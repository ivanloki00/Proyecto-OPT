# Proyecto OPT: planificación de turnos de enfermería (NRP)

Un modelo MILP y una metaheurística para asignar turnos a enfermeras durante 28 días, cumpliendo dos reglas duras (un turno al día y cobertura de cada turno) y minimizando nueve penalizaciones blandas. El enunciado completo está en `enunciado/`.

## Estructura

| Carpeta | Qué contiene |
|---|---|
| `enunciado/` | Descripción del proyecto, PDF y plantillas originales del curso (`plantillas/metaheuristic.py`, `plantillas/tester.py`). |
| `instances/` | Las 7 instancias públicas (`01.json` … `07.json`). |
| `src/` | Núcleo del proyecto: `milp.py`, el evaluador común `schedule_evaluator.py`, el protocolo y el runner de experimentos, los casos calculados a mano y sus tests. |
| `metaheuristicas/local_search/` | Búsqueda local con reparación de cobertura. |
| `metaheuristicas/vns_tabu/` | VNS con búsqueda tabú. |
| `metaheuristicas/baselines_rs_ga/` | Baselines del enunciado: random search y algoritmo genético. |
| `experimentos/` | `experiments_milp.py` y `experiments_metaheuristic.py` (los que pide el enunciado), benchmark, análisis de sensibilidad, validación de instancias, resultados (`.jsonl`), tablas y figuras. |
| `entrega/` | `empaquetar.py` genera el zip para PoliformaT (`milp.py`, `metaheuristic.py` = VNS, `experiments_*.py`, módulos de apoyo, instancias y resultados) tras comprobar Python 3.10, imports permitidos y la interfaz de la plantilla. `tester.py` prueba cualquiera de los dos métodos como en el torneo. |
| `docs/defensa/` | Material para la defensa: mapa código → ecuación → test, fichas de parámetros y explorador visual del código. |
| `docs/informe/` | Borrador del informe. |
| `docs/planificacion/` | Plan de trabajo, notas del proyecto e investigación bibliográfica. |
| `docs/historico/issues_camilo/` | Scripts y resultados de verificación de los issues de modelado del MILP. |
| `material_curso/` | Laboratorios y prácticas de la asignatura. |

Cada metaheurística vive en su propia carpeta con el archivo `metaheuristic.py` y la clase `Metaheuristic`, que es lo que exige el torneo.

## Cómo se ejecuta

Todos los comandos se lanzan **desde la raíz del repositorio**.

```bash
# Tests del evaluador y del MILP
cd src && python -m unittest test_schedule_evaluator test_schedule_evaluator_hand_cases test_milp_hand_cases test_milp && cd ..

# Una ejecución piloto de todos los métodos en todas las instancias
python src/runner.py --pilot --data-dir instances --out experimentos/piloto.jsonl

# Validación del evaluador sobre las 7 instancias
python -m experimentos.validacion_instancias

# Análisis del benchmark (tablas y figuras)
python -m experimentos.analisis_benchmark

# Experimentos del enunciado (añadir --quick para una prueba de humo)
python experimentos/experiments_milp.py --stage size
python experimentos/experiments_milp.py --stage analyze --results experimentos/resultados_benchmark.jsonl
python experimentos/experiments_metaheuristic.py --stage tuning
python experimentos/experiments_metaheuristic.py --stage analyze --results experimentos/resultados_benchmark.jsonl

# Probar un método como en el torneo y generar el zip de entrega
python entrega/tester.py -d 120 -i instances/01.json [--milp]
python entrega/empaquetar.py

# Regenerar el explorador visual del código
python docs/defensa/explorador/build.py
```

Las dependencias de los experimentos están en `experimentos/requirements.txt`.
