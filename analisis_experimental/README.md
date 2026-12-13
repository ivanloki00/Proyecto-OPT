# Validación y análisis experimental

## 1. Introducción

Este directorio contiene los scripts, registros experimentales, tablas estadísticas, figuras y documentación correspondientes al análisis experimental del Nurse Rostering Problem (NRP).

El objetivo es garantizar una evaluación sistemática, trazable y reproducible de los algoritmos de optimización implementados en el proyecto, utilizando un protocolo experimental común.

El trabajo desarrollado comprende cuatro bloques principales:

- Validación del evaluador común y de las siete instancias experimentales.
- Ejecución del protocolo experimental completo.
- Análisis estadístico y visualización de los resultados.
- Análisis de sensibilidad y selección de parámetros.

La metodología detallada, los resultados y las conclusiones se encuentran disponibles en los siguientes documentos:

| Documento | Descripción |
|---|---|
| [BENCHMARK.md](BENCHMARK.md) | Diseño experimental, métricas, resultados, interpretación y conclusiones del benchmark completo. |
| [SENSIBILIDAD.md](SENSIBILIDAD.md) | Metodología del análisis de sensibilidad y justificación de los parámetros seleccionados. |
| [requirements.txt](requirements.txt) | Dependencias y versiones del entorno experimental. |

---

## 2. Entorno de ejecución

### 2.1. Características del equipo

Los experimentos se realizaron utilizando el siguiente entorno:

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
| Entorno virtual | `.venv` |

Las principales dependencias utilizadas son:

| Dependencia | Versión | Finalidad |
|---|---|---|
| OR-Tools | 9.15.6755 | Resolución de modelos de optimización. |
| NumPy | 2.2.6 | Operaciones numéricas. |
| pandas | 2.3.3 | Procesamiento y análisis de datos experimentales. |
| Matplotlib | 3.10.9 | Generación de figuras. |
| Click | 8.5.1 | Interfaces de línea de comandos. |
| func_timeout | 4.3.5 | Control temporal de ejecuciones. |
| pytest | 9.2.0 | Validación mediante pruebas automatizadas. |

El archivo `requirements.txt` recoge las 28 dependencias instaladas en el entorno virtual utilizado.

### 2.2. Preparación del entorno

Todos los comandos de esta guía deben ejecutarse desde el directorio raíz del repositorio.

Se recomienda utilizar Python 3.10.11 para mantener la máxima compatibilidad con el entorno experimental original.

En Windows, crear un entorno virtual mediante:

```powershell
py -3.10 -m venv .venv
```

Activar el entorno virtual:

```powershell
.\.venv\Scripts\Activate.ps1
```

Actualizar el gestor de paquetes:

```powershell
python -m pip install --upgrade pip
```

Instalar las dependencias:

```powershell
python -m pip install -r analisis_experimental/requirements.txt
```

Comprobar la consistencia del entorno:

```powershell
python -m pip check
```

El resultado esperado es:

```text
No broken requirements found.
```

También puede comprobarse la versión de Python mediante:

```powershell
python --version
```

La instalación mediante `requirements.txt` permite reproducir las versiones de las dependencias utilizadas durante el estudio.

No obstante, el entorno fue verificado en Windows, por lo que su compatibilidad con otros sistemas operativos no ha sido comprobada experimentalmente.

### 2.3. Comprobación de los solvers MILP

El benchmark utiliza tres solvers disponibles mediante OR-Tools:

- SCIP.
- CBC.
- HiGHS.

Antes de ejecutar los experimentos, puede comprobarse su disponibilidad mediante:

```powershell
python -c "from ortools.linear_solver import pywraplp; print({s: pywraplp.Solver.CreateSolver(s) is not None for s in ['SCIP', 'CBC', 'Highs']})"
```

El resultado esperado es:

```text
{'SCIP': True, 'CBC': True, 'Highs': True}
```

Si alguno de los solvers no se encuentra disponible, debe revisarse la instalación de OR-Tools antes de iniciar el benchmark.

---

## 3. Estructura del directorio

El análisis experimental se organiza de la siguiente manera:

