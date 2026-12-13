# Análisis experimental del Nurse Rostering Problem

## Índice

1. Objetivo
2. Diseño experimental
3. Reproducibilidad y validación experimental
4. Métricas de evaluación
5. Resultados por instancia
6. Comparación global de los algoritmos
7. Variabilidad y robustez de las soluciones
8. Análisis temporal
9. Análisis de los métodos MILP
10. Análisis de los componentes de penalización
11. Limitaciones del estudio
12. Conclusiones
13. Organización de los resultados experimentales

---

## 1. Objetivo

El presente estudio experimental tiene como objetivo evaluar y comparar el rendimiento de diferentes algoritmos de optimización aplicados al Nurse Rostering Problem (NRP), considerando tanto métodos exactos basados en programación lineal entera mixta (MILP) como métodos heurísticos y metaheurísticos.

El Nurse Rostering Problem consiste en determinar una planificación de turnos para un conjunto de profesionales de enfermería durante un horizonte temporal establecido, satisfaciendo las restricciones obligatorias del problema y minimizando las penalizaciones asociadas al incumplimiento de las restricciones blandas.

La comparación se realiza mediante un protocolo experimental común, utilizando las mismas instancias, un presupuesto temporal homogéneo y un sistema de evaluación compartido.

Los objetivos específicos del análisis son:

- Evaluar la capacidad de los algoritmos para obtener soluciones factibles.
- Comparar la calidad de las soluciones mediante el valor de la función objetivo.
- Analizar la variabilidad de los resultados entre ejecuciones.
- Estudiar el comportamiento de los algoritmos ante diferentes instancias.
- Comparar los tiempos de ejecución y el aprovechamiento del presupuesto computacional.
- Analizar la capacidad de los métodos MILP para certificar la optimalidad del modelo.
- Identificar los componentes de penalización que explican las diferencias en la calidad de las soluciones.
- Determinar qué métodos presentan un mejor comportamiento experimental bajo las condiciones establecidas.

Dado que se trata de un problema de minimización, los valores inferiores de la función objetivo representan soluciones de mayor calidad según el evaluador común.

---

## 2. Diseño experimental

### 2.1. Instancias

El benchmark está compuesto por siete instancias del Nurse Rostering Problem, identificadas mediante los archivos `01.json` a `07.json`.

Todas las instancias presentan un horizonte de planificación de 28 días, cinco tipos de turno y dos categorías de habilidades profesionales.

| Instancia | Enfermeros | Días | Turnos | Habilidades |
|---|---:|---:|---:|---:|
| 01 | 49 | 28 | 5 | 2 |
| 02 | 49 | 28 | 5 | 2 |
| 03 | 49 | 28 | 5 | 2 |
| 04 | 49 | 28 | 5 | 2 |
| 05 | 49 | 28 | 5 | 2 |
| 06 | 50 | 28 | 5 | 2 |
| 07 | 50 | 28 | 5 | 2 |

Previamente a la ejecución del benchmark, se realizó una validación de las siete instancias mediante tres casos de control por instancia:

- Una planificación factible construida mediante un procedimiento voraz.
- Una planificación vacía, sin asignaciones de turnos.
- Una planificación con una asignación que incumple los requisitos de habilidades profesionales.

Las 21 comprobaciones realizadas fueron satisfactorias.

Esta validación permitió comprobar el comportamiento del evaluador común ante los casos de control considerados, tanto en la identificación de soluciones factibles como en la detección de incumplimientos de restricciones obligatorias.

Los resultados se encuentran disponibles en [resultados_validacion.csv](resultados_validacion.csv).

### 2.2. Algoritmos evaluados

Se consideran siete configuraciones experimentales, correspondientes a tres solvers MILP y cuatro métodos de búsqueda heurística o metaheurística.

| Algoritmo | Tipo de método | Repeticiones por instancia |
|---|---|---:|
| MILP - SCIP | Programación lineal entera mixta | 3 |
| MILP - CBC | Programación lineal entera mixta | 3 |
| MILP - HiGHS | Programación lineal entera mixta | 3 |
| Local Search | Búsqueda local | 10 |
| VNS + Tabu | Metaheurística híbrida | 10 |
| Random Search | Búsqueda aleatoria | 10 |
| Genetic Algorithm | Algoritmo genético | 10 |

Los métodos MILP permiten estudiar el comportamiento de la formulación matemática utilizando diferentes solvers.

Random Search actúa como método de referencia, mientras que Local Search, VNS + Tabu y Genetic Algorithm permiten evaluar diferentes estrategias de exploración y explotación del espacio de soluciones.

La inclusión de Random Search permite contextualizar la calidad obtenida mediante procedimientos de búsqueda más elaborados.

### 2.3. Configuración de parámetros

Antes de ejecutar el benchmark completo, se realizó un análisis de sensibilidad sobre dos parámetros pertenecientes a Local Search y VNS + Tabu.

El estudio incluyó tres valores por parámetro, dos instancias y tres repeticiones por configuración, dando lugar a un total de 36 ejecuciones.

Las instancias seleccionadas para este análisis fueron la 01 y la 06.

Las configuraciones evaluadas fueron las siguientes:

| Algoritmo | Parámetro | Valores evaluados | Valor seleccionado |
|---|---|---|---:|
| Local Search | `swap_probability` | 0.25, 0.50, 0.75 | 0.50 |
| VNS + Tabu | `cand_size` | 100, 200, 400 | 200 |

Los resultados medios obtenidos durante el análisis de sensibilidad fueron:

| Algoritmo | Valor del parámetro | Instancia 01 | Instancia 06 |
|---|---:|---:|---:|
| Local Search | 0.25 | 173.33 | 76.67 |
| Local Search | **0.50** | **171.33** | **68.67** |
| Local Search | 0.75 | 173.67 | 77.67 |
| VNS + Tabu | 100 | 163.33 | 39.00 |
| VNS + Tabu | **200** | **162.67** | **31.33** |
| VNS + Tabu | 400 | 164.67 | 39.67 |

Ambos valores fueron seleccionados por presentar la menor penalización media entre las configuraciones evaluadas en las dos instancias utilizadas durante el análisis de sensibilidad.

La metodología, los resultados y las limitaciones de este proceso se encuentran documentados en [SENSIBILIDAD.md](SENSIBILIDAD.md).

Para el resto de los algoritmos se utilizaron las configuraciones establecidas en el protocolo experimental.

### 2.4. Presupuesto temporal

Todas las ejecuciones disponen de un presupuesto temporal nominal de 120 segundos.

El establecimiento de un límite temporal común permite comparar los métodos bajo una misma restricción de tiempo de ejecución.

No obstante, los algoritmos presentan diferentes criterios de terminación. Los métodos MILP pueden finalizar antes de alcanzar el límite temporal cuando el solver certifica la optimalidad del modelo, mientras que los métodos de búsqueda considerados aprovechan prácticamente todo el presupuesto disponible.

Por tanto, el tiempo de ejecución debe interpretarse conjuntamente con la calidad de las soluciones y el estado de resolución.

El tiempo registrado por el runner puede superar ligeramente el presupuesto nominal debido a las operaciones asociadas al control y finalización de las ejecuciones.

### 2.5. Semillas experimentales

Para controlar la componente aleatoria de los experimentos, se utiliza un sistema determinista de generación de semillas definido en `files/protocol.py`.

La semilla de cada ejecución depende exclusivamente de la instancia y del número de repetición:

```python
def seed_for(instance, rep):
    return BASE_SEED + 1000 * INSTANCES.index(instance) + rep
```

De esta forma, los algoritmos comparten la misma semilla para una determinada combinación de instancia y repetición.

Este procedimiento permite controlar la asignación de semillas y facilita la reproducibilidad del diseño experimental, aunque no implica que diferentes algoritmos generen las mismas secuencias aleatorias ni garantiza resultados idénticos en ejecuciones sujetas a restricciones temporales.

### 2.6. Dimensión del benchmark

El número total de ejecuciones se obtiene a partir de las siete instancias y las repeticiones correspondientes a cada configuración experimental.

| Familia de métodos | Configuraciones | Repeticiones | Instancias | Ejecuciones |
|---|---:|---:|---:|---:|
| MILP | 3 | 3 | 7 | 63 |
| Heurísticos y metaheurísticos | 4 | 10 | 7 | 280 |
| **Total** | **7** | | **7** | **343** |

Para cada instancia se realizan 49 ejecuciones, correspondientes a nueve ejecuciones MILP y cuarenta ejecuciones de los restantes métodos.

El presupuesto temporal nominal acumulado es:

$$
343 \cdot 120 = 41160 \text{ segundos}
$$

Esto equivale a 11 horas y 26 minutos, sin considerar posibles costes adicionales de gestión externa al presupuesto de cada ejecución.

La ejecución completa del benchmark requirió aproximadamente diez horas.

---

## 3. Reproducibilidad y validación experimental

### 3.1. Entorno de ejecución

El benchmark se ejecutó en un equipo local con sistema operativo Windows 11 Pro, utilizando un entorno virtual de Python para gestionar las dependencias del proyecto y garantizar la consistencia del entorno experimental.

Las características del hardware y del software utilizados se detallan en la siguiente tabla:

| Elemento | Configuración |
|---|---|
| Procesador | Intel Core i7-13700HX de 13.ª generación |
| Núcleos físicos | 16 |
| Procesadores lógicos | 24 |
| Memoria RAM disponible para el sistema | 31.71 GiB |
| Sistema operativo | Microsoft Windows 11 Pro |
| Versión del sistema operativo | 10.0.26300 |
| Arquitectura | 64 bits |
| Python | 3.10.11 |
| OR-Tools | 9.15.6755 |
| NumPy | 2.2.6 |
| pandas | 2.3.3 |
| Visualización | Matplotlib |
| Solvers MILP | SCIP, CBC y HiGHS |
| Presupuesto temporal | 120 segundos por ejecución |

Todas las ejecuciones del benchmark se realizaron en el mismo equipo y bajo un entorno experimental común.

La ejecución de los algoritmos se gestionó mediante el runner del proyecto, que ejecuta cada experimento en un proceso independiente y aplica el presupuesto temporal establecido en el protocolo.

La documentación de las características del hardware resulta especialmente relevante en este estudio, dado que los algoritmos se evalúan bajo restricciones temporales. La capacidad de procesamiento del equipo puede influir tanto en el número de iteraciones realizadas por los métodos heurísticos y metaheurísticos como en la capacidad de los métodos MILP para explorar el espacio de soluciones y certificar la optimalidad del modelo.

