# Issue #19 — Registro de validación (SVidal05)

Fecha inicial: 2026-12-01; actualización: 2026-12-06. Evidencia: ejecuciones facilitadas desde PowerShell por SVidal05, en Windows/Python 3.13 y copia del repositorio `Proyecto-OPT`. Resultados de ejecuciones puntuales, **no** benchmark estadístico. No confundir la prueba unitaria simulada con una ejecución real del solver.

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

## Actualización 2026-12-06 — Local Search refactorizado (commit main `5f9090d`)

**Fuente:** salida de PowerShell entregada por SVidal05, ejecutada en la rama `qa/issue-19-milp-interface` después del merge de `origin/main`. El comando `git push origin qa/issue-19-milp-interface` se completó correctamente; head remoto tras el push: `669dd78`.

La refactorización de Local Search modificó la API interna; las pruebas anteriores `test_template_compat.py` no pudieron importarse por depender de `construct_initial_schedule` a nivel de módulo, que ya no existe. **Esto es una incompatibilidad de la batería antigua, no evidencia de infactibilidad del algoritmo.** Se añadió la prueba independiente `tarea_3_local_search/test_issue19_local_search_qa.py`, sin dependencias de aquellos tests internos.

Comandos desde la raíz:

```powershell
$env:NRP_QA_FULL="1"
python -m unittest tarea_3_local_search/test_issue19_local_search_qa.py -v
```

Resultado: **5 tests OK**, 0 fallos/errores, tiempo de suite **72.385 s**. Incluye interfaz, JSON malformado, copia defensiva, smoke test 01 y ejecución completa de las siete instancias. Evaluación de todas las soluciones factibles con el evaluador común; nueve componentes y suma de penalizaciones coincidentes con el evaluador interno.

| Instancia | Factible | Penalización | Tiempo total (s) | Motivo de parada |
|---|---|---:|---:|---|
| 01 | Sí | 244 | 9.902 | deadline |
| 02 | Sí | 285 | 9.901 | deadline |
| 03 | Sí | 259 | 9.905 | deadline |
| 04 | Sí | 308 | 9.900 | deadline |
| 05 | Sí | 288 | 9.900 | deadline |
| 06 | Sí | 457 | 9.902 | deadline |
| 07 | Sí | 366 | 9.901 | deadline |

Prueba adicional independiente en 01 con presupuesto de 3 s: factible, penalización 279, 2.900 s. Dos ejecuciones previas de 01 con presupuesto de 10 s produjeron ambas penalización 246, pero no forman parte de esta batería y no deben confundirse con la tabla anterior.

**Alcance y pendiente:** el algoritmo de Local Search validado aquí está en `tarea_3_local_search/metaheuristic.py`, no en `files/metaheuristic.py`. El test nuevo **no** subsana la incompatibilidad de las pruebas heredadas, ni valida por sí mismo el archivo definitivo del torneo. Confirmar con Iván/Lidia cómo se trasladará al punto de entrada final antes de dar por cerrada la integración. Los ensayos de 10 s de MILP y Local Search no sustituyen las corridas finales homogéneas de 120 s previstas en el protocolo experimental.

## Actualización 2026-12-10 — QA independiente de integración

Base de referencia revisada: main 7dd6fbc. Ejecuciones locales comunicadas por SVidal05 desde PowerShell, entorno .venv310. No se dispone aquí del JSONL bruto ni de la salida de git rev-parse HEAD de estas corridas; conservarlos localmente para confirmar trazabilidad exacta. No son resultados del benchmark final.

### VNS directa y regresión MILP

Con NRP_QA_FULL=1, python -m unittest discover -s qa_tests -p "test_vns_interface_qa.py" -v: 3 tests OK en 69.417 s (interfaz, cobertura imposible, factibilidad y copia defensiva).

| Instancia | Objetivo | Tiempo (s) |
|---|---:|---:|
| 01 | 172 | 9.907 |
| 02 | 195 | 9.907 |
| 03 | 203 | 9.906 |
| 04 | 243 | 9.907 |
| 05 | 220 | 9.906 |
| 06 | 68 | 9.906 |
| 07 | 86 | 9.906 |

Las siete soluciones pasan el evaluador común. La prueba test_milp_regression_qa.py (horarios fijados y comparación del objetivo del solver con el evaluador) pasó 1 test en 6.481 s. Existe además test_vns_incremental_qa.py; adjuntar su salida original antes de certificar el resultado de esa batería.

### Piloto del runner (20 s, repetición 0)

Comando: python files/runner.py --pilot --data-dir instances --out files/qa_pilot_dec10.jsonl.

| Método/config | Instancia 01: estado, objetivo, s | Instancia 06: estado, objetivo, s |
|---|---|---|
| milp/scip | OK, 166, 19.550 | NO_SOLUTION, —, 19.405 |
| milp/cbc | OK, 182, 17.840 | NO_SOLUTION, —, 18.153 |
| milp/highs | OK, 162, 19.016 | TIMEOUT, —, 20.529 |
| metaheuristic/default | NO_SOLUTION, —, 0.218 | NO_SOLUTION, —, 0.182 |
| vns_tabu/default | TIMEOUT, —, 20.100 | TIMEOUT, —, 20.084 |
| random_search/default | OK, 638, 19.710 | OK, 979, 19.717 |
| genetic/default | OK, 533, 19.712 | OK, 847, 19.666 |

7 OK, 4 NO_SOLUTION, 3 TIMEOUT. RS/GA reproducen tres de cuatro objetivos del piloto publicado por Isaac en #23 (GA/06: 795 allí, 847 aquí). Isaac ya había comunicado el TIMEOUT de VNS antes de estas pruebas; no atribuir su descubrimiento a este QA.

