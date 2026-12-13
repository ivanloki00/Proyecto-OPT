# Análisis de sensibilidad y selección de parámetros 

## 1. Objetivo

El objetivo de este análisis es estudiar la influencia de determinados parámetros sobre el rendimiento de las dos metaheurísticas desarrolladas para el Nurse Rostering Problem y seleccionar las configuraciones que se utilizarán en el benchmark definitivo.

La métrica principal de comparación es el valor de la función objetivo, correspondiente a la penalización total de la solución. Al tratarse de un problema de minimización, los valores inferiores representan mejores soluciones.

## 2. Diseño experimental

Se ha realizado un análisis de sensibilidad modificando un parámetro de cada algoritmo y manteniendo constantes los restantes.

Las condiciones experimentales son:

- Instancias: `01.json` y `06.json`.
- Tres configuraciones por algoritmo.
- Tres repeticiones por configuración e instancia.
- Mismas semillas para las configuraciones comparadas.
- Presupuesto temporal de 120 segundos por ejecución.
- Total de ejecuciones: 36.

Se han obtenido soluciones factibles en las 36 ejecuciones, sin errores ni interrupciones por exceso del límite temporal.

## 3. Búsqueda local

Se estudia el parámetro `swap_probability`, que controla la probabilidad de utilizar movimientos de intercambio.

| swap_probability | Media 01 | Desv. típica 01 | Media 06 | Desv. típica 06 |
|---:|---:|---:|---:|---:|
| 0.25 | 173.33 | 3.06 | 76.67 | 6.66 |
| **0.50** | **171.33** | 2.52 | **68.67** | 4.16 |
| 0.75 | 173.67 | 0.58 | 77.67 | 2.08 |

![Análisis de sensibilidad de búsqueda local](figuras/sensibilidad_metaheuristic.png)

*Penalización media y desviación típica muestral para cada configuración. Los ejes verticales presentan escalas independientes.*

La configuración con `swap_probability = 0.50` obtiene la menor penalización media en ambas instancias.

En la instancia 06, esta configuración reduce la penalización media aproximadamente un 10.43 % respecto al valor 0.25 y un 11.59 % respecto al valor 0.75.

Aunque la configuración 0.75 presenta una menor variabilidad, su penalización media es superior en ambas instancias. Por tanto, se prioriza la calidad media de las soluciones como criterio de selección.

**Configuración seleccionada: `swap_probability = 0.50`.**

## 4. VNS + Tabu Search

Se estudia el parámetro `cand_size`, relacionado con el número de candidatos evaluados durante la búsqueda tabú.

| cand_size | Media 01 | Desv. típica 01 | Media 06 | Desv. típica 06 |
|---:|---:|---:|---:|---:|
| 100 | 163.33 | 1.15 | 39.00 | 3.61 |
| **200** | **162.67** | **0.58** | **31.33** | **3.06** |
| 400 | 164.67 | 0.58 | 39.67 | 4.04 |

![Análisis de sensibilidad de VNS y búsqueda tabú](figuras/sensibilidad_vns_tabu.png)

*Penalización media y desviación típica muestral para cada configuración. Los ejes verticales presentan escalas independientes.*

La configuración con 200 candidatos obtiene la menor penalización media en ambas instancias.

En la instancia 06, reduce la penalización media aproximadamente un 19.66 % respecto a la configuración de 100 candidatos y un 21.01 % respecto a la de 400 candidatos.

Además, presenta una desviación típica inferior o igual a la de las restantes configuraciones en ambas instancias.

Los resultados sugieren que aumentar el número de candidatos no implica necesariamente una mejora de la solución bajo un presupuesto temporal fijo. Una posible explicación es el compromiso entre el número de candidatos examinados por iteración y el número de iteraciones que pueden realizarse.

**Configuración seleccionada: `cand_size = 200`.**

## 5. Parámetros definitivos

| Algoritmo | Parámetro | Valor seleccionado |
|---|---|---:|
| Búsqueda local | swap_probability | 0.50 |
| VNS + Tabu Search | cand_size | 200 |

Los restantes parámetros mantienen sus valores originales.

Las configuraciones seleccionadas se incorporan a `files/protocol.py` para su utilización en el benchmark definitivo.

## 6. Limitaciones

El análisis se limita a dos instancias, tres semillas y tres valores de un único parámetro por algoritmo.

Por tanto, los resultados permiten seleccionar las mejores configuraciones entre las alternativas evaluadas, pero no garantizan la optimalidad global de los parámetros ni permiten establecer diferencias estadísticamente significativas.

Tampoco se han estudiado las posibles interacciones entre diferentes parámetros.

Las instancias utilizadas para la selección de parámetros también forman parte del benchmark definitivo, por lo que este no constituye una evaluación completamente independiente del ajuste realizado.

## 7. Reproducibilidad

Los experimentos pueden reproducirse desde la raíz del repositorio mediante:

```bash
python -m analisis_experimental.sensibilidad
```

El análisis estadístico y la generación de figuras pueden reproducirse mediante:

```bash
python -m analisis_experimental.analisis_sensibilidad
```

Archivos asociados:

- `sensibilidad.py`: ejecución de los experimentos.
- `resultados_sensibilidad.jsonl`: resultados originales.
- `analisis_sensibilidad.py`: análisis estadístico y representación gráfica.
- `tablas/sensibilidad_por_instancia.csv`: estadísticas descriptivas.
- `figuras/`: representaciones gráficas en formato PNG y SVG.