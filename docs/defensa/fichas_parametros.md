# Fichas de parámetros (issue #30)

Una ficha por parámetro configurable: dónde está, valor por defecto, qué hace, qué pasa al subirlo o bajarlo y **qué evidencia tenemos**.

**Regla para la defensa:** si un valor no se ha probado, se dice que no se ha probado. Nunca hay que responder "es el que mejor funcionó" sin poder señalar la tabla.

**Niveles de evidencia:**

| Nivel | Significado |
|---|---|
| **Fuerte** | Efecto claro, mayor que el ruido entre semillas. |
| **Moderada** | Tendencia consistente con pocos datos. |
| **Débil** | Dentro del ruido. |
| **Ninguna** | Valor por diseño o por requisito. |

> **Evidencia a 120 s (actualizado el 14 dic):** el benchmark de las 7 instancias reales está en `experimentos/resultados_benchmark.jsonl` (343 ejecuciones) y la sensibilidad en `experimentos/resultados_sensibilidad.jsonl`. Las tablas salen de `docs/informe/latex/make_assets.py` (Tablas III–VI del informe). El ajuste amplio de la VNS (`experimentos/resultados_tuning_vns.jsonl`) sigue en marcha; cuando termine, se añade aquí.

---

## 1. Constantes del problema (no son parámetros)

| Constante | Valor | Origen |
|---|---|---|
| Tiempo por ejecución | 120 s, lectura incluida | Enunciado. `src/milp.py` usa todo el `time_deadline` que le pasa el tester (`budget = self.time_deadline`); ya no hay tope propio |
| Hilos | 1 | Enunciado (sin paralelismo). `SetNumThreads(1)` |
| Pesos de las 9 penalizaciones | 1 | Enunciado. `_set_objective` |
| Fin de semana | días 5–6 de cada semana | `weekend_pairs`: el horizonte empieza en lunes |

---

## 2. MILP (`src/milp.py`)

