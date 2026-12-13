# Mapa código → ecuación → prueba (issue #30)

Guía para que **cualquier miembro** pueda seguir una regla del enunciado hasta su ecuación, el código que la implementa y el test que la comprueba. Para abrir el código, busca en el IDE el nombre del método.

- **Versión revisada:** `main` en el commit `486da52` (12 dic 2026), MILP compacto. Repasada el 14 dic 2026 tras cambiar el solver por defecto a CBC y quitar el tope de 120 s.
- **Estado de los tests en esa versión:** 30/30 en verde.

```
cd files
python -m unittest test_schedule_evaluator test_schedule_evaluator_hand_cases test_milp_hand_cases test_milp
```

---

## 0. Notación

| Símbolo | Significado | En el código |
|---|---|---|
| $N, D, S$ | enfermeras, días (28) y turnos (5 en las instancias) | `self.nurses`, `self.number_of_days`, `self.shifts` |
| $Q_n \subseteq S$ | turnos para los que $n$ está cualificada (`needed_skill ∈ skills`) | filtro en `_create_decision_variables` |
| $dem_{ds}$ | demanda preferida del turno $s$ el día $d$ | `shift["demand"][day]` |
| $x_{nds}\in\{0,1\}$ | **variable de decisión**: $n$ trabaja el turno $s$ el día $d$. **Solo existe si $s\in Q_n$** | `self.variables[n, d, s]` (`BoolVar`) |
| $w_{nd}=\sum_{s\in Q_n} x_{nds}$ | $n$ trabaja el día $d$ (es una expresión, no una variable nueva) | `_working_days` |
| $\bar w_{nd}=1-w_{nd}$ | $n$ libra el día $d$ | `[1 - day for day in working]` |
| $W_{sat}, W_{sun}$ | pares sábado-domingo (día 5 y 6 de cada semana; el horizonte empieza en lunes) | `weekend_pairs` (evaluador) |

**Tipos de variable.** La única variable binaria es $x$. Todas las demás (desviaciones e indicadores) son continuas (`NumVar`). Son seguras por dos motivos:
- Todos sus coeficientes son enteros y aparecen en el objetivo con coste positivo.
- El minimizador las empuja a su cota inferior, que es entera cuando $x$ es entera.

Así se ahorran miles de variables enteras de ramificación.

---

## 1. Restricciones duras

| Regla | Ecuación | Código MILP | Evaluador | Tests |
|---|---|---|---|---|
| **H0: cualificación**. Nadie hace un turno sin la habilidad. | No es una restricción: **la variable $x_{nds}$ no se crea** si $s\notin Q_n$. | `_create_decision_variables` | `validate_schedule` ("lacks skill") | H04, H05; `test_invalid_hand_schedules_fail_coverage_or_skill`; `test_daily_uniqueness_and_skill_are_hard_constraints` |
| **H1: unicidad**. Como mucho un turno al día. | $\sum_{s\in Q_n} x_{nds}\le 1\quad\forall n,d$ | `_add_uniqueness_constraints` (`H1_uniqueness_n_d`) | `validate_schedule` ("multiple shifts") | `test_one_cell_cannot_hold_two_shifts`; `test_daily_uniqueness_and_skill_are_hard_constraints` |
| **H2: cobertura**. Al menos una persona cualificada por turno y día. | $\sum_{n: s\in Q_n} x_{nds}\ge 1\quad\forall d,s$ | `_add_coverage_constraints` (`H2_coverage_d_s`) | `validate_schedule` ("no qualified nurse") | H02, **H03** (aunque la demanda sea 0 hay que cubrir); `test_invalid_hand_schedules_fail_coverage_or_skill` |

**Por qué H0 se modela así:** no crear las variables imposibles reduce el modelo y elimina la restricción de raíz. En las instancias, las 43 *Nurse* no tienen ninguna variable para los turnos de *HeadNurse*.

---

## 2. Penalizaciones blandas (objetivo = suma con peso 1)

Objetivo: `_set_objective` → $\min\ \sum_{k=1}^{9} S_k$. Cada familia suma una unidad por desviación u ocurrencia, igual que `evaluate_schedule`.

