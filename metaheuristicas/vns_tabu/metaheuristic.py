import json
import random
import time
from bisect import bisect_right


class Metaheuristic:
    """VNS (Variable Neighbourhood Search) con búsqueda tabú como búsqueda local, para el problema
    de planificación de turnos de enfermería (Nurse Rostering Problem).

    Codificación interna única: matriz enfermeras x días de enteros (0 = OFF, i+1 = i-ésimo turno).
    Solo get_best_solution() traduce al formato externo (cadenas, "OFF").

    Función objetivo (a minimizar): penalización de demanda (|enfermeras asignadas - demanda| por día y
    turno) más las penalizaciones blandas de cada enfermera (ver _row_cost).
    Restricción dura: cada turno de cada día debe tener al menos una enfermera cualificada.

    Ciclo VNS (k recorre los vecindarios de menor a mayor perturbación):
      1. Agitación: movimientos aleatorios factibles del vecindario k.
      2. Búsqueda tabú con lista de candidatos muestreada de la mezcla de vecindarios.
      3. Si mejora la solución base se acepta y k=0; si no, se restaura la base y k+1.
      4. Tras `restart_after` ciclos sin mejorar la mejor global: agitación fuerte desde ella.

    Vecindarios (todos mantienen la cobertura mínima; se comprueba al evaluar):
      cell, swap_day (2 enfermeras, 1 día), row_swap (1 enfermera, 2 días), block_swap (2 enfermeras, varios días).

    Estructura del archivo:
      - Interfaz de la plantilla: __init__, read_problem_instance, get_best_solution, run.
      - Preparación de datos y función objetivo: _prepare, _row_cost.
      - Estado con costes incrementales: _load, _evaluate, _apply.
      - Solución inicial: _construct.
      - Vecindarios: _gen_cell, _gen_swap_day, _gen_row_swap, _gen_block_swap.
      - Búsqueda: _done, _shake, _tabu_search, _vns.
    """

    OFF = "OFF"  # etiqueta externa de "sin turno"; su código interno es 0

    def __init__(self, time_deadline, problem_path, seed=None, cand_size=200, ls_patience=80,
                 tenure_min=6, tenure_max=14, shake_moves=2, restart_after=40, kick_moves=12,
                 block_max=6, row_gap_max=7, neighborhood_weights=(0.40, 0.30, 0.15, 0.15), **kwargs):
        """Guarda los parámetros. No lee la instancia ni hace cálculos (eso ocurre en run()).

        Args:
            time_deadline: tiempo máximo de cómputo en segundos (lo controla el torneo).
            problem_path: ruta del JSON con la instancia.
            seed: semilla del generador aleatorio (None = aleatoria).
            Resto: hiperparámetros de la búsqueda (valores y evidencia en PARAMETROS.md).
            **kwargs: se aceptan y se ignoran, para no fallar si el torneo pasa parámetros extra.
        """
        self.time_deadline = time_deadline
        self.problem_path = problem_path
        self.seed = seed
        self.cand_size = cand_size  # candidatos evaluados por iteración tabú
        self.ls_patience = ls_patience  # iteraciones tabú sin mejorar antes de cortar la búsqueda local
        self.tenure_min = tenure_min  # tenencia tabú mínima (iteraciones)
        self.tenure_max = tenure_max  # tenencia tabú máxima (iteraciones)
        self.shake_moves = shake_moves  # movimientos aleatorios de la agitación
        self.restart_after = restart_after  # ciclos sin mejora global antes de la agitación fuerte
        self.kick_moves = kick_moves  # movimientos de la agitación fuerte (diversificación)
        self.block_max = block_max  # longitud máxima del bloque en block_swap
        self.row_gap_max = row_gap_max  # distancia máxima entre los dos días de row_swap
        # probabilidad de cada vecindario en la búsqueda tabú: (cell, swap_day, row_swap, block_swap)
        self.neighborhood_weights = neighborhood_weights

        self.best_solution = None  # mejor solución global, en codificación interna (enteros)
        self.termination_reason = None  # "optimum_reached", "deadline", "interrupted" o "init_failed: ..."
        self._best_cost = None  # coste de la mejor solución global

    # ------------------------------------------------------------------
    # Interfaz de la plantilla
    # ------------------------------------------------------------------
    def read_problem_instance(self, problem_path):
        """Solo lee y guarda el JSON de la instancia (sin precálculos)."""
        with open(problem_path, encoding="utf-8") as handle:
            instance = json.load(handle)
        self._days = instance["number_of_days"]  # horizonte de planificación (D)
        self._shifts = instance["shifts"]  # lista de turnos: shift_id, needed_skill, demand (por día)
        self._nurses = instance["nurses"]  # lista de enfermeras con sus habilidades, límites y preferencias

    def get_best_solution(self):
        """Mejor solución encontrada hasta ahora en formato externo (lista de listas de cadenas, "OFF").

        Es el único punto donde se traducen los enteros internos a cadenas. Se puede llamar en cualquier
        momento (incluso mientras la búsqueda está en marcha) porque best_solution se actualiza al mejorar.
        """
        if self.best_solution is None:
            return None
        # names[código] = etiqueta externa: names[0] = "OFF", names[i+1] = identificador del i-ésimo turno
        names = [self.OFF] + [s["shift_id"] for s in self._shifts]
        return [[names[x] for x in row] for row in self.best_solution]

    def run(self):
        """Ejecuta todo el algoritmo: lectura, preparación, solución inicial y VNS hasta agotar el tiempo."""
        # Se lee la instancia antes de tomar el tiempo de inicio: el tiempo de lectura no se descuenta
        # del presupuesto time_deadline.
        self.read_problem_instance(self.problem_path)

        start = time.monotonic()
        # Instante límite de la búsqueda: se deja un margen de seguridad (el menor entre 0,5 s y el 5 %
        # del tiempo) para terminar antes de que el torneo corte la ejecución.
        self._end = start + self.time_deadline - min(0.5, 0.05 * self.time_deadline)
        self.best_solution = None
        self.termination_reason = "interrupted"  # valor por defecto si algo corta la ejecución antes de acabar
        self._prepare()
        rng = random.Random(self.seed)

        # Solución inicial factible (cobertura mínima garantizada). Si no existe, la instancia es infactible.
        initial = self._construct()
        if initial is None:
            self.termination_reason = "init_failed: a shift cannot be covered"
            return
        self._load(initial)
        self._best_cost = self._total
        self.best_solution = [r[:] for r in self._sched]  # copia: la mejor global ya es consultable

        self._vns(rng)
        self.termination_reason = "optimum_reached" if self._best_cost <= 0 else "deadline"

    # ------------------------------------------------------------------
    # Preparación de datos (todo en enteros)
    # ------------------------------------------------------------------
    def _prepare(self):
        """Convierte la instancia a una forma numérica y precalcula lo que usa la búsqueda.

        Define, entre otros: D (días), S (turnos), N (enfermeras); _dem (demanda), _q (cualificaciones),
        _opts (códigos permitidos por enfermera), _params (límites y preferencias por enfermera),
        _weekends (parejas sábado-domingo) y los vecindarios con sus probabilidades acumuladas.
        """
        D, S, N = self._days, len(self._shifts), len(self._nurses)
        self._D, self._S, self._N = D, S, N
        # Codificación: "OFF" -> 0 y el i-ésimo turno de la instancia -> i+1
        code = {self.OFF: 0}
        code.update({s["shift_id"]: i + 1 for i, s in enumerate(self._shifts)})
        # _dem[s][d] = demanda preferida del turno s el día d (la fila 0 se rellena con ceros: OFF no tiene demanda)
        self._dem = [[0] * D] + [list(s["demand"]) for s in self._shifts]
        # Parejas (sábado, domingo) de cada semana. Se asume que el día 0 es lunes, así que los fines de
        # semana son los días 5-6, 12-13, ...
        self._weekends = [(d, d + 1) for d in range(5, D - 1, 7)]

        self._q = []  # q[n][s]: la enfermera n puede cubrir el turno s
        self._opts = []  # códigos que puede tomar cada enfermera (incluye 0)
        self._params = []  # parámetros de cada enfermera, en una tupla (ver más abajo)
        for nurse in self._nurses:
            skills = set(nurse.get("skills", []))
            # Puede cubrir el turno s si tiene la habilidad que exige. OFF (índice 0) siempre es posible.
            q = [True] + [s["needed_skill"] in skills for s in self._shifts]
            self._q.append(q)
            self._opts.append([c for c in range(S + 1) if q[c]])
            # Patrones no deseados (p. ej. "L-E"): lista de códigos. Un turno desconocido se codifica -1,
            # de modo que ese patrón nunca coincide. Se descartan los más largos que el horizonte.
            pats = []
            for p in nurse.get("unwanted_patterns", []):
                toks = [code.get(t, -1) for t in p.split("-")]
                if len(toks) <= D:
                    pats.append((toks, len(toks), toks[0]))  # (patrón, longitud, primer código para filtrar rápido)
            # Días libres solicitados y turnos libres solicitados (día, código), ignorando datos fuera de rango
            doff = [d for d in nurse.get("days_off_requests", []) if 0 <= d < D]
            soff = [(r["day"], code[r["shift_type"]]) for r in nurse.get("shift_off_requests", [])
                    if 0 <= r["day"] < D and r["shift_type"] in code]
            # Tupla de parámetros (el orden se desempaqueta en _row_cost):
            # (mín/máx asignaciones, mín/máx días seguidos trabajando, mín/máx días seguidos libres,
            #  fines de semana completos, mismo turno el fin de semana, patrones, días libres, turnos libres)
            self._params.append((
                nurse["min_assignments"], nurse["max_assignments"],
                nurse["min_consecutive_days"], nurse["max_consecutive_days"],
                nurse["min_consecutive_free_days"], nurse["max_consecutive_free_days"],
                bool(nurse.get("complete_weekends")), bool(nurse.get("same_shift_weekend")),
                pats, doff, soff,
            ))

        # Vecindarios disponibles y probabilidad de elegir cada uno (se normalizan los pesos)
        gens = [self._gen_cell, self._gen_swap_day, self._gen_row_swap, self._gen_block_swap]
        weights = list(self.neighborhood_weights)
        if N < 2:  # swap_day y block_swap necesitan dos enfermeras
            gens, weights = [gens[0], gens[2]], [weights[0], weights[2]]
        total = sum(weights)
        self._gens = gens
        # Probabilidades acumuladas: con bisect_right(self._cum, random()) se elige un vecindario.
        self._cum = [sum(weights[:i + 1]) / total for i in range(len(weights))]
        # El último valor se deja ligeramente por encima de 1 para que el redondeo en coma flotante
        # nunca devuelva un índice fuera de rango.
        self._cum[-1] = 1.0 + 1e-9

    # ------------------------------------------------------------------
    # Función objetivo: penalización blanda por enfermera + demanda
    # ------------------------------------------------------------------
    def _row_cost(self, n, row):
        """Todas las penalizaciones de la enfermera n salvo la demanda.

        Suma, para la fila `row` (los turnos de n en cada día, codificados):
          - desviación del número total de asignaciones respecto a su mínimo y máximo;
          - desviación de cada racha de días trabajados y de días libres respecto a sus límites;
          - fines de semana incompletos (si lo exige) y con distinto turno sábado/domingo (si lo exige);
          - apariciones de patrones no deseados;
          - días libres y turnos libres solicitados que no se respetan.
        """
        min_a, max_a, min_c, max_c, min_f, max_f, comp, same, pats, doff, soff = self._params[n]
        cost = work = run = 0
        prev = row[0] != 0  # ¿el día anterior se trabajaba? (arranca con el estado del día 0)
        # Se recorre la fila con un centinela (-1) al final para cerrar y penalizar también la última racha
        for x in row + [-1]:
            w = x > 0 if x >= 0 else not prev  # ¿trabaja ese día? (con el centinela se fuerza un cambio de estado)
            if x > 0:
                work += 1  # cuenta de asignaciones totales
            if w == prev:
                run += 1  # la racha actual continúa
                continue
            # La racha termina: se penaliza cuánto se pasa o no llega a los límites de su tipo
            lo, hi = (min_c, max_c) if prev else (min_f, max_f)
            cost += max(0, lo - run) + max(0, run - hi)
            prev, run = w, 1  # empieza una racha nueva
        cost += max(0, min_a - work) + max(0, work - max_a)

        # Fines de semana: completo = trabaja sábado y domingo, o ninguno; mismo turno = igual en ambos días
        if comp or same:
            for sat, sun in self._weekends:
                a, b = row[sat], row[sun]
                if comp and (a == 0) != (b == 0):
                    cost += 1
                if same and a and b and a != b:
                    cost += 1
        # Patrones no deseados: se cuenta cada aparición (el primer código filtra antes de comparar la ventana)
        for pat, length, first in pats:
            for s in range(self._D - length + 1):
                if row[s] == first and row[s:s + length] == pat:
                    cost += 1
        cost += sum(1 for d in doff if row[d])  # trabaja un día en que pidió libre
        cost += sum(1 for d, s in soff if row[d] == s)  # tiene un turno que pidió no hacer ese día
        return cost

    # ------------------------------------------------------------------
    # Estado de la solución actual con costes incrementales
    # (_sched, _row_cost_list, _cnt[s][d] = nº de enfermeras en el turno s el día d, _total)
    # ------------------------------------------------------------------
    def _load(self, codes):
        """Carga una matriz de códigos como solución actual y calcula todo su estado desde cero:
        _sched (matriz), _rc (coste de cada fila), _cnt (enfermeras por turno y día) y _total (coste total)."""
        self._sched = [list(r) for r in codes]
        self._rc = [self._row_cost(n, r) for n, r in enumerate(self._sched)]
        self._cnt = [[0] * self._D for _ in range(self._S + 1)]
        for row in self._sched:
            for d, x in enumerate(row):
                if x:
                    self._cnt[x][d] += 1
        # Penalización de demanda: desviación absoluta entre asignadas y preferidas, por turno y día
        demand = sum(abs(self._cnt[s][d] - self._dem[s][d])
                     for s in range(1, self._S + 1) for d in range(self._D))
        self._total = demand + sum(self._rc)

    def _evaluate(self, changes):
        """Evalúa sin aplicar. changes = ((enfermera, día, nuevo_código), ...). None si deja un turno sin cubrir.

        Calcula el cambio de coste (delta) de un movimiento recalculando solo lo afectado: las filas
        modificadas y los contadores de las parejas (turno, día) que cambian.

        Returns:
            None si el movimiento deja algún turno sin ninguna enfermera (viola la restricción dura);
            si no, (delta, dc, rows, costs), que _apply puede usar sin volver a calcular.
        """
        D, cnt, dem = self._D, self._cnt, self._dem
        # dc: cambio en el nº de enfermeras de cada pareja (turno, día), con clave turno * D + día
        # rows: copia modificada de cada fila afectada (n -> fila nueva)
        dc, rows = {}, {}
        for n, d, v in changes:
            row = rows.get(n) or rows.setdefault(n, self._sched[n][:])  # copia la fila solo la primera vez
            old, row[d] = row[d], v  # guarda el valor anterior y escribe el nuevo
            if old:
                dc[old * D + d] = dc.get(old * D + d, 0) - 1  # deja de cubrir el turno anterior
            if v:
                dc[v * D + d] = dc.get(v * D + d, 0) + 1  # pasa a cubrir el turno nuevo
        delta = 0
        for key, k in dc.items():
            s, d = divmod(key, D)  # decodifica la clave: turno s, día d
            new = cnt[s][d] + k
            if new < 1:
                return None  # restricción dura: cada turno debe tener al menos una enfermera
            delta += abs(new - dem[s][d]) - abs(cnt[s][d] - dem[s][d])  # cambio en la desviación de demanda
        # Coste de las filas afectadas tras el movimiento, y diferencia respecto al coste actual
        costs = {n: self._row_cost(n, row) for n, row in rows.items()}
        delta += sum(c - self._rc[n] for n, c in costs.items())
        return delta, dc, rows, costs

    def _apply(self, ev):
        """Aplica un movimiento ya evaluado (resultado de _evaluate) actualizando el estado sin recalcularlo."""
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
        aumentantes) y después rellena hacia la demanda preferida.

        Returns:
            La matriz de códigos (enfermeras x días), o None si algún día no se puede cubrir un turno.
        """
        D, S, N = self._D, self._S, self._N
        # cand[s] = enfermeras que pueden cubrir el turno s. order = turnos con menos candidatas primero
        # (los más difíciles de cubrir se asignan antes).
        cand = [[n for n in range(N) if self._q[n][s]] for s in range(S + 1)]
        order = sorted(range(1, S + 1), key=lambda s: len(cand[s]))
        max_a = [p[1] for p in self._params]  # máximo de asignaciones de cada enfermera
        sched = [[0] * D for _ in range(N)]
        worked = [0] * N  # turnos asignados hasta ahora a cada enfermera

        for d in range(D):
            # Prioridad de la enfermera n para el turno s el día d (menor tupla = se prefiere antes):
            #   1) menos opciones de turno (se reservan las más polivalentes para los turnos difíciles),
            #   2) que no haya pedido libre ese día o ese turno,
            #   3) menor carga relativa (asignadas / máximo),
            #   4) índice, para desempatar.
            def key(n, s):
                p = self._params[n]
                return (len(self._opts[n]), d in p[9] or (d, s) in p[10], worked[n] / max(1, max_a[n]), n)

            owner = {}  # enfermera -> turno que cubre ese día

            # Camino aumentante (emparejamiento bipartito): intenta asignar el turno s a una candidata;
            # si está ocupada, intenta reubicar a quien la ocupa en otro turno.
            def augment(s, seen):
                for n in sorted(cand[s], key=lambda m: key(m, s)):
                    if n not in seen:
                        seen.add(n)
                        if n not in owner or augment(owner[n], seen):
                            owner[n] = s
                            return True
                return False

            # Cobertura mínima: un turno cada vez, primero con candidatas libres y, si no hay, reubicando
            for s in order:
                free = [n for n in cand[s] if n not in owner]
                if free:
                    owner[min(free, key=lambda n: key(n, s))] = s
                elif not augment(s, set()):
                    return None  # no hay forma de cubrir este turno: instancia infactible
            count = [0] * (S + 1)  # enfermeras asignadas a cada turno este día
            for n, s in owner.items():
                sched[n][d] = s
                worked[n] += 1
                count[s] += 1

            for s in order:  # relleno hacia la demanda
                for _ in range(self._dem[s][d] - count[s]):
                    # Candidatas libres ese día, con asignaciones disponibles y sin solicitud de libre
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
    # Cada generador propone un movimiento aleatorio sobre la solución actual. Devuelve None si el
    # muestreo no produce un movimiento válido (p. ej., cambia a un valor igual o una enfermera no
    # cualificada). La cobertura mínima no se comprueba aquí, sino en _evaluate.
    def _gen_cell(self, rng):
        """Vecindario 0 (cell): cambia el turno de una enfermera en un día (puede pasar a OFF)."""
        n, d = rng.randrange(self._N), rng.randrange(self._D)
        v = rng.choice(self._opts[n])  # solo valores que la enfermera puede tomar
        return None if v == self._sched[n][d] else ((n, d, v),)

    def _gen_swap_day(self, rng):
        """Vecindario 1 (swap_day): dos enfermeras intercambian sus turnos de un mismo día."""
        a, b = rng.sample(range(self._N), 2)  # dos enfermeras distintas
        d = rng.randrange(self._D)
        ca, cb = self._sched[a][d], self._sched[b][d]
        # No tiene sentido si son iguales, y cada una debe poder hacer el turno de la otra
        if ca == cb or not self._q[a][cb] or not self._q[b][ca]:
            return None
        return ((a, d, cb), (b, d, ca))

    def _gen_row_swap(self, rng):
        """Vecindario 2 (row_swap): una enfermera intercambia sus turnos de dos días cercanos."""
        n, d1 = rng.randrange(self._N), rng.randrange(self._D)
        d2 = d1 + rng.randint(1, self.row_gap_max)  # segundo día, hasta row_gap_max días después
        if d2 >= self._D or self._sched[n][d1] == self._sched[n][d2]:
            return None
        return ((n, d1, self._sched[n][d2]), (n, d2, self._sched[n][d1]))

    def _gen_block_swap(self, rng):
        """Vecindario 3 (block_swap): dos enfermeras intercambian sus turnos en una ventana de días seguidos."""
        a, b = rng.sample(range(self._N), 2)
        length = min(rng.randint(2, self.block_max), self._D)  # longitud de la ventana
        d0 = rng.randrange(self._D - length + 1)  # primer día de la ventana
        changes = []
        for d in range(d0, d0 + length):
            ca, cb = self._sched[a][d], self._sched[b][d]
            # Solo se intercambian los días en que difieren y ambas pueden hacer el turno de la otra
            if ca != cb and self._q[a][cb] and self._q[b][ca]:
                changes += [(a, d, cb), (b, d, ca)]
        # Se exige al menos 2 días distintos (4 cambios); con uno sería igual que swap_day
        return tuple(changes) if len(changes) >= 4 else None

    # ------------------------------------------------------------------
    # VNS + búsqueda tabú
    # ------------------------------------------------------------------
    def _done(self):
        """Condición de parada: se alcanzó el óptimo (coste 0) o se agotó el tiempo."""
        return self._best_cost <= 0 or time.monotonic() >= self._end

    def _shake(self, rng, gen, n_moves):
        """Aplica n_moves movimientos factibles aleatorios (gen=None: vecindario al azar).

        Es la agitación (perturbación) del VNS: los movimientos se aplican sin mirar si empeoran el coste,
        pero sí deben ser factibles. Hay un máximo de intentos por si el vecindario casi nunca produce
        movimientos válidos.
        """
        applied = tries = 0
        while applied < n_moves and tries < 30 * n_moves:
            tries += 1
            # Con gen=None se elige un vecindario según las probabilidades acumuladas
            g = gen or self._gens[bisect_right(self._cum, rng.random())]
            changes = g(rng)
            ev = self._evaluate(changes) if changes else None  # None si no es válido o no es factible
            if ev:
                self._apply(ev)
                applied += 1

    def _tabu_search(self, rng):
        """Búsqueda tabú desde la solución actual. Tras mover una celda se prohíbe restaurar su valor
        anterior durante `tenure` iteraciones (salvo aspiración: mejora la mejor global).
        Devuelve (mejor solución local, coste).

        En cada iteración se evalúan cand_size movimientos aleatorios y se aplica el mejor admisible,
        aunque empeore el coste. Termina tras ls_patience iteraciones sin mejorar la mejor solución local,
        o cuando _done() lo indica. Actualiza la mejor global (best_solution) en cuanto se supera.
        """
        D, S1 = self._D, self._S + 1
        # Memoria tabú: vector plano indexado por (enfermera, día, valor). Cada entrada guarda la iteración
        # hasta la que está prohibido poner ese valor en esa celda.
        tabu = [0] * (self._N * D * S1)
        best_cost, best = self._total, [r[:] for r in self._sched]  # mejor solución local
        since = it = 0  # since: iteraciones sin mejorar la local; it: contador de iteraciones
        while since < self.ls_patience and not self._done():
            it += 1
            chosen, chosen_delta = None, float("inf")  # mejor candidato admisible de esta iteración
            for _ in range(self.cand_size):
                changes = self._gens[bisect_right(self._cum, rng.random())](rng)
                ev = self._evaluate(changes) if changes else None
                if ev is None or ev[0] >= chosen_delta:
                    continue  # no válido, no factible o no mejora al mejor candidato actual
                # Aspiración: un movimiento tabú se permite si deja el coste por debajo de la mejor global
                aspiration = self._total + ev[0] < self._best_cost
                if not aspiration and any(tabu[(n * D + d) * S1 + v] > it for n, d, v in changes):
                    continue  # es tabú: pone en alguna celda un valor recién abandonado
                chosen, chosen_delta = (changes, ev), ev[0]
            if chosen is None:
                since += 1  # ningún candidato admisible: la iteración cuenta como sin mejora
                continue

            changes, ev = chosen
            tenure = rng.randint(self.tenure_min, self.tenure_max)
            # Se marcan como tabú los valores que se abandonan (para no volver a ellos durante `tenure`)
            for n, d, _ in changes:
                tabu[(n * D + d) * S1 + self._sched[n][d]] = it + tenure
            self._apply(ev)

            if self._total < best_cost:
                best_cost, best, since = self._total, [r[:] for r in self._sched], 0
                if best_cost < self._best_cost:  # además mejora la mejor global: se guarda
                    self._best_cost = best_cost
                    self.best_solution = [r[:] for r in best]
            else:
                since += 1
        return best, best_cost

    def _vns(self, rng):
        """Bucle principal del VNS: agitación en el vecindario k, búsqueda tabú y decisión de aceptación.

        k indexa los vecindarios (de menor a mayor perturbación) y vuelve a 0 tras el último.
        stale cuenta los ciclos seguidos sin mejorar la mejor global.
        """
        k, stale = 0, 0
        while not self._done():
            before = self._best_cost  # para saber luego si este ciclo mejoró la mejor global
            base, base_cost = [r[:] for r in self._sched], self._total  # solución de partida del ciclo

            if stale >= self.restart_after:  # diversificación: agitación fuerte desde la mejor global
                self._load(self.best_solution)
                self._shake(rng, None, self.kick_moves)  # vecindarios al azar
                self._load(self._tabu_search(rng)[0])  # se acepta el resultado aunque sea peor
                k = stale = 0
                continue

            self._shake(rng, self._gens[k], self.shake_moves)  # agitación en el vecindario k
            local, cost = self._tabu_search(rng)  # mejor solución local de la búsqueda tabú
            if cost <= base_cost:
                self._load(local)  # mejora o empata con la base: se acepta
                k = 0 if cost < base_cost else (k + 1) % len(self._gens)  # si mejora k=0; si empata, siguiente
            else:
                self._load(base)  # empeora: se restaura la base y se prueba un vecindario más perturbador
                k = (k + 1) % len(self._gens)
            stale = 0 if self._best_cost < before else stale + 1
