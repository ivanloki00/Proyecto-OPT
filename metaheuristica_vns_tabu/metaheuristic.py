import json
import random
import time
from bisect import bisect_right


class Metaheuristic:
    """VNS (Variable Neighbourhood Search) con búsqueda tabú como búsqueda local.

    Codificación interna única: matriz enfermeras x días de enteros (0 = OFF, i+1 = i-ésimo turno).
    Solo get_best_solution() traduce al formato externo (cadenas, "OFF").

    Ciclo VNS (k recorre los vecindarios de menor a mayor perturbación):
      1. Agitación: movimientos aleatorios factibles del vecindario k.
      2. Búsqueda tabú con lista de candidatos muestreada de la mezcla de vecindarios.
      3. Si mejora la solución base se acepta y k=0; si no, se restaura la base y k+1.
      4. Tras `restart_after` ciclos sin mejorar la mejor global: agitación fuerte desde ella.

    Vecindarios (todos mantienen la cobertura mínima; se comprueba al evaluar):
      cell, swap_day (2 enfermeras, 1 día), row_swap (1 enfermera, 2 días), block_swap (2 enfermeras, varios días).
    """

    OFF = "OFF"

    def __init__(self, time_deadline, problem_path, seed=None, cand_size=200, ls_patience=80,
                 tenure_min=6, tenure_max=14, shake_moves=2, restart_after=40, kick_moves=12,
                 block_max=6, row_gap_max=7, neighborhood_weights=(0.40, 0.30, 0.15, 0.15), **kwargs):
        self.time_deadline = time_deadline
        self.problem_path = problem_path
        self.seed = seed
        self.cand_size = cand_size  # candidatos evaluados por iteración tabú
        self.ls_patience = ls_patience  # iteraciones tabú sin mejorar antes de cortar la búsqueda local
        self.tenure_min = tenure_min
        self.tenure_max = tenure_max
        self.shake_moves = shake_moves  # movimientos aleatorios de la agitación
        self.restart_after = restart_after  # ciclos sin mejora global antes de la agitación fuerte
        self.kick_moves = kick_moves  # movimientos de la agitación fuerte (diversificación)
        self.block_max = block_max  # longitud máxima del bloque en block_swap
        self.row_gap_max = row_gap_max  # distancia máxima entre los dos días de row_swap
        # probabilidad de cada vecindario en la búsqueda tabú: (cell, swap_day, row_swap, block_swap)
        self.neighborhood_weights = neighborhood_weights

        self.best_solution = None  # codificación interna (enteros)
        self.termination_reason = None
        self._best_cost = None

    # ------------------------------------------------------------------
    # Interfaz de la plantilla
    # ------------------------------------------------------------------
    def read_problem_instance(self, problem_path):
        """Solo lee y guarda el JSON de la instancia (sin precálculos)."""
        with open(problem_path, encoding="utf-8") as handle:
            instance = json.load(handle)
        self._days = instance["number_of_days"]
        self._shifts = instance["shifts"]
        self._nurses = instance["nurses"]

    def get_best_solution(self):
        """Mejor solución encontrada hasta ahora en formato externo (lista de listas de cadenas, "OFF")."""
        if self.best_solution is None:
            return None
        names = [self.OFF] + [s["shift_id"] for s in self._shifts]
        return [[names[x] for x in row] for row in self.best_solution]

    def run(self):
        self.read_problem_instance(self.problem_path)
        
        start = time.monotonic()
        self._end = start + self.time_deadline - min(0.5, 0.05 * self.time_deadline)
        self.best_solution = None
        self.termination_reason = "interrupted"
        self._prepare()
        rng = random.Random(self.seed)

        initial = self._construct()
        if initial is None:
            self.termination_reason = "init_failed: a shift cannot be covered"
            return
        self._load(initial)
        self._best_cost = self._total
        self.best_solution = [r[:] for r in self._sched]

        self._vns(rng)
        self.termination_reason = "optimum_reached" if self._best_cost <= 0 else "deadline"

    # ------------------------------------------------------------------
    # Preparación de datos (todo en enteros)
    # ------------------------------------------------------------------
    def _prepare(self):
        D, S, N = self._days, len(self._shifts), len(self._nurses)
        self._D, self._S, self._N = D, S, N
        code = {self.OFF: 0}
        code.update({s["shift_id"]: i + 1 for i, s in enumerate(self._shifts)})
        self._dem = [[0] * D] + [list(s["demand"]) for s in self._shifts]
        self._weekends = [(d, d + 1) for d in range(5, D - 1, 7)]

        self._q = []  # q[n][s]: la enfermera n puede cubrir el turno s
        self._opts = []  # códigos que puede tomar cada enfermera (incluye 0)
        self._params = []
        for nurse in self._nurses:
            skills = set(nurse.get("skills", []))
            q = [True] + [s["needed_skill"] in skills for s in self._shifts]
            self._q.append(q)
            self._opts.append([c for c in range(S + 1) if q[c]])
            pats = []
            for p in nurse.get("unwanted_patterns", []):
                toks = [code.get(t, -1) for t in p.split("-")]
                if len(toks) <= D:
                    pats.append((toks, len(toks), toks[0]))
            doff = [d for d in nurse.get("days_off_requests", []) if 0 <= d < D]
            soff = [(r["day"], code[r["shift_type"]]) for r in nurse.get("shift_off_requests", [])
                    if 0 <= r["day"] < D and r["shift_type"] in code]
            self._params.append((
                nurse["min_assignments"], nurse["max_assignments"],
                nurse["min_consecutive_days"], nurse["max_consecutive_days"],
                nurse["min_consecutive_free_days"], nurse["max_consecutive_free_days"],
                bool(nurse.get("complete_weekends")), bool(nurse.get("same_shift_weekend")),
                pats, doff, soff,
            ))

        gens = [self._gen_cell, self._gen_swap_day, self._gen_row_swap, self._gen_block_swap]
        weights = list(self.neighborhood_weights)
        if N < 2:  # swap_day y block_swap necesitan dos enfermeras
            gens, weights = [gens[0], gens[2]], [weights[0], weights[2]]
        total = sum(weights)
        self._gens = gens
        self._cum = [sum(weights[:i + 1]) / total for i in range(len(weights))]
        self._cum[-1] = 1.0 + 1e-9

    # ------------------------------------------------------------------
    # Función objetivo: penalización blanda por enfermera + demanda
    # ------------------------------------------------------------------
    def _row_cost(self, n, row):
        """Todas las penalizaciones de la enfermera n salvo la demanda."""
        min_a, max_a, min_c, max_c, min_f, max_f, comp, same, pats, doff, soff = self._params[n]
        cost = work = run = 0
        prev = row[0] != 0
        for x in row + [-1]:  # el centinela cierra la última racha
            w = x > 0 if x >= 0 else not prev
            if x > 0:
                work += 1
            if w == prev:
                run += 1
                continue
            lo, hi = (min_c, max_c) if prev else (min_f, max_f)
            cost += max(0, lo - run) + max(0, run - hi)
            prev, run = w, 1
        cost += max(0, min_a - work) + max(0, work - max_a)

        if comp or same:
            for sat, sun in self._weekends:
                a, b = row[sat], row[sun]
                if comp and (a == 0) != (b == 0):
                    cost += 1
                if same and a and b and a != b:
                    cost += 1
        for pat, length, first in pats:
            for s in range(self._D - length + 1):
                if row[s] == first and row[s:s + length] == pat:
                    cost += 1
        cost += sum(1 for d in doff if row[d])
        cost += sum(1 for d, s in soff if row[d] == s)
        return cost

    # ------------------------------------------------------------------
    # Estado de la solución actual con costes incrementales
    # (_sched, _row_cost_list, _cnt[s][d] = nº de enfermeras en el turno s el día d, _total)
    # ------------------------------------------------------------------
    def _load(self, codes):
        self._sched = [list(r) for r in codes]
        self._rc = [self._row_cost(n, r) for n, r in enumerate(self._sched)]
        self._cnt = [[0] * self._D for _ in range(self._S + 1)]
        for row in self._sched:
            for d, x in enumerate(row):
                if x:
                    self._cnt[x][d] += 1
        demand = sum(abs(self._cnt[s][d] - self._dem[s][d])
                     for s in range(1, self._S + 1) for d in range(self._D))
        self._total = demand + sum(self._rc)

    def _evaluate(self, changes):
        """Evalúa sin aplicar. changes = ((enfermera, día, nuevo_código), ...). None si deja un turno sin cubrir."""
        D, cnt, dem = self._D, self._cnt, self._dem
        dc, rows = {}, {}
        for n, d, v in changes:
            row = rows.get(n) or rows.setdefault(n, self._sched[n][:])
            old, row[d] = row[d], v
            if old:
                dc[old * D + d] = dc.get(old * D + d, 0) - 1
            if v:
                dc[v * D + d] = dc.get(v * D + d, 0) + 1
        delta = 0
        for key, k in dc.items():
            s, d = divmod(key, D)
            new = cnt[s][d] + k
            if new < 1:
                return None
            delta += abs(new - dem[s][d]) - abs(cnt[s][d] - dem[s][d])
        costs = {n: self._row_cost(n, row) for n, row in rows.items()}
        delta += sum(c - self._rc[n] for n, c in costs.items())
        return delta, dc, rows, costs

    def _apply(self, ev):
        delta, dc, rows, costs = ev
        for key, k in dc.items():
            s, d = divmod(key, self._D)
            self._cnt[s][d] += k
        for n, row in rows.items():
            self._sched[n] = row
            self._rc[n] = costs[n]
        self._total += delta

    # ------------------------------------------------------------------
    # Construcción inicial factible
    # ------------------------------------------------------------------
    def _construct(self):
        """Cada día cubre cada turno con una enfermera cualificada (emparejamiento con caminos
        aumentantes) y después rellena hacia la demanda preferida."""
        D, S, N = self._D, self._S, self._N
        cand = [[n for n in range(N) if self._q[n][s]] for s in range(S + 1)]
        order = sorted(range(1, S + 1), key=lambda s: len(cand[s]))
        max_a = [p[1] for p in self._params]
        sched = [[0] * D for _ in range(N)]
        worked = [0] * N

        for d in range(D):
            def key(n, s):
                p = self._params[n]
                return (len(self._opts[n]), d in p[9] or (d, s) in p[10], worked[n] / max(1, max_a[n]), n)

            owner = {}  # enfermera -> turno

            def augment(s, seen):
                for n in sorted(cand[s], key=lambda m: key(m, s)):
                    if n not in seen:
                        seen.add(n)
                        if n not in owner or augment(owner[n], seen):
                            owner[n] = s
                            return True
                return False

            for s in order:
                free = [n for n in cand[s] if n not in owner]
                if free:
                    owner[min(free, key=lambda n: key(n, s))] = s
                elif not augment(s, set()):
                    return None
            count = [0] * (S + 1)
            for n, s in owner.items():
                sched[n][d] = s
                worked[n] += 1
                count[s] += 1

            for s in order:  # relleno hacia la demanda
                for _ in range(self._dem[s][d] - count[s]):
                    free = [n for n in cand[s] if sched[n][d] == 0 and worked[n] < max_a[n]
                            and d not in self._params[n][9] and (d, s) not in self._params[n][10]]
                    if not free:
                        break
                    n = min(free, key=lambda m: key(m, s))
                    sched[n][d] = s
                    worked[n] += 1
                    count[s] += 1
        return sched

    # ------------------------------------------------------------------
    # Vecindarios: devuelven ((enfermera, día, nuevo_código), ...) o None
    # ------------------------------------------------------------------
    def _gen_cell(self, rng):
        n, d = rng.randrange(self._N), rng.randrange(self._D)
        v = rng.choice(self._opts[n])
        return None if v == self._sched[n][d] else ((n, d, v),)

    def _gen_swap_day(self, rng):
        a, b = rng.sample(range(self._N), 2)
        d = rng.randrange(self._D)
        ca, cb = self._sched[a][d], self._sched[b][d]
        if ca == cb or not self._q[a][cb] or not self._q[b][ca]:
            return None
        return ((a, d, cb), (b, d, ca))

    def _gen_row_swap(self, rng):
        n, d1 = rng.randrange(self._N), rng.randrange(self._D)
        d2 = d1 + rng.randint(1, self.row_gap_max)
        if d2 >= self._D or self._sched[n][d1] == self._sched[n][d2]:
            return None
        return ((n, d1, self._sched[n][d2]), (n, d2, self._sched[n][d1]))

    def _gen_block_swap(self, rng):
        a, b = rng.sample(range(self._N), 2)
        length = min(rng.randint(2, self.block_max), self._D)
        d0 = rng.randrange(self._D - length + 1)
        changes = []
        for d in range(d0, d0 + length):
            ca, cb = self._sched[a][d], self._sched[b][d]
            if ca != cb and self._q[a][cb] and self._q[b][ca]:
                changes += [(a, d, cb), (b, d, ca)]
        return tuple(changes) if len(changes) >= 4 else None

    # ------------------------------------------------------------------
    # VNS + búsqueda tabú
    # ------------------------------------------------------------------
    def _done(self):
        return self._best_cost <= 0 or time.monotonic() >= self._end

    def _shake(self, rng, gen, n_moves):
        """Aplica n_moves movimientos factibles aleatorios (gen=None: vecindario al azar)."""
        applied = tries = 0
        while applied < n_moves and tries < 30 * n_moves:
            tries += 1
            g = gen or self._gens[bisect_right(self._cum, rng.random())]
            changes = g(rng)
            ev = self._evaluate(changes) if changes else None
            if ev:
                self._apply(ev)
                applied += 1

    def _tabu_search(self, rng):
        """Búsqueda tabú desde la solución actual. Tras mover una celda se prohíbe restaurar su valor
        anterior durante `tenure` iteraciones (salvo aspiración: mejora la mejor global).
        Devuelve (mejor solución local, coste)."""
        D, S1 = self._D, self._S + 1
        tabu = [0] * (self._N * D * S1)
        best_cost, best = self._total, [r[:] for r in self._sched]
        since = it = 0
        while since < self.ls_patience and not self._done():
            it += 1
            chosen, chosen_delta = None, float("inf")
            for _ in range(self.cand_size):
                changes = self._gens[bisect_right(self._cum, rng.random())](rng)
                ev = self._evaluate(changes) if changes else None
                if ev is None or ev[0] >= chosen_delta:
                    continue
                aspiration = self._total + ev[0] < self._best_cost
                if not aspiration and any(tabu[(n * D + d) * S1 + v] > it for n, d, v in changes):
                    continue
                chosen, chosen_delta = (changes, ev), ev[0]
            if chosen is None:
                since += 1
                continue

            changes, ev = chosen
            tenure = rng.randint(self.tenure_min, self.tenure_max)
            for n, d, _ in changes:
                tabu[(n * D + d) * S1 + self._sched[n][d]] = it + tenure
            self._apply(ev)

            if self._total < best_cost:
                best_cost, best, since = self._total, [r[:] for r in self._sched], 0
                if best_cost < self._best_cost:
                    self._best_cost = best_cost
                    self.best_solution = [r[:] for r in best]
            else:
                since += 1
        return best, best_cost

    def _vns(self, rng):
        k, stale = 0, 0
        while not self._done():
            before = self._best_cost
            base, base_cost = [r[:] for r in self._sched], self._total

            if stale >= self.restart_after:  # diversificación: agitación fuerte desde la mejor global
                self._load(self.best_solution)
                self._shake(rng, None, self.kick_moves)
                self._load(self._tabu_search(rng)[0])
                k = stale = 0
                continue

            self._shake(rng, self._gens[k], self.shake_moves)
            local, cost = self._tabu_search(rng)
            if cost <= base_cost:
                self._load(local)
                k = 0 if cost < base_cost else (k + 1) % len(self._gens)
            else:
                self._load(base)
                k = (k + 1) % len(self._gens)
            stale = 0 if self._best_cost < before else stale + 1