```text
analisis_experimental/
├── README.md
├── BENCHMARK.md
├── SENSIBILIDAD.md
├── requirements.txt
│
├── validacion_instancias.py
├── sensibilidad.py
├── analisis_sensibilidad.py
├── analisis_benchmark.py
│
├── resultados_validacion.csv
├── piloto_actualizado.jsonl
├── resultados_sensibilidad.jsonl
├── resultados_benchmark.jsonl
│
├── tablas/
│   ├── sensibilidad_por_instancia.csv
│   ├── benchmark_por_instancia.csv
│   ├── benchmark_global.csv
│   ├── penalizaciones_por_ejecucion.csv
│   ├── penalizaciones_por_instancia.csv
│   ├── milp_por_ejecucion.csv
│   ├── milp_por_instancia.csv
│   ├── milp_tiempos_por_ejecucion.csv
│   └── milp_tiempos_por_instancia.csv
│
└── figuras/
    ├── sensibilidad_metaheuristic.png
    ├── sensibilidad_metaheuristic.svg
    ├── sensibilidad_vns_tabu.png
    ├── sensibilidad_vns_tabu.svg
    ├── benchmark_rpd_heatmap.png
    ├── benchmark_rpd_heatmap.svg
    ├── benchmark_global_comparison.png
    ├── benchmark_global_comparison.svg
    ├── benchmark_objective_distribution.png
    ├── benchmark_objective_distribution.svg
    ├── benchmark_objective_distribution_focused.png
    ├── benchmark_objective_distribution_focused.svg
    ├── benchmark_execution_times.png
    ├── benchmark_execution_times.svg
    ├── benchmark_milp_status.png
    ├── benchmark_milp_status.svg
    ├── benchmark_penalty_composition.png
    └── benchmark_penalty_composition.svg
```

Los archivos de resultados se generan mediante los comandos descritos en los siguientes apartados. Para reproducir únicamente el análisis estadístico, es necesario disponer previamente de los registros JSONL originales.

Los componentes compartidos del proyecto utilizados durante los experimentos se encuentran en el directorio `files/`:

| Archivo | Función |
|---|---|
| `files/protocol.py` | Definición del protocolo experimental, configuraciones, semillas y matriz de ejecuciones. |
| `files/runner.py` | Gestión, ejecución y registro de los experimentos. |
| `files/schedule_evaluator.py` | Evaluación común de la factibilidad y calidad de las planificaciones. |
| `files/milp.py` | Implementación del modelo MILP y su resolución mediante diferentes solvers. |

Las siete instancias utilizadas se encuentran en el directorio `instances/`.

---

## 4. Validación del evaluador común

Antes de realizar los experimentos, se ejecutaron las pruebas unitarias y los casos calculados manualmente del evaluador común.

Para reproducir estas comprobaciones:

```powershell
python -m pytest files/test_schedule_evaluator.py -v
```

```powershell
python -m pytest files/test_schedule_evaluator_hand_cases.py -v
```

Los resultados obtenidos fueron:

| Conjunto de pruebas | Resultado |
|---|---|
| Pruebas unitarias del evaluador | 4 pruebas superadas |
| Casos calculados manualmente | 17 pruebas superadas |
| Subpruebas | 128 subpruebas superadas |
| **Total de pruebas principales** | **21 pruebas superadas** |

Estas pruebas permiten comprobar el comportamiento del evaluador ante diferentes situaciones y contrastar los valores obtenidos con los resultados esperados.

La superación de las pruebas proporciona evidencia de corrección para los casos evaluados, aunque no constituye una demostración exhaustiva de la corrección del evaluador para todas las planificaciones posibles.

---

## 5. Validación de las siete instancias

El script `validacion_instancias.py` genera tres soluciones de control para cada una de las siete instancias experimentales.

### 5.1. Casos de control

| Caso | Descripción | Resultado esperado |
|---|---|---|
| `feasible` | Planificación construida mediante una estrategia voraz que satisface las restricciones obligatorias consideradas. | Solución factible y cero violaciones. |
| `empty` | Planificación sin asignaciones de turnos. | Solución no factible por ausencia de cobertura. |
| `unqualified` | Planificación que contiene una asignación sin la habilidad profesional requerida. | Solución no factible por incumplimiento de habilidades. |

Las soluciones factibles construidas no pretenden ser óptimas. Su finalidad es verificar el comportamiento del evaluador ante casos de control conocidos.

El procedimiento constructivo utilizado tampoco constituye un método general para demostrar la existencia o inexistencia de soluciones factibles.

### 5.2. Ejecución

Desde el directorio raíz del repositorio:

```powershell
python -m analisis_experimental.validacion_instancias
```

El script realiza las siguientes operaciones:

1. Carga las instancias disponibles.
2. Genera las tres planificaciones de control.
3. Evalúa cada planificación mediante el evaluador común.
4. Compara los resultados obtenidos con los esperados.
5. Registra los resultados en formato CSV.

### 5.3. Resultados

Se realizaron 21 comprobaciones, correspondientes a tres casos de control por cada una de las siete instancias.

| Tipo de comprobación | Casos superados |
|---|---:|
| Planificación factible | 7/7 |
| Planificación vacía | 7/7 |
| Asignación sin habilidad requerida | 7/7 |
| **Total** | **21/21** |

Los resultados se almacenan en `resultados_validacion.csv`.

El archivo contiene información sobre:

