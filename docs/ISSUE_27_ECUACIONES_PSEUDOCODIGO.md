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