| Parámetro | Defecto | Rango probado | Efecto | Evidencia |
|---|---|---|---|---|
| `solver_type` | `"CBC"` | SCIP, CBC, HiGHS (`src/protocol.py`, 3 repeticiones a 120 s en las 7 instancias) | Cambia la potencia de ramificación y los cortes. HiGHS necesita un camino especial para respetar el tiempo. | **Moderada.** Los tres demuestran el óptimo en 01–05. En 06/07: CBC 190/315, SCIP 530/486 (y 1 TIMEOUT de 3 en 06), HiGHS 670/642. Friedman $p=0.223$ (solo 7 bloques, no significativo). Tabla III del informe. |
| Reserva de tiempo | SCIP/CBC: min(1 s, 5 %). HiGHS: min(3 s, 15 %) | — | Deja margen para extraer y validar la solución antes de los 120 s. Si es demasiado pequeña, se pierde la solución por pasarse de plazo. | **Débil/diagnóstica.** El margen se amplió tras un TIMEOUT que reportó Isaac y reprodujo Sergio (QA #19, commits `ac4b482` y `809a23b`). |

**Por qué CBC por defecto:** no es peor que los otros en ninguna instancia, es con diferencia el mejor en las dos difíciles y nunca se pasó del límite. La diferencia no es estadísticamente significativa con 7 instancias, y hay que decirlo así en la defensa. Además, CBC y SCIP no escriben en disco (HiGHS usa un fichero temporal, por eso no es el defecto).

---

## 3. VNS + búsqueda tabú (`metaheuristicas/vns_tabu/metaheuristic.py`)

La evidencia detallada está en `metaheuristicas/vns_tabu/PARAMETROS.md`.

> **Limitación de esa evidencia:**
> - Se obtuvo con **2 instancias sintéticas** (no las 7 oficiales), 3 semillas y 6–15 s, no 120 s.
> - El ruido entre semillas es de unos ±4 puntos.

| Parámetro | Defecto | Rango probado | Qué es | ↑ Subirlo | ↓ Bajarlo | Evidencia |
|---|---|---|---|---|---|---|
| `cand_size` | 200 | 25–800 (sintéticas); 100/200/400 a 120 s en 01 y 06 | candidatos evaluados por iteración tabú | más cerca de la "mejor mejora", pero menos iteraciones por segundo | más iteraciones pero casi aleatorias | **Fuerte**: 25 → 89,3 y 200 → 50,0 en `inst2`. A 120 s, 200 es el mejor en 01 (162,7) y 06 (31,3 frente a 39,0 y 39,7); Friedman $p=0.016$ (Tabla IV). |
| `ls_patience` | 80 | 20–150 | iteraciones tabú sin mejora antes de volver al ciclo VNS | búsqueda local más profunda | más agitaciones | **Débil**: 20–40 empeora en `inst2`. |
| `tenure_min/max` | 6 / 14 | 3–25 | iteraciones que una celda tiene prohibido volver a su valor anterior (sorteado en el rango) | más diversificación | riesgo de ciclar | **Débil**: todo dentro del ruido. |
| `shake_moves` | 2 | 2, 4 | movimientos de la agitación en el vecindario *k* | escapa más, pero puede romper demasiado | vuelve al mismo óptimo | **Débil**: no se probó 1. |
| `restart_after` | 40 | 3–40 | ciclos sin mejora global antes de la agitación fuerte | más intensificación | más diversificación | **Débil**. En 15 s casi no se activa (unos 4 ciclos/s), y a 120 s **no se ha probado**. |
| `kick_moves` | 12 | 4–40 | movimientos de la agitación fuerte | se parece más a reiniciar | reinicio suave | **Débil**. |
| `block_max` | 6 | 3–12 | longitud máxima de `block_swap` | reorganiza rachas y fines de semana | movimientos finos | **Moderada**: 3 empeora (59,7 frente a 52,3). |
| `row_gap_max` | 7 | 3–14 | distancia máxima entre los dos días de `row_swap` | mueve turnos entre semanas | solo reordena días cercanos | **Débil**. |
| `neighborhood_weights` | (0,40; 0,30; 0,15; 0,15) | 4 mezclas | probabilidad de (`cell`, `swap_day`, `row_swap`, `block_swap`) | — | — | **Moderada**: uniforme ≈ defecto; concentrar en `cell` o en `swap_day` empeora. |
| `seed` | `None` | — | semilla del RNG; la construcción es determinista | — | — | **Ninguna** (por diseño). El torneo hace 10 ejecuciones independientes y en los experimentos se fija la semilla. |

**Por qué cada vecindario (pregunta segura en la defensa):**

| Vecindario | Qué hace | Para qué sirve |
|---|---|---|
| `cell` | cambia el turno de una celda | el único que cambia **cuántas** personas trabajan, así que mueve S1/S2. Es el que más se descarta porque deja turnos sin cubrir. |
| `swap_day` | dos enfermeras se intercambian el turno de un día | **mantiene la cobertura intacta** (H2 y S1 no cambian) y redistribuye S2–S9 entre personas |
| `row_swap` | una enfermera intercambia dos de sus días | reordena su semana sin tocar su número de asignaciones (S2): ataca rachas, patrones y fines de semana |
| `block_swap` | dos enfermeras se intercambian un bloque de varios días | movimiento estructural que reubica rachas y fines de semana completos de una vez |

---

## 4. Búsqueda local (`metaheuristicas/local_search/metaheuristic.py`)

La evidencia está en `metaheuristicas/local_search/exploration_results.csv`. La tabla da la media de 3 semillas a **5 s** en las instancias 01, 04 y 06 (menor es mejor):

| Config. | 01 | 04 | 06 |
|---|---|---|---|
| **defecto** (swap 0,5, tol 0) | 283,3 | 353,7 | 645,3 |
| swap 0,0 | **276,7** | 358,0 | 765,7 |
| swap 0,25 | 279,3 | **343,0** | 687,0 |
| swap 0,75 | 290,3 | 362,3 | 577,0 |
| swap 1,0 | 292,0 | 383,3 | **504,3** |
| tolerance 1 | 338,0 | 411,0 | 691,7 |
| tolerance 2 | 365,7 | 446,3 | 765,0 |
| repair off | 284,0 | 362,0 | 638,0 |
| fill_to_demand off | 387,3 | 445,7 | 700,3 |

| Parámetro | Defecto | Qué es | Evidencia (de la tabla) |
|---|---|---|---|
| `swap_probability` | 0,5 | probabilidad de swap frente a reassign | **Depende de la instancia.** A 5 s, en 06 más swap es mucho mejor (504 frente a 645) y en 01 un poco peor. A 120 s (0,25/0,5/0,75 en 01 y 06), 0,5 da la mejor media pero sin significación (Friedman $p=0.070$, Tabla IV). Es un compromiso, no un óptimo demostrado. |
| `tolerance` | 0 | acepta empeoramientos de hasta `tolerance` (meseta) | **Moderada**: 1 y 2 empeoran en las 3 instancias. Aceptar peores sin control (no es recocido) solo hace deriva. |
| `fill_to_demand` | True | la construcción rellena hasta la demanda preferida | **Fuerte**: apagarlo empeora entre 50 y 100 puntos en todas las instancias. |
| `repair` | True | si un reassign deja un turno sin cubrir, se trae una reserva | **Débil**: casi igual. Pero sin reparar se rechazan más movimientos, así que se mantiene por factibilidad. |
| `use_augmenting` | True | caminos aumentantes en la construcción | **Ninguna empírica**. Se justifica por teoría: sin ellos la construcción voraz puede fallar aunque exista una cobertura factible (Hall). |
| `randomize_initial` | False | aleatoriza el orden de construcción | **Ninguna**. |
| `max_iterations`, `stagnation_limit` | None | cortes alternativos al tiempo | **Ninguna**. En el torneo manda el tiempo. |
| `safety_margin` | min(0,5 s, 5 %) | margen antes del plazo | **Ninguna empírica**. `PARAMETERS.md` dice otra cosa (desfasado). |
| `seed` | 0 | semilla | Por diseño. |

**Limitaciones:**
- Solo son 5 s y 3 instancias, y la iteración es lenta (re-evalúa el horario completo).
- A 120 s el ranking de configuraciones puede cambiar.

---

## 5. Baselines (`metaheuristicas/baselines_rs_ga/`): parámetros fijados por el enunciado

| Método | Parámetro | Valor | Origen |
|---|---|---|---|
| GA | población | 30 | `metaheuristicas/baselines_rs_ga/README.md` |
| GA | selección | torneo binario, 10 padres | enunciado |
| GA | cruce | un punto por fila de enfermera, p = 0,7 | enunciado |
| GA | mutación | p = 0,2 por hijo, 0,05 por gen | enunciado |
| GA | supervivencia | los mejores de padres + hijos | enunciado |
| RS | — | genera horarios aleatorios factibles hasta agotar el tiempo | enunciado |

No se ajustan: son la referencia que hay que batir.

---

## 6. Protocolo experimental (`src/protocol.py`)

| Elemento | Valor | Justificación |
|---|---|---|
| Semilla | 2026 + 1000·instancia + repetición | **Emparejada:** la ejecución *i* usa la misma semilla en todos los métodos y configuraciones. Lo pide el enunciado: misma población inicial al comparar. |
| Repeticiones | 10 en los estocásticos y 3 en el MILP por solver | Igual que el torneo (10). El MILP es casi determinista. |
| Métrica | mejor objetivo; en empate, el tiempo; infactible = ∞ | Enunciado. |
| Comparación | ranking por instancia y rango medio (Derrac et al., 2011) | Enunciado. Faltan los tests de Friedman y Wilcoxon (#25). |
