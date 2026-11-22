"""
Runner del benchmark (tarea #22).

Uso (desde la carpeta files):
    python runner.py --pilot --data-dir ../instances --out piloto.jsonl   # piloto reducido
    python runner.py --data-dir ../instances --out results.jsonl          # matriz completa

- Cada ejecucion se lanza en un proceso aparte con limite duro de tiempo.
- Guarda una linea JSON por ejecucion en --out (campos en protocol.CAMPOS_RESULTADO).
- Reanuda: si --out ya existe, se saltan los run_id guardados. Para repetir, borra o cambia --out.
- Requiere: ortools. El campo 'commit' solo funciona dentro de un repositorio git.
"""

import argparse, importlib, inspect, json, os, random, subprocess, time
import multiprocessing as mp
from datetime import datetime

import protocol
from schedule_evaluator import evaluate_schedule


def _worker(run, conn):
    """Se ejecuta en un proceso hijo: construye el algoritmo, resuelve y devuelve la solucion."""
    t0 = time.time()
    try:
        random.seed(run["seed"])
        modulo, clase = run["clase"].rsplit(".", 1)
        cls = getattr(importlib.import_module(modulo), clase)
        kwargs = dict(run["params"])
        # Pasa la semilla solo si el constructor la admite (parametro 'seed' o **kwargs)
        sig = inspect.signature(cls.__init__).parameters
        if "seed" in sig or any(p.kind == p.VAR_KEYWORD for p in sig.values()):
            kwargs["seed"] = run["seed"]
        alg = cls(run["deadline"], run["path"], **kwargs)
        alg.run()
        conn.send(("ok", alg.get_best_solution(), time.time() - t0))
    except Exception as e:
        conn.send(("error", f"{type(e).__name__}: {e}", time.time() - t0))


def run_one(run, commit):
    """Ejecuta una corrida con limite duro y devuelve el registro a guardar."""
    recv, send = mp.Pipe(duplex=False)
    p = mp.Process(target=_worker, args=(run, send))
    p.start()
    send.close()
    msg = None
    if recv.poll(run["deadline"] + 10):          # margen de 10 s para arranque y cierre
        try:
            msg = recv.recv()
        except EOFError:                           # el hijo murio sin responder
            msg = ("error", "el proceso termino sin devolver resultado", 0.0)
    p.join(1)
    if p.is_alive():
        p.terminate()

    rec = {k: run[k] for k in ("run_id", "method", "config", "params", "instance",
                                "repetition", "seed", "deadline")}
    rec.update(status="", feasible=False, objective=None, penalties=None,
               elapsed=0.0, error=None, commit=commit,
               timestamp=datetime.now().isoformat(timespec="seconds"))

    if msg is None:
        rec.update(status="TIMEOUT", elapsed=float(run["deadline"]))
        return rec
    kind, payload, elapsed = msg
    rec["elapsed"] = round(elapsed, 3)
    if kind == "error":
        rec.update(status="ERROR", error=payload)
        return rec
    if not payload:
        rec["status"] = "NO_SOLUTION"
        return rec
    try:
        with open(run["path"], encoding="utf-8") as f:
            res = evaluate_schedule(payload, json.load(f))
    except ValueError as e:                        # dimensiones o turnos invalidos
        rec.update(status="INFEASIBLE", error=str(e))
        return rec
    rec["penalties"] = dict(res.penalties)
    rec["feasible"] = res.feasible
    if not res.feasible:
        rec["status"] = "INFEASIBLE"
    elif elapsed > run["deadline"]:
        rec["status"] = "TIMEOUT"                  # solucion valida pero fuera de tiempo
    else:
        rec.update(status="OK", objective=res.total_penalty)
    return rec


def git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"],
                                       text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true", help="matriz reducida del piloto")
    ap.add_argument("--out", default="results.jsonl")
    ap.add_argument("--data-dir", default=".", help="carpeta con 01.json ... 07.json")
    args = ap.parse_args()

    done = set()
    if os.path.exists(args.out):                   # reanudar: ids ya guardados
        with open(args.out, encoding="utf-8") as f:
            done = {json.loads(l)["run_id"] for l in f if l.strip()}

    runs = [r for r in protocol.build_matrix(args.pilot) if r["run_id"] not in done]
    commit = git_commit()
    print(f"{len(runs)} ejecuciones pendientes ({len(done)} ya hechas)")
    for i, run in enumerate(runs, 1):
        run["path"] = os.path.join(args.data_dir, run["instance"])
        rec = run_one(run, commit)
        with open(args.out, "a", encoding="utf-8") as f:   # una linea por ejecucion
            f.write(json.dumps(rec) + "\n")
        print(f"[{i}/{len(runs)}] {rec['run_id']} -> {rec['status']} "
              f"obj={rec['objective']} t={rec['elapsed']}s")


if __name__ == "__main__":                         # obligatorio en Windows (multiprocessing)
    main()