Las dependencias del entorno se recogen en el archivo [requirements.txt](requirements.txt) del directorio de análisis experimental.

Aunque la utilización de un entorno común, semillas deterministas y versiones registradas del código facilita la reproducibilidad experimental, no garantiza la obtención de resultados idénticos en equipos diferentes o bajo distintas condiciones de carga computacional.

### 3.2. Versionado del código

Todas las ejecuciones del benchmark registraron la misma versión del código, identificada mediante el siguiente commit:

```text
9998c7497ce416a3aebbb16667d1bdb6d34a6214
```

El identificador del commit se almacena individualmente en los registros experimentales, permitiendo mantener la trazabilidad entre los resultados y la versión del código registrada durante su obtención.

Adicionalmente, se comprobó que el archivo `files/protocol.py` no presenta diferencias entre el commit experimental y la versión utilizada durante el análisis posterior.

La comprobación se realizó mediante:

```powershell
git --no-pager diff 9998c7497ce416a3aebbb16667d1bdb6d34a6214 -- files/protocol.py
```

### 3.3. Ejecución del benchmark

La ejecución completa se realizó desde el directorio raíz del repositorio mediante el siguiente comando:

```powershell
python files/runner.py --data-dir instances --out analisis_experimental/resultados_benchmark.jsonl
```

Los resultados individuales se almacenan en formato JSON Lines (JSONL), incluyendo los identificadores experimentales, parámetros, semillas, estados de ejecución, valores objetivos, componentes de penalización y tiempos registrados.

El análisis posterior se realiza mediante:

```powershell
python -m analisis_experimental.analisis_benchmark
```

Este script procesa los resultados experimentales almacenados, realiza las comprobaciones de integridad, calcula las métricas estadísticas y genera automáticamente las tablas y figuras.

Por tanto, siempre que se disponga del archivo JSONL original, no es necesario volver a ejecutar los algoritmos para reproducir el análisis estadístico.

### 3.4. Validación de los resultados

Antes de realizar el análisis estadístico, se aplicaron diferentes comprobaciones de integridad y consistencia sobre los registros experimentales.

| Comprobación | Resultado |
|---|---|
| Número total de ejecuciones | 343/343 |
| Identificadores de ejecución únicos | Correcto |
| Instancias experimentales | 7/7 |
| Configuraciones experimentales | 7/7 |
| Número de repeticiones por configuración | Correcto |
| Presupuesto temporal registrado | Correcto |
| Consistencia del commit experimental | Correcto |
| Parámetros registrados | Correcto |
| Consistencia de semillas entre algoritmos | Correcto |
| Correspondencia exacta con las semillas del protocolo | 343/343 |
| Soluciones válidas | 342/343 |
| Correspondencia entre objetivo y suma de penalizaciones | 342/342 |
| Consistencia de los estados de resolución MILP | Correcto |
| Consistencia de los tiempos por fase disponibles | 62/62 |

La única ejecución que no proporcionó una solución válida corresponde a MILP - SCIP, en la tercera repetición de la instancia 06, debido a la finalización por límite temporal del runner.

El tiempo registrado para dicha ejecución fue de 120.016 segundos.

Esta ejecución se conserva en los resultados experimentales y se incluye en el cálculo de las tasas de éxito y factibilidad, así como en las estadísticas generales de tiempo de ejecución.

Sin embargo, se excluye de las métricas de calidad de las soluciones, puesto que no dispone de un valor objetivo válido.

De esta forma, se evita introducir valores artificiales en el análisis estadístico y se mantiene constancia del fallo observado durante el benchmark.

---

## 4. Métricas de evaluación

La comparación experimental se realiza mediante diferentes métricas complementarias, con el objetivo de evitar que las conclusiones dependan exclusivamente de un único indicador de rendimiento.

### 4.1. Función objetivo

Sea $x$ una planificación factible del problema.

La función objetivo evaluada se define como la suma de nueve componentes de penalización:

$$
f(x)=\sum_{j=1}^{9}p_j(x)
$$

donde $p_j(x)$ representa la penalización ponderada asociada al componente $j$.

Los componentes considerados son:

| Componente | Descripción |
|---|---|
| `demand` | Penalización asociada a la demanda de personal. |
| `assignments` | Penalización asociada al número de asignaciones. |
| `working_streaks` | Penalización asociada a las secuencias de días trabajados. |
| `free_streaks` | Penalización asociada a las secuencias de días libres. |
| `complete_weekends` | Penalización asociada a los fines de semana completos. |
| `same_shift_weekends` | Penalización asociada a la consistencia de los turnos durante el fin de semana. |
| `unwanted_patterns` | Penalización asociada a patrones de trabajo no deseados. |
| `days_off` | Penalización asociada a las solicitudes de días libres. |
| `shift_off` | Penalización asociada a las solicitudes de no realizar determinados turnos. |

Los valores de estos componentes representan penalizaciones ponderadas y no necesariamente el número de incumplimientos de cada restricción.

El objetivo del problema consiste en minimizar $f(x)$.

Las soluciones que incumplen restricciones obligatorias no se consideran válidas para el análisis de calidad.

### 4.2. Estadísticos descriptivos

Para cada algoritmo $a$ e instancia $i$, se considera el conjunto de valores objetivos correspondientes a las ejecuciones válidas:

$$
F_{a,i}=\{f_{a,i,1},f_{a,i,2},\ldots,f_{a,i,n}\}
$$

donde $n$ representa el número de soluciones válidas obtenidas por el algoritmo en dicha instancia.

Se calculan los siguientes estadísticos:

**Media aritmética**

$$
\overline{f}_{a,i}=
\frac{1}{n}\sum_{r=1}^{n}f_{a,i,r}
$$

Representa la calidad media de las soluciones obtenidas.

**Desviación típica muestral**

$$
s_{a,i}=
\sqrt{
\frac{1}{n-1}
\sum_{r=1}^{n}
(f_{a,i,r}-\overline{f}_{a,i})^2
}
$$

Permite cuantificar la dispersión de los resultados entre repeticiones.

**Mediana**

Representa el valor central de la distribución ordenada de resultados y proporciona una medida de tendencia central menos sensible a valores extremos.

**Mínimo y máximo**

Permiten identificar la mejor y la peor solución válida obtenida por cada algoritmo.

**Cuartiles y rango intercuartílico**

$$
IQR=Q_3-Q_1
$$

El rango intercuartílico permite analizar la dispersión del 50 % central de las observaciones.

Estos estadísticos se utilizan conjuntamente para estudiar tanto la calidad de las soluciones como la estabilidad de los resultados.

### 4.3. Relative Percentage Deviation (RPD)

Los valores absolutos de la función objetivo pueden presentar magnitudes diferentes entre instancias.

Por ello, se utiliza el Relative Percentage Deviation (RPD), que permite expresar la desviación porcentual de cada solución respecto a una referencia común dentro de su instancia.

Para cada instancia $i$, se define el mejor valor observado durante el benchmark como:

$$
f_i^{ref}=
\min_{a,r}
\{f_{a,i,r}\}
$$

considerando exclusivamente las soluciones válidas.

El RPD de una ejecución se calcula mediante:

$$
RPD_{a,i,r}=
\frac{f_{a,i,r}-f_i^{ref}}
{f_i^{ref}}\cdot100
$$

Los valores de referencia obtenidos son estrictamente positivos en las siete instancias, por lo que la métrica está definida para todos los resultados válidos.

Un RPD igual a cero indica que la ejecución alcanza el mejor valor observado para su instancia.

Un RPD positivo indica una penalización superior a dicha referencia.

Por ejemplo, un RPD del 10 % representa una función objetivo un 10 % superior al mejor valor observado.

Para cada algoritmo e instancia se calcula el RPD medio:

$$
\overline{RPD}_{a,i}=
\frac{1}{n_{a,i}}
\sum_{r=1}^{n_{a,i}}RPD_{a,i,r}
$$

donde $n_{a,i}$ representa el número de ejecuciones válidas.

Finalmente, el RPD medio global de cada algoritmo se calcula como:

$$
RPD_a^{global}=
\frac{1}{7}
\sum_{i=1}^{7}
\overline{RPD}_{a,i}
$$

Esta agregación asigna el mismo peso a cada instancia, independientemente del número de repeticiones válidas.

Es importante destacar que la referencia utilizada corresponde al mejor valor observado experimentalmente. Por tanto, el RPD no representa un gap de optimalidad certificado respecto al óptimo global.

### 4.4. Ranking medio

Como medida complementaria al RPD, se calcula el ranking de los algoritmos en cada instancia.

Los algoritmos se ordenan de menor a mayor valor medio de la función objetivo.

El algoritmo con menor penalización media recibe la primera posición y el algoritmo con mayor penalización media recibe la séptima posición.

En caso de empate, se asigna a los algoritmos la media de las posiciones correspondientes.

Por ejemplo, si tres algoritmos empatan en las tres primeras posiciones, cada uno recibe el ranking:

$$
\frac{1+2+3}{3}=2
$$

El ranking medio global se calcula mediante:

$$
\overline{rank}_a=
\frac{1}{7}\sum_{i=1}^{7}rank_{a,i}
$$

Un ranking medio inferior indica un mejor posicionamiento relativo del algoritmo.

A diferencia del RPD, esta métrica no tiene en cuenta la magnitud de las diferencias entre los valores objetivos.

### 4.5. Tasa de alcance del mejor valor observado (Hit Rate)

El Hit Rate mide la frecuencia con la que un algoritmo consigue alcanzar el mejor valor observado de una instancia.

Para cada algoritmo e instancia se define:

$$
HitRate_{a,i}=
\frac{h_{a,i}}{N_{a,i}}\cdot100
$$

donde:

- $h_{a,i}$ es el número de ejecuciones válidas que alcanzan el mejor valor observado de la instancia.
- $N_{a,i}$ es el número total de ejecuciones realizadas.

Las ejecuciones fallidas se incluyen en el denominador, pero no pueden contabilizarse como aciertos.

El Hit Rate global se calcula mediante:

$$
HitRate_a^{global}=
\frac{\sum_{i=1}^{7}h_{a,i}}
{\sum_{i=1}^{7}N_{a,i}}\cdot100
$$

Esta métrica permite analizar la frecuencia con la que cada algoritmo alcanza los mejores resultados experimentales.

### 4.6. Cobertura de instancias

La cobertura mide el porcentaje de instancias en las que un algoritmo consigue alcanzar el mejor valor observado al menos una vez.