- Identificador de la instancia.
- Caso de control evaluado.
- Factibilidad obtenida y esperada.
- Número de violaciones obligatorias obtenido y esperado.
- Penalización total.
- Desglose de los componentes de penalización.
- Tiempo de evaluación.
- Resultado de la comprobación.

---

## 6. Protocolo experimental

### 6.1. Configuraciones evaluadas

El protocolo experimental se define en `files/protocol.py`.

Se consideran siete configuraciones correspondientes a tres solvers MILP y cuatro métodos de búsqueda heurística o metaheurística.

| Método | Configuración | Repeticiones por instancia |
|---|---|---:|
| MILP | SCIP | 3 |
| MILP | CBC | 3 |
| MILP | HiGHS | 3 |
| Local Search | `swap_probability = 0.50` | 10 |
| VNS + Tabu | `cand_size = 200` | 10 |
| Random Search | Configuración por defecto | 10 |
| Genetic Algorithm | Configuración por defecto | 10 |

Los parámetros de Local Search y VNS + Tabu fueron seleccionados mediante el análisis de sensibilidad descrito en [SENSIBILIDAD.md](SENSIBILIDAD.md).

### 6.2. Instancias y presupuesto temporal

El benchmark completo utiliza las siete instancias disponibles, identificadas mediante los archivos `01.json` a `07.json`.

Cada ejecución dispone de un presupuesto temporal nominal de 120 segundos.

El número total de ejecuciones es:

| Familia | Ejecuciones |
|---|---:|
| MILP | 63 |
| Métodos heurísticos y metaheurísticos | 280 |
| **Total** | **343** |

El presupuesto temporal nominal acumulado es de 41 160 segundos, equivalentes a 11 horas y 26 minutos.

La duración real puede ser inferior cuando los algoritmos finalizan antes de alcanzar su límite temporal, y puede incluir costes adicionales de gestión de los procesos experimentales.

### 6.3. Semillas

Las semillas experimentales se generan mediante la función `seed_for()` definida en `files/protocol.py`:

```python
def seed_for(instance, rep):
    return BASE_SEED + 1000 * INSTANCES.index(instance) + rep
```

De esta forma, todos los algoritmos utilizan la misma semilla registrada para una determinada combinación de instancia y repetición.

El procedimiento facilita la reproducibilidad del diseño experimental, aunque no garantiza resultados idénticos entre ejecuciones sujetas a restricciones temporales.

---

## 7. Runner experimental

### 7.1. Descripción

El runner experimental se encuentra en `files/runner.py`.

Su finalidad es gestionar la ejecución de los algoritmos utilizando las configuraciones establecidas en el protocolo experimental.

Entre sus principales funciones se encuentran:

- Construcción de la matriz de ejecuciones.
- Selección del algoritmo y su configuración.
- Asignación de las semillas experimentales.
- Ejecución de cada experimento en un proceso independiente.
- Aplicación del presupuesto temporal.
- Registro de la factibilidad y calidad de las soluciones.
- Registro de los tiempos y estados de ejecución.
- Almacenamiento individual de los resultados.
- Continuación de experimentos previamente interrumpidos.

### 7.2. Argumentos disponibles

Los argumentos pueden consultarse mediante:

```powershell
python files/runner.py --help
```

La interfaz disponible es:

```text
usage: runner.py [-h] [--pilot] [--data-dir DATA_DIR] [--out OUT]
```

| Argumento | Descripción |
|---|---|
| `-h`, `--help` | Muestra la ayuda del runner. |
| `--pilot` | Ejecuta el protocolo piloto en lugar del benchmark completo. |
| `--data-dir DATA_DIR` | Especifica el directorio que contiene las instancias. |
| `--out OUT` | Especifica el archivo JSONL de salida. |

Si no se utiliza el argumento `--pilot`, se ejecuta la matriz experimental completa.

### 7.3. Formato de almacenamiento

Los resultados se almacenan mediante JSON Lines (JSONL).

Cada línea contiene un objeto JSON independiente correspondiente a una ejecución experimental.

Los principales campos registrados son:

| Campo | Descripción |
|---|---|
| `run_id` | Identificador único de la ejecución. |
| `method` | Método de optimización utilizado. |
| `config` | Configuración experimental. |
| `params` | Parámetros registrados del algoritmo. |
| `instance` | Instancia evaluada. |
| `repetition` | Índice de repetición, comenzando en cero. |
| `seed` | Semilla experimental. |
| `deadline` | Presupuesto temporal aplicado. |
| `status` | Estado de ejecución registrado por el runner. |
| `feasible` | Indicador de factibilidad de la solución. |
| `objective` | Valor de la función objetivo. |
| `penalties` | Desglose de los componentes de penalización. |
| `elapsed` | Tiempo de ejecución registrado, en segundos. |
| `error` | Información sobre errores, cuando está disponible. |
| `commit` | Identificador de la versión del código registrada. |
| `timestamp` | Marca temporal de la ejecución. |