| # | Regla | Linealización | Código MILP | Evaluador | Tests |
|---|---|---|---|---|---|
| **S1** | Demanda: $\lvert\text{asignadas}-dem\rvert$ | $\delta_{ds}\ge \sum_n x_{nds}-dem_{ds}$, $\ \delta_{ds}\ge dem_{ds}-\sum_n x_{nds}$, $\ \delta\ge0$ | `_add_demand_deviation_variables` | `_demand_penalty` | S01 |
| **S2** | Asignaciones fuera de $[min_n, max_n]$ | **Una sola** variable: $\alpha_n\ge min_n-\sum_d w_{nd}$, $\ \alpha_n\ge \sum_d w_{nd}-max_n$ | `_add_assignment_deviation_variables` | `_range_deviation` | S02; `test_reported_cost_with_slack_in_assignment_penalty` |
| **S3** | Rachas de trabajo fuera de $[min, max]$ | Ver §3 (rachas cortas y ventanas largas) sobre $w$ | `_add_streak_penalty_variables` → `_add_streak_terms` | `_streak_deviation` | S03, S04, S05; `test_fixed_feasible_schedules_reproduce_total_and_streak_costs` |
| **S4** | Rachas de descanso fuera de $[min, max]$ | Lo mismo que S3 aplicado a $\bar w = 1-w$ | igual que S3 (`free_streaks`) | `_streak_deviation` sobre la lista invertida | S06, S07 |
| **S5** | Fin de semana completo (si `complete_weekends`) | $c\ge w_{sat}-w_{sun}$, $\ c\ge w_{sun}-w_{sat}$ (valor absoluto) | `_add_weekend_penalty_terms` | `_complete_weekend_penalty` | S08, S09, S10, S12; `test_weekend_flags_and_assignments_match_evaluator`; `test_consecutive_weekends_and_incomplete_horizon_edge`; `test_horizon_without_a_complete_weekend_has_no_weekend_cost` |
| **S6** | Mismo turno sáb./dom. (si `same_shift_weekend`) | $m\ge x_{n,sat,s}+w_{n,sun}-x_{n,sun,s}-1\quad\forall s\in Q_n$ (ver §4) | `_add_weekend_penalty_terms` | `_same_shift_weekend_penalty` | S11, S12; `test_weekend_flags_and_assignments_match_evaluator` |
| **S7** | Patrones no deseados (`"L-D"`, `"D-E-D"`…) | Un indicador AND por ventana (§3) con literales $x_{n,d+i,s_i}$, o $\bar w$ si el token es `OFF` | `_add_pattern_terms`, `_shift_match`, `_all_match_indicator` | `_pattern_penalty` | S13 (ventanas solapadas), S14 (bordes), S15 (patrón ≥ horizonte) |
| **S8** | Día libre pedido y trabajado | Sin variable nueva: suma $w_{nd}$ por cada petición | `_add_preference_terms` | suma en `evaluate_schedule` | S16, S17 (la petición duplicada cuenta dos veces); `test_negative_day_wraps_to_the_end_of_the_row`; `test_day_equal_to_horizon_raises_index_error` |
| **S9** | Turno libre pedido y asignado | Sin variable nueva: $x_{nds}$ directamente (solo si $0\le d<D$ y $s\in Q_n$) | `_add_preference_terms` | suma en `evaluate_schedule` | S18, S19 (fuera del horizonte se ignora) |
| **Total** | 9 componentes | `solver.Minimize(sum)` | `evaluate_schedule.total_penalty` | X01 (las 9 a la vez); `test_breakdown_has_exactly_the_nine_components` |

**Por qué basta con cotas inferiores (S1, S2, S5, S6):** como el objetivo minimiza, la variable baja hasta el máximo de sus cotas inferiores, que es exactamente el valor absoluto o la penalización. Las cotas superiores sobrarían.

**S2 con una sola variable (compactación de Camilo, commit `0760529`).** Antes había dos variables (déficit y exceso). Como $min_n\le max_n$, a lo sumo una de las dos cotas es positiva, así que una variable basta. La comprobación es que el evaluador valida $min\le max$ en `_range_deviation`.

---

## 3. La pieza común: el indicador AND (`_all_match_indicator`)

Dado un conjunto de $k$ literales binarios $\ell_1..\ell_k$ (cada uno un $x$, un $w$ o un $1-w$), se crea $z\in[0,1]$ con:

$$z \ge \sum_i \ell_i - k + 1 \qquad z \le \ell_i\ \ \forall i$$

- Si todos los literales valen 1, la primera desigualdad da $z\ge1$, luego $z=1$.
- Si alguno vale 0, la segunda da $z\le 0$, luego $z=0$.
- Las cotas superiores no son estrictamente necesarias al minimizar, pero hacen el indicador exacto. Así el valor de $z$ es interpretable y se puede auditar.

**Se usa para:** las rachas cortas y largas (S3, S4) y los patrones (S7).

### Rachas (S3/S4), `_add_streak_terms`: la restricción no obvia más importante

El evaluador mide cada racha completa y suma $\max(0,min-L)+\max(0,L-max)$. En el MILP se divide en dos familias.

**Racha demasiado corta ($L<min$).** Para cada longitud $l<min$ y cada inicio $t$ se crea un indicador AND que vale 1 si y solo si:
- los días $t..t+l-1$ están activos, y
- el día $t-1$ y el día $t+l$ **no** lo están (la racha es exactamente de longitud $l$).

