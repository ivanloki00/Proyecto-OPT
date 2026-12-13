# Parámetros de `Metaheuristic` (VNS + búsqueda tabú)

Todos los parámetros son opcionales salvo `time_deadline` y `problem_path`. Los valores por defecto son los que usará el torneo.

## Aviso sobre la evidencia experimental

- Todos los experimentos se hicieron con **dos instancias sintéticas generadas por mí** (`inst1`: 20 enfermeras, 28 días; `inst2`: 40 enfermeras, 28 días), **3 semillas** por configuración y **6 s** por ejecución, salvo que se indique otra cosa. Las cifras son la penalización de la mejor solución (menor es mejor).
- El ruido entre semillas es grande: con la configuración por defecto en `inst2` salieron 48, 53 y 56 con 6 s. **Diferencias de unos 3-5 puntos en `inst2` no son concluyentes.**
- Algunos experimentos antiguos (`ls_patience`, `shake_moves`, `tenure_*`) se hicieron con `cand_size=25` y una versión anterior del código con el mismo algoritmo. Se indica en cada caso.
- No se han probado las instancias reales ni el límite de 120 s del enunciado. Estos valores son un punto de partida, no un ajuste final. Para el informe conviene repetir los barridos con las instancias reales.
- Referencia de velocidad: con `cand_size=200` caben unos 4 ciclos VNS por segundo (55-67 ciclos en 15 s).

## Resumen

| Parámetro | Defecto | Rango razonable | Evidencia |
|---|---|---|---|
| `seed` | `None` | cualquier entero o `None` | No aplica |
| `cand_size` | 200 | 100-400 | Fuerte |
| `ls_patience` | 80 | 40-150 | Débil |
| `tenure_min` / `tenure_max` | 6 / 14 | 3-25 | Débil |
| `shake_moves` | 2 | 1-4 | Débil |
| `restart_after` | 40 | 5-150 | Débil |
| `kick_moves` | 12 | 4-40 | Débil |
| `block_max` | 6 | 3-12 | Moderada |
| `row_gap_max` | 7 | 3-14 | Débil |
| `neighborhood_weights` | (0.40, 0.30, 0.15, 0.15) | cualquier combinación de 4 pesos no negativos | Moderada |

## Detalle

### `seed`
- **Defecto:** `None` (semilla aleatoria del sistema).
- **Rango:** cualquier entero para reproducir una ejecución.
- **Efecto:** fija la secuencia de números aleatorios. La construcción inicial es determinista, así que la semilla solo afecta a la búsqueda.
- **Evidencia:** ninguna. Se deja en `None` para que las 10 ejecuciones del torneo sean independientes. En los experimentos se usaron las semillas 1, 2 y 3.

### `cand_size`
- **Defecto:** 200. **Rango:** 100-400.
- **Qué es:** número de movimientos aleatorios que se evalúan en cada iteración tabú. Se elige el mejor admisible.
- **Subirlo:** la iteración se acerca a una búsqueda de mejor vecino. Cada paso es de más calidad, pero hay menos iteraciones por segundo.
- **Bajarlo:** más iteraciones, pero cada paso es casi aleatorio y se pierde calidad.
- **Evidencia (fuerte, es el parámetro que más influye):**

| `cand_size` | 25 | 50 | 100 | 200 | 400 | 800 |
|---|---|---|---|---|---|---|
| `inst2` (media de 3) | 89.3 | 65.0 / 66.0 | 52.3 | **50.0** | 53.0 | 57.7 |
| `inst1` (media de 3) | n/d | 84.3 | 84.0 | **83.3** | 84.7 | 83.7 |

  En `inst1` las diferencias entre 100 y 800 están dentro del ruido. La mejora clara es pasar de 25 a 100 o más en `inst2`.

### `ls_patience`
- **Defecto:** 80. **Rango:** 40-150.
- **Qué es:** iteraciones tabú sin mejorar el óptimo local antes de cortar la búsqueda local y volver al ciclo VNS.
- **Subirlo:** búsquedas locales más largas y profundas, menos agitaciones por segundo.
- **Bajarlo:** más ciclos VNS y más diversificación, pero la búsqueda local puede cortarse antes de converger.
- **Evidencia (débil):**
  - Con `cand_size=25` en `inst2`: 150 dio 91.0 frente a 89.3 con 80, es decir, igual dentro del ruido.
  - Con `cand_size=200`: 20 dio 56.3 en `inst2` y 85.0 en `inst1`, peor que el defecto (50.0 y 83.3).
  - Con `cand_size=100`: 40 dio 59.0 en `inst2` (peor que 52.3 con 80) y 83.3 en `inst1` (igual).
  - Conclusión provisional: valores bajos como 20-40 tienden a empeorar en `inst2`. No se probó por encima de 150 con `cand_size=200`.

### `tenure_min` y `tenure_max`
- **Defecto:** 6 y 14 (la tenencia de cada movimiento se elige al azar en `[tenure_min, tenure_max]`).
- **Rango:** 3-25, con `tenure_min <= tenure_max`.
- **Qué es:** iteraciones durante las que se prohíbe devolver a una celda el valor que acaba de abandonar.
- **Subirlos:** más diversificación y menos ciclos, pero se descartan más candidatos como tabú.
- **Bajarlos:** más intensificación, con riesgo de ciclar.
- **Evidencia (débil):**
  - Con `cand_size=25` en `inst2`, 10-25 dio 91.3 frente a 89.3 con 6-14.
  - Con `cand_size=200`, 3-8 dio 52.7 en `inst2` (50.0 con el defecto) y 84.3 en `inst1` (83.3).
  - Todo está dentro del ruido o algo peor que el defecto, y no se puede afirmar un efecto claro.