Los métodos MILP pueden proporcionar adicionalmente:

| Campo | Descripción |
|---|---|
| `solver_limit_seconds` | Límite temporal asignado al solver. |
| `solver_status` | Código de estado devuelto por el solver. |
| `phase_seconds` | Tiempos internos de las fases de resolución. |

Cuando no existe una solución válida, el valor objetivo puede almacenarse como `null`.

### 7.4. Identificación de las ejecuciones

Cada ejecución se identifica mediante una combinación del método, configuración, instancia y repetición.

Por ejemplo:

```text
milp|scip|01.json|0
```

Este identificador corresponde a la primera repetición de SCIP sobre la instancia 01.

El identificador permite distinguir las ejecuciones y detectar resultados previamente registrados.

### 7.5. Continuación de experimentos interrumpidos

El runner guarda cada ejecución individualmente en el archivo JSONL de salida.

Si el proceso se interrumpe, puede ejecutarse nuevamente el mismo comando utilizando el mismo archivo de salida.

El runner identifica las ejecuciones previamente registradas mediante su `run_id` y continúa con las pendientes.

Este mecanismo evita repetir innecesariamente experimentos ya registrados.

No obstante, deben tenerse en cuenta las siguientes consideraciones:

- Una ejecución previamente registrada con un estado de error o timeout puede considerarse completada a efectos de continuación.
- No deben modificarse los parámetros, las semillas, las instancias ni el presupuesto temporal durante la continuación de un mismo experimento.
- El identificador de ejecución no incorpora todos los parámetros ni la versión del código.
- Si se modifica el protocolo experimental, debe utilizarse un nuevo archivo de salida.
- Los resultados del piloto, del análisis de sensibilidad y del benchmark definitivo deben mantenerse separados.

Antes de continuar un experimento interrumpido, debe comprobarse que se conserva la misma configuración experimental.

---

## 8. Protocolo piloto

### 8.1. Finalidad

El protocolo piloto permite comprobar el funcionamiento integrado del runner y de los algoritmos antes de realizar el benchmark completo.

El piloto utiliza las instancias 01 y 06 y realiza una ejecución por cada una de las siete configuraciones.

Por tanto, el número total de ejecuciones es:

```text
7 configuraciones × 2 instancias = 14 ejecuciones
```

### 8.2. Ejecución

Para ejecutar el piloto:

```powershell
python files/runner.py --pilot --data-dir instances --out analisis_experimental/piloto_actualizado.jsonl
```

El archivo de salida debe mantenerse separado del correspondiente al benchmark definitivo.

### 8.3. Resultados

El piloto actualizado completó las 14 ejecuciones previstas.

| Estado | Ejecuciones |
|---|---:|
| `OK` | 12 |
| `NO_SOLUTION` | 2 |
| `TIMEOUT` | 0 |
| **Total** | **14** |

Las dos ejecuciones sin solución corresponden a SCIP y CBC en la instancia 06.

Los resultados permitieron comprobar el funcionamiento integrado del protocolo experimental y detectar diferencias en el comportamiento de los métodos.

La finalidad del piloto es verificar la integración experimental, no obtener conclusiones definitivas sobre la calidad de los algoritmos.

---

## 9. Análisis de sensibilidad

### 9.1. Objetivo

El análisis de sensibilidad permite estudiar la influencia de determinados parámetros sobre el rendimiento de Local Search y VNS + Tabu.

Se evaluaron las siguientes configuraciones:

| Algoritmo | Parámetro | Valores evaluados |
|---|---|---|
| Local Search | `swap_probability` | 0.25, 0.50 y 0.75 |
| VNS + Tabu | `cand_size` | 100, 200 y 400 |

Se utilizaron las instancias 01 y 06, con tres repeticiones por configuración y un presupuesto temporal de 120 segundos por ejecución.

El número total de ejecuciones fue de 36.

### 9.2. Ejecución del estudio

Para ejecutar el análisis de sensibilidad:

```powershell
python -m analisis_experimental.sensibilidad
```

Los resultados se almacenan en:

```text
analisis_experimental/resultados_sensibilidad.jsonl
```

El script incorpora un mecanismo de continuación basado en los identificadores de las ejecuciones previamente registradas.

Si se desea realizar un nuevo estudio con configuraciones diferentes, debe preservarse previamente el archivo de resultados original y evitar reutilizar registros correspondientes a otro diseño experimental.

### 9.3. Procesamiento de resultados

Para generar las estadísticas y figuras del análisis de sensibilidad:

```powershell
python -m analisis_experimental.analisis_sensibilidad
```

