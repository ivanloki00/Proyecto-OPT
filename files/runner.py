
"""
Runner del benchmark (tarea #22).

Ejecutar desde la raiz Proyecto-OPT:

    python files/runner.py --pilot --data-dir instances --out files/piloto4.jsonl
    python files/runner.py --data-dir instances --out files/results.jsonl

Cada ejecucion se guarda en JSONL y puede reanudarse sin duplicados.
"""
import sys
import argparse
import importlib
import inspect
import json
import multiprocessing as mp
import random
import subprocess
import time
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import protocol
from schedule_evaluator import evaluate_schedule


def _worker(run, conn):
    """Ejecuta el algoritmo en un proceso independiente."""
    inicio = time.perf_counter()

    try:
        random.seed(run["seed"])

        modulo, clase = run["clase"].rsplit(".", 1)
        cls = getattr(importlib.import_module(modulo), clase)

        kwargs = dict(run["params"])
        parametros = inspect.signature(cls.__init__).parameters

        if "seed" in parametros or any(
            p.kind == inspect.Parameter.VAR_KEYWORD
            for p in parametros.values()
        ):
            kwargs["seed"] = run["seed"]

        algoritmo = cls(run["deadline"], run["path"], **kwargs)
        algoritmo.run()

        conn.send((
            "ok",
            algoritmo.get_best_solution(),
            time.perf_counter() - inicio
        ))

    except Exception as exc:
        try:
            conn.send((
                "error",
                f"{type(exc).__name__}: {exc}",
                time.perf_counter() - inicio
            ))
        except (BrokenPipeError, EOFError, OSError):
            pass

    finally:
        conn.close()


def run_one(run, commit):
    """Ejecuta una prueba con limite de tiempo y evalua el resultado."""
    inicio = time.perf_counter()
    receptor, emisor = mp.Pipe(duplex=False)

    proceso = mp.Process(target=_worker, args=(run, emisor))
    proceso.start()
    emisor.close()

    mensaje = None
    limite = inicio + run["deadline"] + 10

    try:
        while time.perf_counter() < limite:
            if receptor.poll(0.1):
                try:
                    mensaje = receptor.recv()
                except (EOFError, OSError):
                    mensaje = (
                        "error",
                        "El proceso termino sin devolver resultado",
                        0.0
                    )
                break

            if not proceso.is_alive():
                if receptor.poll():
                    try:
                        mensaje = receptor.recv()
                    except (EOFError, OSError):
                        pass

                if mensaje is None:
                    mensaje = (
                        "error",
                        "El proceso termino sin devolver resultado",
                        0.0
                    )
                break

    finally:
        if proceso.is_alive():
            proceso.terminate()
            proceso.join(timeout=2)

            if proceso.is_alive():
                proceso.kill()
                proceso.join()

        else:
            proceso.join()

        receptor.close()

    tiempo_total = time.perf_counter() - inicio

    registro = {
        k: run[k]
        for k in (
            "run_id", "method", "config", "params",
            "instance", "repetition", "seed", "deadline"
        )
    }

    registro.update(
        status="",
        feasible=False,
        objective=None,
        penalties=None,
        elapsed=round(tiempo_total, 3),
        error=None,
        commit=commit,
        timestamp=datetime.now().isoformat(timespec="seconds")
    )

    if mensaje is None:
        registro["status"] = "TIMEOUT"
        return registro

    tipo, resultado, _ = mensaje

    if tipo == "error":
        registro.update(status="ERROR", error=resultado)
        return registro

    if tiempo_total > run["deadline"]:
        registro["status"] = "TIMEOUT"
        return registro

    if resultado is None or resultado == []:
        registro["status"] = "NO_SOLUTION"
        return registro

    try:
        with open(run["path"], encoding="utf-8") as archivo:
            instancia = json.load(archivo)

        evaluacion = evaluate_schedule(resultado, instancia)

    except Exception as exc:
        registro.update(
            status="ERROR",
            error=f"{type(exc).__name__}: {exc}"
        )
        return registro

    registro["penalties"] = dict(evaluacion.penalties)
    registro["feasible"] = evaluacion.feasible

    if not evaluacion.feasible:
        registro["status"] = "INFEASIBLE"
        registro["error"] = "; ".join(evaluacion.violations)
    else:
        registro["status"] = "OK"
        registro["objective"] = evaluacion.total_penalty

    return registro


def git_commit():
    """Obtiene el commit actual del repositorio."""
    try:
        raiz = Path(__file__).resolve().parent.parent

        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=raiz,
            text=True,
            stderr=subprocess.DEVNULL
        ).strip()

    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--data-dir", default="instances")
    parser.add_argument("--out", default="files/results.jsonl")

    args = parser.parse_args()

    raiz = Path(__file__).resolve().parent.parent

    datos = Path(args.data_dir)
    salida = Path(args.out)

    if not datos.is_absolute():
        datos = raiz / datos

    if not salida.is_absolute():
        salida = raiz / salida

    if not datos.is_dir():
        parser.error(f"No existe la carpeta de instancias: {datos}")

    matriz = protocol.build_matrix(args.pilot)

    faltantes = [
        run["instance"]
        for run in matriz
        if not (datos / run["instance"]).is_file()
    ]

    if faltantes:
        parser.error(
            "Faltan instancias: " + ", ".join(sorted(set(faltantes)))
        )

    salida.parent.mkdir(parents=True, exist_ok=True)

    realizados = set()

    if salida.exists():
        with salida.open(encoding="utf-8") as archivo:
            for numero, linea in enumerate(archivo, 1):
                if not linea.strip():
                    continue

                try:
                    registro = json.loads(linea)
                    realizados.add(registro["run_id"])
                except (json.JSONDecodeError, KeyError) as exc:
                    parser.error(
                        f"JSONL invalido en linea {numero}: {exc}"
                    )

    pendientes = [
        run for run in matriz
        if run["run_id"] not in realizados
    ]

    commit = git_commit()

    print(f"Commit: {commit}")
    print(
        f"{len(pendientes)} ejecuciones pendientes "
        f"({len(realizados)} ya guardadas)"
    )

    for indice, run in enumerate(pendientes, 1):
        run["path"] = str(datos / run["instance"])

        registro = run_one(run, commit)

        with salida.open("a", encoding="utf-8") as archivo:
            archivo.write(
                json.dumps(registro, ensure_ascii=False) + "\n"
            )

        print(
            f"[{indice}/{len(pendientes)}] "
            f"{registro['run_id']} -> {registro['status']} "
            f"obj={registro['objective']} "
            f"t={registro['elapsed']}s"
        )


if __name__ == "__main__":
    mp.freeze_support()
    main()
