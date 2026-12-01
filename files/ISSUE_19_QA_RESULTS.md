# Issue #19 — Registro de validación (SVidal05)

Fecha: 2026-12-01. Evidencia: ejecuciones facilitadas desde PowerShell por SVidal05, en Windows/Python 3.13 y copia del repositorio `Proyecto-OPT`. Resultados de ejecuciones puntuales, **no** benchmark estadístico. No confundir la prueba unitaria simulada con una ejecución real del solver.

## MILP — tests automatizados

`python -m unittest discover -s files -p "test_milp*.py" -v`

- **12 pruebas OK**, 0 errores, 0 fallos; 0,760 s.
- Incluyen **7 pruebas del nuevo archivo** `files/test_milp_interface_qa.py`: firmas, getter sin solución y copia independiente, estados SCIP simulados (OPTIMAL/FEASIBLE/INFEASIBLE/UNBOUNDED/ABNORMAL/NOT_SOLVED), backend inexistente, JSON malformado y presupuestos agotados.
- Los otros **5 casos** ya existían: fines de semana, comparación con casos manuales y horarios inválidos.

## MILP — ejecuciones reales

Se usó `MILP(t, 'instances/NN.json')`, `run()`, `get_best_solution()` y el evaluador `schedule_evaluator.evaluate_schedule()`. En una primera pasada con **t=10 s**:

| Instancia | Estado SCIP | Factible según evaluador | Penalización | Tiempo total (s) |
|---|---:|---|---:|---:|
| 01 | 1 (FEASIBLE) | No se devolvió solución | — | 10.153 |
| 02 | 1 (FEASIBLE) | Sí | 288 | 9.853 |
| 03 | 1 (FEASIBLE) | Sí | 243 | 9.877 |
| 04 | 1 (FEASIBLE) | Sí | 256 | 9.863 |
| 05 | 1 (FEASIBLE) | Sí | 242 | 9.848 |
| 06 | 6 (NOT_SOLVED) | No se devolvió solución | — | 9.782 |
| 07 | 6 (NOT_SOLVED) | No se devolvió solución | — | 9.830 |

La instancia 01 superó el límite interno de 10 s y descartó un incumbente; requiere seguimiento de la reserva de tiempo de SCIP. Los estados de 06/07 con 10 s **no** demuestran infactibilidad.

Segunda pasada, **t=120 s**, solo instancias 01, 06 y 07:

| Instancia | Estado SCIP | Factible | Penalización | Tiempo total (s) |
|---|---:|---|---:|---:|
| 01 | 0 (OPTIMAL) | Sí | 162 | 53.573 |
| 06 | 1 (FEASIBLE) | Sí | 777 | 118.470 |
| 07 | 1 (FEASIBLE) | Sí | 796 | 118.735 |

En la ejecución separada de 01 con t=10 s, el evaluador confirmó factibilidad, 0 violaciones y penalización 237, con 9,799 s en total (lectura 0,0006 s; construcción 0,4840 s; solver 9,3118 s; extracción 0,0023 s). Las variaciones entre ejecuciones son reales: no confundir resultados aislados con valores deterministas.

## Local Search — implementación de desarrollo

Archivo validado: `tarea_3_local_search/metaheuristic.py`, **no** `files/metaheuristic.py`, que continúa siendo una plantilla en `main`.

Preparación local desde `tarea_3_local_search`:

```powershell
python -m pip install func_timeout
$env:NURSE_INSTANCES="C:\Users\sergi\Proyecto-OPT\instances"
$env:PYTHONPATH=".;..\files"
python -m unittest test_template_compat.py -v
```

**20 pruebas totales: 18 OK, 2 omitidas** por ausencia de `tester_1.py`, 0 fallos, 13,219 s. Las pruebas existentes cubren firmas, formato, comportamiento ante tiempo agotado, acceso a la mejor solución, `tester.py` y ejecución independiente.

**Siete instancias reales con t=10 s**, todas factibles según `evaluate_schedule()`:

| Instancia | Penalización | Tiempo total (s) |
|---|---:|---:|
| 01 | 248 | 9.502 |
| 02 | 288 | 9.502 |
| 03 | 263 | 9.501 |
| 04 | 322 | 9.502 |
| 05 | 296 | 9.501 |
| 06 | 413 | 9.502 |
| 07 | 441 | 9.502 |

## Pendiente antes de cerrar #19

1. Confirmar con Lidia e Iván el punto de entrada final para la entrega e integrar/revalidar Local Search sin sustituir el trabajo de sus autores.
2. Verificar de forma explícita que el ejecutor final usa dicho archivo y que no son necesarias dependencias ajenas al paquete admitido.
3. Revisar la superación ocasional del límite de 10 s en MILP 01; comprobar margen con 120 s también en ejecuciones repetidas.
4. Si el equipo desea un registro homogéneo a 120 s para todas las instancias, completar las restantes (02–05 MILP) con la versión congelada y el protocolo experimental del #20/#24. No presentar este registro como ensayo completo.
5. Conservar evidencia de entorno/commit al cerrar y ajustar documentación si cambian los algoritmos.

**No cerrar #19 solo a partir de estos resultados preliminares.**