### `shake_moves`
- **Defecto:** 2. **Rango:** 1-4.
- **Qué es:** número de movimientos aleatorios de la agitación de cada ciclo VNS, que se aplican en el vecindario k.
- **Subirlo:** perturbación más fuerte, con más probabilidad de salir de un óptimo local pero también de que la búsqueda tabú no consiga reparar el daño.
- **Bajarlo:** perturbación débil. La búsqueda tabú puede acabar volviendo al mismo óptimo.
- **Evidencia (débil):** con `cand_size=25` en `inst2`, 4 dio 94.3 frente a 89.3 con 2. Parece algo peor pero está cerca del ruido. No se probó el valor 1.

### `restart_after`
- **Defecto:** 40. **Rango:** 5-150.
- **Qué es:** número de ciclos VNS consecutivos sin mejorar la mejor solución global antes de hacer una agitación fuerte desde ella y aceptar el resultado aunque sea peor.
- **Subirlo:** el algoritmo se queda más tiempo intensificando cerca de la mejor solución.
- **Bajarlo:** más diversificación, pero se abandona antes cada región prometedora.
- **Evidencia (débil), `inst2`, 15 s, 3 semillas:**

| Configuración | Media | Valores |
|---|---|---|
| defecto (`restart_after=40`) | **47.0** | 49, 43, 49 |
| `restart_after=3`, `kick_moves=12` | 52.0 | 56, 49, 51 |
| `restart_after=3`, `kick_moves=40` | 54.3 | 55, 51, 57 |
| `restart_after=3`, `kick_moves=4` | 48.7 | 51, 45, 50 |

  Con unos 4 ciclos por segundo, en 15 s casi no llega a activarse el valor 40. Por eso el defecto equivale casi a no reiniciar. Reiniciar muy a menudo (3) empeoró con `kick_moves` altos. Con 120 s sí se activará, y ese caso no se probó.

### `kick_moves`
- **Defecto:** 12. **Rango:** 4-40.
- **Qué es:** número de movimientos aleatorios de la agitación fuerte del reinicio, que usa los vecindarios según `neighborhood_weights`.
- **Subirlo:** el reinicio se parece más a empezar de cero.
- **Bajarlo:** un reinicio suave que se queda en la misma zona.
- **Evidencia (débil):** véase la tabla de `restart_after`. Con reinicios muy frecuentes, 4 movimientos (48.7) fue mejor que 12 (52.0) y que 40 (54.3). No se probó con reinicios poco frecuentes.

### `block_max`
- **Defecto:** 6. **Rango:** 3-12.
- **Qué es:** longitud máxima, en días, de la ventana que intercambian dos enfermeras en `block_swap`. La longitud se elige al azar entre 2 y `block_max`.
- **Subirlo:** movimientos más grandes que reorganizan rachas y fines de semana, pero que cambian más la cobertura y son más difíciles de aceptar.
- **Bajarlo:** movimientos más finos y casi siempre factibles.
- **Evidencia (moderada), `inst2`, 6 s:** 3 dio 59.7, peor que 6 (52.3). 12 dio 52.7, igual que 6. Los bloques muy cortos parecen perjudicar. No se probó en `inst1`.

### `row_gap_max`
- **Defecto:** 7. **Rango:** 3-14.
- **Qué es:** distancia máxima entre los dos días que una enfermera intercambia en `row_swap`.
- **Subirlo:** permite mover un turno de una semana a otra.
- **Bajarlo:** solo reordena días cercanos y limita la capacidad de arreglar las rachas.
- **Evidencia (débil), `inst2`, 6 s:** 3 dio 55.7 y 14 dio 52.7, frente a 52.3 con 7. Sin diferencia clara.

### `neighborhood_weights`
- **Defecto:** `(0.40, 0.30, 0.15, 0.15)` para `(cell, swap_day, row_swap, block_swap)`. Los pesos se normalizan, así que no hace falta que sumen 1.
- **Rango:** cualquier combinación de cuatro números no negativos con suma positiva.
- **Qué es:** probabilidad de que cada candidato de la búsqueda tabú proceda de cada vecindario. Con una sola enfermera se ignoran `swap_day` y `block_swap`.
- **Efecto:** más peso en `cell` da movimientos baratos pero que alteran la cobertura (muchos se descartan por dejar turnos sin cubrir). Más peso en `swap_day` mantiene la cobertura intacta. Más peso en `row_swap` y `block_swap` da movimientos más estructurales.
- **Evidencia (moderada), `inst2`, 6 s:**

| Pesos | Media | Valores |
|---|---|---|
| (0.40, 0.30, 0.15, 0.15) defecto | **52.3** | 53, 48, 56 |
| (0.25, 0.25, 0.25, 0.25) | 52.7 | 53, 55, 50 |
| (0.70, 0.10, 0.10, 0.10) | 57.0 | 55, 55, 61 |
| (0.20, 0.50, 0.15, 0.15) | 57.7 | 57, 54, 62 |

  Los pesos uniformes son equivalentes al defecto. Concentrar el peso en `cell` o en `swap_day` empeora un poco, pero los datos son pocos.