Se define como:

$$
Coverage_a=
\frac{
\sum_{i=1}^{7}\mathbb{1}(h_{a,i}>0)
}{7}\cdot100
$$

donde $\mathbb{1}$ representa la función indicadora.

Esta métrica complementa el Hit Rate, permitiendo distinguir entre algoritmos que alcanzan repetidamente los mejores resultados en determinadas instancias y algoritmos que consiguen alcanzarlos en un conjunto más amplio de problemas.

Debe tenerse en cuenta que el número de repeticiones no es igual para todos los métodos, lo que influye en la probabilidad de alcanzar al menos una vez el mejor valor observado.

### 4.7. Tasas de éxito y factibilidad

La tasa de éxito mide el porcentaje de ejecuciones que finalizan con estado `OK`:

$$
SuccessRate_a=
\frac{N_a^{OK}}{N_a}\cdot100
$$

La tasa de factibilidad mide el porcentaje de ejecuciones que proporcionan una solución válida:

$$
ValidRate_a=
\frac{N_a^{valid}}{N_a}\cdot100
$$

En el benchmark realizado, ambas tasas coinciden, dado que todas las ejecuciones con estado `OK` proporcionaron soluciones válidas.

Sin embargo, se mantienen como métricas independientes para distinguir conceptualmente entre el estado de ejecución y la validez de la solución obtenida.

### 4.8. Tiempo de ejecución

El tiempo de ejecución se mide en segundos mediante el tiempo de pared registrado por el runner.

Para cada algoritmo e instancia se calculan:

- Tiempo medio.
- Mediana del tiempo.
- Desviación típica.
- Tiempo mínimo.
- Tiempo máximo.

A diferencia de las métricas de calidad, las estadísticas temporales incluyen todas las ejecuciones, independientemente de que hayan obtenido una solución válida.

### 4.9. Contribución de las penalizaciones

Para cada algoritmo, instancia y componente de penalización se calcula su valor medio.

Dada la naturaleza aditiva de la función objetivo:

$$
\overline{f}_{a,i}
=
\sum_{j=1}^{9}\overline{p}_{a,i,j}
$$

La contribución porcentual del componente $j$ se calcula mediante:

$$
C_{a,i,j}=
\frac{\overline{p}_{a,i,j}}
{\overline{f}_{a,i}}\cdot100
$$

siempre que el valor medio de la función objetivo sea positivo.

La contribución representa el cociente entre la penalización media del componente y la penalización total media, no la media de los porcentajes individuales de cada ejecución.

Para todos los grupos experimentales analizados se verificó que:

$$
\sum_{j=1}^{9}C_{a,i,j}=100
$$

salvo diferencias numéricas despreciables asociadas a la representación en coma flotante.

---

## 5. Resultados por instancia

### 5.1. Factibilidad de las soluciones

De las 343 ejecuciones realizadas, 342 proporcionaron una solución válida.

La tasa global de factibilidad del benchmark fue:

$$
\frac{342}{343}\cdot100=99.71\%
$$

| Algoritmo | Ejecuciones | Soluciones válidas | Tasa de factibilidad |
|---|---:|---:|---:|
| MILP - SCIP | 21 | 20 | 95.24 % |
| MILP - CBC | 21 | 21 | 100 % |
| MILP - HiGHS | 21 | 21 | 100 % |
| Local Search | 70 | 70 | 100 % |
| VNS + Tabu | 70 | 70 | 100 % |
| Random Search | 70 | 70 | 100 % |
| Genetic Algorithm | 70 | 70 | 100 % |
| **Total** | **343** | **342** | **99.71 %** |

Todos los métodos, excepto SCIP, proporcionaron soluciones válidas en la totalidad de sus ejecuciones.

El único fallo observado corresponde a la tercera repetición de SCIP en la instancia 06.

Por tanto, las diferencias entre los algoritmos se manifiestan principalmente en la calidad de las soluciones obtenidas, más que en su capacidad para satisfacer las restricciones obligatorias.

### 5.2. Valores medios de la función objetivo

La siguiente tabla recoge los valores medios de la función objetivo para cada combinación de algoritmo e instancia.

Los mejores valores medios de cada instancia se destacan en negrita.

| Algoritmo | 01 | 02 | 03 | 04 | 05 | 06 | 07 |
|---|---:|---:|---:|---:|---:|---:|---:|
| MILP - SCIP | **162.0** | **185.0** | **198.0** | **232.0** | **213.0** | 530.0 | 486.0 |
| MILP - CBC | **162.0** | **185.0** | **198.0** | **232.0** | **213.0** | 190.0 | 315.0 |
| MILP - HiGHS | **162.0** | **185.0** | **198.0** | **232.0** | **213.0** | 670.0 | 642.0 |
| Local Search | 172.4 | 194.8 | 202.7 | 244.1 | 224.1 | 72.3 | 97.4 |
| VNS + Tabu | 163.2 | 187.7 | 198.9 | 233.0 | 213.4 | **35.1** | **66.9** |
| Random Search | 634.4 | 679.2 | 626.8 | 735.0 | 713.1 | 957.9 | 965.6 |
| Genetic Algorithm | 527.3 | 577.3 | 522.4 | 624.9 | 601.9 | 756.3 | 772.1 |

Los resultados permiten identificar dos comportamientos claramente diferenciados.

En las instancias 01–05, los tres métodos MILP obtienen exactamente los mismos valores medios de la función objetivo. Además, estos valores coinciden con los mejores resultados observados durante el benchmark.

En estas instancias, VNS + Tabu presenta un comportamiento muy competitivo, obteniendo valores medios próximos a los de los métodos MILP.

Sin embargo, en las instancias 06 y 07 se produce un cambio significativo en el rendimiento relativo de los algoritmos.

En ambas instancias, Local Search y VNS + Tabu superan a los tres métodos MILP dentro del presupuesto temporal establecido.

VNS + Tabu obtiene una penalización media de 35.1 en la instancia 06 y de 66.9 en la instancia 07.

El método MILP con mejor resultado medio en ambas instancias es CBC, con valores de 190.0 y 315.0, respectivamente.

La reducción porcentual de la penalización media de VNS + Tabu respecto a CBC es:

**Instancia 06:**

$$
\frac{190-35.1}{190}\cdot100
=81.53\%
$$

**Instancia 07:**

$$
\frac{315-66.9}{315}\cdot100
=78.76\%
$$

Estos resultados muestran la capacidad de VNS + Tabu para obtener soluciones de elevada calidad relativa en aquellas instancias en las que los métodos MILP no consiguen certificar la optimalidad dentro del tiempo disponible.

### 5.3. Mejores valores observados

Los mejores valores individuales obtenidos durante el benchmark son:

| Instancia | Mejor valor observado | Algoritmos que lo alcanzan |
|---|---:|---|
| 01 | 162 | SCIP, CBC, HiGHS y VNS + Tabu |
| 02 | 185 | SCIP, CBC, HiGHS y VNS + Tabu |
| 03 | 198 | SCIP, CBC, HiGHS y VNS + Tabu |
| 04 | 232 | SCIP, CBC, HiGHS y VNS + Tabu |
| 05 | 213 | SCIP, CBC, HiGHS y VNS + Tabu |
| 06 | 28 | VNS + Tabu |
| 07 | 63 | VNS + Tabu |

VNS + Tabu es el único algoritmo que consigue alcanzar el mejor valor observado en las siete instancias.

En las instancias 01–05 iguala, en determinadas ejecuciones, los valores obtenidos por los métodos MILP.

En las instancias 06 y 07 obtiene de forma exclusiva los mejores resultados individuales del benchmark.

No obstante, estos valores deben interpretarse como las mejores soluciones observadas bajo las condiciones experimentales establecidas y no necesariamente como óptimos globales certificados del problema.

### 5.4. Análisis del RPD por instancia

La siguiente tabla recoge el RPD medio de cada algoritmo respecto al mejor valor observado de cada instancia.

| Algoritmo | 01 | 02 | 03 | 04 | 05 | 06 | 07 |
|---|---:|---:|---:|---:|---:|---:|---:|
| MILP - SCIP | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 1792.86 | 671.43 |
| MILP - CBC | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 578.57 | 400.00 |
| MILP - HiGHS | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 2292.86 | 919.05 |
| Local Search | 6.42 | 5.30 | 2.37 | 5.22 | 5.21 | 158.21 | 54.60 |
| VNS + Tabu | 0.74 | 1.46 | 0.45 | 0.43 | 0.19 | 25.36 | 6.19 |
| Random Search | 291.60 | 267.14 | 216.57 | 216.81 | 234.79 | 3321.07 | 1432.70 |
| Genetic Algorithm | 225.49 | 212.05 | 163.84 | 169.35 | 182.58 | 2601.07 | 1125.56 |

![Mapa de calor del RPD medio por instancia](figuras/benchmark_rpd_heatmap.png)

*Figura 1. Relative Percentage Deviation medio por algoritmo e instancia.*

El mapa de calor permite identificar visualmente las diferencias de rendimiento relativo entre los algoritmos.

En las primeras cinco instancias, los métodos MILP presentan un RPD igual a cero, mientras que VNS + Tabu mantiene desviaciones inferiores al 1.5 %.

Esto indica que, incluso en las instancias en las que los métodos MILP presentan un mejor comportamiento medio, VNS + Tabu obtiene soluciones muy próximas a la referencia experimental.

Local Search también presenta desviaciones relativamente reducidas en las primeras cinco instancias, aunque sistemáticamente superiores a las de VNS + Tabu.

En las instancias 06 y 07, los métodos MILP experimentan un incremento considerable del RPD, especialmente SCIP y HiGHS.

Debe tenerse en cuenta que los valores de referencia de estas instancias son especialmente reducidos, lo que amplifica las desviaciones porcentuales.

Por este motivo, el RPD debe interpretarse conjuntamente con los valores absolutos de la función objetivo.

Genetic Algorithm mejora sistemáticamente los resultados medios de Random Search en las siete instancias. Sin embargo, ambos métodos presentan desviaciones considerablemente superiores a las de Local Search y VNS + Tabu.

Los resultados detallados se encuentran disponibles en [benchmark_por_instancia.csv](tablas/benchmark_por_instancia.csv).

---

## 6. Comparación global de los algoritmos

### 6.1. Métricas globales

La siguiente tabla resume las principales métricas comparativas globales.

