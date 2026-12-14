# Historical snapshots of Sergio's superseded branches

These are verbatim text snapshots, not active code or current report claims. The current report and adapted QA remain in their normal locations. Original blob IDs are recorded for verification.

## docs/issue-27-formulacion — docs/ISSUE_27_ECUACIONES_PSEUDOCODIGO.md

Original blob: `c7af9cf06bd78bae1b086f7e6217454d632c8bb4`

``````text
# Issue #27 — Formulación MILP detallada y pseudocódigo de búsqueda local

**06/12/2026 — anexo técnico para revisión, no texto IEEE definitivo.**
Base: \`files/milp.py\`, \`files/schedule_evaluator.py\` y \`tarea_3_local_search/metaheuristic.py\` del \`main\` revisado. Complementa \`ISSUE_27_FORMULACION_METODOLOGIA.md\`. El modelo de penalizaciones corresponde al **código implementado**, no a variantes hipotéticas.

## 1. Símbolos y funciones auxiliares

Conjuntos: personal \(N\), días \(D=\{0,\ldots,T-1\}\), turnos \(S\), subconjunto \(S_n\) de turnos para los que \(n\) está habilitado. Cada instancia tiene \(T=28\).

Decisión \(x_{nds}\in\{0,1\}\) cuando \(s\in S_n\); para turnos incompatibles no existe variable (equivale a 0). Definimos:

\[
w_{nd}=\sum_{s\in S_n}x_{nds}, \quad
f_{nd}=1-w_{nd},\quad
a_n=\sum_{d\in D}w_{nd},\quad
c_{ds}=\sum_{n:s\in S_n}x_{nds}.
\]

Por H1, \(w_{nd}\) y \(f_{nd}\) toman valores 0/1.

Restricciones duras:
\[
\sum_{s\in S_n}x_{nds}\le1\;\;\forall n,d,\qquad
\sum_{n:s\in S_n}x_{nds}\ge1\;\;\forall d,s.
\]

Definición de un **indicador de conjunción** \(\mathcal A(b_1,\ldots,b_k)\) de literales binarios \(b_j\) (pueden ser \(w\), \(1-w\), \(x\) o \(1-x\)): introducir \(h\in[0,1]\) con

\[
h\le b_j\quad(\forall j),\qquad h\ge\sum_{j=1}^k b_j-k+1 .
\tag{A}
\]

Aunque en el código se usa \`solver.NumVar(0,1)\` y no \`BoolVar\`, estas desigualdades fuerzan \(h\in\{0,1\}\) siempre que los literales sean binarios. El indicador vale uno **si y solo si** todos sus literales valen uno. Un término de conjunción aporta un entero cuando se evalúa una solución entera.

## 2. S1 y S2: desviaciones numéricas

**S1 — Demanda preferida.** Para cada día y turno, variable \(z_{ds}\ge0\), continua, con

\[
z_{ds}\ge c_{ds}-q_{ds},\qquad z_{ds}\ge q_{ds}-c_{ds}.
\]
\[
P_1=\sum_{d,s} z_{ds}.
\]

**S2 — Asignaciones preferidas.** Introducir una única variable continua \(e_n\ge0\), con
\[
a_n+e_n\ge L^A_n,\qquad a_n-e_n\le U^A_n,\qquad P_2=\sum_n e_n.
\]
Para límites coherentes \(L^A_n\le U^A_n\), minimizar fija \(e_n=\max(0,L^A_n-a_n,a_n-U^A_n)\), equivalente a sumar déficit y exceso.

## 3. S3 y S4: rachas de trabajo y descanso

Ambas familias usan la misma subrutina \`_add_streak_terms\`. Para cada \(n\), usar \(b_d=w_{nd}\) en S3 y \(b_d=f_{nd}\) en S4. Límites respectivos \((L,U)=(L^W_n,U^W_n)\) o \((L^F_n,U^F_n)\).

### Rachas demasiado cortas

Para cada longitud \(1\le\ell<L\) y comienzo \(t\) con \(0\le t\le T-\ell\), formar los literales:

\[
B_{t,\ell}=\{b_t,\ldots,b_{t+\ell-1}\}
\cup\begin{cases}\{1-b_{t-1}\},&t>0\\\emptyset,&t=0\end{cases}
\cup\begin{cases}\{1-b_{t+\ell}\},&t+\ell<T\\\emptyset,&t+\ell=T\end{cases}.
\]

El indicador \(r^-_{t,\ell}=\mathcal A(B_{t,\ell})\) reconoce una **racha maximal** de longitud exactamente \(\ell\): todos los días del bloque están activos y, si existen, los vecinos inmediatos están inactivos. La penalización de rachas cortas es

\[
P^-_{\mathrm{racha}}=\sum_{\ell=1}^{L-1}\sum_{t=0}^{T-\ell}(L-\ell)r^-_{t,\ell}.
\tag{S3/S4-a}
\]

El último sumatorio se considera vacío si \(L\le1\) o la longitud supera el horizonte.

### Rachas demasiado largas

Para \(U\ge0\) se utilizan ventanas completas de longitud \(U+1\):

\[
r^+_{t}=\mathcal A(b_t,\dots,b_{t+U}),\quad
t=0,\dots,T-U-1,
\]
\[
P^+_{\mathrm{racha}}=\sum_{t=0}^{T-U-1}r^+_t.
\tag{S3/S4-b}
\]

Una racha maximal activa de longitud \(\ell>U\) contiene exactamente \(\ell-U\) ventanas de tamaño \(U+1\); por tanto, el sumatorio equivale a \(\max(0,\ell-U)\). En el código se incluye una rama para \(U<0\): cuenta ventanas de un día y añade \(-U\) por cada comienzo de racha, reproduciendo \(\ell-U\). No es un valor habitual de las instancias públicas.

La penalización de cada familia suma las partes corta y larga para todos los enfermeros. **No se penalizan rachas de longitud válida**, incluso si el horario contiene múltiples rachas.

**Ejemplo de comprobación:** para una racha de 6 días y máximo \(U=4\), se activan dos ventanas de longitud 5, de modo que la penalización es \(6-4=2\). Para una racha de 1 día con mínimo \(L=3\), el indicador de racha maximal vale uno y aporta \(3-1=2\).

## 4. S5 y S6: fines de semana

El horizonte empieza en lunes. \(\mathcal W=\{(5,6),(12,13),(19,20),(26,27)\}\) para \(T=28\). Las reglas solo generan penalización si están activadas para la enfermera correspondiente.

**S5 — Fin de semana completo:** Para cada fin de semana aplicable, introducir \(g_{n,s,u}\in[0,1]\):
\[
g_{n,s,u}\ge w_{ns}-w_{nu},\qquad g_{n,s,u}\ge w_{nu}-w_{ns}.
\]
\[
P_5=\sum_{n:\mathrm{complete}_n}\sum_{(s,u)\in\mathcal W}g_{n,s,u}.
\]
La minimización fija el valor absoluto de la diferencia: uno si trabaja exactamente un día y cero en otro caso.


**S6 — Mismo turno los dos días (formulación compacta revisada por Camilo, commit \`51f6bf6\`):** para cada profesional con la regla activa y al menos dos turnos compatibles, y cada fin de semana \((s,u)\in\mathcal W\), introducir **una sola variable** \(v_{n,s,u}\in[0,1]\).

Para cada turno compatible \(p\in S_n\), imponer

\[
v_{n,s,u}\ge x_{n,s,p}+w_{n,u}-x_{n,u,p}-1.
\tag{S6}
\]

La penalización es

\[
P_6=\sum_{\substack{n:\mathrm{sameShift}_n\\ |S_n|\ge2}}\sum_{(s,u)\in\mathcal W}v_{n,s,u}.
\]

Si el profesional trabaja el turno \(p\) el sábado y un turno diferente el domingo, \(x_{n,s,p}=w_{n,u}=1\) y \(x_{n,u,p}=0\); por tanto \(v_{n,s,u}\ge1\). Si libra uno de los dos días o repite el mismo turno, todas las cotas inferiores son menores o iguales a cero, y la **minimización** fija \(v_{n,s,u}=0\). Si hay menos de dos turnos compatibles no puede existir incumplimiento y el MILP no crea esa variable. Esta reformulación reduce el número de auxiliares frente al modelo por pares de turnos, conservando el valor de S6.

**Trazabilidad:** S6 integrada en main mediante PR #44; S1, S2 y S5 mediante PR #45. Código contrastado en main 7dd6fbc.


## 5. S7: patrones de turnos no deseados

Sea \(\mathcal P_n\) el conjunto/lista de patrones de cada profesional; un patrón \(p=(p_0,\dots,p_{k-1})\) es una secuencia contigua de identificadores de turno, potencialmente con \`OFF\`.

Definir el literal de coincidencia con símbolo \(p_j\):

\[
m_{n,d}(p_j)=
\begin{cases}
1-w_{nd}, & p_j=\mathrm{OFF},\\
x_{nd,p_j}, & p_j\in S_n,\\
0 \text{ (inviable)}, & \text{otro turno no permitido}.
\end{cases}
\]

Para cada inicio \(t=0,\dots,T-k\), si todos los símbolos son representables, definir:

\[
h_{n,p,t}=\mathcal A(m_{n,t}(p_0),\dots,m_{n,t+k-1}(p_{k-1})).
\]

La penalización es
\[
P_7=\sum_n\sum_{p\in\mathcal P_n}\sum_{t=0}^{T-|p|}h_{n,p,t}.
\]

Si el profesional no tiene cualificación para alguno de los turnos del patrón, esa ventana **aporta cero**: el patrón es imposible y el MILP omite su indicador. **Las ventanas pueden solaparse**: una aparición en cada posición de inicio suma una unidad.

Ejemplo: si \`N-N-N\` está prohibido y se asignan cuatro noches consecutivas, aparecen dos coincidencias (días 0–2 y 1–3), y \(P_7\) suma 2 para ese patrón.

## 6. S8 y S9: preferencias individuales

**S8 — Días libres solicitados.** Sea \(\mathcal R^D_n\) el conjunto/lista de días solicitados. Cada petición incumplida suma \(w_{nd}\):

\[
P_8=\sum_n\sum_{d\in\mathcal R^D_n}w_{nd}.
\]

**S9 — Turnos evitados.** La coincidencia vale \(x_{ndp}\) para un turno ordinario compatible \(p\) y \(1-w_{nd}\) para \`OFF\`. Sea \(\mathcal R^S_n\) la colección de pares \((d,p)\). Cada petición incumplida suma el literal de coincidencia \(m_{n,d}(p)\):

\[
P_9=\sum_n\sum_{(d,p)\in\mathcal R^S_n}m_{n,d}(p).
\]

La implementación comprueba límites de índice para S9; para S8 usa indexación de listas, como el evaluador. En las instancias públicas los índices deben ser válidos. Si aparecen peticiones duplicadas en listas, la interpretación del evaluador y MILP cuenta las ocurrencias; no tratarlas como conjunto matemático sin comprobar los datos.

## 7. Función objetivo completa y dominio de auxiliares

\[
\boxed{\min\;P(x)=\sum_{i=1}^{9}P_i(x)}
\]

Sujeto a H1, H2, a las ecuaciones auxiliares de S1–S9 y a dominios:
- \(x\): binarias sobre asignaciones compatibles;
- \(z_{ds},e_n\): continuas no negativas;
- indicadores \(r^\pm,h\): continuos entre cero y uno, forzados a 0/1 por conjunción; auxiliares \(g,v\): continuos en [0,1], fijados a su mínimo por el objetivo.

El modelo de MILP minimiza desviaciones blandas **sin imponer la demanda preferida como restricción dura**. Los valores óptimos de auxiliares de S1/S2 se alcanzan por minimización; los indicadores de conjunción están forzados lógicamente por las restricciones (A). **La variable compacta de S6 es continua en [0,1] y toma su valor mínimo por la función objetivo, no por una equivalencia bidireccional de conjunción.**

## 8. Pseudocódigo de la metaheurística implementada

Este pseudocódigo sigue \`Metaheuristic.run\`, \`_construct_initial_schedule\`, \`_sample_move\`, \`_apply_move\` y \`_local_search\`. **Esta sección describe exclusivamente Local Search, no la alternativa VNS + Tabú.**

Algorithm: Feasible Construction + Stochastic Local Search

**Input:** `instance_path`, `total_time_budget`, optional parameters (`seed`, `tolerance`, ...)  
**Output:** `best` feasible schedule, or `None`

```text
Read instance and validate input              // external runner already measures elapsed time
Start internal timer
hard deadline = start + budget
soft deadline = hard deadline - margin        // default margin = min(0.5 s, 5 % of budget) (main 486da52)
Build, for each nurse, the set of qualified shifts and the allowed values (shifts + OFF)
Initialize a schedule full of OFF

