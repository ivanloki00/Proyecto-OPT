"""Genera el zip de código para PoliformaT a partir del repositorio, sin tocar los originales.

    python entrega/empaquetar.py            # crea entrega/codigo_entrega.zip

El zip queda plano, con los nombres que pide el enunciado:
    milp.py, metaheuristic.py, experiments_milp.py, experiments_metaheuristic.py
más los módulos que necesitan los experimentos, el tester, las instancias y los
resultados obtenidos. Antes de escribirlo comprueba:
    - que todo el código es sintaxis válida de Python 3.10 (versión del torneo);
    - que milp.py y metaheuristic.py solo importan la biblioteca estándar, numpy,
      scikit-learn u OR-Tools, sin hilos ni procesos;
    - que las clases y los métodos obligatorios de la plantilla existen.
"""

import ast
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = HERE / "codigo_entrega.zip"

# nombre en el zip -> archivo del repositorio
FILES = {
    "milp.py": "src/milp.py",
    "metaheuristic.py": "metaheuristicas/vns_tabu/metaheuristic.py",
    "experiments_milp.py": "experimentos/experiments_milp.py",
    "experiments_metaheuristic.py": "experimentos/experiments_metaheuristic.py",
    "experiments_common.py": "experimentos/experiments_common.py",
    "runner.py": "src/runner.py",
    "protocol.py": "src/protocol.py",
    "schedule_evaluator.py": "src/schedule_evaluator.py",
    "metaheuristic_local_search.py": "metaheuristicas/local_search/metaheuristic.py",
    "metaheuristic_bl_rs.py": "metaheuristicas/baselines_rs_ga/metaheuristic_bl_rs.py",
    "metaheuristic_bl_ga.py": "metaheuristicas/baselines_rs_ga/metaheuristic_bl_ga.py",
    "tester.py": "entrega/tester.py",
    "README.md": "entrega/README.md",
    "requirements.txt": "experimentos/requirements.txt",
    "resultados/resultados_benchmark.jsonl": "experimentos/resultados_benchmark.jsonl",
    "resultados/resultados_sensibilidad.jsonl": "experimentos/resultados_sensibilidad.jsonl",
}

ALLOWED_TOP_LEVEL = {"numpy", "sklearn", "ortools", "schedule_evaluator"}
FORBIDDEN = {"threading", "multiprocessing", "concurrent", "subprocess", "_thread"}
REQUIRED = {
    "milp.py": ("MILP", {"__init__", "read_problem_instance", "run", "get_best_solution"}),
    "metaheuristic.py": ("Metaheuristic", {"__init__", "read_problem_instance", "run",
                                           "get_best_solution"}),
}


def check(name, source):
    errors = []
    try:
        tree = ast.parse(source, filename=name, feature_version=(3, 10))
    except SyntaxError as exc:
        return [f"{name}: no es Python 3.10 válido ({exc})"]
    if name in REQUIRED:
        stdlib = set(getattr(sys, "stdlib_module_names", ()))
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [node.module or ""]
            for module in modules:
                top = module.split(".")[0]
                if top in FORBIDDEN:
                    errors.append(f"{name}: importa {module} (no se permite paralelismo)")
                elif top not in ALLOWED_TOP_LEVEL and stdlib and top not in stdlib:
                    errors.append(f"{name}: importa {module}, que no está permitido")
        cls_name, methods = REQUIRED[name]
        classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
        if cls_name not in classes:
            errors.append(f"{name}: falta la clase {cls_name}")
        else:
            defined = {n.name for n in classes[cls_name].body if isinstance(n, ast.FunctionDef)}
            for method in sorted(methods - defined):
                errors.append(f"{name}: falta el método {cls_name}.{method}")
    return errors


def main():
    errors, contents = [], {}
    for arcname, relative in FILES.items():
        path = ROOT / relative
        if not path.is_file():
            errors.append(f"No existe {relative}")
            continue
        data = path.read_bytes()
        contents[arcname] = data
        if arcname.endswith(".py"):
            errors += check(arcname, data.decode("utf-8"))
    instances = sorted((ROOT / "instances").glob("*.json"))
    if len(instances) != 7:
        errors.append(f"Se esperaban 7 instancias y hay {len(instances)}")
    if errors:
        print("No se genera el zip:\n  " + "\n  ".join(errors))
        sys.exit(1)

    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for arcname, data in contents.items():
            archive.writestr(arcname, data)
        for instance in instances:
            archive.write(instance, f"instances/{instance.name}")
    print(f"Comprobaciones superadas. Zip creado: {OUTPUT}")
    for arcname in list(contents) + [f"instances/{i.name}" for i in instances]:
        print(f"  {arcname}")


if __name__ == "__main__":
    main()