| Algoritmo | RPD medio global (%) | Ranking medio | Hit Rate (%) | Cobertura (%) | Factibilidad (%) |
|---|---:|---:|---:|---:|---:|
| VNS + Tabu | **4.97** | 3.14 | 22.86 | **100.00** | 100.00 |
| Local Search | 33.91 | 4.14 | 0.00 | 0.00 | 100.00 |
| MILP - CBC | 139.80 | **2.29** | **71.43** | 71.43 | 100.00 |
| MILP - SCIP | 352.04 | 2.57 | **71.43** | 71.43 | 95.24 |
| MILP - HiGHS | 458.84 | 2.86 | **71.43** | 71.43 | 100.00 |
| Genetic Algorithm | 668.56 | 6.00 | 0.00 | 0.00 | 100.00 |
| Random Search | 854.38 | 7.00 | 0.00 | 0.00 | 100.00 |

Los resultados muestran que la clasificación de los algoritmos depende de la métrica utilizada.

VNS + Tabu obtiene el menor RPD medio global, mientras que CBC obtiene el mejor ranking medio.

Esta diferencia no constituye una contradicción, sino que refleja la naturaleza de ambas métricas.

### 6.2. Comparación entre RPD y ranking medio

![Comparación global de los algoritmos](figuras/benchmark_global_comparison.png)

*Figura 2. Comparación global mediante el RPD medio y el ranking medio.*

El primer panel representa el RPD medio global mediante una escala logarítmica, debido a las diferencias de magnitud existentes entre los algoritmos.

El segundo panel representa el ranking medio mediante una escala lineal.

El RPD tiene en cuenta la magnitud de las diferencias entre las soluciones obtenidas y las referencias experimentales.

Por el contrario, el ranking únicamente considera la posición relativa de cada algoritmo dentro de cada instancia.

Los rankings obtenidos por instancia son:

| Algoritmo | 01 | 02 | 03 | 04 | 05 | 06 | 07 |
|---|---:|---:|---:|---:|---:|---:|---:|
| MILP - SCIP | 2 | 2 | 2 | 2 | 2 | 4 | 4 |
| MILP - CBC | 2 | 2 | 2 | 2 | 2 | 3 | 3 |
| MILP - HiGHS | 2 | 2 | 2 | 2 | 2 | 5 | 5 |
| Local Search | 5 | 5 | 5 | 5 | 5 | 2 | 2 |
| VNS + Tabu | 4 | 4 | 4 | 4 | 4 | 1 | 1 |
| Random Search | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| Genetic Algorithm | 6 | 6 | 6 | 6 | 6 | 6 | 6 |

CBC obtiene el mejor ranking medio debido a que comparte las primeras posiciones en cinco de las siete instancias y ocupa la tercera posición en las dos restantes.

VNS + Tabu ocupa la cuarta posición en las primeras cinco instancias, a pesar de que sus valores medios se encuentran muy próximos a los de los métodos MILP.

En las instancias 06 y 07 ocupa la primera posición con diferencias considerablemente superiores respecto al resto de los algoritmos.

El ranking no refleja la magnitud de estas diferencias.

Por ello, VNS + Tabu obtiene un ranking medio inferior en calidad al de los métodos MILP, pero un RPD medio global considerablemente más favorable.

Esta observación pone de manifiesto la importancia de utilizar métricas complementarias en la evaluación experimental de algoritmos de optimización.

### 6.3. Comparación entre Local Search y VNS + Tabu

Local Search obtiene el segundo mejor RPD medio global, con un valor del 33.91 %, frente al 4.97 % de VNS + Tabu.

VNS + Tabu mejora el valor medio de la función objetivo de Local Search en las siete instancias.

Las diferencias son especialmente relevantes en las instancias 06 y 07.

En la instancia 06, la reducción de la penalización media es:

$$
\frac{72.3-35.1}{72.3}\cdot100
=51.45\%
$$

En la instancia 07:

$$
\frac{97.4-66.9}{97.4}\cdot100
=31.31\%
$$

Los resultados son compatibles con una mayor capacidad de exploración y explotación del espacio de soluciones por parte de la estrategia híbrida VNS + Tabu.

La utilización de diferentes estructuras de vecindad y mecanismos de memoria puede favorecer la exploración de regiones alternativas del espacio de búsqueda y reducir el riesgo de permanecer en óptimos locales.

No obstante, el benchmark compara implementaciones completas y no incluye un estudio de ablación que permita cuantificar de forma independiente la contribución de cada mecanismo.

Por tanto, la mejora observada no puede atribuirse de manera concluyente a un componente específico de la metaheurística.

### 6.4. Comparación con Random Search

Random Search proporciona una referencia experimental para valorar la utilidad de las estrategias de búsqueda implementadas.

Todos los demás algoritmos mejoran sus valores medios en las siete instancias.

Genetic Algorithm obtiene un RPD medio global del 668.56 %, frente al 854.38 % de Random Search.

Esto evidencia una mejora de la implementación genética respecto a la búsqueda aleatoria bajo las condiciones experimentales consideradas.

Sin embargo, la calidad obtenida por Genetic Algorithm continúa siendo considerablemente inferior a la de Local Search y VNS + Tabu.

Los resultados sugieren que las estrategias de búsqueda local implementadas resultan especialmente competitivas para las instancias estudiadas.

No puede concluirse que los algoritmos genéticos sean intrínsecamente inadecuados para el Nurse Rostering Problem, puesto que su rendimiento depende de la representación de las soluciones, los operadores utilizados, los mecanismos de reparación y la configuración de parámetros.

### 6.5. Hit Rate y cobertura

La siguiente tabla recoge el número de ejecuciones que alcanzan el mejor valor observado de cada instancia.

| Algoritmo | 01 | 02 | 03 | 04 | 05 | 06 | 07 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MILP - SCIP | 3 | 3 | 3 | 3 | 3 | 0 | 0 | 15 |
| MILP - CBC | 3 | 3 | 3 | 3 | 3 | 0 | 0 | 15 |
| MILP - HiGHS | 3 | 3 | 3 | 3 | 3 | 0 | 0 | 15 |
| Local Search | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VNS + Tabu | 2 | 1 | 2 | 3 | 6 | 1 | 1 | 16 |
| Random Search | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Genetic Algorithm | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Los tres métodos MILP alcanzan el mejor valor observado en 15 de sus 21 ejecuciones, obteniendo un Hit Rate global del 71.43 %.

VNS + Tabu alcanza el mejor valor observado en 16 de sus 70 ejecuciones, obteniendo un Hit Rate global del 22.86 %.

Aunque los métodos MILP presentan una mayor frecuencia relativa de aciertos, estos se concentran exclusivamente en las instancias 01–05.

VNS + Tabu, por el contrario, consigue alcanzar el mejor valor observado al menos una vez en cada una de las siete instancias.

Por tanto, su cobertura experimental es del 100 %, frente al 71.43 % de los métodos MILP.

La interpretación conjunta de ambas métricas permite distinguir entre frecuencia de alcance de la referencia y amplitud del conjunto de instancias en las que se consigue alcanzarla.

La cobertura debe interpretarse teniendo en cuenta que VNS + Tabu dispone de diez repeticiones por instancia, frente a las tres repeticiones de cada método MILP.

Las métricas globales completas se encuentran disponibles en [benchmark_global.csv](tablas/benchmark_global.csv).

---

## 7. Variabilidad y robustez de las soluciones

### 7.1. Distribución general de los valores objetivos

El análisis de los valores medios no permite describir completamente el comportamiento de los algoritmos, especialmente cuando existe una componente aleatoria.

Por ello, se utilizan diagramas de caja y bigotes para estudiar la distribución de los valores objetivos obtenidos en las diferentes ejecuciones.

![Distribución de los valores de la función objetivo](figuras/benchmark_objective_distribution.png)

*Figura 3a. Distribución de los valores objetivos de los siete algoritmos por instancia.*

Cada panel representa una instancia independiente.

Las cajas muestran el rango intercuartílico y la mediana de las soluciones válidas.

Los bigotes alcanzan las observaciones más extremas situadas dentro de los límites definidos por 1.5 veces el rango intercuartílico.

Adicionalmente, se representan las observaciones individuales, permitiendo identificar los valores obtenidos en cada repetición.

Esta representación resulta especialmente importante debido al reducido y desigual número de repeticiones entre los métodos MILP y los restantes algoritmos.

La figura muestra diferencias considerables entre Random Search, Genetic Algorithm y los métodos más competitivos.

Sin embargo, estas diferencias dificultan la visualización detallada de la dispersión de los algoritmos con menores valores objetivos.

Por este motivo, se incluye una representación complementaria centrada en los cinco métodos más competitivos.

### 7.2. Distribución de los métodos más competitivos

![Distribución detallada de los métodos más competitivos](figuras/benchmark_objective_distribution_focused.png)

*Figura 3b. Distribución de los valores objetivos de los métodos MILP, Local Search y VNS + Tabu.*

Esta figura permite estudiar con mayor precisión las diferencias entre los métodos MILP y las estrategias de búsqueda local.

En las primeras cinco instancias, los tres métodos MILP obtienen exactamente el mismo valor objetivo en todas sus repeticiones.

Como consecuencia, sus diagramas de caja aparecen reducidos a una línea horizontal.

Este comportamiento también se observa en las ejecuciones válidas de las instancias 06 y 07 para cada solver, aunque en estas instancias los valores obtenidos difieren considerablemente entre solvers.

La ausencia de dispersión observada indica que los métodos MILP han obtenido el mismo valor objetivo en sus repeticiones válidas, pero no constituye una garantía general de comportamiento determinista o de robustez ante otras configuraciones.

### 7.3. Dispersión de Local Search y VNS + Tabu

La siguiente tabla recoge las desviaciones típicas muestrales de los valores objetivos de Local Search y VNS + Tabu.

| Instancia | Local Search | VNS + Tabu |
|---|---:|---:|
| 01 | 1.90 | **1.14** |
| 02 | 2.53 | **1.49** |
| 03 | 1.57 | **0.57** |
| 04 | 2.38 | **0.82** |
| 05 | 2.42 | **0.52** |
| 06 | 5.03 | **3.75** |
| 07 | 4.74 | **1.97** |

VNS + Tabu presenta una desviación típica inferior a Local Search en las siete instancias.

Además, obtiene un valor medio inferior en todas ellas.

Por tanto, VNS + Tabu no solo mejora la calidad media de las soluciones, sino que también presenta una menor dispersión absoluta de los resultados observados.

Este comportamiento resulta especialmente interesante desde una perspectiva práctica, puesto que permite obtener soluciones de elevada calidad relativa con una menor variabilidad entre ejecuciones.

