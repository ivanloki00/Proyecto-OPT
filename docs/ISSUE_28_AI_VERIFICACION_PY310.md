# Issue #28 — IA: evidencias concretas y correcciones humanas

**Fecha:** 6 de diciembre de 2026. **Ámbito:** interacciones de SVidal05 conocidas durante la validación del issue #19 y preparación documental de #27–#29. No describe usos de IA por parte de Camilo, Lidia, Isaac u otras personas, que deben declararlos por separado.

## 1. Para la sección de IA del informe IEEE

Generative AI assisted with interface explanations, generation and revision of test code, interpretation of test outputs, technical documentation and repository edits. The student executed the tests locally; AI did not run the solvers. The student ran the tests on his own Windows machine and verified their outputs against an independent feasibility and objective evaluator. AI suggestions were not accepted as conclusive evidence: the workflow required checking actual installed tools, correcting module import paths, and inspecting the returned solver statuses. Human-in-the-loop validation and the provenance of reported experiments were preserved.

**No afirmar** que estos son todos los usos de IA del equipo: faltan declaraciones individuales y, si la rúbrica lo exige, extractos auténticos de prompts/respuestas.

## 2. Ejemplos trazables de decisiones y correcciones

| Situación | Asistencia IA / hipótesis inicial | Resultado real y corrección comprobada |
|---|---|---|
| Entorno de evaluación | Verificar Python 3.10, que exige el proyecto | El usuario instaló CPython **3.10.20** con `uv python install 3.10` y creó `.venv310`; `python --version` devolvió **Python 3.10.20** |
| Dependencias | Se sugirió `python -m pip install ortools` | `pip` no estaba incluido en el entorno creado por `uv`; el usuario usó **`uv pip install ortools`**, que instaló **ortools 9.15.6755** |
| Imports de tests MILP | Ejecutar `python -m unittest files/test_milp_interface_qa.py -v` | Falló con `ModuleNotFoundError: No module named 'milp'`; se corrigió en PowerShell mediante `$env:PYTHONPATH = (Resolve-Path .\files).Path`, **sin modificar el código** |
| QA de MILP | Repetir con `NRP_QA_FULL=1` | Fueron **7/7 OK** en ambas ejecuciones, sin ampliación del número de tests. No se contabilizó falsamente como una batería más larga |
| QA de local search | Ejecutar pruebas de interfaz y factibilidad | **5/5 OK**; una prueba recorrió las **siete instancias**, con presupuestos cercanos a 10 s por instancia y horarios reportados como factibles |
| Pruebas MILP adicionales | Validación de casos con fines de semana | `python -m unittest files/test_milp.py -v`: **3/3 OK** |
| Resolución real | Probar Python 3.10 con SCIP en `instances/01.json` y presupuesto de 120 s | El usuario reportó **106,8 s**, estado OR-Tools **0 (OPTIMAL)**, `feasible=True` y objetivo **162** según el evaluador común |
| Interpretación de resultados | Distinguir QA de benchmark | Los datos anteriores **no prueban** resultados estadísticos para todas las instancias a 120 s; el benchmark queda pendiente |

### Desglose de penalización verificado en la instancia 01

`demand=98`, `assignments=54`, `working_streaks=0`, `free_streaks=1`, `complete_weekends=1`, `same_shift_weekends=0`, `unwanted_patterns=0`, `days_off=8`, `shift_off=0`. Total **162**.

## 3. Limitaciones de esta evidencia

- Los resultados anteriores son **salidas comunicadas por el estudiante**; no se ha importado a esta rama un log crudo y firmado del entorno local.
- El PR #40 tiene registrado el resumen de las comprobaciones; la integración final del algoritmo en `files/metaheuristic.py` requiere verificación separada.
- No describir los cambios o tests sugeridos por IA como si demostraran por sí mismos corrección global ni como evidencia de optimalidad estadística.
- Antes de entregar el informe, incorporar declaraciones de cada miembro del equipo, distinguir recomendaciones aceptadas de rechazadas y conservar únicamente evidencias auténticas de uso de IA.


## 10/12/2026 — QA de integración y revisión crítica

La IA propuso y escribió tres pruebas independientes (interfaz VNS, evaluación incremental y regresión MILP con horario fijado) en la rama de QA, y sugirió ejecutar el piloto original y tres corridas selectivas de 120 s. SVidal05 ejecutó los comandos localmente y comunicó las salidas. La IA no ejecutó los solvers ni tuvo acceso directo a los JSONL locales.

Evidencia comunicada: 3 tests de interfaz VNS OK, siete instancias factibles a 10 s; 1 test de regresión MILP OK; piloto de 14 corridas con 7 OK, 4 NO_SOLUTION y 3 TIMEOUT; tres corridas selectivas a 120 s con TIMEOUT (VNS 01/06 y HiGHS 06). La salida original del test incremental debe adjuntarse antes de certificarla.

Revisión humana: SVidal05 cuestionó si las incidencias eran nuevas y si los resultados eran definitivos. La revisión de GitHub y la comunicación posterior del estudiante aclararon que Isaac ya había detectado el TIMEOUT de VNS; Lidia propuso aumentar el margen interno. Se corrigió la atribución: el QA aporta confirmación independiente a 120 s, no descubrimiento original. No se ha probado aún la corrección ni aislado la causa exacta. No se modificaron algoritmos ajenos ni se relajó el protocolo.

Decisión pendiente del equipo: integración final y reservas temporales. Los datos no constituyen una comparación estadística ni permiten afirmar superioridad definitiva. La evidencia detallada está en PR #40; este registro no sustituye los logs de prompts y la validación personal de cada integrante.

## Revalidación posterior — 10/12/2026
La IA había escrito una instancia simulada incompleta y una expectativa de objetivo ficticio (17) que dejaron de ser compatibles con el MILP actualizado. El estudiante ejecutó los tests y comunicó tres errores; se revisó el traceback, se completaron los campos contractuales y se cambió la expectativa al coste real cero (00817e8). El estudiante confirmó 16/16 OK. No se alteró el solver para hacer pasar las pruebas. También confirmó regresión incremental VNS (1/1, 1.540 s), piloto 10 OK / 4 NO_SOLUTION / 0 TIMEOUT y tres revalidaciones a 120 s OK. Las correcciones de algoritmos pertenecen a Lidia y Camilo; Isaac había detectado previamente el TIMEOUT VNS. La IA escribió documentación y código de tests mediante GitHub, no solo sugirió explicaciones; debe declararse explícitamente en el informe. Los logs originales y revisión humana final siguen pendientes. No se han ejecutado solvers por parte de la IA.