En los bordes del horizonte se omite el literal exterior: la racha que empieza el día 0 o acaba el día $D-1$ cuenta completa (casos S03 y S06). El coste del indicador es $(min-l)$.

**Racha demasiado larga ($L>max$).** Se crea un indicador AND por **cada ventana de $max+1$ días consecutivos activos**, con coste 1. La idea clave es que una racha de longitud $L$ contiene exactamente $L-max$ ventanas de ese tamaño, que es justo su exceso. Así no hace falta "detectar" dónde acaba la racha.
- Ejemplo: con $max=5$ y $L=7$ hay ventanas de 6 días en los inicios 0 y 1, es decir 2 = 7−5.
- Caso límite ($max<0$): las ventanas son de 1 día y se añade $-max$ por cada inicio de racha (bloque `if maximum < 0`).

**Por qué este diseño y no otro:**
- La alternativa clásica usa variables de longitud de racha con big-M, que tiene una relajación muy débil.
- Los indicadores exactos son más numerosos pero se ajustan a la relajación.
- Su número crece con $min$ y con el horizonte. Por eso las instancias 06 y 07 duplican el modelo (ver §5).

---

## 4. S6 compacto (commit `51f6bf6`)

Se crea una variable $m\in[0,1]$ por enfermera y fin de semana, con una restricción por turno elegible:

$$m \ge x_{n,sat,s} + w_{n,sun} - x_{n,sun,s} - 1 \qquad \forall s\in Q_n$$

El lado derecho vale 1 solo si trabaja $s$ el sábado ($=1$), trabaja el domingo ($w=1$) y el domingo **no** hace $s$ ($x_{sun,s}=0$). Es decir, si trabaja los dos días con turnos distintos. En cualquier otro caso vale ≤ 0 y el minimizador deja $m=0$.