// Construction, phase 1: guarantee minimum cover
Order shifts by increasing number of qualified nurses     // fixed count, independent of the day
For each day:
    If hard deadline expired: stop without solution
    For each shift (in that order):
        Choose a qualified nurse not yet assigned that day, minimizing, in this order:
            (flexibility, day/shift-off request, normalized load, tie order)
            // requests and load only break ties here; they may be violated
        If no free qualified nurse:
            Try an augmenting reassignment of nurses already assigned that day
            If it fails: stop without solution          // shift cannot be covered
    Write the day's assignments (one qualified nurse per shift)

// Construction, phase 2: approach preferred demand (optional)
For each day:
    If soft deadline expired: stop filling
    For each shift (same order):
        While assigned nurses < preferred demand:
            candidates = qualified nurses that are OFF that day,
                         below their maximum assignments,
                         and without a day-off / shift-off request for that slot
                         // strict filters in this phase
            If no candidates: break
            Assign the candidate minimizing (flexibility, normalized load, tie order)
If the roster fails hard validation: stop without solution

best = copy(initial schedule)
current = initial schedule
best_cost = evaluate(initial schedule)                  // nine penalties

While time and configured stop criteria permit:
    Sample ONE random move (no scan of the full neighbourhood):
        SWAP with probability swap_probability, else REASSIGN
    Build candidate:
        SWAP:     exchange two nurses' assignments on one day, if both are qualified
        REASSIGN: replace one nurse/day assignment with another allowed value (incl. OFF);
                  if this leaves a shift uncovered and repair=True,
                  assign it to another qualified nurse who is OFF that day
    If candidate is invalid or cannot be repaired: continue
    score = evaluate(candidate)
    If score < best_cost:
        best = copy(candidate)
        best_cost = score
        current = candidate
        reset stagnation counter
    Else if score <= best_cost + tolerance:
        current = candidate

Return a defensive copy of best
```

**Matiz importante:** el criterio de aceptación no compara el nuevo candidato con el coste de \`current\`, sino con \`best_cost + tolerance\`. Con tolerancia cero puede recorrer movimientos de igual coste al mejor global; no se le debe atribuir aceptación general de empeoramientos.

### Ejemplos conceptuales para explicar los operadores

- \`SWAP\`: el lunes A tiene \`E\` y B \`OFF\`; se intercambian y quedan A \`OFF\`, B \`E\` si B está cualificado para \`E\`. El intercambio conserva la cantidad de personas en ese turno/día. No todas las parejas/turnos son admisibles.
- \`REASSIGN\`: A pasa de \`E\` a \`OFF\` el martes. Si A era la **única** enfermera que cubría \`E\`, se busca una B cualificada y libre ese día para cubrirlo; si no existe, el movimiento se descarta.

Esos ejemplos ilustran la lógica del algoritmo **sin afirmar que proceden de una traza experimental real**.

## 9. Verificación pendiente

- Camilo: confirmar exactitud de notación de rachas, límites de índices, auxiliares y casos de prueba MILP (incluido \(U<0\)).
- Lidia: confirmar criterios de selección, tolerancia, reparación y cómo explicar la heurística en entrevista.
- Isaac: verificar protocolo experimental, configuraciones finales y artefactos reproducibles.
- Sergio: seleccionar las ecuaciones y pseudocódigo que caben en un informe IEEE en inglés de hasta 10 páginas y conservar el anexo como apoyo de defensa técnica.


## Actualización 10/12/2026 — alternativa VNS + Tabú

Fuente: main 7dd6fbc, otra_metaheuristica/metaheuristic.py y METAHEURISTICA.md. La plantilla files/metaheuristic.py sigue sin integrar un algoritmo; no confundir ambos puntos de entrada.

```text
Construct feasible roster using scarcity ordering and augmenting paths
Fill toward preferred demand with workload and request filters
best = current = initial roster; k = 0; stagnation = 0
while time remains and global best cost > 0:
    if stagnation >= restart_after:
        perturb global best with kick_moves mixed moves
        current = tabu_search(perturbed roster)
        k = 0; stagnation = 0
    else:
        base = current
        perturb current using shake_moves in neighborhood k
        local = tabu_search(perturbed roster)
        if cost(local) < cost(base): current = local; k = 0
        else if equal: current = local; advance k cyclically
        else: current = base; advance k cyclically
        update stagnation based on global improvement