Este script utiliza los registros experimentales existentes, por lo que no vuelve a ejecutar los algoritmos.

Se generan los siguientes resultados:

| Archivo | Descripción |
|---|---|
| `tablas/sensibilidad_por_instancia.csv` | Estadísticas descriptivas por configuración e instancia. |
| `figuras/sensibilidad_metaheuristic.png` | Representación gráfica de la sensibilidad de Local Search. |
| `figuras/sensibilidad_metaheuristic.svg` | Versión vectorial de la figura anterior. |
| `figuras/sensibilidad_vns_tabu.png` | Representación gráfica de la sensibilidad de VNS + Tabu. |
| `figuras/sensibilidad_vns_tabu.svg` | Versión vectorial de la figura anterior. |

### 9.4. Configuraciones seleccionadas

Las 36 ejecuciones proporcionaron soluciones válidas.

Las configuraciones seleccionadas fueron:

| Algoritmo | Parámetro | Valor |
|---|---|---:|
| Local Search | `swap_probability` | 0.50 |
| VNS + Tabu | `cand_size` | 200 |

Ambas configuraciones obtuvieron la menor penalización media entre los valores evaluados en las dos instancias consideradas.

Los parámetros seleccionados se incorporaron al protocolo antes de ejecutar el benchmark completo.

La justificación detallada, los resultados estadísticos y las limitaciones del estudio se encuentran disponibles en [SENSIBILIDAD.md](SENSIBILIDAD.md).

---

## 10. Ejecución del benchmark completo

### 10.1. Versión experimental

Las 343 ejecuciones del benchmark registraron el siguiente commit:

```text
9998c7497ce416a3aebbb16667d1bdb6d34a6214
```

Para reproducir las condiciones originales debe utilizarse una versión compatible del código, las mismas instancias y las configuraciones experimentales correspondientes.

El archivo `files/protocol.py` utilizado durante el análisis posterior se comprobó frente al commit experimental, sin observarse diferencias.

### 10.2. Ejecución

Desde el directorio raíz del repositorio:

```powershell
python files/runner.py --data-dir instances --out analisis_experimental/resultados_benchmark.jsonl
```

El benchmark completo realiza 343 ejecuciones.

El presupuesto temporal nominal acumulado es de 11 horas y 26 minutos.

La ejecución original requirió aproximadamente diez horas.

Durante la ejecución se recomienda:

- Mantener el equipo conectado a la alimentación eléctrica.
- Evitar la suspensión automática del sistema.
- Evitar tareas simultáneas que consuman recursos computacionales de forma intensiva.
- No modificar el código ni el protocolo experimental.
- Mantener el mismo archivo de salida si se necesita continuar una ejecución interrumpida.

### 10.3. Resultados originales

| Indicador | Resultado |
|---|---:|
| Instancias evaluadas | 7 |
| Configuraciones experimentales | 7 |
| Ejecuciones previstas | 343 |
| Ejecuciones registradas | 343 |
| Soluciones válidas | 342 |
| Ejecuciones con timeout | 1 |
| Tasa global de factibilidad | 99.71 % |

La única ejecución con timeout corresponde a la tercera repetición de SCIP sobre la instancia 06.

Esta ejecución se conserva como parte de los resultados originales.

No debe eliminarse ni sustituirse únicamente por haber obtenido un resultado desfavorable.

### 10.4. Reproducción sin repetir el benchmark

Si se dispone del archivo original:

```text
analisis_experimental/resultados_benchmark.jsonl
```

no es necesario volver a ejecutar los 343 experimentos para obtener las tablas, figuras y métricas estadísticas.

El análisis puede reproducirse directamente mediante el procedimiento descrito en el siguiente apartado.

---

## 11. Análisis estadístico del benchmark

### 11.1. Ejecución

Para procesar los resultados experimentales:

```powershell
python -m analisis_experimental.analisis_benchmark
```

El script carga el archivo `resultados_benchmark.jsonl` y genera automáticamente las tablas estadísticas y las representaciones gráficas.

No ejecuta nuevamente los algoritmos de optimización.

### 11.2. Validaciones realizadas

Antes de calcular las métricas estadísticas, el script comprueba:

- Existencia del archivo de resultados.
- Número total de ejecuciones.
- Ausencia de identificadores duplicados o ausentes.
- Correspondencia de las instancias experimentales.
- Correspondencia de las configuraciones evaluadas.
- Número e índices de las repeticiones.
- Presupuesto temporal registrado.
- Consistencia del commit experimental.
- Correspondencia de los parámetros registrados.
- Consistencia de las semillas entre algoritmos.
- Correspondencia exacta de las semillas con el protocolo.
- Coherencia entre los estados de ejecución y las soluciones válidas.
- Validez numérica de los valores objetivos y los tiempos.
- Correspondencia entre la función objetivo y la suma de las penalizaciones.
- Consistencia de los tiempos internos disponibles de los métodos MILP.