En las instancias 06 y 07, los mejores valores individuales de VNS + Tabu son 28 y 63, respectivamente, frente a 64 y 90 de Local Search.

Los resultados indican una mayor competitividad experimental de VNS + Tabu tanto en calidad media como en los mejores valores individuales.

No obstante, la comparación de desviaciones típicas se realiza sobre diez observaciones por instancia y algoritmo. Por ello, las conclusiones relativas a la robustez deben interpretarse como evidencia descriptiva y no como una demostración estadística de superioridad general.

---

## 8. Análisis temporal

### 8.1. Tiempos medios de ejecución

La siguiente tabla recoge los tiempos medios de ejecución, expresados en segundos, de los métodos MILP para cada instancia.

| Algoritmo | 01 | 02 | 03 | 04 | 05 | 06 | 07 |
|---|---:|---:|---:|---:|---:|---:|---:|
| MILP - SCIP | 18.21 | 15.24 | 8.07 | 11.05 | 13.04 | 119.63 | 119.31 |
| MILP - CBC | 43.20 | 31.19 | 5.60 | 24.99 | 6.93 | 115.60 | 116.19 |
| MILP - HiGHS | 12.36 | 12.03 | 9.37 | 9.33 | 10.76 | 118.24 | 118.03 |

Los cuatro métodos heurísticos y metaheurísticos presentan tiempos medios próximos a 119.59 segundos en todas las instancias.

![Comparación de los tiempos de ejecución](figuras/benchmark_execution_times.png)

*Figura 4. Tiempo medio de ejecución por algoritmo e instancia. Las barras de error representan una desviación típica y la línea discontinua indica el presupuesto temporal de 120 segundos.*

La figura muestra un comportamiento temporal claramente diferenciado entre los métodos MILP y los métodos de búsqueda.

En las instancias 01–05, los métodos MILP finalizan considerablemente antes de alcanzar el límite temporal.

Los tiempos medios registrados en estas instancias se encuentran aproximadamente entre 5.60 y 43.20 segundos.

En las instancias 06 y 07, los tres solvers consumen prácticamente todo el presupuesto disponible.

Este comportamiento coincide con la ausencia de certificaciones de optimalidad del modelo en dichas instancias.

Por otro lado, Local Search, VNS + Tabu, Random Search y Genetic Algorithm presentan tiempos de ejecución prácticamente constantes, debido a que su criterio de parada está asociado al presupuesto temporal establecido.

### 8.2. Tiempos medios globales

| Algoritmo | Tiempo medio global (s) |
|---|---:|
| MILP - HiGHS | **41.44** |
| MILP - SCIP | 43.51 |
| MILP - CBC | 49.10 |
| Genetic Algorithm | 119.59 |
| Random Search | 119.59 |
| VNS + Tabu | 119.59 |
| Local Search | 119.59 |

HiGHS presenta el menor tiempo medio global de ejecución.

Sin embargo, este resultado no implica que HiGHS sea el método más eficiente en términos generales, puesto que la eficiencia debe evaluarse conjuntamente con la calidad de las soluciones y los criterios de terminación.

En las instancias 01–05, los métodos MILP presentan una ventaja práctica importante: obtienen los mejores valores observados y certifican la optimalidad del modelo utilizando únicamente una parte del presupuesto temporal disponible.

En las instancias 06 y 07, esta ventaja desaparece, dado que los métodos MILP consumen prácticamente el mismo presupuesto que las metaheurísticas, pero obtienen soluciones de menor calidad según el evaluador común.

### 8.3. Interpretación del presupuesto computacional

La utilización de un límite temporal común permite comparar la calidad final de las soluciones obtenidas bajo una misma restricción temporal.

Sin embargo, no permite determinar directamente la velocidad de convergencia de los algoritmos.

Los registros analizados contienen el valor final de la función objetivo y el tiempo total de ejecución, pero no una trayectoria temporal completa de las mejoras de las soluciones.

Por tanto, no es posible determinar en qué momento cada algoritmo alcanzó una determinada calidad de solución.

En particular, el hecho de que una metaheurística utilice los 120 segundos disponibles no implica que necesite todo ese tiempo para alcanzar una solución competitiva.

Un análisis de convergencia o de tiempo necesario para alcanzar un valor objetivo determinado requeriría registrar soluciones intermedias durante la ejecución.

---

## 9. Análisis de los métodos MILP

### 9.1. Estados de resolución

Los métodos MILP proporcionan información adicional relativa al estado de resolución del modelo matemático.

Para interpretar correctamente esta información, se distingue entre el estado registrado por el runner, el código devuelto por el solver y la validez de la solución obtenida según el evaluador común.

Se consideran las siguientes categorías:

| Categoría | Descripción |
|---|---|
| `SOLVER_OPTIMAL` | Solución válida para la que el solver declara optimalidad del modelo. |
| `FEASIBLE` | Solución válida con estado factible, sin certificación de optimalidad. |
| `RECOVERED_FEASIBLE` | Solución válida recuperada mediante el procedimiento de recuperación de HiGHS, sin certificación de optimalidad. |
| `VALID_UNCERTIFIED` | Solución válida sin otro estado de resolución reconocido. |
| `NO_VALID_SOLUTION` | Ejecución que no proporciona una solución válida. |

La clasificación permite evitar la identificación incorrecta entre una ejecución satisfactoria y una solución óptima.

### 9.2. Resultados de resolución

De las 63 ejecuciones MILP realizadas, se obtuvieron los siguientes resultados:

| Algoritmo | Óptimas según solver | Factibles | Factibles recuperadas | Válidas sin otra clasificación | Sin solución válida |
|---|---:|---:|---:|---:|---:|
| MILP - SCIP | 15 | 5 | 0 | 0 | 1 |
| MILP - CBC | 15 | 6 | 0 | 0 | 0 |
| MILP - HiGHS | 15 | 0 | 6 | 0 | 0 |
| **Total** | **45** | **11** | **6** | **0** | **1** |

En términos porcentuales:

| Estado | Ejecuciones | Porcentaje |
|---|---:|---:|
| Optimalidad declarada por el solver | 45 | 71.43 % |
| Factibilidad sin certificación de optimalidad | 11 | 17.46 % |
| Soluciones factibles recuperadas | 6 | 9.52 % |
| Sin solución válida | 1 | 1.59 % |

![Estados de resolución de los métodos MILP](figuras/benchmark_milp_status.png)

*Figura 5. Estados de resolución de SCIP, CBC y HiGHS por instancia.*

Los tres solvers declaran la optimalidad del modelo en todas las ejecuciones de las instancias 01–05.

Estos resultados coinciden con la obtención de los mejores valores observados y con unos tiempos de ejecución inferiores al límite temporal.

En las instancias 06 y 07, ninguno de los tres solvers declara la optimalidad del modelo.

CBC obtiene soluciones factibles en las seis ejecuciones correspondientes a estas instancias.

SCIP obtiene cinco soluciones factibles y presenta un timeout en la tercera repetición de la instancia 06.

HiGHS proporciona seis soluciones válidas recuperadas mediante el mecanismo de recuperación implementado.

### 9.3. Interpretación del estado de HiGHS

Las seis ejecuciones de HiGHS correspondientes a las instancias 06 y 07 registran el código de estado 99.

Este código no pertenece a los estados estándar de resolución identificados mediante las constantes de `pywraplp.Solver` utilizadas en el análisis.

La implementación de HiGHS dispone de un mecanismo específico de recuperación de soluciones a partir de los registros de soluciones incumbentes.

Las soluciones obtenidas mediante dicho procedimiento se evalúan posteriormente utilizando el evaluador común.

Dado que las seis ejecuciones proporcionan soluciones válidas, se clasifican como `RECOVERED_FEASIBLE`.

Sin embargo, no se interpreta el código 99 como una certificación de optimalidad ni se le atribuye un significado específico que no haya sido verificado.

Esta distinción permite conservar los resultados válidos de HiGHS sin introducir conclusiones incorrectas sobre su estado de resolución.

### 9.4. Análisis de los tiempos por fase

La implementación MILP registra diferentes fases del proceso de resolución:

| Fase | Descripción |
|---|---|
| `read` | Lectura de la instancia. |
| `build` | Construcción del modelo matemático. |
| `solve` | Resolución del modelo mediante el solver. |
| `extract` | Extracción o recuperación de la solución. |
| `total` | Tiempo interno total registrado. |

Se dispone de información temporal completa para 62 de las 63 ejecuciones MILP.

La única ejecución sin información por fase corresponde al timeout de SCIP en la instancia 06.

Se comprobó que, para todas las ejecuciones con información disponible:

$$
t_{total}
=
t_{read}+t_{build}+t_{solve}+t_{extract}
$$

Los tiempos medios obtenidos son:

| Fase | Tiempo medio (s) |
|---|---:|
| Lectura | 0.0010 |
| Construcción | 0.4584 |
| Resolución | 42.6379 |
| Extracción | 0.0143 |
| **Tiempo interno total** | **43.1116** |

Para cada ejecución se calcula adicionalmente la proporción del tiempo interno dedicada a la resolución:

$$
SolvePct_r=
\frac{t_{solve,r}}{t_{total,r}}\cdot100
$$

La media de estas proporciones es del 97.40 %.

Por tanto, la resolución del modelo constituye la fase dominante del coste temporal de los métodos MILP.

Las fases de lectura, construcción y extracción representan una proporción reducida del tiempo interno total.

### 9.5. Diferencias temporales entre instancias

En las instancias 01–05, el tiempo medio de construcción del modelo se sitúa aproximadamente entre 0.34 y 0.38 segundos.

En las instancias 06 y 07, aumenta hasta valores próximos a 0.72–0.76 segundos.

Sin embargo, el incremento más relevante se produce en la fase de resolución.

La siguiente tabla recoge los tiempos medios de resolución de las dos instancias más exigentes para los métodos MILP:

| Algoritmo | Instancia 06 (s) | Instancia 07 (s) |
|---|---:|---:|
| MILP - SCIP | 118.44 | 118.31 |
| MILP - CBC | 114.70 | 115.32 |
| MILP - HiGHS | 117.31 | 117.14 |

En la instancia 06, el tiempo medio de SCIP se calcula únicamente a partir de las dos ejecuciones con información temporal disponible.

En las instancias 06 y 07, la fase de resolución representa aproximadamente más del 99.3 % del tiempo interno de los tres solvers.