- **Si $|Q_n|<2$ no se crea nada:** con un solo turno posible, trabajar los dos días implica el mismo turno.
- **Versión anterior:** un AND por cada par de turnos (sáb $s$, dom $s'\ne s$), es decir $O(|Q_n|^2)$ indicadores. La compacta tiene $|Q_n|$ restricciones y una variable.

---

## 5. Tamaño del modelo (dato de la Fase 1)

Medido construyendo el modelo de `main` (`_build_model`) sin resolverlo:

| Inst. | N×D×S | Variables | Binarias ($x$) | Continuas | Restricciones | Construcción |
|---|---|---|---|---|---|---|
| 01 | 49×28×5 | 11 368 | 5 656 | 5 712 | 30 999 | 0,4 s |
| 02 | 49×28×5 | 11 459 | 5 656 | 5 803 | 29 620 | 0,3 s |
| 03 | 49×28×5 | 10 944 | 5 656 | 5 288 | 29 877 | 0,3 s |
| 04 | 49×28×5 | 11 374 | 5 656 | 5 718 | 30 747 | 0,4 s |
| 05 | 49×28×5 | 11 349 | 5 656 | 5 693 | 31 022 | 0,4 s |
| 06 | 50×28×5 | **21 593** | 5 712 | 15 881 | **65 049** | 0,7 s |
| 07 | 50×28×5 | **21 294** | 5 656 | 15 638 | **64 052** | 0,7 s |

- **Binarias:** de las $49\cdot28\cdot5 = 6\,860$ combinaciones posibles solo existen 5 656. Las 1 204 restantes son turnos sin cualificación que nunca se crean (H0).
- **Por qué 06 y 07 doblan el tamaño (comparación 01 frente a 06):**

| | 01 | 06 |
|---|---|---|
| `min_consecutive_days` típico | 1–2 | 2–3 |
| `min_consecutive_free_days` típico | 1 | 2–3 |
| Patrones por enfermera | 2 | 8 |
| Indicadores de racha (trabajo + descanso) | 1 469 + 1 065 | 3 510 + 3 515 |
| Indicadores de patrón | 2 597 | 8 266 |

  Esto cuadra con los resultados de `docs/historico/issues_camilo/resultados-tarea15.jsonl` (SCIP, 120 s, modelo anterior a la compactación):
  - 01, 03, 04 y 05 llegan al óptimo.
  - 02 no cierra el gap.
  - 06 y 07 dan objetivos de unas 4 veces más (777 y 796 frente a 160–230).

  **Confirmado con el benchmark nuevo** (modelo compacto, 120 s, `experimentos/resultados_benchmark.jsonl`): los tres solvers demuestran el óptimo en 01–05 (162, 185, 198, 232, 213) y ninguno cierra el gap en 06–07 (mejor: CBC con 190 y 315). La VNS llega a 35,1 y 66,9 de media en esas dos.

---

## 6. Tiempo y estados del solver (`run`, `_solve`)

| Aspecto | Qué hace | Código | Test |
|---|---|---|---|
| Presupuesto | todo el `time_deadline` desde el inicio de `run`, con la lectura incluida (ya no hay tope propio de 120 s) | `run` (`budget = self.time_deadline`) | `test_expired_runner_deadline_skips_instance_read` |
| Corte en la construcción | se comprueba el plazo entre cada familia de restricciones | `_build_model` | idem |
| Reserva | SCIP/CBC: $\min(1\,s, 5\%)$. HiGHS: $\min(3\,s, 15\%)$ para extraer la solución | `run` | — |
| HiGHS | OR-Tools no aplica `SetTimeLimit` a HiGHS, así que se resuelve vía proto y se leen las soluciones mejoradas de un fichero | `_solve`, `_recover_highs_schedules` | `test_highs_uses_remaining_time_and_returns_a_valid_schedule` |
| Validez | si `schedule_evaluator` está disponible, toda solución pasa por `evaluate_schedule` antes de guardarse; si no (zip del torneo sin él), se usa el objetivo del solver. Si está fuera de plazo se descarta | `_keep_if_better`, bloque `finally` | `test_unknown_status_keeps_best_valid_native_schedule` |
| Hilos | `SetNumThreads(1)` (lo exige el torneo) | `_build_model` | — |

---

## 7. Metaheurísticas: cómo se cumple cada regla

La función objetivo se reimplementa **dentro** de cada metaheurística, porque el torneo no permite importar el evaluador. Hay que saber dónde está cada término.

| Regla | LS (`metaheuristicas/local_search/metaheuristic.py`) | VNS + tabú (`metaheuristicas/vns_tabu/metaheuristic.py`) |
|---|---|---|
| H0 | `_options[n]` solo contiene turnos cualificados y `_apply_move` rechaza los demás | `_opts[n]`, `_q[n][s]` |
| H1 | por representación: una celda = un turno | por representación: matriz de enteros, 0 = OFF |
| H2 | construcción con matching (`_construct_initial_schedule`); `_apply_move` **repara** con una reserva libre cualificada y, si no hay, rechaza el movimiento | construcción con caminos aumentantes (`_construct`); `_evaluate` devuelve `None` si algún contador `_cnt[s][d]` baja de 1 |
| S1 | `_evaluate_schedule` (recalcula **todo** el horario) | contadores `_cnt` y delta incremental en `_evaluate` |
| S2–S9 | `_evaluate_schedule` y su `_streak_deviation` | `_row_cost(n, row)`: coste por fila, recalculado solo para las filas que cambian |
| Test frente al evaluador común | `test_metaheuristic.py` (ojo: tests desfasados, ver §8) | `metaheuristicas/vns_tabu/tester.py` |

---

## 8. Puntos débiles conocidos (mejor decirlos nosotros antes de que pregunten)

1. **S8 con índices negativos.** El evaluador y el MILP tratan un día negativo como índice de Python (cuenta desde el final de la fila; lo cubre `test_negative_day_wraps_to_the_end_of_the_row`). La VNS **filtra** `0 ≤ d < D`. Solo difiere con datos malformados, y las 7 instancias no los tienen.
2. **La LS evalúa el horario completo en cada iteración**, con un coste de $O(N\cdot D)$. La VNS es incremental. Es la principal razón de rendimiento entre las dos.
3. **Tests de `metaheuristicas/local_search/`** referencian módulos de una versión anterior (`initial_solution.py`, `LocalSearch`…). Hay que arreglarlos o quitarlos antes de congelar (#32).
4. **El modelo no informa del tamaño en tiempo de ejecución.** La tabla del §5 se generó aparte. Si se quiere en el JSONL, basta con guardar `solver.NumVariables()` y `solver.NumConstraints()` en `run`.
5. **Pesos.** Todas las penalizaciones pesan 1 porque así lo define el enunciado. No hay ponderación propia que justificar.

---

## 9. Comprobación de la guía (criterio de cierre de #30)

Un miembro que **no** implementó el MILP debe poder, solo con este documento:
- [ ] seguir **S3** desde la ecuación (§3) hasta `_add_streak_terms` y los casos **S03–S05** de `hand_cases.py`, y explicar con un ejemplo propio por qué una racha de 7 días con máximo 5 cuesta 2 (dos ventanas de 6 días);
- [ ] seguir **S6** hasta su restricción y explicar por qué no hace falta cota superior;
- [ ] explicar por qué la instancia 06 tiene el doble de restricciones que la 01.

Lector: ______ · Fecha: ______ · Pasos ambiguos encontrados: ______