Estas comprobaciones permiten detectar inconsistencias en los registros experimentales antes de realizar el análisis.

No constituyen una reevaluación independiente de las planificaciones originales, puesto que el análisis se realiza sobre los resultados almacenados por el runner.

### 11.3. Métricas calculadas

El análisis incluye:

| Categoría | Métricas |
|---|---|
| Calidad de las soluciones | Media, mediana, mínimo y máximo de la función objetivo. |
| Dispersión | Desviación típica muestral, cuartiles y rango intercuartílico. |
| Calidad relativa | Relative Percentage Deviation (RPD). |
| Comparación ordinal | Ranking por instancia y ranking medio global. |
| Alcance de referencias | Hit Rate y cobertura de instancias. |
| Factibilidad | Tasas de éxito y obtención de soluciones válidas. |
| Rendimiento temporal | Media, mediana, desviación típica, mínimo y máximo de los tiempos. |
| Penalizaciones | Estadísticos y contribución de los nueve componentes de la función objetivo. |
| Resolución MILP | Estados del solver, soluciones factibles y certificaciones de optimalidad del modelo. |
| Fases MILP | Tiempos de lectura, construcción, resolución y extracción. |

Las métricas de calidad se calculan exclusivamente sobre soluciones válidas.

Las tasas de éxito, factibilidad, Hit Rate y estadísticas generales de tiempo incluyen todas las ejecuciones correspondientes.

El RPD se calcula respecto al mejor valor observado experimentalmente en cada instancia, no respecto a un óptimo global certificado.

### 11.4. Tablas generadas

| Archivo | Dimensiones | Descripción |
|---|---|---|
| `benchmark_por_instancia.csv` | 49 × 29 | Métricas descriptivas y comparativas por algoritmo e instancia. |
| `benchmark_global.csv` | 7 × 23 | Métricas comparativas globales. |
| `penalizaciones_por_ejecucion.csv` | 342 × 15 | Componentes individuales de penalización. |
| `penalizaciones_por_instancia.csv` | 441 × 11 | Estadísticas agrupadas por componente de penalización. |
| `milp_por_ejecucion.csv` | 63 × 14 | Resultados individuales de los métodos MILP. |
| `milp_por_instancia.csv` | 21 × 13 | Estados de resolución MILP por instancia. |
| `milp_tiempos_por_ejecucion.csv` | 62 × 17 | Tiempos internos de las ejecuciones MILP disponibles. |
| `milp_tiempos_por_instancia.csv` | 21 × 20 | Estadísticas temporales de las fases MILP. |

Todas las tablas se almacenan en el directorio `tablas/`.

Las dimensiones indicadas corresponden al número de filas y columnas de los resultados originales.

### 11.5. Figuras generadas

| Figura | Descripción |
|---|---|
| `benchmark_rpd_heatmap` | Mapa de calor del RPD medio por algoritmo e instancia. |
| `benchmark_global_comparison` | Comparación mediante RPD medio global y ranking medio. |
| `benchmark_objective_distribution` | Distribución de los valores objetivos de los siete algoritmos. |
| `benchmark_objective_distribution_focused` | Distribución detallada de los cinco métodos más competitivos. |
| `benchmark_execution_times` | Comparación de los tiempos medios de ejecución. |
| `benchmark_milp_status` | Estados de resolución de los métodos MILP. |
| `benchmark_penalty_composition` | Descomposición de la función objetivo por componentes de penalización. |

Cada figura se genera en dos formatos:

- PNG, para su visualización directa.
- SVG, para su utilización en documentos y presentaciones con calidad vectorial.

Las figuras se almacenan en el directorio `figuras/`.

La ejecución del script genera un total de ocho tablas estadísticas y siete figuras del benchmark, correspondientes a catorce archivos gráficos.

### 11.6. Tratamiento de casos especiales

Durante el análisis se consideran explícitamente las siguientes situaciones:

**Timeout de SCIP**

La tercera repetición de SCIP en la instancia 06 no proporciona una solución válida.

Se conserva en las estadísticas de ejecución y se excluye únicamente de las métricas que requieren un valor objetivo válido.

**Estados de HiGHS**

Seis ejecuciones de HiGHS registran el código de estado 99 y proporcionan soluciones válidas.

Estas soluciones se clasifican como soluciones factibles recuperadas, de acuerdo con el mecanismo de recuperación implementado.

El código 99 no se interpreta como una certificación de optimalidad ni se le atribuye un significado específico no verificado.

**Tiempos internos MILP**

Se dispone de información temporal por fase para 62 de las 63 ejecuciones MILP.