Estos resultados indican que el principal cuello de botella temporal se encuentra en la resolución del modelo matemático, y no en su construcción o en la extracción de soluciones.

No obstante, el estudio no permite identificar de forma concluyente qué características estructurales de las instancias explican este incremento de dificultad.

### 9.6. Diferencia entre el tiempo interno y el tiempo del runner

El tiempo total registrado por el runner incluye operaciones adicionales que no forman parte de las fases internas del modelo MILP.

Se define la diferencia temporal como:

$$
t_{overhead}=t_{elapsed}-t_{total}
$$

Los resultados obtenidos para las 62 ejecuciones con información disponible son:

| Estadístico | Diferencia temporal (s) |
|---|---:|
| Media | 0.3581 |
| Mediana | 0.1405 |
| Mínimo | 0.0930 |
| Máximo | 5.0310 |

La diferencia temporal presenta una mediana reducida, aunque existen ejecuciones con una sobrecarga considerablemente superior.

Esta diferencia puede estar asociada a las operaciones de gestión del proceso experimental, pero los registros disponibles no permiten atribuirla de manera precisa a una operación específica.

Por ello, se mantiene el tiempo registrado por el runner como referencia principal para la comparación temporal entre algoritmos.

### 9.7. Optimalidad del modelo y calidad evaluada

La declaración de optimalidad por parte de un solver se refiere al modelo matemático que ha sido resuelto.

Por otro lado, la comparación experimental utiliza el valor de la función objetivo obtenido mediante el evaluador común.

Aunque ambas medidas están relacionadas, una certificación de optimalidad del modelo no debe trasladarse automáticamente a cualquier formulación alternativa del problema sin establecer previamente la equivalencia correspondiente.

Adicionalmente, los registros experimentales no contienen las cotas necesarias para calcular un gap de optimalidad certificado.

Por este motivo, el estudio utiliza el RPD respecto al mejor valor observado como medida de calidad relativa y mantiene separada la información relativa al estado de resolución del solver.

Los resultados detallados del análisis MILP se encuentran disponibles en:

- [milp_por_ejecucion.csv](tablas/milp_por_ejecucion.csv).
- [milp_por_instancia.csv](tablas/milp_por_instancia.csv).
- [milp_tiempos_por_ejecucion.csv](tablas/milp_tiempos_por_ejecucion.csv).
- [milp_tiempos_por_instancia.csv](tablas/milp_tiempos_por_instancia.csv).

---

## 10. Análisis de los componentes de penalización

### 10.1. Descomposición de la función objetivo

La comparación mediante el valor total de la función objetivo permite determinar qué soluciones presentan una mayor calidad global.

Sin embargo, no permite identificar directamente qué componentes de penalización explican las diferencias observadas.

Por ello, se realiza un análisis detallado de los nueve componentes de la función objetivo para las 342 soluciones válidas del benchmark.

En total, se analizan:

$$
342\cdot9=3078
$$

valores individuales de penalización.

Posteriormente, se calculan estadísticas agrupadas por algoritmo, instancia y componente, obteniendo:

$$
7\cdot7\cdot9=441
$$

grupos estadísticos.

Para cada grupo se calculan la media, mediana, desviación típica, mínimo, máximo y contribución porcentual al valor medio de la función objetivo.

### 10.2. Composición media de las penalizaciones

![Descomposición de la función objetivo por instancia](figuras/benchmark_penalty_composition.png)

*Figura 6. Descomposición del valor medio de la función objetivo mediante los nueve componentes de penalización.*

Cada barra representa el valor medio de la función objetivo de un algoritmo en una instancia.

Los segmentos de las barras representan las penalizaciones medias correspondientes a cada componente.

Dado que la función objetivo es aditiva, la longitud total de cada barra coincide con el valor medio de la función objetivo.

Las escalas horizontales se ajustan de manera independiente para cada instancia, por lo que las longitudes deben compararse principalmente dentro de cada panel.

La figura permite identificar diferencias relevantes entre las estrategias de búsqueda, incluso cuando los algoritmos obtienen valores objetivos similares.

### 10.3. Análisis de la instancia 01

La siguiente tabla muestra la composición media de la función objetivo para los siete algoritmos en la instancia 01.

| Componente | SCIP | CBC | HiGHS | LS | VNS | RS | GA |
|---|---:|---:|---:|---:|---:|---:|---:|
| Demand | 112.0 | 125.0 | 131.0 | 77.6 | 77.3 | 0.0 | 0.0 |
| Assignments | 39.0 | 30.0 | 19.0 | 72.5 | 73.0 | 187.4 | 163.9 |
| Working streaks | 0.0 | 0.0 | 0.0 | 0.5 | 0.3 | 48.6 | 24.0 |
| Free streaks | 1.0 | 0.0 | 0.0 | 0.0 | 0.1 | 5.0 | 0.7 |
| Complete weekends | 2.0 | 1.0 | 0.0 | 1.3 | 0.4 | 82.0 | 69.6 |
| Same shift weekends | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 27.1 | 26.5 |
| Unwanted patterns | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 18.0 | 10.5 |
| Days off | 8.0 | 6.0 | 12.0 | 20.3 | 12.1 | 246.0 | 215.0 |
| Shift off | 0.0 | 0.0 | 0.0 | 0.2 | 0.0 | 20.3 | 17.1 |
| **Total** | **162.0** | **162.0** | **162.0** | **172.4** | **163.2** | **634.4** | **527.3** |

LS: Local Search; VNS: VNS + Tabu; RS: Random Search; GA: Genetic Algorithm.

Los resultados muestran que los tres métodos MILP obtienen el mismo valor objetivo total, pero presentan diferentes distribuciones de penalizaciones.

Por ejemplo, SCIP obtiene una penalización media por demanda de 112 y una penalización por asignaciones de 39.

HiGHS, por el contrario, obtiene una penalización por demanda de 131 y una penalización por asignaciones de 19.

A pesar de estas diferencias, ambos métodos obtienen un valor objetivo total de 162.

Esto evidencia que diferentes planificaciones pueden presentar la misma calidad global según la función objetivo, aunque difieran en la distribución de los incumplimientos de restricciones blandas.

Desde una perspectiva práctica, esta observación resulta relevante, puesto que dos soluciones con idéntico valor objetivo pueden presentar características diferentes en términos de organización de turnos y satisfacción de preferencias.

### 10.4. Diferencias entre Local Search y VNS + Tabu

En la instancia 01, Local Search obtiene una penalización media total de 172.4, mientras que VNS + Tabu obtiene un valor de 163.2.

La diferencia total es de 9.2 unidades de penalización.

Uno de los componentes que explica principalmente esta diferencia es `days_off`.

Local Search presenta una penalización media de 20.3 en este componente, frente a 12.1 de VNS + Tabu.

La reducción relativa es:

$$
\frac{20.3-12.1}{20.3}\cdot100
=40.39\%
$$

La diferencia de 8.2 unidades en este componente representa aproximadamente el 89.13 % de la mejora neta de la función objetivo entre ambos métodos en la instancia 01.

Además, VNS + Tabu presenta menores penalizaciones en componentes como `working_streaks` y `complete_weekends`.

Sin embargo, no mejora todos los componentes de forma simultánea, dado que su penalización media por asignaciones es ligeramente superior.

Estos resultados ilustran el carácter compensatorio de la función objetivo: una mejora global puede obtenerse mediante reducciones en determinados componentes, incluso cuando otros experimentan pequeños incrementos.

La comparación anterior corresponde específicamente a la instancia 01 y no implica que la misma distribución de mejoras se reproduzca necesariamente en todas las instancias.

### 10.5. Comportamiento de Random Search y Genetic Algorithm

En la instancia 01, Random Search y Genetic Algorithm presentan una penalización media por demanda igual a cero.

Sin embargo, obtienen valores objetivos totales de 634.4 y 527.3, respectivamente.

Las penalizaciones más relevantes se concentran en:

- Número de asignaciones.
- Solicitudes de días libres.
- Organización de los fines de semana.
- Secuencias de trabajo.
- Patrones de turnos no deseados.

Estos resultados muestran que minimizar individualmente un componente no garantiza una solución de elevada calidad global.

Una planificación puede presentar una penalización reducida respecto a la demanda y, simultáneamente, acumular penalizaciones elevadas en otras restricciones blandas.

Por tanto, resulta necesario considerar conjuntamente los diferentes componentes de la función objetivo.

Genetic Algorithm consigue reducir varias de estas penalizaciones respecto a Random Search, lo que contribuye a explicar su mejor comportamiento medio.

No obstante, las reducciones obtenidas resultan insuficientes para alcanzar la calidad de las soluciones generadas por Local Search y VNS + Tabu.

### 10.6. Diferencias entre instancias

La composición de las penalizaciones varía entre las siete instancias.

En las instancias 01–05, las soluciones obtenidas mediante los métodos MILP concentran una parte importante de sus penalizaciones en los componentes de demanda y asignaciones.

En las instancias 06 y 07, adquieren una mayor relevancia otros componentes relacionados con la organización de las secuencias de trabajo y descanso.

Las diferencias observadas sugieren que las características de cada instancia influyen en la distribución de las penalizaciones y en el comportamiento de los algoritmos.

VNS + Tabu consigue mantener valores objetivos reducidos en las siete instancias, mostrando una capacidad favorable para gestionar conjuntamente los diferentes componentes de penalización.

No obstante, el análisis realizado es descriptivo y no permite identificar relaciones causales entre características específicas de las instancias y el rendimiento de los algoritmos.

### 10.7. Implicaciones del análisis de penalizaciones

El análisis de los componentes permite complementar las conclusiones obtenidas mediante las métricas globales.

En particular, pone de manifiesto que:

- Dos soluciones con idéntico valor objetivo pueden presentar diferentes distribuciones de penalizaciones.
- La minimización de un único componente no garantiza una mejora de la calidad global.
- Las estrategias de búsqueda deben considerar las interacciones y compensaciones entre las restricciones blandas.
- La calidad de una planificación no depende únicamente de la satisfacción de la demanda, sino también de la organización de los turnos y de las preferencias del personal.
- El análisis de componentes puede orientar futuras modificaciones de los operadores de búsqueda y de las estrategias de generación de soluciones.

Los resultados detallados se encuentran disponibles en:

- [penalizaciones_por_ejecucion.csv](tablas/penalizaciones_por_ejecucion.csv).
- [penalizaciones_por_instancia.csv](tablas/penalizaciones_por_instancia.csv).

---

## 11. Limitaciones del estudio