return global best
```
Tabu search samples cand_size candidates from cell, swap_day, row_swap and block_swap. Reject coverage violations and incompatible assignments; forbid recently abandoned cell values unless the move improves the global best. Apply best admissible candidate even if worse, update local/global incumbents and stop at ls_patience, deadline or zero cost. Incremental evaluation recomputes affected rows and coverage counts. Default cand_size=200, ls_patience=80, tenure=6–14, shake_moves=2, restart_after=40, kick_moves=12. Parameter evidence is synthetic, not a final benchmark. Internal safety margin is 0.5 s at 120 s since ac4b482. External runner compliance was revalidated for VNS 01/06 at 20 and 120 s. Reading precedes the internal search timer; the external runner includes reading and process startup.

## Revisión 10/12 — main 486da52
El MILP conserva las ecuaciones anteriores; los cambios recientes afectan al plazo absoluto, recuperación de incumbentes HiGHS y selección por coste del evaluador. La regresión de horario fijado y los 16 tests MILP fueron superados. No confundir factibilidad con optimalidad ni el margen interno con el presupuesto externo. Los auxiliares g y v no están forzados por una conjunción: su valor mínimo se obtiene al minimizar. La selección final de metaheurística sigue pendiente.

``````

## docs/issue-27-formulacion — docs/ISSUE_27_FORMULACION_METODOLOGIA.md

Original blob: `0fd57a6807aba2481f25a105bd1b4301cae58e43`

``````text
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

``````

## docs/issue-27-formulacion — docs/ISSUE_27_REVISION_ENUNCIADO.md

Original blob: `471db984630226b4b210979e87c6e2b4555db3ba`

``````text
# Revisión del issue #27 frente al enunciado oficial (06/12/2026)

Fuente primaria: cuaderno `Project - OPT 2026` suministrado por el profesor (exportación `project_opt_2026.py`), apartado *Implementation requirements* y apartado *Project report*. Esta revisión complementa `ISSUE_27_FORMULACION_METODOLOGIA.md`, no lo sustituye.

## Correspondencia confirmada

- El enunciado define como factible un horario con una persona cualificada por turno/día y como máximo un turno diario por profesional. El código MILP y el evaluador emplean estas dos reglas obligatorias.
- El objetivo suma desviaciones frente al horario ideal, incluida demanda y preferencias. Se describen nueve familias en el proyecto; nuestro borrador identifica S1–S9.
- El modelo MILP se implementa en `files/milp.py` con OR-Tools `pywraplp`.
- El protocolo del profesor fija 120 segundos por ejecución, incluyendo lectura, inicialización, construcción y búsqueda. El protocolo del equipo sigue ese presupuesto.
- **Orden de argumentos:** aunque el texto narrativo del cuaderno dice primero ruta y luego tiempo, la plantilla oficial `files/metaheuristic.py` contiene `def __init__(self,time_deadline,problem_path,**kwargs)`, y un ejemplo `Metaheuristic(20, 'instance1.txt', ...)`. Por tanto, es correcto conservar el orden **tiempo, ruta** y no modificar las cabeceras obligatorias.

## Ajustes pendientes para convertir el borrador #27 en informe definitivo

1. **Formalizar S3–S9:** el borrador define las nueve penalizaciones y la conjunción auxiliar, pero el artículo debe presentar las familias de restricciones lineales con nombre, todos los índices, dominio de auxiliares y explicación en lenguaje natural. En particular, explicar explícitamente el recuento de rachas cortas/largas, los indicadores de fin de semana y la detección de patrones.
2. **Métodos y ejemplos:** el artículo requiere descripción detallada de fases y operadores de la metaheurística, ejemplos/trazas y pseudocódigo. El borrador describe construcción, `swap`, `reassign` y aceptación, pero aún no aporta trazas/pseudocódigo final.
3. **Herramientas de entrega y experimentación:** el profesor pide `experiments_metaheuristic.py` y `experiments_milp.py` ejecutables y replicables. El equipo trabaja con `files/protocol.py` y `files/runner.py`; comprobar si se requieren wrappers con esos nombres y documentar las configuraciones finalmente ejecutadas. Debe confirmarlo el responsable experimental antes de afirmar cumplimiento.
4. **Idioma y formato:** el artículo final se presenta en **inglés**, plantilla IEEE y **máximo diez páginas**, con resumen de **150–250 palabras**. El borrador de trabajo está en español y no debe presentarse directamente.
5. **Estadística:** la sección experimental del informe debe apoyar sus conclusiones con pruebas de significación. Esperar los resultados definitivos trazables antes de redactar afirmaciones comparativas.
6. **Entorno y torneo:** se usará **Python 3.10**, ejecución secuencial de un hilo, RAM máxima de 8 GB y sin persistencia de información entre ejecuciones. Nuestros tests del #19 se ejecutaron con Python 3.13: hace falta una validación de compatibilidad real antes de certificar torneo.
7. **Integración:** en `main`, el `files/metaheuristic.py` sigue siendo plantilla, mientras el algoritmo probado está en `tarea_3_local_search/metaheuristic.py`; no confundir cierre de desarrollo de Lidia con incorporación final al paquete de entrega.
8. **Auditoría de IA:** la sección obligatoria del artículo debe indicar qué hizo la IA, qué se aceptó/corrigió y cómo se verificó, sin inventar casos para otros integrantes.

## Revisión solicitada

- Camilo: formulación completa de indicadores S3–S9 y compatibilidad OR-Tools/Python 3.10.
- Lidia e Iván: archivo de entrega, cabeceras y pseudocódigo fiel a implementación.
- Isaac y responsables de benchmarks: nombres de scripts finales, repeticiones, configuraciones y evidencia estadística.
- Sergio: integración del texto en IEEE, revisión crítica de las pruebas, trazabilidad bibliográfica y defensa oral.

``````

## docs/issue-28-literatura-ia — docs/ISSUE_28_AI_VERIFICACION_PY310.md

Original blob: `c524db84866a973377f33acfa032c55651e92d5a`

``````text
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

``````

## docs/issue-28-literatura-ia — docs/ISSUE_28_ESTADO_ARTE_IA.md

Original blob: `04519c0e06b7b42bd684d2a79800c0e23b8a5492`

``````text
# Issue #28 — Estado del arte, limitaciones y auditoría de IA

**Borrador para informe IEEE — 06/12/2026.** Revisión documental de `Investigación bibliográfica y enfoque recomendado.md` del repositorio y contraste externo de las referencias. **No equivale a certificar que cada integrante leyó íntegramente los trabajos ni a una auditoría completa de sus conversaciones con IA.** Requiere revisión del equipo.

## 1. Estado del arte (texto propuesto para el informe)

La planificación de turnos de enfermería (*Nurse Rostering Problem*, NRP) consiste en asignar personal a turnos respetando restricciones de cobertura y habilidades, mientras se minimizan incumplimientos de condiciones laborales y preferencias. Se trata de un problema de optimización combinatoria con restricciones duras y blandas, estudiado mediante programación matemática y métodos heurísticos. La revisión de Burke et al. [1] organiza los principales enfoques específicos de enfermería y sus dificultades; Ernst et al. [2] sitúan la planificación de personal en un contexto más amplio de aplicaciones, modelos y algoritmos.

Los modelos de programación entera representan explícitamente decisiones de asignación y permiten incorporar condiciones de factibilidad y penalizaciones, aunque el tamaño y la complejidad de las variables auxiliares pueden dificultar la resolución bajo presupuestos temporales. Frente a ellos, la búsqueda local explora modificaciones de un horario existente y puede mejorar su calidad sin demostrar optimalidad global. En la bibliografía también existen enfoques híbridos; Burke, Li y Qu [3] combinan programación entera con *Variable Neighbourhood Search* (VNS). **Se cita como antecedente de la literatura, no como algoritmo implementado por nuestro grupo.**

Para enmarcar la evaluación, las competiciones de NRP son una referencia relevante. La segunda competición internacional, estudiada por Ceschia et al. [4], ofrece un contexto de comparación de algoritmos bajo reglas comunes. No se debe afirmar que nuestro proyecto reproduce exactamente las restricciones, conjuntos de datos ni el protocolo de esa competición.

**Aportación concreta del proyecto.** Se estudian varias aproximaciones independientes a siete instancias de 28 días: (a) un MILP con OR-Tools que modela explícitamente las dos condiciones duras y nueve familias de penalización; (b) una búsqueda local basada en construcción factible, movimientos de intercambio y reasignación y posible reparación de cobertura. También se ha incorporado una VNS con búsqueda tabú en otra_metaheuristica, y el protocolo activa Random Search y Genetic Algorithm como baselines. Todas las configuraciones se deben evaluar con el mismo validador. En particular, el MILP **no** se utiliza como generador inicial de la búsqueda local en la implementación actual, por lo que no corresponde describir el enfoque como método híbrido MILP+VNS/ALNS. El documento preliminar `Investigación bibliográfica y enfoque recomendado.md` propone tales extensiones como hipótesis de diseño, pero no acredita que se hayan desarrollado.

## 2. Limitaciones del trabajo (texto propuesto)

1. **Simplificación de la cobertura.** La condición dura exige al menos una persona cualificada por turno y día. La demanda preferida de cada turno se representa mediante una penalización por desviación; no es una exigencia de cobertura dura. Esta diferencia limita la interpretación de los horarios como planes de dotación clínica real.
2. **Restricciones blandas no garantizadas.** Mínimos/máximos de asignaciones, rachas, fines de semana, patrones y preferencias se penalizan. La factibilidad no implica ausencia de incumplimientos de estas condiciones.
3. **Horizonte y muestra.** Siete instancias con horizonte común de 28 días y dotaciones de 49–50 personas. No basta para generalizar a otros hospitales o configuraciones.
4. **Presupuesto temporal.** Con 120 s, un modelo MILP puede devolver incumbentes factibles sin certificar optimalidad o no devolver ninguno. La búsqueda local no certifica óptimo global; sus resultados pueden depender de la semilla y los parámetros.
5. **Comparabilidad experimental.** Las pruebas de QA realizadas a 10 s y las ejecuciones aisladas a 120 s no son el benchmark estadístico homogéneo. Las conclusiones cuantitativas deben basarse en `files/protocol.py` y los resultados definitivos trazables de `files/runner.py`.
6. **Estado de integración y repetibilidad.** En el momento de este borrador, `files/metaheuristic.py` sigue siendo una plantilla en `main` y Local Search está en `tarea_3_local_search/metaheuristic.py` y VNS + Tabú en `otra_metaheuristica/metaheuristic.py`. Debe verificarse la integración definitiva, las dependencias, el commit y el entorno.
7. **Alternativas no implementadas.** No atribuir al grupo ALNS, CP-SAT, generación de columnas ni un método híbrido MILP+VNS por el simple hecho de aparecer en su investigación bibliográfica.

## 3. Auditoría del uso de herramientas de IA — borrador verificable

**Regla de transparencia:** registrar únicamente usos confirmados, con responsable y evidencia disponible. El hecho de que una propuesta o fragmento aparezca en un documento no prueba por sí solo qué herramienta lo generó ni que se implementara. Los ejemplos de *prompts* solo podrán citarse si proceden de una conversación conservada, no de reconstrucciones inventadas.

### 3.1 Uso confirmado en el trabajo de QA y documentación de SVidal05

En el historial de trabajo con ChatGPT, SVidal05 ha utilizado asistencia de IA para:
- revisar las firmas y estados de `files/milp.py` y la compatibilidad con el torneo;
- proponer una batería de tests automatizados para el issue #19 y crearla en una rama separada;
- interpretar salidas de PowerShell y detectar una incompatibilidad de tests tras la refactorización de Local Search;
- preparar un nuevo test independiente, que el estudiante **ejecutó** en su equipo y contrastó con el evaluador común (5/5 tests OK; 7/7 instancias factibles a 10 s, 06/12/2026);
- redactar borradores técnicos para los issues #27 y #28, contrastando métodos y detalles contra código y bibliografía.

**Verificaciones y correcciones humanas documentables:** el estudiante instaló dependencias, ejecutó suites y programas reales en Windows/Python 3.13, comunicó errores y resultados, contrastó factibilidad y tiempos y confirmó la actualización de ramas mediante Git. Ejemplo importante de límite: tras la refactorización del 05/12, los tests antiguos dependían de funciones que habían desaparecido; fue necesario separar la interfaz pública de detalles internos. Los resultados nuevos no se presentaron como si validaran el archivo de entrega final. Otra corrección: un error de carga de tests previo era consecuencia de probar una versión desactualizada de la rama y no un defecto comprobado del algoritmo.

**Evidencia consultable en el repositorio:** PR #40 (tests y registro QA), PR #41 (borrador de formulación), issue #19 y registro `files/ISSUE_19_QA_RESULTS.md` en la rama del PR #40. La prueba `tarea_3_local_search/test_issue19_local_search_qa.py` contrasta resultados contra el evaluador externo.

### 3.2 Registro del resto del equipo: completar, no inferir

| Persona o área | ¿Se confirmó algún uso específico de IA? | Qué documentar antes de entregar |
|---|---|---|
| Camilo — MILP | No comprobado aquí | Herramientas, prompts reales si los conserva, código sugerido y revisión/correcciones |
| Lidia — Local Search | No comprobado aquí | Herramientas, prompts reales, refactorización, pruebas y revisiones humanas |
| Isaac — runner/protocolo | No comprobado aquí | Herramientas, intervenciones, verificaciones y correcciones |
| Resto del equipo — baselines, resultados e integración | No comprobado aquí | Declaraciones individuales, con evidencia de revisiones |

### 3.3 Plantilla mínima de evidencia individual

Completar **solo** cuando cada persona lo confirme:

- Integrante / fecha aproximada / tarea o issue.
- Herramienta y finalidad concreta (por ejemplo, explicación de una API o propuesta de tests).
- Prompt auténtico y fragmento de respuesta, si la rúbrica lo requiere y están disponibles.
- Qué se aceptó, adaptó, descartó o corrigió.
- Validación propia (tests, comprobación matemática, revisión bibliográfica o ejecución reproducible).
- Referencia a commit, PR, registro experimental o documento.

Se debe comprobar la exigencia exacta de la rúbrica antes de escoger el formato definitivo. La IA no debe citarse como fuente científica primaria ni sustituir a los autores académicos.

## 4. Bibliografía contrastada (para convertir a IEEE)

**[1]** E. K. Burke, P. De Causmaecker, G. Vanden Berghe y H. Van Landeghem, “The State of the Art of Nurse Rostering,” *Journal of Scheduling*, vol. 7, no. 6, pp. 441–499, 2004. DOI: [10.1023/B:JOSH.0000046076.75950.0b](https://doi.org/10.1023/B:JOSH.0000046076.75950.0b).

**[2]** A. T. Ernst, H. Jiang, M. Krishnamoorthy y D. Sier, “Staff scheduling and rostering: A review of applications, methods and models,” *European Journal of Operational Research*, vol. 153, no. 1, pp. 3–27, 2004. DOI: [10.1016/S0377-2217(03)00095-X](https://doi.org/10.1016/S0377-2217(03)00095-X).

**[3]** E. K. Burke, J. Li y R. Qu, “A hybrid model of integer programming and variable neighbourhood search for highly-constrained nurse rostering problems,” *European Journal of Operational Research*, vol. 203, no. 2, pp. 484–493, 2010. DOI: [10.1016/j.ejor.2009.07.036](https://doi.org/10.1016/j.ejor.2009.07.036).

**[4]** S. Ceschia, N. Dang, P. De Causmaecker, S. Haspeslagh y A. Schaerf, “The Second International Nurse Rostering Competition,” *Annals of Operations Research*, vol. 274, pp. 171–186, 2019. DOI: [10.1007/s10479-018-2816-0](https://doi.org/10.1007/s10479-018-2816-0).

**[5]** J. Van den Bergh, J. Beliën, P. De Bruecker, E. Demeulemeester y L. De Boeck, “Personnel scheduling: A literature review,” *European Journal of Operational Research*, vol. 226, no. 3, pp. 367–385, 2013. DOI: [10.1016/j.ejor.2012.11.029](https://doi.org/10.1016/j.ejor.2012.11.029).

**Verificación bibliográfica:** contrastados título, autores y metadatos esenciales mediante páginas académicas/editora o índices como DBLP, RePEc y universidades, no mediante la salida de un generador de texto. Esta comprobación de metadatos **no** significa lectura íntegra de los cinco trabajos. Revisar estilo final de referencias y cualquier cita directa antes de integrar.

## 5. Tareas pendientes para cerrar el issue #28

- [ ] Cada integrante revisa su sección de uso de IA y aporta ejemplos auténticos exigidos por la rúbrica.
- [ ] Confirmar que todas las afirmaciones bibliográficas se apoyan en resúmenes o textos realmente consultados, y recortar referencias que no se utilicen en el informe final.
- [ ] Verificar la rúbrica de IA de la asignatura y su nivel de exigencia respecto a prompts, porcentajes y evidencias.
- [ ] Adaptar el texto al espacio disponible en el informe IEEE (máximo diez páginas) y corregir referencias cruzadas.
- [ ] Confirmar integración y versión final de código antes de fijar limitaciones definitivas.

**No cerrar #28 ni afirmar auditoría completa hasta que el equipo valide estas declaraciones.**


## Actualización 10/12/2026 (main 7dd6fbc)

La VNS alternativa combina cuatro vecindarios, evaluación incremental, agitación, búsqueda tabú con aspiración y reinicios. No es el híbrido MILP+VNS de [3]: su construcción no llama al MILP. La documentación de la implementación menciona trabajos de Lü y Hao, Ceschia et al. y Burke et al. como inspiración; verificar metadatos y alcance de esos trabajos antes de añadirlos a la bibliografía final. Los experimentos de parámetros documentados se limitan a dos instancias sintéticas y presupuestos cortos; no acreditan superioridad en las siete instancias oficiales. El margen histórico de 0,1 s motivó una hipótesis de riesgo temporal. Posteriormente Isaac comunicó TIMEOUT y Sergio lo reprodujo a 20 y 120 s. Tras ampliar el margen y actualizar el runner, las tres corridas selectivas de 120 s fueron satisfactorias; véase el registro QA. Esto no demuestra ausencia universal de TIMEOUT.

### Registro adicional de IA — SVidal05

En esta sesión se utilizó ChatGPT con acceso al repositorio para inspeccionar el código y actualizar documentación de las ramas propias. Se contrastaron las compactaciones MILP, el protocolo de 343 ejecuciones y la alternativa VNS con los archivos de main. Los cambios documentales se hicieron mediante commits asistidos por IA; no se ejecutaron nuevos experimentos ni se modificaron algoritmos de compañeros. La revisión humana de estas nuevas aportaciones sigue pendiente. No atribuir esta revisión al estudiante como validación ya realizada.

``````

## docs/issue-29-ieee-report — report/IEEE_report_draft.tex

Original blob: `22b7a384b20e1080a18e55b3dcd686c41c1f624d`

``````text
\documentclass[conference]{IEEEtran}
\usepackage{amsmath,booktabs}
\begin{document}
\title{Nurse Rostering with Mixed-Integer Programming and Feasible Metaheuristics}
\author{\IEEEauthorblockN{Project team --- names to confirm}}
\maketitle
\begin{abstract}
% TODO: Replace with verified 150--250 word abstract after final benchmark.
This working draft investigates nurse rostering with mixed-integer linear programming and feasible-first local search. Both methods share an independent validator and objective evaluator. This document distinguishes preliminary observations from final repeated experiments. Quantitative claims, parameter comparisons and statistical analyses are pending verification.
\end{abstract}
\begin{IEEEkeywords}
Nurse rostering, MILP, local search, experimental evaluation
\end{IEEEkeywords}
\section{Introduction and Related Work}
Nurse rostering assigns qualified personnel to daily shifts, balancing hard coverage and skill constraints against softer workload and personal preferences. Burke et al. survey nurse rostering approaches \cite{burke2004}, while Ernst et al. review general staff scheduling \cite{ernst2004}. Existing research includes hybrid integer-programming and variable-neighborhood methods \cite{burke2010}; our implementations are separate, not hybrid. The Second International Nurse Rostering Competition motivates standardized experimental evaluation \cite{ceschia2019}, but its instances and rules differ from our assignment.

Seven provided JSON instances cover 28 days, five shift types and two skill categories, with 49 or 50 nurses. We study an OR-Tools mixed-integer linear program (MILP), feasible-first local search (LS), and an alternative variable neighborhood search (VNS) with tabu search, alongside random and genetic baselines under a shared evaluator.
\section{Use of Generative AI}
AI assistance was used by SVidal05 to generate and revise validation test code, interpret execution errors, and draft technical documentation. An incomplete synthetic contract and outdated objective assertion in AI-assisted tests caused three errors after integration; the tests were corrected and the student verified all 16 MILP tests. The student executed tests independently and compared scores to the shared evaluator. AI also assisted the repository inspection and documentation commits of 10 December; these changes require human review. The rest of the team's use of AI must be documented individually, without inventing conversations.
\section{MILP Model}
Let $N$, $D=\{0,\ldots,27\}$ and $S$ denote nurses, days and shifts, and $S_n\subseteq S$ the shifts compatible with nurse $n$'s qualifications. Binary $x_{nds}$ denotes the assignment of nurse $n$ to shift $s$ on day $d$, for $s\in S_n$. Define $w_{nd}=\sum_{s\in S_n}x_{nds}$, $a_n=\sum_d w_{nd}$ and $c_{ds}=\sum_{n:s\in S_n}x_{nds}$. The hard constraints are
\begin{align}
\sum_{s\in S_n}x_{nds}&\leq1 &&\forall n,d,\\
\sum_{n:s\in S_n}x_{nds}&\geq1 &&\forall d,s.
\end{align}
Only one qualified nurse is strictly required per shift/day; preferred demand is a soft target. The unweighted objective is $\min \sum_{j=1}^9 P_j$, comprising deviations in demand (S1), assignment counts (S2), working and free streaks (S3--S4), complete weekends (S5), same-shift weekends (S6), unwanted patterns (S7), days off (S8), and shift-off requests (S9).

Let $q_{ds}$ be preferred demand. For S1, nonnegative continuous $z_{ds}$ satisfies $z_{ds}\geq c_{ds}-q_{ds}$ and $z_{ds}\geq q_{ds}-c_{ds}$, with $P_1=\sum_{d,s}z_{ds}$. For S2, a nonnegative continuous $e_n$ satisfies $a_n+e_n\geq L_n^A$ and $a_n-e_n\leq U_n^A$, with $P_2=\sum_n e_n$.

Several other penalties use an indicator $h\in[0,1]$ for the conjunction of binary literals $b_1,\dots,b_k$:
\begin{equation}
h\leq b_j\quad(\forall j),\qquad h\geq \sum_{j=1}^k b_j-k+1.
\end{equation}
These inequalities make $h$ exactly binary for integer decisions. For S3--S4, let $b_d=w_{nd}$ for working runs and $b_d=1-w_{nd}$ for free runs, with respective contract bounds $L,U$. Write $\mathcal A(B)$ for the conjunction of a list of binary literals. A maximal run of length $\ell$ starting at $t$ is recognized by
\begin{equation}
r_{t,\ell}=\mathcal A(b_t,\ldots,b_{t+\ell-1},
\text{boundary literals}),
\end{equation}
where the boundary literals are $1-b_{t-1}$ and $1-b_{t+\ell}$ whenever the corresponding days exist. For each nurse the short-run penalty is
\begin{equation}
\sum_{\ell=1}^{L-1}\sum_{t=0}^{T-\ell}(L-\ell)r_{t,\ell},
\end{equation}
with $T=28$ and empty sums interpreted as zero. For nonnegative $U$, the long-run penalty is
\begin{equation}
\sum_{t=0}^{T-U-1}\mathcal A(b_t,\ldots,b_{t+U}).
\end{equation}
A maximal run of length $k>U$ contains exactly $k-U$ such windows. Summing both penalties over nurses gives S3 or S4. For example, six consecutive working days with maximum four incur two penalty units, not one. This construction avoids penalizing nonmaximal short subruns. S5 uses one continuous $g\in[0,1]$ per applicable weekend with $g\geq w_{ns}-w_{nu}$ and $g\geq w_{nu}-w_{ns}$, counting weekends worked on exactly one day.

For S6, the compact formulation is integrated in main (PR 44; S1, S2 and S5 in PR 45). For every applicable nurse with at least two compatible shifts and weekend $(s,u)$, define one $v_{n,s,u}\in[0,1]$. For every compatible shift $p\in S_n$, require
\begin{equation}
v_{n,s,u}\geq x_{n,s,p}+w_{n,u}-x_{n,u,p}-1,
\end{equation}
and set $P_6=\sum_{n,(s,u)}v_{n,s,u}$ over the variables created. Different shifts on both days force $v=1$; otherwise minimization sets it to zero. For S7, define $m_{nd}(p)$ as $1-w_{nd}$ for OFF, $x_{ndp}$ for a compatible shift, and zero otherwise. For each nonempty unwanted pattern $p=(p_0,\ldots,p_{k-1})$ in the nurse's pattern list $\mathcal P_n$,
\begin{equation}
P_7=\sum_n\sum_{p\in\mathcal P_n}
\sum_{t=0}^{T-|p|}\mathcal A
\bigl(m_{n,t}(p_0),\ldots,m_{n,t+k-1}(p_{k-1})\bigr).
\end{equation}
Impossible occurrences are omitted from the model. Overlapping matches count separately: four consecutive nights contain two occurrences of a three-night pattern. S8 is $P_8=\sum_n\sum_{d\in R_n^D}w_{nd}$. For S9, let $R_n^S$ be the list of shift-off requests. Its penalty is $P_9=\sum_n\sum_{(d,p)\in R_n^S}m_{nd}(p)$.

The model uses one solver thread and counts reading, construction, solving and extraction against its time budget. The public getter returns a roster or the empty list when no valid incumbent can be returned. The internal state can be None; the evaluator separately scores invalid rosters as infinity.
\section{Feasible Construction and Local Search}
The local search reads the instance, checks nurse qualifications and builds an initially feasible roster. It processes shift types by scarcity of qualified personnel and assigns a qualified nurse to each shift/day, preferring less flexible nurses, fewer conflicting requests and lower normalized workload. When direct coverage is impossible, an augmenting reassignment of already assigned nurses is attempted. If coverage cannot be achieved, no initial solution is returned.

An optional completion stage approaches preferred demand, with stricter filters for assignment maxima and days/shift-off requests. The search then samples one random move per iteration: a same-day swap between two nurses, or a reassignment of one nurse/day to a compatible shift or OFF. A reassignment that leaves a shift uncovered may be repaired by assigning another qualified free nurse; otherwise the move is rejected. Strictly better candidates update the best roster. Otherwise, a candidate may update the current roster only when its penalty does not exceed the global best penalty plus the specified tolerance. Ties are accepted at the default zero tolerance. Stopping criteria include the deadline, a zero penalty and optional iteration or stagnation limits. This algorithm does not prove global optimality.

\subsection{Local search procedure}
\begin{enumerate}
\item Construct minimum qualified coverage; optionally fill toward preferred demand.
\item Evaluate the feasible roster and initialize current and best solutions.
\item Sample a swap or reassignment; reject or repair hard-constraint violations.
\item Evaluate the candidate. Update the best if strictly improved; otherwise accept as current only within the tolerance of the best.
\item Repeat until a stopping criterion holds; return the best feasible roster.
\end{enumerate}
The construction separates mandatory coverage from soft demand, so failure to reach preferred demand does not imply infeasibility.
% Methodology revised by Lidia on PR 41; check against frozen integration.
\subsection{Alternative VNS with Tabu Search}
The alternative uses an integer roster matrix, a feasible construction with augmenting paths, and incremental evaluation of affected nurse rows and coverage counts. Four neighborhoods change a cell, exchange two nurses' assignments on one day, exchange two days within a row, or exchange a contiguous block between nurses. Variable-neighborhood shaking precedes tabu search, which selects the best admissible sampled move, including worsening moves. Recently abandoned cell values are tabu unless the move improves the global incumbent. The outer search accepts improvements and equal-cost solutions, changes neighborhoods on non-improvement, and periodically restarts from a strongly perturbed global best. The search maintains a global incumbent; whether every improvement during shaking is recorded requires an additional targeted QA check. Default parameters include 200 sampled candidates, patience 80 and tabu tenure 6--14 iterations. These settings are provisional: their documented evidence uses synthetic instances and short budgets.

\section{Experimental Methodology}
The recorded protocol specifies a 120-second end-to-end budget, seven instances, common feasibility scoring, sequential runs, three repetitions per MILP configuration and ten for stochastic configurations. The current protocol enables SCIP, CBC and HiGHS (three repetitions each), and four stochastic methods (ten each): LS, VNS-tabu, random search and genetic search. This yields 343 planned runs. The LS protocol entry still points to a template in main and must be corrected before the final benchmark. The updated runner uses an absolute deadline and measures elapsed time through receipt of the solution. HiGHS reserves time for incumbent recovery and the metaheuristics reserve an internal margin of 0.5 seconds at the 120-second budget. Final environment and full-matrix timing compliance require verification.
\section{Results and Discussion}
\subsection{Preliminary observations --- not a final benchmark}
The repository file \texttt{metaheuristics\_results.txt} reports the following one-off feasible 120-second observations on instance 01. These observations cannot establish statistical superiority or performance across all seven instances.
\begin{table}[t]
\centering
\caption{Preliminary instance 01 observations (unpaired log)}
\begin{tabular}{lrr}
\toprule
Method & Penalty & Runtime (s)\\
\midrule
Local search & 205 & 118.999\\
Random search & 641 & 119.506\\
Genetic baseline & 550 & 119.491\\
\bottomrule
\end{tabular}
\end{table}
A separate pilot in \texttt{files/piloto\_final.jsonl} used only 20 seconds on 22 November 2026 and a historical code commit. It must not be pooled with the final benchmark.
\subsection{Integration and validation}
Following integration of the timing corrections (main commit 486da52), the student reported 16 successful MILP tests, a fixed-roster objective regression, and an incremental VNS evaluation test covering all seven instances and four neighborhoods. The 20-second pilot returned ten successful runs, four without a solution, and no timeouts. Three previously timed-out configurations were rechecked at 120 seconds: VNS on instances 01 and 06 returned penalties 164 and 36 in 119.704 and 119.672 seconds, respectively; HiGHS on instance 06 returned 670 in 118.312 seconds. These targeted checks are not a representative benchmark. The result-audit script passed six synthetic unit tests, including incomplete matrices, inconsistent seeds and invalid timing. Raw experimental logs and final configuration selection remain pending.
\subsection{Final comparison --- pending}
% TODO: Add verified 120-second results, rates of feasibility, central tendency, dispersion, run times and justified significance tests. Do not invent p-values.
\section{Conclusions}
The implemented approaches use the same objective evaluator and prioritize feasible nurse assignments. Final evidence-backed comparative conclusions will follow the controlled benchmark.
\begin{thebibliography}{4}
\bibitem{burke2004} E. K. Burke, P. De Causmaecker, G. Vanden Berghe, and H. Van Landeghem, ``The state of the art of nurse rostering,'' \emph{Journal of Scheduling}, vol. 7, no. 6, pp. 441--499, 2004.
\bibitem{ernst2004} A. T. Ernst, H. Jiang, M. Krishnamoorthy, and D. Sier, ``Staff scheduling and rostering: A review of applications, methods and models,'' \emph{European Journal of Operational Research}, vol. 153, no. 1, pp. 3--27, 2004.
\bibitem{burke2010} E. K. Burke, J. Li, and R. Qu, ``A hybrid model of integer programming and variable neighbourhood search for highly-constrained nurse rostering problems,'' \emph{European Journal of Operational Research}, vol. 203, no. 2, pp. 484--493, 2010.
\bibitem{ceschia2019} S. Ceschia, N. Dang, P. De Causmaecker, S. Haspeslagh, and A. Schaerf, ``The Second International Nurse Rostering Competition,'' \emph{Annals of Operations Research}, vol. 274, pp. 171--186, 2019.
\end{thebibliography}
\end{document}
``````

## docs/issue-29-ieee-report — report/README.md

Original blob: `ed5c2e9b07f25a47dfc98e9c8ab4dc1c4a74ea19`

``````text
# Informe IEEE — guía de integración y verificación (#29)

## Archivos de esta rama

- `IEEE_report_draft.tex`: borrador académico en inglés, expresamente **no final**.
- `analyze_results.py`: inspecciona el JSONL del benchmark sin ejecutar algoritmos y genera tablas descriptivas; únicamente usa librería estándar.

## Ejecutar cuando estén los datos definitivos

Desde la raíz del repositorio, con Python 3.10:

```powershell
python report/analyze_results.py files/results.jsonl --markdown report/FINAL_RESULTS.md
```

El script verificará: instancias 01–07, presupuesto declarado exactamente 120 s, unicidad de IDs, incoherencias entre estado y objetivo, configuración/instancia sin ejecuciones, repeticiones ausentes y discrepancias de commits. Por cada método/configuración/instancia, muestra número de ejecuciones, proporción factible, mejor, mediana, media, desviación estándar de los **éxitos** y mediana de tiempo de todas las ejecuciones.

**Importante:** una tabla de medias que omite fallos no representa las clasificaciones oficiales. Debe acompañarse de tasas de éxito y conservar los fallos como (+\infty) en análisis de ranking cuando corresponda. Si existen avisos, el script produce informe pero termina con código de salida 1; con errores bloqueantes, código 2. No interpreta ausencia de datos como ejecuciones completadas.

## Datos que faltan antes de cerrar #29

1. **Integración congelada:** `files/metaheuristic.py` debe contener el método definitivo; las ejecuciones deben conservar `commit` verificable.
2. **Experimentos completos:** 7 instancias, 120 s por ejecución incluidos carga e inicialización, configuraciones finales y repeticiones documentadas.
3. **Comparabilidad:** máquinas/CPU/RAM, Python, OR-Tools, semillas, hilos y parámetros. No comparar ejecuciones de 20 s con las de 120 s.
4. **Pruebas estadísticas:** elegir prueba adecuada con resultados válidos y emparejados, justificar el contraste, presentar resultado real y limitaciones.
5. **Documento:** abstract de 150–250 palabras, notación y linealización S1–S9 revisadas por Camilo, pseudocódigo confirmado por Lidia, estado del arte y uso de IA revisados individualmente, autoría correcta, referencias y compilación real en la plantilla IEEE, máximo 10 páginas.
6. **Guiones exigidos:** verificar con Isaac la disponibilidad de `experiments_metaheuristic.py` y `experiments_milp.py` o su formato equivalente aceptado por el profesor. La existencia de `files/runner.py` no acredita por sí sola el cumplimiento formal de nombres de entrega.

## Datos que NO son resultados finales

- `files/piloto_final.jsonl`: 20 s, 22/11/2026, versiones históricas.
- `metaheuristics_results.txt`: ejecuciones individuales, instancia 01, 120 s. Muestra los costes 205 (LS), 641 (Random Search), 550 (GA), pero **no contiene evidencia suficiente** de comparabilidad y significación estadística.
- QA de Python 3.10 del issue #19: validez de interfaz y factibilidad en los escenarios comprobados; no es benchmark homogéneo.

**No cerrar #29** hasta disponer de las evidencias del benchmark y la compilación revisada del PDF.

``````

## docs/issue-29-ieee-report — report/analyze_results.py

Original blob: `7900f5ff2192f5ebb4f89048b5eca95f26ecb906`

``````text
"""Summarize final 120 s JSONL runs without inventing missing experiments.

Usage (repository root):
    python report/analyze_results.py files/results.jsonl
    python report/analyze_results.py files/results.jsonl --markdown report/FINAL_RESULTS.md

Standard library only; does not execute algorithms and does not alter raw logs.
"""
import argparse
import collections
import json
import math
import statistics
from pathlib import Path

INSTANCES = tuple(f"{i:02d}.json" for i in range(1, 8))
EXPECTED_REPS = {"milp": 3, "metaheuristic": 10, "vns_tabu": 10, "random_search": 10, "genetic": 10}
EXPECTED_CONFIGS = {("milp", c) for c in ("scip", "cbc", "highs")} | {
    (m, "default") for m in EXPECTED_REPS if m != "milp"
}
VALID_STATUS = {"OK", "INFEASIBLE", "NO_SOLUTION", "TIMEOUT", "ERROR"}
REQUIRED = {
    "run_id", "method", "config", "instance", "repetition",
    "deadline", "status", "feasible", "objective", "elapsed",
    "seed", "commit"
}


def load(path):
    records = []
    seen = set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {lineno}: invalid JSON: {exc}") from exc
        missing = REQUIRED - row.keys()
        if missing:
            raise ValueError(f"line {lineno}: missing {sorted(missing)}")
        rid = row["run_id"]
        if rid in seen:
            raise ValueError(f"line {lineno}: duplicate run_id {rid!r}")
        seen.add(rid)
        records.append(row)
    if not records:
        raise ValueError("JSONL file has no records")
    return records


def verify(records):
    errors = []
    warns = []
    commits = {str(r["commit"]) for r in records}
    if len(commits) != 1 or "unknown" in commits:
        warns.append(f"Mixed or unknown commits: {sorted(commits)}; do not aggregate without checking versions.")
    for row in records:
        ident = row["run_id"]
        if row["instance"] not in INSTANCES:
            errors.append(f"{ident}: unexpected instance {row['instance']!r}")
        if row["deadline"] != 120:
            errors.append(f"{ident}: deadline {row['deadline']} instead of 120 s")
        if type(row["repetition"]) is not int or row["repetition"] < 0:
            errors.append(f"{ident}: invalid repetition")
        if not isinstance(row["elapsed"], (int, float)) or not math.isfinite(row["elapsed"]) or row["elapsed"] < 0:
            errors.append(f"{ident}: invalid elapsed")
        if row["status"] not in VALID_STATUS:
            errors.append(f"{ident}: unknown status")
        if (row["method"], row["config"]) not in EXPECTED_CONFIGS:
            errors.append(f"{ident}: unexpected method/config")
        expected_id = f"{row['method']}|{row['config']}|{row['instance']}|{row['repetition']}"
        if ident != expected_id:
            errors.append(f"{ident}: inconsistent run_id")
        if row["instance"] in INSTANCES and isinstance(row["repetition"], int):
            expected_seed = 2026 + 1000 * INSTANCES.index(row["instance"]) + row["repetition"]
            if row["seed"] != expected_seed:
                errors.append(f"{ident}: incorrect paired seed")
        if row["status"] == "OK":
            if isinstance(row["elapsed"], (int, float)) and row["elapsed"] > 120:
                errors.append(f"{ident}: OK beyond deadline")
            if row["feasible"] is not True:
                errors.append(f"{ident}: OK without feasible=True")
            if not isinstance(row["objective"], (int, float)) or not math.isfinite(row["objective"]):
                errors.append(f"{ident}: OK without finite objective")
        else:
            if row["objective"] is not None:
                errors.append(f"{ident}: non-OK result has a numeric objective")
            if row["feasible"] is True:
                errors.append(f"{ident}: non-OK result marked feasible")
    groups = collections.defaultdict(list)
    for row in records:
        groups[(row["method"], row["config"], row["instance"])].append(row)
    methods = {(r["method"], r["config"]) for r in records}
    for method, config in sorted(methods | EXPECTED_CONFIGS):
        expected = EXPECTED_REPS.get(method)
        for instance in INSTANCES:
            rows = groups.get((method, config, instance), [])
            reps = {r["repetition"] for r in rows}
            if not rows:
                warns.append(f"{method}/{config}/{instance}: no executions")
            elif expected is not None and reps != set(range(expected)):
                warns.append(
                    f"{method}/{config}/{instance}: repetitions {sorted(reps)}, expected 0..{expected-1}"
                )
            elif expected is None:
                warns.append(f"{method}/{config}: no predefined repetition target; check protocol")
    return errors, warns, groups


def fmt(value):
    return "—" if value is None else f"{value:.2f}"


def build_report(records, errors, warns, groups):
    lines = [
        "# Final experiment audit (auto-generated)",
        "",
        "**This report is descriptive; it does not establish statistical significance.**",
        "No missing, infeasible or timed-out run is silently discarded.",
        "",
        f"Input records: **{len(records)}**.",
        f"Unique commits: `{', '.join(sorted({str(r['commit']) for r in records}))}`.",
        "",
        f"**Audit:** {len(errors)} error(s), {len(warns)} warning(s).",
    ]
    if errors:
        lines += ["", "## Blocking errors"] + [f"- {s}" for s in errors]
    if warns:
        lines += ["", "## Warnings"] + [f"- {s}" for s in warns]
    lines += [
        "", "## Per-instance results",
        "",
        "| Method | Config | Instance | Runs | Valid | Feasible % | Best | Median valid | Mean valid | SD valid | Median wall time (s) |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"
    ]
    for (method, config, instance), rows in sorted(groups.items()):
        valid = [r for r in rows if r["status"] == "OK" and r["feasible"] is True
                 and isinstance(r["objective"], (int, float)) and math.isfinite(r["objective"])]
        scores = [r["objective"] for r in valid]
        times = [r["elapsed"] for r in rows if isinstance(r["elapsed"], (int, float)) and math.isfinite(r["elapsed"])]
        lines.append(
            f"| {method} | {config} | {instance} | {len(rows)} | {len(valid)} "
            f"| {100 * len(valid)/len(rows):.1f} "
            f"| {fmt(min(scores) if scores else None)} "
            f"| {fmt(statistics.median(scores) if scores else None)} "
            f"| {fmt(statistics.mean(scores) if scores else None)} "
            f"| {fmt(statistics.stdev(scores) if len(scores) >= 2 else None)} "
            f"| {fmt(statistics.median(times) if times else None)} |"
        )
    lines += [
        "", "## Interpretation limits",
        "",
        "- Mean/median/SD of objective scores use only feasible successful runs; **always report the success fraction alongside them**.",
        "- The intended tournament considers missing/invalid runs as infinity; do not use the success-only means as the official ranking.",
        "- Do not perform paired tests without complete genuinely paired runs, consistent algorithm versions and suitable statistical assumptions.",
        "- The source file and its commit IDs must be archived with the IEEE report.",
        ""
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("jsonl", type=Path, help="Final JSONL results (not 20 s pilot)")
    parser.add_argument("--markdown", type=Path, help="Optional Markdown output path")
    args = parser.parse_args()
    records = load(args.jsonl)
    errors, warnings, groups = verify(records)
    report = build_report(records, errors, warnings, groups)
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(report, encoding="utf-8")
        print(f"Written {args.markdown}")
    else:
        print(report)
    if errors:
        raise SystemExit(2)
    if warnings:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

``````

## docs/issue-29-ieee-report — report/test_analyze_results.py

Original blob: `7da67ce3b1c8903d0f3b10361a33001068876a15`

``````text
"""Synthetic audit tests; no solver runs or real benchmark data."""
import unittest
from report.analyze_results import verify, build_report, EXPECTED_CONFIGS, EXPECTED_REPS, INSTANCES

def synthetic_matrix():
    return [
        dict(run_id=f"{m}|{c}|{i}|{r}", method=m, config=c,
             instance=i, repetition=r, seed=2026+1000*j+r,
             deadline=120, status="OK", feasible=True,
             objective=100.0, elapsed=119.0, commit="synthetic")
        for m,c in sorted(EXPECTED_CONFIGS)
        for j,i in enumerate(INSTANCES)
        for r in range(EXPECTED_REPS[m])
    ]

class AuditTests(unittest.TestCase):
    def test_complete(self):
        rows = synthetic_matrix()
        self.assertEqual(len(rows), 343)
        errors, warnings, groups = verify(rows)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(len(groups), 49)

    def test_missing_method(self):
        rows = [r for r in synthetic_matrix() if r["method"] != "vns_tabu"]
        errors, warnings, _ = verify(rows)
        self.assertFalse(errors)
        self.assertEqual(len(warnings), 7)

    def test_invalid_seed_and_deadline(self):
        rows = synthetic_matrix()
        rows[0].update(seed=-1, elapsed=120.1)
        errors, _, _ = verify(rows)
        self.assertTrue(any("seed" in e for e in errors))
        self.assertTrue(any("beyond deadline" in e for e in errors))

    def test_timeout_preserved(self):
        rows = synthetic_matrix()
        rows[0].update(status="TIMEOUT", feasible=False, objective=None, elapsed=120.1)
        errors, warnings, groups = verify(rows)
        self.assertFalse(errors)
        self.assertFalse(warnings)
        report = build_report(rows, errors, warnings, groups)
        self.assertIn("90.0", report)

    def test_nonfinite_time_and_conflicting_status(self):
        rows = synthetic_matrix()
        rows[0].update(elapsed=float("nan"))
        rows[1].update(status="TIMEOUT", objective=None, feasible=True)
        errors, _, _ = verify(rows)
        self.assertTrue(any("invalid elapsed" in e for e in errors))
        self.assertTrue(any("marked feasible" in e for e in errors))

    def test_pilot_rejected(self):
        rows = synthetic_matrix()[:1]
        rows[0]["deadline"] = 20
        errors, warnings, _ = verify(rows)
        self.assertTrue(errors)
        self.assertTrue(warnings)

if __name__ == "__main__":
    unittest.main()

``````

## qa/issue-19-milp-interface — files/ISSUE_19_QA_RESULTS.md

Original blob: `22e028810697968e202850cb1da83996b4302641`

``````text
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

``````

## qa/issue-19-milp-interface — files/test_milp_interface_qa.py

Original blob: `43da6fd7e8450b11cdff3502da69e651c6cbaadc`

``````text
"""Issue #19: tournament-facing MILP interface and failure-path tests.

Run from repository root:
    PYTHONPATH=files python -m unittest files/test_milp_interface_qa.py -v

Uses a fake solver for status handling; numerical MILP correctness is tested separately.
"""
import inspect
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from ortools.linear_solver import pywraplp
from milp import MILP


class FakeSolver:
    def __init__(self, status, objective=17.0):
        self.status = status
        self.objective = objective
        self.limit_ms = None

    def SetTimeLimit(self, milliseconds):
        self.limit_ms = milliseconds

    def Solve(self):
        return self.status

    def Objective(self):
        return self

    def Value(self):
        return self.objective


class MILPInterfaceQATests(unittest.TestCase):
    def setUp(self):
        instance = {
            "number_of_days": 2,
            "shifts": [{"shift_id": "E", "needed_skill": "Nurse", "demand": [1, 1]}],
            "nurses": [{
                "nurse_id": 0, "skills": ["Nurse"],
                "min_assignments": 2, "max_assignments": 2,
                "min_consecutive_days": 1, "max_consecutive_days": 2,
                "min_consecutive_free_days": 1, "max_consecutive_free_days": 2,
                "complete_weekends": False, "same_shift_weekend": False,
                "unwanted_patterns": [], "days_off_requests": [],
                "shift_off_requests": [],
            }],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".json", delete=False
        ) as handle:
            json.dump(instance, handle)
            self.path = handle.name

    def tearDown(self):
        os.unlink(self.path)

    def _model(self, deadline=2):
        return MILP(deadline, self.path, solver_type="SCIP")

    def test_tournament_method_signatures(self):
        self.assertEqual(list(inspect.signature(MILP.run).parameters), ["self"])
        self.assertEqual(list(inspect.signature(MILP.get_best_solution).parameters), ["self"])
        self.assertEqual(list(inspect.signature(MILP.read_problem_instance).parameters),
                         ["self", "problem_path"])
        params = list(inspect.signature(MILP.__init__).parameters.values())
        self.assertEqual([p.name for p in params[:3]],
                         ["self", "time_deadline", "problem_path"])
        self.assertTrue(all(p.default is inspect.Parameter.empty for p in params[:3]))
        self.assertTrue(all(
            p.default is not inspect.Parameter.empty
            for p in params[3:] if p.kind != inspect.Parameter.VAR_KEYWORD
        ))

    def test_getter_is_empty_before_run_and_returns_independent_copy(self):
        model = self._model()
        self.assertEqual(model.get_best_solution(), [])
        model.best_solution = [["E", "OFF"]]
        result = model.get_best_solution()
        result[0][0] = "OFF"
        self.assertEqual(model.get_best_solution(), [["E", "OFF"]])

    def test_only_incumbent_statuses_return_a_schedule(self):
        statuses = {
            "optimal": pywraplp.Solver.OPTIMAL,
            "feasible": pywraplp.Solver.FEASIBLE,
            "infeasible": pywraplp.Solver.INFEASIBLE,
            "unbounded": pywraplp.Solver.UNBOUNDED,
            "abnormal": pywraplp.Solver.ABNORMAL,
            "not_solved": pywraplp.Solver.NOT_SOLVED,
        }
        for name, status in statuses.items():
            with self.subTest(status=name):
                model = self._model()
                fake = FakeSolver(status)
                with mock.patch.object(model, "_build_model", return_value=fake), \
                     mock.patch.object(model, "_extract_solution", return_value=[["E", "E"]]) as extract:
                    model.run()
                self.assertEqual(model.solver_status, status)
                self.assertIsNotNone(fake.limit_ms)
                self.assertGreater(fake.limit_ms, 0)
                self.assertLessEqual(fake.limit_ms, 2000)
                self.assertIsNotNone(model.phase_seconds["total"])
                if status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
                    extract.assert_called_once()
                    self.assertEqual(model.get_best_solution(), [["E", "E"]])
                    self.assertEqual(model.objective_value, 0.0)
                else:
                    extract.assert_not_called()
                    self.assertEqual(model.get_best_solution(), [])
                    self.assertIsNone(model.objective_value)

    def test_unavailable_solver_is_explicit_failure(self):
        model = self._model()
        with mock.patch.object(pywraplp.Solver, "CreateSolver", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "Unable to create solver"):
                model.run()
        self.assertEqual(model.get_best_solution(), [])
        self.assertIsNotNone(model.phase_seconds["total"])

    def test_malformed_json_is_explicit_failure(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{invalid-json")
        model = self._model()
        with self.assertRaises(json.JSONDecodeError):
            model.run()
        self.assertEqual(model.get_best_solution(), [])
        self.assertIsNotNone(model.phase_seconds["total"])

    def test_expired_budget_never_returns_a_solution(self):
        model = self._model(deadline=0)
        with mock.patch.object(model, "_build_model") as build:
            model.run()
        build.assert_not_called()
        self.assertEqual(model.get_best_solution(), [])
        self.assertTrue(model.deadline_reached)

    def test_overrunning_extraction_discards_solution(self):
        model = self._model(deadline=0.03)
        fake = FakeSolver(pywraplp.Solver.OPTIMAL)

        def slow_extract():
            time.sleep(0.05)
            return [["E", "E"]]

        with mock.patch.object(model, "_build_model", return_value=fake), \
             mock.patch.object(model, "_extract_solution", side_effect=slow_extract):
            model.run()
        self.assertTrue(model.deadline_reached)
        self.assertEqual(model.get_best_solution(), [])
        self.assertIsNone(model.objective_value)
        self.assertGreaterEqual(model.phase_seconds["total"], 0.03)


if __name__ == "__main__":
    unittest.main()

``````

## qa/issue-19-milp-interface — qa_tests/test_milp_regression_qa.py

Original blob: `a1d78100c8c14bf9a0f80c18874879bb9bcde760`

``````text
"""Fix feasible rosters and compare the actual MILP objective with the evaluator."""
import json
import random
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "files"))
from milp import MILP
from ortools.linear_solver import pywraplp
from schedule_evaluator import evaluate_schedule
from otra_metaheuristica.metaheuristic import Metaheuristic


class MILPRegressionQA(unittest.TestCase):
    def test_fixed_roster_objective(self):
        for path in sorted((ROOT / "instances").glob("[0-9][0-9].json")):
            with self.subTest(instance=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                vns = Metaheuristic(10, str(path), seed=2026)
                vns.read_problem_instance(str(path))
                vns._prepare()
                vns._load(vns._construct())
                rng = random.Random(2026)
                for _ in range(100):
                    changes = rng.choice(vns._gens)(rng)
                    ev = vns._evaluate(changes) if changes else None
                    if ev is not None:
                        vns._apply(ev)
                names = ["OFF"] + [s["shift_id"] for s in data["shifts"]]
                roster = [[names[x] for x in row] for row in vns._sched]
                expected = evaluate_schedule(roster, data)
                self.assertTrue(expected.feasible)
                model = MILP(120, str(path), solver_type="SCIP")
                model.read_problem_instance(str(path))
                solver = model._build_model(time.monotonic() + 60)
                self.assertIsNotNone(solver)
                for (n, d, shift), var in model.variables.items():
                    value = int(roster[n][d] == shift)
                    var.SetBounds(value, value)
                solver.SetTimeLimit(30000)
                self.assertEqual(solver.Solve(), pywraplp.Solver.OPTIMAL)
                self.assertAlmostEqual(solver.Objective().Value(), expected.total_penalty, places=5)


if __name__ == "__main__":
    unittest.main()

``````

## qa/issue-19-milp-interface — qa_tests/test_vns_incremental_qa.py

Original blob: `90b106285dce5e45df033144111d41a2abd2833e`

``````text
"""Deterministic differential QA against the common evaluator."""
import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "files"))
from schedule_evaluator import evaluate_schedule
from otra_metaheuristica.metaheuristic import Metaheuristic


class IncrementalQA(unittest.TestCase):
    def test_all_instances_and_neighborhoods(self):
        for path in sorted((ROOT / "instances").glob("[0-9][0-9].json")):
            with self.subTest(instance=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                model = Metaheuristic(10, str(path), seed=2026)
                model.read_problem_instance(str(path))
                model._prepare()
                initial = model._construct()
                self.assertIsNotNone(initial)
                model._load(initial)
                names = ["OFF"] + [s["shift_id"] for s in data["shifts"]]
                def score(codes):
                    return evaluate_schedule([[names[x] for x in row] for row in codes], data)
                self.assertTrue(score(initial).feasible)
                self.assertEqual(model._total, score(initial).total_penalty)
                rng = random.Random(2026)
                for gen in model._gens:
                    accepted = 0
                    for _ in range(500):
                        changes = gen(rng)
                        if not changes:
                            continue
                        before = [r[:] for r in model._sched]
                        old = model._total
                        candidate = [r[:] for r in before]
                        for n, d, v in changes:
                            candidate[n][d] = v
                        expected = score(candidate)
                        ev = model._evaluate(changes)
                        self.assertEqual(before, model._sched)
                        self.assertEqual(old, model._total)
                        self.assertEqual(ev is not None, expected.feasible)
                        if ev is None:
                            continue
                        self.assertEqual(old + ev[0], expected.total_penalty)
                        model._apply(ev)
                        self.assertEqual(model._sched, candidate)
                        self.assertEqual(model._total, expected.total_penalty)
                        accepted += 1
                        if accepted == 20:
                            break
                    self.assertGreater(accepted, 0, gen.__name__)


if __name__ == "__main__":
    unittest.main()

``````

## qa/issue-19-milp-interface — qa_tests/test_vns_interface_qa.py

Original blob: `c2bb77b2440af7765e33e0ad76dfe939f80bf36e`

``````text
"""Public interface and feasibility checks; not a benchmark."""
import inspect
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "files"))
from schedule_evaluator import evaluate_schedule
from otra_metaheuristica.metaheuristic import Metaheuristic


class VNSInterfaceQA(unittest.TestCase):
    def test_interface(self):
        path = ROOT / "instances/01.json"
        model = Metaheuristic(2, str(path), seed=2026)
        self.assertIn("time_deadline", inspect.signature(Metaheuristic).parameters)
        self.assertIn("problem_path", inspect.signature(Metaheuristic).parameters)
        self.assertTrue(callable(model.read_problem_instance))
        self.assertFalse(model.get_best_solution())

    def test_feasible_and_defensive_copy(self):
        paths = sorted((ROOT / "instances").glob("[0-9][0-9].json"))
        self.assertEqual(len(paths), 7)
        budget = 10 if os.getenv("NRP_QA_FULL") == "1" else 2
        for path in paths:
            with self.subTest(instance=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                start = time.monotonic()
                model = Metaheuristic(budget, str(path), seed=2026)
                model.run()
                roster = model.get_best_solution()
                elapsed = time.monotonic() - start
                self.assertTrue(roster)
                result = evaluate_schedule(roster, data)
                self.assertTrue(result.feasible, result.violations)
                self.assertEqual(result.total_penalty, model._best_cost)
                roster[0][0] = "INVALID"
                self.assertNotEqual(roster, model.get_best_solution())
                print(f"{path.name}: objective={result.total_penalty}, elapsed={elapsed:.3f}s")
                self.assertLessEqual(elapsed, budget, "Direct call exceeded budget; runner overhead tested separately")

    def test_impossible_coverage(self):
        data = json.loads((ROOT / "instances/01.json").read_text(encoding="utf-8"))
        for nurse in data["nurses"]:
            nurse["skills"] = []
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "impossible.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            model = Metaheuristic(2, str(path), seed=2026)
            model.run()
            self.assertFalse(model.get_best_solution())


if __name__ == "__main__":
    unittest.main()

``````

## qa/issue-19-milp-interface — tarea_3_local_search/test_issue19_local_search_qa.py

Original blob: `26a89e2cb70d9e2425f8c7cc2348edc8e97336ee`

``````text
"""Issue #19: independent black-box QA for the refactored Local Search.

No imports from obsolete test_initial_solution/test_metaheuristic internals.
Run from the repository root (Windows PowerShell):
    python -m unittest tarea_3_local_search/test_issue19_local_search_qa.py -v

Optional seven-instance acceptance run (about 70 seconds):
    $env:NRP_QA_FULL="1"
    python -m unittest tarea_3_local_search/test_issue19_local_search_qa.py -v
"""
from __future__ import annotations

import importlib.util
import inspect
import json
import os
from pathlib import Path
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
META_FILE = ROOT / "tarea_3_local_search" / "metaheuristic.py"
INSTANCE_DIR = ROOT / "instances"
import sys
sys.path.insert(0, str(ROOT / "files"))
from schedule_evaluator import evaluate_schedule

spec = importlib.util.spec_from_file_location("issue19_local_search", META_FILE)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Cannot import {META_FILE}")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Metaheuristic = module.Metaheuristic


class LocalSearchIssue19QA(unittest.TestCase):
    def test_tournament_method_signatures(self):
        for method, expected in (
            (Metaheuristic.read_problem_instance, ["self", "problem_path"]),
            (Metaheuristic.run, ["self"]),
            (Metaheuristic.get_best_solution, ["self"]),
        ):
            self.assertEqual(list(inspect.signature(method).parameters), expected)
        params = list(inspect.signature(Metaheuristic.__init__).parameters.values())
        self.assertEqual([x.name for x in params[:3]],
                         ["self", "time_deadline", "problem_path"])
        self.assertTrue(all(x.default is inspect.Parameter.empty for x in params[:3]))
        self.assertTrue(all(x.default is not inspect.Parameter.empty
                            for x in params[3:]
                            if x.kind is not inspect.Parameter.VAR_KEYWORD))

    def test_no_solution_before_run_and_copy_protection(self):
        model = Metaheuristic(2, str(INSTANCE_DIR / "01.json"))
        self.assertIsNone(model.get_best_solution())
        model.best_solution = [["OFF", "E"]]
        solution = model.get_best_solution()
        solution[0][0] = "E"
        self.assertEqual(model.get_best_solution(), [["OFF", "E"]])

    def test_bad_json_rejected_instead_of_fake_solution(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "bad.json"
            p.write_text("{bad", encoding="utf-8")
            model = Metaheuristic(2, str(p))
            with self.assertRaises(json.JSONDecodeError):
                model.run()
            self.assertIsNone(model.get_best_solution())

    def _check_instance(self, number: int, budget: float):
        path = INSTANCE_DIR / f"{number:02d}.json"
        self.assertTrue(path.is_file(), f"Missing {path}")
        with path.open(encoding="utf-8") as file:
            instance = json.load(file)

        start = time.perf_counter()
        model = Metaheuristic(budget, str(path), seed=2026)
        model.run()
        schedule = model.get_best_solution()
        elapsed = time.perf_counter() - start

        # A small scheduling allowance avoids false failures on loaded Windows hosts.
        self.assertLessEqual(elapsed, budget + 0.35,
                             f"{path.name}: exceeded budget ({elapsed:.3f}s)")
        self.assertIsNotNone(schedule, f"{path.name}: no schedule; {model.termination_reason}")
        self.assertIsInstance(schedule, list)
        self.assertEqual(len(schedule), len(instance["nurses"]))
        self.assertTrue(all(isinstance(row, list) and
                            len(row) == instance["number_of_days"] for row in schedule))
        self.assertTrue(all(isinstance(v, str) for row in schedule for v in row))

        result = evaluate_schedule(schedule, instance)
        self.assertTrue(result.feasible,
                        f"{path.name}: hard violations: {result.violations}")
        self.assertEqual(len(result.penalties), 9)
        self.assertAlmostEqual(result.total_penalty, sum(result.penalties.values()))

        internal_total, internal_breakdown = model._evaluate_schedule(schedule)
        self.assertAlmostEqual(internal_total, result.total_penalty,
                               msg=f"{path.name}: internal/external objective mismatch")
        self.assertEqual(dict(internal_breakdown), dict(result.penalties),
                         f"{path.name}: penalty breakdown differs")

        print(f"\\n{path.name}: feasible=True penalty={result.total_penalty} "
              f"elapsed={elapsed:.3f}s reason={model.termination_reason}", flush=True)

    def test_current_version_smoke_instance_01(self):
        self._check_instance(1, budget=3)

    @unittest.skipUnless(os.environ.get("NRP_QA_FULL") == "1",
                         "Set NRP_QA_FULL=1 to validate all seven instances")
    def test_all_seven_public_instances(self):
        for n in range(1, 8):
            with self.subTest(instance=f"{n:02d}"):
                self._check_instance(n, budget=10)


if __name__ == "__main__":
    unittest.main()

``````