### Confirmación selectiva con presupuesto oficial (120 s)

Se filtró build_matrix() a repetición 0 y se llamó al run_one original, sin alterar algoritmos ni protocolo. Salida local: files/qa_120s_dec10.jsonl.

| Método | Instancia | Estado | Tiempo (s) |
|---|---|---|---:|
| vns_tabu | 01 | TIMEOUT | 120.088 |
| milp/highs | 06 | TIMEOUT | 120.469 |
| vns_tabu | 06 | TIMEOUT | 120.107 |

Objetivo null en las tres corridas. Se confirma la incidencia en este entorno a ambos presupuestos; la sobrecarga del runner y el margen interno son hipótesis, no causas aisladas experimentalmente. Lidia señaló la línea de margen interno de VNS y propuso aumentar 0.1. Pendiente aplicar y revalidar por su responsable. HiGHS pendiente de contrastar con Camilo. El punto de entrada metaheuristic sigue pendiente de integración; NO_SOLUTION a 20 s en SCIP/CBC no implica infactibilidad.

### Criterio de revalidación

Tras las correcciones, registrar SHA, entorno y JSONL separados; repetir piloto y las tres corridas selectivas, comprobar OK/factibilidad/objetivo/tiempo <= presupuesto, y conservar los fallos previos. No relajar el límite ni mezclar pilotos con benchmark. Issue #19 permanece cerrada; PR #40 abierta para evidencias y revisión. No se han modificado algoritmos de otros integrantes.


## Revalidación posterior a las correcciones — 10/12/2026

Main de referencia 486da52, incorporado a la rama local qa/regression-dec10 mediante merge 0f1e120fe25e5716fc711dcb61dc52e987fdcf79. Entorno .venv310, Windows PowerShell, HiGHS 1.12.0. Salidas comunicadas por SVidal05; JSONL bruto no inspeccionado directamente.

- ac4b482: margen interno de metaheurísticas ampliado.
- 809a23b / PR #46: plazo absoluto del MILP, recuperación de incumbentes HiGHS y medición del runner hasta recepción del horario.
- Regresión MILP con horario fijado: 1/1 OK, 6.430 s.
- Primera batería MILP: tres errores en dos métodos de test QA por contrato simulado incompleto y expectativa de objetivo obsoleta. Se corrigió exclusivamente el test en 00817e8, sin modificar algoritmos. Tras restaurar el archivo corregido localmente: 16/16 OK, 0.628 s.

### Piloto posterior (20 s)

| Método/config | 01: estado, objetivo, s | 06: estado, objetivo, s |
|---|---|---|
| milp/scip | OK, 163, 19.625 | NO_SOLUTION, —, 18.828 |
| milp/cbc | OK, 182, 18.375 | NO_SOLUTION, —, 18.719 |
| milp/highs | OK, 162, 17.703 | OK, 708, 18.172 |
| metaheuristic/default | NO_SOLUTION, —, 0.172 | NO_SOLUTION, —, 0.172 |
| vns_tabu/default | OK, 171, 19.671 | OK, 44, 19.672 |
| random_search/default | OK, 638, 19.657 | OK, 979, 19.672 |
| genetic/default | OK, 533, 19.656 | OK, 847, 19.671 |

10 OK, 4 NO_SOLUTION, 0 TIMEOUT. Archivo local files/qa_pilot_dec10_v2.jsonl. Segunda invocación: 0 pendientes, 14 guardadas; confirma reanudación sin duplicados en este caso.

### Revalidación selectiva (120 s, repetición 0)

| Método | Instancia | Estado | Objetivo | Tiempo (s) |
|---|---|---|---:|---:|
| vns_tabu | 01 | OK | 164 | 119.704 |
| milp/highs | 06 | OK | 670 | 118.312 |
| vns_tabu | 06 | OK | 36 | 119.672 |

Archivo local files/qa_120s_dec10_v2.jsonl. Las tres incidencias temporales anteriores quedan revalidadas satisfactoriamente en estos casos, no se garantiza ausencia de TIMEOUT en todas las semillas o máquinas. El test corregido estaba modificado localmente sin commit durante esta última ejecución; no se modificaron algoritmos según git status posterior. Pendiente comprobar integración del punto de entrada Local Search y adjuntar logs originales. No son resultados definitivos del benchmark.

### Regresión incremental VNS posterior al merge

Comando: python -m unittest discover -s qa_tests -p "test_vns_incremental_qa.py" -v

Resultado comunicado por SVidal05: test_all_instances_and_neighborhoods OK; 1 test en 1.540 s. Comprueba equivalencia de costes incrementales y evaluador común en las siete instancias y cuatro vecindarios, para los movimientos muestreados. No constituye una demostración exhaustiva. La issue #19 está abierta (reabierta el 10/12); cualquier referencia anterior a su cierre describe el estado histórico. Pendiente integración del punto de entrada y revisión de PR #40.


## Revisión estática adicional — 10/12/2026
En VNS, `_shake` aplica movimientos sin actualizar el incumbente global; `_tabu_search` inicializa su mejor local con el horario perturbado y solo actualiza el global al mejorar posteriormente ese mejor local. Hipótesis: una mejora obtenida exclusivamente durante la perturbación puede no registrarse como incumbente global. Pendiente prueba dirigida y revisión con la autora; no es un fallo reproducido ni invalida las pruebas de factibilidad previas. No se modifica el algoritmo desde QA.
