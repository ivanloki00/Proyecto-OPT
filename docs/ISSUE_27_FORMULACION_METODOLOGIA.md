# Issue #27 — Problema, formulación matemática y metodología

**Estado:** borrador técnico para revisión de Camilo (MILP), Lidia (búsqueda local) e Isaac/equipo de experimentación. **Fecha:** 10/12/2026. **Base comprobada:** \`main\` del proyecto tras el commit \`7dd6fbc\`. Este texto actualiza la descripción *histórica* de MILP-0/MILP-1 de \`Borrador de informe.md\`: el MILP actual incorpora S1–S9.

## 1. Problema y datos

Se aborda un *Nurse Rostering Problem* (NRP): asignar personal de enfermería a turnos a lo largo de un horizonte discreto, cumpliendo las restricciones obligatorias y minimizando penalizaciones de preferencias y condiciones individuales. El conjunto de datos está formado por \`instances/01.json\` a \`07.json\`, con **28 días**, **cinco turnos** (E, L, D, N y DH) y **dos habilidades** (\`Nurse\` y \`HeadNurse\`). Las instancias 01–05 contienen 49 profesionales, y las 06–07, 50. El campo \`needed_skill\` identifica la habilidad necesaria para cada turno; una persona solo puede realizar los turnos para los que está cualificada.

Los datos contienen la demanda *preferida* por turno y día, los límites individualizados de asignaciones y de rachas, condiciones de fin de semana, patrones no deseados y peticiones de libranza. **La demanda preferida no es una restricción de cobertura mínima:** el mínimo obligatorio del modelo es **una persona cualificada por turno y día**.

### Notación

- \(\mathcal N\): enfermeros; \(\mathcal D=\{0,\dots,27\}\): días; \(\mathcal S\): turnos.
- \(\mathcal S_n\subseteq\mathcal S\): turnos compatibles con las habilidades del profesional \(n\).
- \(q_{ds}\): demanda preferida para turno \(s\) en día \(d\).
- \(L_n^A,U_n^A\): mínimo/máximo de asignaciones de \(n\); \(L_n^W,U_n^W\): límites de rachas de trabajo; \(L_n^F,U_n^F\): límites de rachas libres.
- \(\mathcal W\): pares sábado-domingo del horizonte; \(\mathcal R_n^D\): días libres solicitados; \(\mathcal R_n^S\): pares (día, turno) cuya libranza se solicita; \(\mathcal P_n\): patrones de turnos no deseados.

## 2. Formulación MILP implementada

### Variables y restricciones duras

La variable binaria de decisión es

\[
x_{nds}=\begin{cases}
1 & \text{si }n\text{ trabaja el turno }s\text{ el día }d,\\
0 & \text{en otro caso.}
\end{cases}
\qquad (n\in\mathcal N,\ d\in\mathcal D,\ s\in\mathcal S_n).
\]

No se crean variables para turnos incompatibles con la cualificación. Se define \(w_{nd}=\sum_{s\in\mathcal S_n}x_{nds}\), que, por H1, es binaria. \`OFF\` corresponde a \(w_{nd}=0\).

**H1 — máximo un turno por día y enfermero:**

\[
\sum_{s\in\mathcal S_n}x_{nds}\leq1
\qquad \forall n,d.
\tag{H1}
\]

**H2 — cobertura mínima por turno y día:**

\[
\sum_{\{n:s\in\mathcal S_n\}}x_{nds}\geq1
\qquad \forall d,s.
\tag{H2}
\]

Ambas restricciones están en \`MILP._add_uniqueness_constraints\` y \`MILP._add_coverage_constraints\`. El evaluador común verifica también dimensiones y validez de identificadores.

### Función objetivo: nueve penalizaciones blandas

El objetivo es minimizar la suma no ponderada de las nueve penalizaciones:

\[
\min P(x)=P_1(x)+P_2(x)+\cdots+P_9(x).
\tag{1}
\]

En la implementación actual, cada unidad de desviación u ocurrencia penalizada añade una unidad; no hay pesos diferentes entre familias. Esto permite comparar la solución MILP con \`schedule_evaluator.evaluate_schedule\`.

| Familia | Penalización sobre el horario | Implementación |
|---|---|---|
| S1 — demanda | \(\sum_{d,s}\left|\sum_n x_{nds}-q_{ds}\right|\) | \`_add_demand_deviation_variables\` |
| S2 — asignaciones | \(\sum_n[\max(0,L_n^A-a_n)+\max(0,a_n-U_n^A)]\), \(a_n=\sum_d w_{nd}\) | \`_add_assignment_deviation_variables\` |
| S3 — rachas de trabajo | Para cada racha maximal trabajada de longitud \(\ell\): \(\max(0,L_n^W-\ell)+\max(0,\ell-U_n^W)\) | \`_add_streak_penalty_variables\`, \`_add_streak_terms\` |
| S4 — rachas libres | Misma desviación para rachas maximales de días \`OFF\`, con límites \(L_n^F,U_n^F\) | mismos métodos |
| S5 — fin de semana completo | Si se exige, 1 por sábado/domingo en los que se trabaja exactamente uno de los dos días | \`_add_weekend_penalty_terms\` |
| S6 — mismo turno en fin de semana | Si se exige, 1 cuando se trabajan ambos días con turnos distintos; variable compacta por persona y fin de semana (Camilo, \`51f6bf6\`) | \`_add_weekend_penalty_terms\` |
| S7 — patrones no deseados | 1 por cada aparición contigua de un patrón de \(\mathcal P_n\), admitiendo ventanas solapadas; si algún turno del patrón requiere una habilidad que la persona no posee, esa ventana aporta 0 y se omite su indicador | \`_add_pattern_terms\` |
| S8 — petición de día libre | 1 por cada \(d\in\mathcal R_n^D\) en que \(w_{nd}=1\) | \`_add_preference_terms\` |
| S9 — petición de turno libre | 1 por petición coincidente: \(m_{nd}(p)=x_{ndp}\) si \(p\) es turno compatible, o \(m_{nd}(\mathrm{OFF})=1-w_{nd}\) | \`_add_preference_terms\` |

Para S1 se introduce una variable continua no negativa \(z_{ds}\) con

\[
z_{ds}\geq \sum_n x_{nds}-q_{ds},\qquad
z_{ds}\geq q_{ds}-\sum_n x_{nds}.
\tag{2}
\]

Para S2, una variable continua \(e_n\ge0\) satisface \(a_n+e_n\ge L_n^A\) y \(a_n-e_n\le U_n^A\); se minimiza \(\sum_n e_n\). Para límites coherentes, equivale a sumar déficit y exceso.

Para S3, S4 y S7, el código utiliza **indicadores de conjunción de literales binarios**. Si \(b_1,\dots,b_k\) son literales, el indicador \(h\) de que todos valen 1 se modela mediante

\[
h\geq\sum_{j=1}^{k}b_j-k+1,\qquad h\leq b_j\ \forall j,\qquad 0\leq h\leq1.
\tag{3}
\]

En S3–S4, una racha corta se reconoce por sus fronteras y se penaliza por su déficit de longitud. Para rachas largas se contabilizan ventanas consecutivas de longitud \(U+1\), que suman \(\ell-U\) para una racha de longitud \(\ell>U\). Para la versión compacta **S6** confirmada por Camilo (commit \`51f6bf6\`), definir \(v_{n,s,u}\in[0,1]\) por profesional y fin de semana con la regla activa y al menos dos turnos compatibles. Para cada turno compatible \(p\), imponer \(v_{n,s,u}\ge x_{n,s,p}+w_{n,u}-x_{n,u,p}-1\), y sumar \(v_{n,s,u}\) en \(P_6\). La minimización deja \(v=0\) si no hay incumplimiento y fuerza \(v=1\) cuando se trabajan turnos diferentes sábado y domingo. **S6 integrada en main por PR #44; S1, S2 y S5 por PR #45.** S5 usa una variable continua \(g\in[0,1]\) por fin de semana aplicable, con \(g\ge w_{ns}-w_{nu}\) y \(g\ge w_{nu}-w_{ns}\). Los patrones y peticiones se convierten también en términos lineales. La implementación detallada reside en \`files/milp.py\`; esta exposición resume el modelo sin desplegar todas las familias de indicadores y sus índices.

### Resolución y salida

\`MILP(time_deadline, problem_path, solver_type="SCIP")\` crea el modelo con **OR-Tools Linear Solver**; el tipo de solver es configurable (SCIP por defecto). El código fija **un hilo**, cuenta lectura, construcción, resolución y extracción en el presupuesto máximo de **120 s**, y reserva parte del tiempo para extraer el horario. Solo entrega incumbente si el estado es \`OPTIMAL\` o \`FEASIBLE\` y la ejecución no ha agotado el plazo. \`get_best_solution()\` devuelve una matriz \(\lvert\mathcal N\rvert\times28\) con identificadores de turno o \`OFF\`, o una lista vacía \`[]\` si no existe solución entregable. El valor interno \`best_solution\` puede ser \`None\`; el evaluador asigna \(+\infty\) a un horario infactible, que no es el retorno del getter.

## 3. Local Search original

**Fuente:** \`tarea_3_local_search/metaheuristic.py\`, revisada tras la refactorización de 05/12/2026 (commit \`5f9090d\`). El punto de entrada \`files/metaheuristic.py\` todavía es una plantilla en \`main\`, por lo que su integración final debe confirmarse.

La clase \`Metaheuristic\` implementa **construcción factible seguida de búsqueda local con descenso y aceptación tolerante**; no debe describirse como VNS, algoritmo genético o búsqueda tabú.

1. **Lectura e inicialización:** valida los campos de la instancia y calcula, para cada profesional, los turnos para los que está cualificado y sus opciones de asignación, incluyendo OFF.
2. **Cobertura inicial obligatoria:** recorre los días y, dentro de cada día, los turnos ordenados de menor a mayor número de profesionales cualificados (un recuento fijo que no depende del día). Asigna a cada turno un profesional cualificado que siga libre ese día. Entre los candidatos prefiere, por este orden, menor flexibilidad, ausencia de petición de libre para ese día o turno, menor carga normalizada (asignaciones hechas entre max_assignments) y menor identificador. Si no queda ningún candidato libre, intenta recolocar a un profesional ya asignado mediante un camino aumentante. Si tampoco es posible, la instancia no admite cobertura y no se devuelve solución. El plazo se comprueba durante la construcción.
3. **Relleno opcional:** añade asignaciones hacia la demanda preferida, siempre con profesionales cualificados y libres ese día (un turno por día). En esta fase max_assignments y las peticiones de día o turno libre son filtros estrictos: no se superan ni se contradicen. Entre los elegibles se prefiere menor flexibilidad y, después, menor carga normalizada. En la cobertura obligatoria, en cambio, la carga normalizada y las peticiones solo sirven de desempate y pueden incumplirse si no hay alternativa. La construcción no usa min_assignments. La factibilidad se valida antes de aceptar el horario inicial.
4. **Vecindarios:** swap intercambia los turnos diarios de dos profesionales; reassign asigna un turno o OFF a un profesional en un día. Los movimientos incompatibles se rechazan. Si un reassign deja un turno sin cubrir, puede repararse con otro profesional libre y cualificado ese día.
5. **Búsqueda:** en cada iteración se muestrea un único movimiento al azar (no se explora el vecindario completo) y se evalúa el candidato con las nueve penalizaciones. Si mejora estrictamente el mejor coste, actualiza el mejor horario y el estado actual. Si no lo mejora pero está dentro de la tolerancia configurada, puede convertirse en estado actual sin sustituir el mejor global. swap_probability regula la elección de vecindario. Los parámetros por defecto incluyen seed=0, swap_probability=0.5 y tolerance=0.0.
6. **Parada:** objetivo cero, máximo de iteraciones, estancamiento o plazo, según los límites configurados. \`get_best_solution()\` devuelve una copia del mejor horario encontrado, sin garantizar óptimo global.

El método usa un margen de tiempo previo al límite estricto. Para la discusión experimental, distinguir **factibilidad inicial** de **mejora de calidad** y el objetivo conseguido de una posible garantía de optimalidad, que aquí no existe.

### 3.2 Alternativa VNS + Tabú

En main 7dd6fbc, otra_metaheuristica/metaheuristic.py implementa construcción factible por caminos aumentantes, representación matricial entera, evaluación incremental de filas y cobertura, cuatro vecindarios (cell, swap_day, row_swap, block_swap), agitación VNS, búsqueda tabú con aspiración y reinicios. Se conserva el mejor global; la búsqueda tabú puede aceptar empeoramientos. Los parámetros por defecto proceden de pruebas sintéticas, no del benchmark oficial. El margen interno de 0,1 s puede ser insuficiente para el tiempo externo del runner; confirmado en QA independiente en 01 y 06 con presupuestos de 20 y 120 s; Isaac ya había observado el problema en el piloto. La causa exacta y la corrección siguen pendientes de revalidación. Véase el pseudocódigo detallado del documento complementario.

## 4. Metodología experimental definida en código

El protocolo actual está documentado en \`files/protocol.py\` y su ejecución en \`files/runner.py\`:

- **Instancias:** 01–07, con idéntico evaluador común \`files/schedule_evaluator.py\`.
- **Presupuesto:** 120 s por combinación de método, configuración, instancia y repetición, medidos de extremo a extremo (lectura + construcción + ejecución + extracción).
- **Ejecución:** secuencial, un hilo, sin otros procesos pesados según el protocolo.
- **Métrica principal:** \`total_penalty\`; menor es mejor. Desempate por tiempo.
- **Fallos:** \`INFEASIBLE\`, \`NO_SOLUTION\`, \`TIMEOUT\` y \`ERROR\` se conservan; su objetivo se considera infinito (representado como \`null\` en JSONL). No eliminar selectivamente ejecuciones fallidas.
- **Repeticiones y semillas:** tres por configuración MILP, diez por método estocástico; \`BASE_SEED=2026\`, semilla \`2026+1000*index(instancia)+repetición\`. La igualdad de semilla se aplica al comparador; MILP está clasificado como no estocástico.
- **Configuraciones definidas actualmente:** SCIP, CBC y HiGHS (3 repeticiones cada uno), metaheuristic, vns_tabu, random_search y genetic (10 cada uno). Total: 343 ejecuciones, 11 h 26 min de presupuesto nominal. El piloto actualizado define 14 ejecuciones; el QA independiente del 10/12 completó las 14 (7 OK, 4 NO_SOLUTION, 3 TIMEOUT), sin constituir el benchmark final. La configuración metaheuristic todavía apunta a la plantilla, no a Local Search; resolver antes del benchmark.
- **Piloto:** instancias 01 y 06, 20 s y una repetición.
- **Trazabilidad:** salida JSONL por ejecución, identificación del commit, parámetros, semilla, penalización desglosada, tiempo y estado.

Estas reglas son el **diseño implementado del protocolo**, no una afirmación de que el benchmark completo esté ejecutado ni de que todas las configuraciones funcionen en cada entorno. La parametrización final de la metaheurística y las baselines debe contrastarse con los responsables de #18, #23, #24 y #26.

## 5. Validación y límites que deben reflejarse en el informe

El evaluador común separa **factibilidad** (H1/H2, cualificación, formato) y **calidad** (nueve penalizaciones). Los tests unitarios del evaluador y MILP, casos de cálculo manual y pruebas de Local Search sirven para contrastar reglas y funcionamiento, pero **no sustituyen** resultados comparables del experimento completo.

El trabajo de QA de #19 registró para MILP 12/12 pruebas automáticas aprobadas y soluciones factibles para las siete instancias, usando 10 o 120 segundos según el caso. La versión refactorizada de Local Search superó 5/5 pruebas de QA; siete instancias factibles con 10 s y coincidencia de las nueve penalizaciones con el evaluador. **Estas observaciones tienen límites de presupuesto y versión**, y no deben mezclarse sin advertencia con las comparaciones de 120 s.

Limitaciones a declarar: (i) la cobertura mínima es una persona por turno, distinta de la demanda preferida; (ii) las condiciones contractuales y solicitudes se penalizan, pero no son restricciones duras; (iii) el MILP puede terminar con incumbente factible sin certificar óptimo, o sin incumbente; (iv) la metaheurística no certifica optimalidad; (v) el archivo final de entrega e integración está pendiente de confirmación; (vi) los resultados dependen de la versión y del entorno de ejecución.

## 6. Trazabilidad y revisión pendiente

| Contenido del informe | Fuente de código / pruebas |
|---|---|
| Variables, H1, H2 | \`files/milp.py\`: \`_create_decision_variables\`, \`_add_uniqueness_constraints\`, \`_add_coverage_constraints\` |
| S1–S2 | \`_add_demand_deviation_variables\`, \`_add_assignment_deviation_variables\` |
| S3–S4 | \`_add_streak_penalty_variables\`, \`_add_streak_terms\` |
| S5–S6 | \`_add_weekend_penalty_terms\` |
| S7–S9 | \`_add_preference_terms\`, \`_add_pattern_terms\` |
| Objetivo y estados | \`_set_objective\`, \`run\`, \`get_best_solution\` |
| Local Search | \`tarea_3_local_search/metaheuristic.py\`: \`_construct_initial_schedule\`, \`_sample_move\`, \`_apply_move\`, \`_local_search\` |
| Métricas | \`files/schedule_evaluator.py\`: \`validate_schedule\`, \`evaluate_schedule\` |
| Protocolo y runner | \`files/protocol.py\`, \`files/runner.py\` |
| QA | \`files/test_milp*.py\`, \`tarea_3_local_search/test_issue19_local_search_qa.py\` (PR #40) |

**Por verificar antes de cerrar #27:** revisión técnica de Camilo sobre ecuaciones de rachas/patrones, confirmación de Lidia sobre la descripción exacta de vecindarios y aceptación, confirmación con Isaac de protocolo/configuraciones y punto de entrada definitivo, selección de resultados definitivos por #25. Tras esa revisión, adaptar este borrador al estilo y extensión de la plantilla IEEE, evitando tablas de trazabilidad internas en el cuerpo final.