La ejecución correspondiente al timeout de SCIP no contiene esta información y se excluye del análisis específico de tiempos por fase.

**Optimalidad**

Se distingue entre la optimalidad declarada por el solver para el modelo matemático y la calidad de la planificación según el evaluador común.

Los registros disponibles no permiten calcular un gap de optimalidad certificado para las soluciones que carecen de certificación de optimalidad.

---

## 12. Resumen de resultados

Los principales resultados del benchmark son:

| Algoritmo | RPD medio global (%) | Ranking medio | Hit Rate (%) | Cobertura (%) | Factibilidad (%) |
|---|---:|---:|---:|---:|---:|
| VNS + Tabu | 4.97 | 3.14 | 22.86 | 100.00 | 100.00 |
| Local Search | 33.91 | 4.14 | 0.00 | 0.00 | 100.00 |
| MILP - CBC | 139.80 | 2.29 | 71.43 | 71.43 | 100.00 |
| MILP - SCIP | 352.04 | 2.57 | 71.43 | 71.43 | 95.24 |
| MILP - HiGHS | 458.84 | 2.86 | 71.43 | 71.43 | 100.00 |
| Genetic Algorithm | 668.56 | 6.00 | 0.00 | 0.00 | 100.00 |
| Random Search | 854.38 | 7.00 | 0.00 | 0.00 | 100.00 |

![Comparación global de los algoritmos](figuras/benchmark_global_comparison.png)

VNS + Tabu obtiene el menor RPD medio global y alcanza el mejor valor observado en las siete instancias.

Los métodos MILP presentan un comportamiento especialmente favorable en las instancias 01–05, donde declaran la optimalidad del modelo y obtienen los mejores valores observados antes de alcanzar el presupuesto temporal.

En las instancias 06 y 07, VNS + Tabu obtiene soluciones de calidad considerablemente superior a las de los métodos MILP bajo el límite temporal establecido.

CBC obtiene el mejor ranking medio, lo que evidencia la importancia de utilizar diferentes métricas complementarias para comparar los algoritmos.

La interpretación completa de estos resultados, junto con las tablas, figuras y conclusiones, se encuentra disponible en [BENCHMARK.md](BENCHMARK.md).

---

## 13. Guía rápida de reproducción

### 13.1. Reproducir únicamente las tablas y figuras

Este procedimiento es el recomendado cuando se dispone de los registros experimentales originales y no se desea repetir las ejecuciones de los algoritmos.