Aunque el protocolo experimental permite realizar una comparación sistemática de los algoritmos, existen determinadas limitaciones que deben tenerse en cuenta al interpretar los resultados.

### 11.1. Número y diversidad de instancias

El benchmark está compuesto por siete instancias con dimensiones relativamente similares.

Todas presentan un horizonte de planificación de 28 días, cinco tipos de turno y dos categorías de habilidades profesionales.

Por tanto, los resultados no permiten garantizar que el comportamiento observado se mantenga en instancias de dimensiones considerablemente superiores o con estructuras de restricciones diferentes.

Sería conveniente ampliar el estudio a un conjunto más diverso de instancias para analizar la capacidad de generalización de los algoritmos.

### 11.2. Número de repeticiones

Los métodos MILP se evalúan mediante tres repeticiones por instancia, mientras que los métodos heurísticos y metaheurísticos se evalúan mediante diez.

Aunque esta configuración permite obtener una primera caracterización experimental, el número de observaciones es reducido para realizar afirmaciones concluyentes sobre la distribución de resultados.

Además, el diferente número de repeticiones influye en métricas como la cobertura de instancias y en la probabilidad de alcanzar el mejor valor observado.

### 11.3. Ausencia de contrastes estadísticos inferenciales

El análisis realizado se basa en estadísticos descriptivos, métricas comparativas y representaciones gráficas.

No se han realizado contrastes de hipótesis para determinar si las diferencias observadas entre algoritmos son estadísticamente significativas.

Por tanto, las conclusiones se refieren al comportamiento experimental observado y no constituyen una demostración estadística de superioridad general.

Un estudio posterior podría incorporar contrastes no paramétricos adecuados para comparaciones de algoritmos sobre múltiples instancias, junto con procedimientos de comparación múltiple y medidas del tamaño del efecto.

### 11.4. Ajuste de parámetros

El análisis de sensibilidad se ha realizado sobre dos parámetros, utilizando únicamente tres valores por parámetro y dos instancias.

Además, las instancias empleadas durante el ajuste de parámetros forman parte del benchmark final.

Por tanto, existe una posible dependencia entre el proceso de selección de parámetros y la evaluación posterior.

Los resultados permiten identificar las mejores configuraciones entre las alternativas consideradas, pero no garantizan que los parámetros seleccionados sean globalmente óptimos.

Tampoco se han estudiado interacciones entre diferentes parámetros.

Un procedimiento de ajuste más exhaustivo debería considerar un conjunto más amplio de configuraciones y utilizar instancias independientes para el ajuste y la evaluación final.

### 11.5. Dependencia del presupuesto temporal

Todas las ejecuciones se realizan bajo un presupuesto nominal de 120 segundos.

La clasificación de los algoritmos podría variar si se utilizaran presupuestos temporales diferentes.

En particular, los métodos MILP podrían mejorar sus soluciones o certificar la optimalidad del modelo en las instancias 06 y 07 si dispusieran de un mayor tiempo de resolución.

Del mismo modo, las metaheurísticas podrían presentar comportamientos diferentes bajo presupuestos temporales más reducidos.

Por tanto, las conclusiones deben interpretarse dentro del escenario temporal establecido.

### 11.6. Ausencia de cotas de optimalidad

Los registros experimentales no contienen información suficiente sobre las mejores cotas obtenidas por los solvers.

En consecuencia, no es posible calcular el gap de optimalidad certificado para las soluciones que no disponen de una certificación de optimalidad.

El RPD utilizado en el estudio mide la desviación respecto al mejor valor observado durante el benchmark, no respecto al óptimo global desconocido.

Además, al depender de las referencias observadas, sus valores podrían cambiar si se incorporaran nuevos algoritmos o ejecuciones que mejorasen dichas referencias.

### 11.7. Sensibilidad del RPD

El RPD es una medida relativa cuyo valor depende del denominador utilizado.

Las instancias 06 y 07 presentan valores de referencia especialmente reducidos, lo que produce desviaciones porcentuales elevadas para los algoritmos que obtienen soluciones considerablemente peores.

Por este motivo, estas instancias tienen una influencia importante sobre el RPD medio global.

Para evitar interpretaciones sesgadas, esta métrica se analiza conjuntamente con los valores objetivos absolutos, el ranking medio y las tasas de factibilidad.

### 11.8. Ejecución fallida de SCIP

Una de las ejecuciones de SCIP en la instancia 06 finaliza con estado `TIMEOUT` y no proporciona una solución válida.

Esta ejecución se conserva en el benchmark y se incluye en las métricas de éxito, factibilidad, Hit Rate y tiempo de ejecución.

Sin embargo, no puede incluirse en las estadísticas de calidad de las soluciones.

Como consecuencia, los valores medios de calidad de SCIP en la instancia 06 se calculan a partir de dos ejecuciones válidas, en lugar de tres.

Esta circunstancia debe tenerse en cuenta al interpretar sus resultados.

### 11.9. Interpretación de los estados de HiGHS

El código 99 registrado en seis ejecuciones de HiGHS no ha podido asociarse de forma concluyente a un estado estándar del solver.

Las soluciones obtenidas se consideran válidas porque superan la evaluación común, pero no se les atribuye una certificación de optimalidad.

La interpretación de los resultados de HiGHS debe mantener esta distinción.

### 11.10. Reproducibilidad temporal

La utilización de semillas deterministas y el registro de la versión del código permiten reproducir el diseño experimental.

Sin embargo, las ejecuciones sujetas a límites temporales pueden verse afectadas por factores externos, como la carga del sistema operativo, las características del procesador, la gestión de procesos y el rendimiento del equipo.

Por tanto, repetir el benchmark utilizando las mismas semillas no garantiza obtener exactamente los mismos valores objetivos.

Además, la verificación de las semillas registradas no demuestra por sí sola que todos los componentes internos de los algoritmos utilicen exclusivamente dichas semillas.

La reproducción del análisis estadístico a partir del mismo archivo JSONL sí permite obtener las mismas métricas, siempre que se mantengan las operaciones de análisis y un entorno compatible.

### 11.11. Ausencia de información sobre convergencia

El estudio analiza los valores objetivos finales y los tiempos totales de ejecución.

No se dispone de una trayectoria temporal completa de las soluciones intermedias.

Por tanto, no es posible comparar directamente la velocidad de convergencia, el tiempo necesario para alcanzar una calidad determinada o el beneficio marginal de ampliar el presupuesto temporal.

### 11.12. Comparación de implementaciones concretas

Los resultados corresponden a las implementaciones desarrolladas en el proyecto y a sus configuraciones experimentales.

Por tanto, no deben generalizarse automáticamente a todas las implementaciones posibles de programación lineal entera mixta, búsqueda local, VNS, búsqueda tabú o algoritmos genéticos.

En particular, no se ha realizado un estudio de ablación que permita determinar la contribución individual de los diferentes componentes de VNS + Tabu.

Tampoco se ha realizado una optimización exhaustiva de los parámetros de todos los algoritmos.

---

## 12. Conclusiones

### 12.1. Cumplimiento del protocolo experimental

El benchmark completo ha permitido evaluar siete configuraciones de algoritmos sobre siete instancias del Nurse Rostering Problem, realizando un total de 343 ejecuciones bajo un presupuesto temporal nominal común de 120 segundos.

Las comprobaciones de integridad realizadas confirman la consistencia de los identificadores experimentales, el número de repeticiones, los parámetros registrados, las semillas y la versión del código asociada a los resultados.

Se han obtenido 342 soluciones válidas, lo que representa una tasa global de factibilidad del 99.71 %.

El único fallo observado corresponde a una ejecución de SCIP en la instancia 06.

Por tanto, el protocolo experimental proporciona una base consistente para comparar el comportamiento de los algoritmos bajo las condiciones establecidas.

### 12.2. Rendimiento de los métodos MILP

Los métodos MILP presentan un comportamiento especialmente favorable en las instancias 01–05.

Los tres solvers obtienen los mejores valores observados y declaran la optimalidad del modelo en todas las ejecuciones correspondientes a estas instancias.

Además, finalizan considerablemente antes de alcanzar el límite temporal.

Estos resultados muestran que los métodos exactos resultan especialmente competitivos cuando la formulación matemática puede resolverse dentro de un presupuesto computacional reducido.

Sin embargo, en las instancias 06 y 07, los tres solvers consumen prácticamente todo el tiempo disponible sin certificar la optimalidad del modelo.

En estas instancias, las soluciones obtenidas presentan penalizaciones considerablemente superiores a las de Local Search y VNS + Tabu.

Por tanto, el rendimiento de los métodos MILP depende de la dificultad de resolución de las instancias y del presupuesto temporal disponible.

### 12.3. Rendimiento de VNS + Tabu

VNS + Tabu presenta el mejor comportamiento global en términos de calidad relativa de las soluciones.

Sus principales resultados son:

- RPD medio global del 4.97 %, el menor de los siete algoritmos.
- Tasa de factibilidad del 100 %.
- Cobertura del 100 % de las instancias.
- Mejor valor observado en las siete instancias.
- Mejor valor medio de la función objetivo en las instancias 06 y 07.
- Desviación típica inferior a Local Search en las siete instancias.
- Valores medios inferiores a Local Search en todas las instancias.
- Desviaciones medias inferiores al 1.5 % respecto a los mejores valores observados en las instancias 01–05.

En las instancias 06 y 07, VNS + Tabu reduce la penalización media respecto al mejor método MILP en un 81.53 % y un 78.76 %, respectivamente.

Estos resultados muestran que la estrategia híbrida consigue mantener una calidad competitiva en las instancias en las que los métodos MILP presentan un buen comportamiento y obtener mejoras considerables en aquellas en las que los métodos exactos encuentran mayores dificultades bajo el límite temporal establecido.

Por tanto, VNS + Tabu constituye la alternativa experimental más favorable cuando se prioriza la calidad relativa de las soluciones y la capacidad de mantener un buen rendimiento en el conjunto de instancias.

### 12.4. Rendimiento de Local Search

Local Search obtiene el segundo mejor RPD medio global, con un valor del 33.91 %.

Presenta una tasa de factibilidad del 100 % y obtiene mejores resultados medios que los tres métodos MILP en las instancias 06 y 07.

Estos resultados muestran que una estrategia de búsqueda local puede proporcionar soluciones competitivas bajo restricciones temporales.

No obstante, VNS + Tabu mejora tanto su calidad media como su dispersión absoluta en todas las instancias.

