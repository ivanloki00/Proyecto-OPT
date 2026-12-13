# Metaheurística: VNS con búsqueda tabú para la planificación de enfermeras

Documento de diseño de `metaheuristic.py`. Los parámetros y su evidencia experimental están en `PARAMETROS.md`.

## 1. Resumen

El algoritmo es una **búsqueda por entornos variables (VNS)** cuya búsqueda local es una **búsqueda tabú**:

1. Construye una solución inicial que cumple la restricción dura de cobertura.
2. Repite un ciclo: perturba la solución con un vecindario k (agitación), la mejora con una búsqueda tabú y decide si la acepta.
3. Si pasa mucho tiempo sin mejorar, hace una perturbación fuerte desde la mejor solución encontrada.
4. Mantiene siempre la mejor solución global y la devuelve al terminar el tiempo.

Está pensado para aprovechar tres ideas que recoge la literatura de *nurse rostering*: vecindarios sencillos que intercambian turnos entre enfermeras, mecanismos de diversificación y evaluación incremental. En concreto se inspira en la búsqueda tabú con vecindarios adaptativos de Lü y Hao (EJOR, 2012), en el recocido simulado con vecindarios de varios días de Ceschia, Guido y Schaerf (Annals of OR, 2020) y en las cadenas de movimientos de Burke et al. (INFORMS JoC, 2013). Es una implementación propia y no una reproducción de ninguno de ellos.

## 2. El problema que resuelve

- **Datos:** un horizonte de `D` días, `S` turnos (cada uno exige una habilidad y tiene una demanda preferida por día) y `N` enfermeras, cada una con sus habilidades, límites y preferencias.
- **Restricción dura:** cada día, cada turno debe estar cubierto por al menos una enfermera cualificada. Además, cada enfermera hace como mucho un turno al día y solo turnos para los que está cualificada.
- **Objetivo (a minimizar):** suma de las penalizaciones blandas:
  - **Demanda:** desviación absoluta entre enfermeras asignadas y demanda preferida, por día y turno.
  - **Asignaciones:** desviación respecto a los mínimos y máximos de turnos trabajados por enfermera.
  - **Rachas de trabajo y de descanso:** desviación respecto a los límites de días consecutivos.
  - **Fines de semana completos** (si la enfermera lo exige) y **mismo turno el fin de semana**.
  - **Patrones no deseados**, **días libres solicitados** y **turnos libres solicitados** que no se respetan.

## 3. Representación

Una única codificación interna: una matriz `N × D` de enteros, donde `0` es OFF y `i+1` es el i-ésimo turno de la instancia. `get_best_solution()` es el único punto que traduce a cadenas (`"OFF"`, identificadores de turno).

Con esta matriz, "un turno por enfermera y día" se cumple por construcción. Los movimientos nunca asignan un turno que la enfermera no puede cubrir. Solo la cobertura mínima necesita comprobación explícita.

## 4. Solución inicial

`_construct()` recorre los días uno a uno:

1. **Cobertura mínima.** Ordena los turnos del día de menos a más enfermeras cualificadas y asigna a cada uno una enfermera distinta. Si todos los candidatos de un turno ya están ocupados, usa **caminos aumentantes** (reubica a una enfermera ya asignada para liberar a otra), como en un emparejamiento bipartito.
2. **Preferencia entre candidatas.** Elige la de menor tupla (flexibilidad, ¿pidió ese día o turno libre?, carga relativa, índice). Así reserva a las enfermeras más polivalentes y reparte la carga.
3. **Relleno hacia la demanda.** Añade enfermeras libres hasta alcanzar la demanda preferida, respetando el máximo de asignaciones y las solicitudes de día o turno libre.

Si algún turno no puede cubrirse, la instancia es infactible y el algoritmo termina con `termination_reason = "init_failed: ..."`. La construcción es determinista, así que la semilla solo afecta a la búsqueda.

## 5. Evaluación incremental

Es la pieza que hace viable la búsqueda en Python. El estado guarda la matriz, el coste de cada fila (`_rc`), los contadores de cobertura `_cnt[s][d]` y el coste total.

Un movimiento es una tupla de cambios `((enfermera, día, nuevo_código), ...)`. `_evaluate` calcula su coste sin aplicarlo:

- Actualiza los contadores solo en las celdas afectadas. Si alguno baja de 1 en un turno, devuelve `None` (movimiento no factible).
- Recalcula únicamente el coste de las filas afectadas (una o dos enfermeras), con `_row_cost`, que recorre la fila una vez para las rachas y las asignaciones y después comprueba fines de semana, patrones y solicitudes.
- Devuelve el cambio de coste (delta) y lo necesario para aplicarlo después con `_apply` sin recalcular.

## 6. Vecindarios

Todos devuelven un movimiento aleatorio o `None` si el muestreo no produce uno válido. Están ordenados de menor a mayor perturbación, que es el orden que usa el VNS.