Preparar el entorno:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r analisis_experimental/requirements.txt
python -m pip check
```

Comprobar que existen los archivos:

```powershell
Test-Path analisis_experimental/resultados_sensibilidad.jsonl
Test-Path analisis_experimental/resultados_benchmark.jsonl
```

Ambos comandos deben devolver `True`.

Generar las tablas y figuras:

```powershell
python -m analisis_experimental.analisis_sensibilidad
python -m analisis_experimental.analisis_benchmark
```

Este procedimiento evita repetir las 379 ejecuciones correspondientes al análisis de sensibilidad y al benchmark completo.

### 13.2. Reproducir el proceso experimental completo

Si se desea repetir todas las fases experimentales, deben conservarse previamente los registros originales.

Es necesario utilizar una versión compatible del código y comprobar que el protocolo contiene las configuraciones correspondientes a cada fase.

El orden general de ejecución es el siguiente:

**Fase 1. Validación del evaluador**

```powershell
python -m pytest files/test_schedule_evaluator.py -v
python -m pytest files/test_schedule_evaluator_hand_cases.py -v
```

**Fase 2. Validación de las instancias**

```powershell
python -m analisis_experimental.validacion_instancias
```

**Fase 3. Protocolo piloto**

```powershell
python files/runner.py --pilot --data-dir instances --out analisis_experimental/piloto_actualizado.jsonl
```

**Fase 4. Análisis de sensibilidad**

```powershell
python -m analisis_experimental.sensibilidad
python -m analisis_experimental.analisis_sensibilidad
```

**Fase 5. Selección de parámetros**

Revisar los resultados del análisis de sensibilidad y establecer en `files/protocol.py` las configuraciones seleccionadas.

Las configuraciones utilizadas en el benchmark original fueron:

```text
Local Search: swap_probability = 0.50
VNS + Tabu: cand_size = 200
```

**Fase 6. Benchmark completo**

```powershell
python files/runner.py --data-dir instances --out analisis_experimental/resultados_benchmark.jsonl
```

**Fase 7. Análisis estadístico**

```powershell
python -m analisis_experimental.analisis_benchmark
```

**Fase 8. Interpretación de resultados**

Consultar las tablas, figuras y documentación generadas.

Los comandos anteriores reproducen el flujo experimental general. No constituyen una reconstrucción exacta de todas las versiones históricas del código utilizadas durante el desarrollo.

Los mecanismos de continuación pueden omitir ejecuciones ya registradas. Por tanto, para realizar un experimento completamente nuevo deben utilizarse archivos de salida nuevos o conservar los originales en una ubicación independiente antes de ejecutar los scripts.

Las tablas y figuras utilizan nombres de salida fijos, por lo que una nueva ejecución de los scripts de análisis puede sustituir los archivos previamente generados.

### 13.3. Coste temporal estimado

| Fase | Ejecuciones | Presupuesto nominal acumulado |
|---|---:|---:|
| Protocolo piloto | 14 | 28 minutos |
| Análisis de sensibilidad | 36 | 72 minutos |
| Benchmark completo | 343 | 11 horas y 26 minutos |
| **Total** | **393** | **13 horas y 6 minutos** |

Los tiempos indicados corresponden a la suma de los presupuestos nominales de las ejecuciones y no incluyen las operaciones adicionales de preparación, validación, almacenamiento y análisis.

La duración real puede ser inferior cuando los algoritmos finalizan antes de alcanzar el presupuesto temporal.

---

## 14. Trazabilidad y reproducibilidad

Para mantener la trazabilidad experimental se recomienda conservar conjuntamente:

- Los archivos JSONL originales.
- El identificador del commit experimental.
- Las configuraciones de parámetros.
- Las instancias utilizadas.
- Las semillas registradas.
- El presupuesto temporal.
- Las características del hardware.
- Las versiones de las dependencias.
- Los scripts de procesamiento estadístico.
- Las tablas y figuras generadas.

Debe distinguirse entre dos niveles de reproducibilidad.

**Reproducción del análisis estadístico**

Consiste en utilizar los mismos registros experimentales y los mismos procedimientos de procesamiento para regenerar las métricas, tablas y figuras.

No requiere repetir las ejecuciones de los algoritmos.

**Repetición de los experimentos**

Consiste en ejecutar nuevamente los algoritmos bajo las mismas configuraciones experimentales.

Debido a la utilización de límites temporales, los resultados pueden verse afectados por las características del hardware, la carga computacional, el sistema operativo y la gestión de procesos.

Por tanto, repetir el benchmark con las mismas semillas no garantiza obtener exactamente los mismos valores objetivos.

Las comprobaciones de integridad realizadas verifican la información registrada, pero no garantizan por sí solas la ausencia de modificaciones no registradas en el código ni el uso interno correcto de todas las semillas.

---

## 15. Limitaciones

El análisis experimental debe interpretarse teniendo en cuenta las siguientes consideraciones:

- Se utilizan siete instancias con dimensiones relativamente similares.
- El número de repeticiones es reducido y diferente entre los métodos MILP y los restantes algoritmos.
- El análisis estadístico es descriptivo y no incluye contrastes de hipótesis.
- El ajuste de parámetros se realiza sobre dos instancias que también forman parte del benchmark final.
- Los resultados dependen del presupuesto temporal de 120 segundos.
- No se dispone de una trayectoria temporal completa de convergencia.
- No se registran las cotas necesarias para calcular gaps de optimalidad certificados.
- El RPD utiliza referencias obtenidas dentro del propio benchmark.
- La interpretación del código 99 de HiGHS permanece limitada a la información verificada.
- Los resultados corresponden a las implementaciones y configuraciones concretas desarrolladas en el proyecto.

Las limitaciones metodológicas se desarrollan con mayor detalle en [BENCHMARK.md](BENCHMARK.md) y [SENSIBILIDAD.md](SENSIBILIDAD.md).

---

## 16. Estado del análisis experimental

| Actividad | Resultado |
|---|---|
| Validación del evaluador común | 21 pruebas principales y 128 subpruebas superadas |
| Validación de las siete instancias | 21/21 casos de control superados |
| Protocolo piloto actualizado | 14/14 ejecuciones registradas |
| Análisis de sensibilidad | 36/36 ejecuciones válidas |
| Selección de parámetros | Completada |
| Benchmark completo | 343/343 ejecuciones registradas |
| Validación de semillas | 343/343 semillas verificadas |
| Soluciones válidas del benchmark | 342/343 |
| Tablas estadísticas | 9 archivos CSV |
| Figuras experimentales | 9 figuras en PNG y SVG |
| Documentación de sensibilidad | SENSIBILIDAD.md |
| Documentación del benchmark | BENCHMARK.md |

El análisis experimental proporciona una comparación sistemática de los algoritmos implementados, permitiendo evaluar su calidad, factibilidad, estabilidad observada y comportamiento temporal bajo un protocolo común.

La separación entre los registros originales, los scripts de procesamiento, los resultados estadísticos y la documentación facilita la revisión del trabajo y la reproducción del análisis.