La comparación sugiere que la incorporación de mecanismos adicionales de exploración y memoria resulta favorable en las implementaciones estudiadas, aunque no permite aislar experimentalmente la contribución individual de cada mecanismo.

### 12.5. Rendimiento de Genetic Algorithm y Random Search

Random Search presenta los peores resultados medios en las siete instancias.

Su inclusión permite establecer una referencia experimental para valorar la utilidad de las estrategias de búsqueda más elaboradas.

Genetic Algorithm mejora sistemáticamente los resultados de Random Search, lo que evidencia una mejora respecto a la búsqueda aleatoria.

Sin embargo, ambos métodos presentan penalizaciones considerablemente superiores a las de los métodos MILP, Local Search y VNS + Tabu.

El análisis de penalizaciones muestra que sus principales dificultades se relacionan con la gestión conjunta de las asignaciones, las preferencias del personal y la organización de las secuencias de turnos.

Estos resultados permiten identificar posibles líneas de mejora de la implementación genética, especialmente en la representación de soluciones, los operadores de búsqueda y la incorporación de procedimientos de mejora local.

### 12.6. Importancia de las métricas complementarias

Uno de los resultados más relevantes del estudio es la diferencia entre las clasificaciones obtenidas mediante el RPD medio global y el ranking medio.

CBC obtiene el mejor ranking medio, con un valor de 2.29, mientras que VNS + Tabu obtiene el mejor RPD medio global, con un valor del 4.97 %.

Esta diferencia se explica porque el ranking considera únicamente la posición relativa de los algoritmos, mientras que el RPD tiene en cuenta la magnitud de las diferencias entre soluciones.

De manera similar, los métodos MILP presentan un mayor Hit Rate global, pero VNS + Tabu alcanza una mayor cobertura de instancias.

Por tanto, la evaluación experimental de algoritmos de optimización no debe depender exclusivamente de una única métrica.

La utilización conjunta de medidas de calidad, dispersión, factibilidad, cobertura, tiempo y estado de resolución permite obtener una caracterización más completa del comportamiento de los algoritmos.

### 12.7. Selección del método según el objetivo de optimización

A partir de los resultados obtenidos, pueden establecerse diferentes recomendaciones en función de las necesidades del problema.

| Objetivo | Método experimentalmente favorable |
|---|---|
| Obtener la menor desviación relativa media | VNS + Tabu |
| Mantener una elevada calidad en el conjunto de instancias | VNS + Tabu |
| Alcanzar el mejor valor observado en un conjunto amplio de instancias | VNS + Tabu |
| Obtener una certificación de optimalidad del modelo cuando sea posible | Métodos MILP |
| Obtener el mejor ranking medio | MILP - CBC |
| Reducir el tiempo medio de ejecución observado | MILP - HiGHS |
| Utilizar una estrategia de búsqueda local competitiva | Local Search |

Si el objetivo principal consiste en obtener soluciones de elevada calidad dentro de un presupuesto temporal limitado, VNS + Tabu representa la alternativa más favorable entre los métodos evaluados.

Si el objetivo consiste en certificar la optimalidad del modelo matemático, los métodos MILP presentan una ventaja fundamental que las metaheurísticas no proporcionan por sí mismas.

Por tanto, ambos enfoques deben considerarse complementarios.

### 12.8. Posibles líneas de trabajo futuro

Los resultados obtenidos permiten identificar diferentes líneas de mejora y ampliación del proyecto:

- Evaluar los algoritmos sobre instancias de mayor tamaño y diversidad estructural.
- Incrementar el número de repeticiones experimentales.
- Realizar contrastes estadísticos para analizar la significación de las diferencias observadas.
- Ampliar el análisis de sensibilidad a otros parámetros y estudiar sus interacciones.
- Utilizar instancias independientes para el ajuste de parámetros.
- Evaluar diferentes presupuestos temporales.
- Registrar la evolución temporal de la función objetivo durante la búsqueda.
- Incorporar el registro de cotas de los métodos MILP para calcular gaps de optimalidad.
- Analizar la contribución individual de los mecanismos de VNS y búsqueda tabú mediante estudios de ablación.
- Mejorar los operadores del algoritmo genético mediante estrategias de búsqueda local.
- Estudiar estrategias híbridas que combinen métodos exactos y metaheurísticos.

Una posible extensión especialmente interesante consiste en utilizar soluciones generadas mediante VNS + Tabu como soluciones iniciales para los métodos MILP, siempre que la formulación y el solver permitan incorporar este tipo de información.

Esta estrategia podría combinar la capacidad de las metaheurísticas para obtener soluciones competitivas con la capacidad de los métodos exactos para mejorar las soluciones y proporcionar certificaciones de optimalidad.

Su efectividad debería evaluarse mediante un nuevo estudio experimental.

### 12.9. Conclusión general

El análisis experimental muestra que no existe un único algoritmo que domine simultáneamente todas las métricas consideradas.

Los métodos MILP presentan ventajas importantes en aquellas instancias que pueden resolver dentro del presupuesto temporal, proporcionando soluciones de elevada calidad y certificaciones de optimalidad del modelo.

Sin embargo, su rendimiento relativo disminuye considerablemente en las instancias en las que el proceso de resolución resulta más exigente.

Por otro lado, VNS + Tabu presenta el comportamiento más favorable en términos de calidad relativa global, cobertura y estabilidad observada frente a Local Search.

En particular, consigue aproximarse a los resultados de los métodos MILP en las primeras cinco instancias y superar ampliamente sus resultados en las dos restantes.

Por tanto, bajo las condiciones del benchmark realizado, VNS + Tabu constituye la alternativa recomendada cuando se prioriza la obtención de soluciones de elevada calidad dentro de un presupuesto temporal limitado.

Esta conclusión se restringe a las instancias, implementaciones, parámetros y condiciones experimentales considerados, y no implica una superioridad universal de la metaheurística frente a los métodos exactos.

---

## 13. Organización de los resultados experimentales

### 13.1. Scripts

| Archivo | Descripción |
|---|---|
| `validacion_instancias.py` | Validación de las siete instancias mediante casos de control. |
| `sensibilidad.py` | Ejecución del análisis de sensibilidad de parámetros. |
| `analisis_sensibilidad.py` | Procesamiento estadístico y visualización del análisis de sensibilidad. |
| `analisis_benchmark.py` | Validación, procesamiento estadístico y visualización del benchmark completo. |

### 13.2. Registros experimentales

| Archivo | Contenido |
|---|---|
| `resultados_validacion.csv` | Resultados de los 21 casos de control. |
| `resultados_sensibilidad.jsonl` | Resultados individuales de las 36 ejecuciones del análisis de sensibilidad. |
| `resultados_benchmark.jsonl` | Resultados individuales de las 343 ejecuciones del benchmark. |

Los archivos JSONL originales constituyen la fuente de datos necesaria para reproducir el análisis estadístico sin repetir las ejecuciones experimentales.

### 13.3. Tablas estadísticas

| Archivo | Contenido |
|---|---|
| [benchmark_por_instancia.csv](tablas/benchmark_por_instancia.csv) | Estadísticas descriptivas y métricas comparativas por algoritmo e instancia. |
| [benchmark_global.csv](tablas/benchmark_global.csv) | Métricas comparativas globales de los siete algoritmos. |
| [penalizaciones_por_ejecucion.csv](tablas/penalizaciones_por_ejecucion.csv) | Componentes individuales de penalización de las soluciones válidas. |
| [penalizaciones_por_instancia.csv](tablas/penalizaciones_por_instancia.csv) | Estadísticas de penalización por algoritmo, instancia y componente. |
| [milp_por_ejecucion.csv](tablas/milp_por_ejecucion.csv) | Estados de resolución y resultados individuales de los métodos MILP. |
| [milp_por_instancia.csv](tablas/milp_por_instancia.csv) | Estadísticas de resolución MILP agrupadas por instancia. |
| [milp_tiempos_por_ejecucion.csv](tablas/milp_tiempos_por_ejecucion.csv) | Tiempos individuales de las fases de resolución MILP. |
| [milp_tiempos_por_instancia.csv](tablas/milp_tiempos_por_instancia.csv) | Estadísticas temporales por fase, solver e instancia. |
| [sensibilidad_por_instancia.csv](tablas/sensibilidad_por_instancia.csv) | Estadísticas descriptivas del análisis de sensibilidad. |

### 13.4. Figuras

Todas las figuras se generan en formato PNG y SVG.

El formato PNG facilita su visualización directa, mientras que el formato SVG permite incorporar las representaciones gráficas a documentos y presentaciones manteniendo su calidad vectorial.

| Figura | PNG | SVG |
|---|---|---|
| Mapa de calor del RPD | [PNG](figuras/benchmark_rpd_heatmap.png) | [SVG](figuras/benchmark_rpd_heatmap.svg) |
| Comparación global | [PNG](figuras/benchmark_global_comparison.png) | [SVG](figuras/benchmark_global_comparison.svg) |
| Distribución completa | [PNG](figuras/benchmark_objective_distribution.png) | [SVG](figuras/benchmark_objective_distribution.svg) |
| Distribución ampliada | [PNG](figuras/benchmark_objective_distribution_focused.png) | [SVG](figuras/benchmark_objective_distribution_focused.svg) |
| Tiempos de ejecución | [PNG](figuras/benchmark_execution_times.png) | [SVG](figuras/benchmark_execution_times.svg) |
| Estados de resolución MILP | [PNG](figuras/benchmark_milp_status.png) | [SVG](figuras/benchmark_milp_status.svg) |
| Componentes de penalización | [PNG](figuras/benchmark_penalty_composition.png) | [SVG](figuras/benchmark_penalty_composition.svg) |
| Sensibilidad de Local Search | [PNG](figuras/sensibilidad_metaheuristic.png) | [SVG](figuras/sensibilidad_metaheuristic.svg) |
| Sensibilidad de VNS + Tabu | [PNG](figuras/sensibilidad_vns_tabu.png) | [SVG](figuras/sensibilidad_vns_tabu.svg) |

### 13.5. Documentación complementaria

- [README.md](README.md): instrucciones generales de ejecución y organización del análisis experimental.
- [SENSIBILIDAD.md](SENSIBILIDAD.md): metodología, resultados y selección de parámetros.
- [requirements.txt](requirements.txt): dependencias del entorno experimental.

La separación entre los registros experimentales, los scripts de procesamiento, las tablas estadísticas, las figuras y la documentación permite mantener una estructura organizada, facilitar la revisión de los resultados y reproducir el análisis realizado.