| k | Nombre | Qué hace | Para qué sirve |
|---|---|---|---|
| 0 | `cell` | Cambia el turno de una enfermera en un día (puede ser OFF) | Ajustes finos de demanda y asignaciones |
| 1 | `swap_day` | Dos enfermeras intercambian sus turnos de un día | No altera la cobertura, repara patrones y rachas |
| 2 | `row_swap` | Una enfermera intercambia sus turnos de dos días cercanos (hasta `row_gap_max`) | Reordena rachas y fines de semana de una enfermera |
| 3 | `block_swap` | Dos enfermeras intercambian sus turnos en una ventana de 2 a `block_max` días | Reorganizaciones mayores de patrones |

Con una sola enfermera se omiten `swap_day` y `block_swap`.

## 7. Búsqueda tabú (búsqueda local)

En cada iteración:

1. Muestrea `cand_size` movimientos de la mezcla de vecindarios (según `neighborhood_weights`) y los evalúa.
2. Descarta los no factibles y los **tabú**: un movimiento es tabú si pone en una celda `(n, d)` un valor que esa celda perdió hace menos de `tenure` iteraciones.
3. **Aspiración:** un movimiento tabú se acepta igualmente si deja la solución mejor que la mejor global.
4. Aplica el mejor candidato admisible aunque empeore el coste (esto es lo que permite salir de óptimos locales). Marca como tabú los valores que acaba de abandonar, con una tenencia aleatoria entre `tenure_min` y `tenure_max`.
5. Si la solución mejora la mejor local, la guarda. Si mejora la global, actualiza `best_solution`.

Termina cuando pasan `ls_patience` iteraciones sin mejorar la mejor local, cuando se acaba el tiempo o cuando el coste llega a 0. Devuelve su mejor solución local.

La memoria tabú se reinicia en cada llamada, porque cada búsqueda parte de una solución perturbada distinta.

## 8. Bucle VNS

```
solución actual = construcción inicial; mejor global = actual
k = 0; ciclos_sin_mejora = 0
mientras haya tiempo y coste > 0:
    base = actual
    si ciclos_sin_mejora >= restart_after:
        actual = mejor global
        agitación fuerte: kick_moves movimientos de vecindarios al azar
        actual = mejor local de la búsqueda tabú     # se acepta aunque sea peor
        k = 0; ciclos_sin_mejora = 0
    si no:
        agitación: shake_moves movimientos del vecindario k
        local = mejor local de la búsqueda tabú
        si coste(local) < coste(base):  actual = local; k = 0
        si es igual:                    actual = local; k = k + 1   # deriva por mesetas
        si es peor:                     actual = base;  k = k + 1
        ciclos_sin_mejora = 0 si mejoró la mejor global, si no + 1
```

Al avanzar `k` (que vuelve a 0 tras el último vecindario) cambia el tipo de perturbación, que es la idea central del VNS: si un tipo de movimiento no consigue sacar a la solución del óptimo local, se prueba con otra estructura de vecindad.

## 9. Control del tiempo y salida

- El límite efectivo es `time_deadline` menos un margen de seguridad (el menor entre 0,1 s y el 5 % del límite).
- `best_solution` se actualiza en cuanto aparece una mejora, de modo que `get_best_solution()` siempre puede devolver algo válido si el tiempo externo corta la ejecución.
- `termination_reason` vale `optimum_reached` (coste 0), `deadline` (se agotó el tiempo) o `init_failed: ...`.

## 10. Garantías y verificación

- **Factibilidad:** la solución inicial cubre todos los turnos y todos los movimientos se descartan si dejan un turno sin cubrir, así que cada solución devuelta cumple la restricción dura.
- **Consistencia del coste:** el coste incremental coincidió con un evaluador de referencia independiente, basado en cadenas, tras miles de movimientos aleatorios sobre dos instancias sintéticas. Ese evaluador ya no forma parte del archivo entregado.
- **Evidencia de rendimiento:** solo hay pruebas en instancias sintéticas generadas por mí. Con 20 s, la penalización fue de 84-85 y 84-88 (dos instancias, tres semillas), frente a 87 y 89 de un descenso simple anterior. No se ha medido con las instancias reales ni con 120 s.

## 11. Limitaciones

- Los hiperparámetros se ajustaron de forma rápida (véase `PARAMETROS.md`). `cand_size` es el único con efecto claro.
- Es un algoritmo de un solo hilo en Python puro, con unos 4 ciclos VNS por segundo en las instancias de prueba. En instancias mucho mayores la velocidad por iteración será el cuello de botella.
- La búsqueda no explota la estructura exacta de las instancias reales (por ejemplo, la distribución de habilidades). Si algún turno tiene muy pocas enfermeras cualificadas, los movimientos que lo tocan se descartan con frecuencia por dejarlo sin cobertura.
