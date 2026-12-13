"""
Análisis experimental del benchmark definitivo.

Este script procesa los resultados de las 343 ejecuciones experimentales realizadas sobre las siete instancias del
Nurse Rostering Problem.

El objetivo es comparar los métodos de resolución en términos de calidad, estabilidad, fiabilidad y rendimiento computacional.

Los resultados del análisis se exportan mediante tablas CSV y representaciones gráficas en formatos PNG y SVG.

Ejecución desde la raíz del repositorio:
    python -m analisis_experimental.analisis_benchmark
"""

from pathlib import Path
from ortools.linear_solver import pywraplp
from matplotlib.colors import SymLogNorm
from files.protocol import seed_for

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# ============================================================
# 1. CONFIGURACIÓN DE RUTAS
# ============================================================

# Directorio en el que se encuentra el propio script.
BASE_DIR = Path(__file__).resolve().parent

# Archivo que contiene los resultados originales del benchmark.
INPUT_FILE = BASE_DIR / "resultados_benchmark.jsonl"

# Directorios de salida para las tablas y figuras generadas.
TABLES_DIR = BASE_DIR / "tablas"
FIGURES_DIR = BASE_DIR / "figuras"

# Crear los directorios si todavía no existen.
TABLES_DIR.mkdir(exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)

# ============================================================
# 2. CONFIGURACIÓN DEL PROTOCOLO EXPERIMENTAL
# ============================================================

# Nombres descriptivos de los métodos de resolución.
# Cada método se identifica mediante la combinación de su nombre interno y su configuración experimental.
METHOD_NAMES = {
    ("milp", "scip"): "MILP - SCIP",
    ("milp", "cbc"): "MILP - CBC",
    ("milp", "highs"): "MILP - HiGHS",
    ("metaheuristic", "default"): "Local Search",
    ("vns_tabu", "default"): "VNS + Tabu",
    ("random_search", "default"): "Random Search",
    ("genetic", "default"): "Genetic Algorithm",
}

# Número esperado de repeticiones por algoritmo e instancia.
# Los métodos exactos tienen tres repeticiones, mientras que los métodos heurísticos y metaheurísticos tienen diez.
EXPECTED_REPETITIONS = {
    "MILP - SCIP": 3,
    "MILP - CBC": 3,
    "MILP - HiGHS": 3,
    "Local Search": 10,
    "VNS + Tabu": 10,
    "Random Search": 10,
    "Genetic Algorithm": 10,
}

# Instancias incluidas en el benchmark definitivo.
EXPECTED_INSTANCES = [
    f"{i:02d}.json" for i in range(1, 8)
]

# Número total de ejecuciones previstas según el protocolo.
EXPECTED_RUNS = (
    len(EXPECTED_INSTANCES)
    * sum(EXPECTED_REPETITIONS.values())
)

# Presupuesto temporal máximo por ejecución, en segundos.
DEADLINE = 120

# Componentes de penalizacion de la funcion objetivo.
PENALTY_COMPONENTS = [
    "demand",
    "assignments",
    "working_streaks",
    "free_streaks",
    "complete_weekends",
    "same_shift_weekends",
    "unwanted_patterns",
    "days_off",
    "shift_off",
]

# Estados estandar de resolucion de OR-Tools.
SOLVER_STATES = {
    pywraplp.Solver.OPTIMAL: "OPTIMAL",
    pywraplp.Solver.FEASIBLE: "FEASIBLE",
    pywraplp.Solver.INFEASIBLE: "INFEASIBLE",
    pywraplp.Solver.UNBOUNDED: "UNBOUNDED",
    pywraplp.Solver.ABNORMAL: "ABNORMAL",
    pywraplp.Solver.MODEL_INVALID: "MODEL_INVALID",
    pywraplp.Solver.NOT_SOLVED: "NOT_SOLVED",
}

# Fases temporales registradas por los modelos MILP.
MILP_PHASES = [
    "read",
    "build",
    "solve",
    "extract",
    "total",
]

# Orden de representacion de los algoritmos.
ALGORITHM_ORDER = [
    "MILP - SCIP",
    "MILP - CBC",
    "MILP - HiGHS",
    "Local Search",
    "VNS + Tabu",
    "Random Search",
    "Genetic Algorithm",
]

# Paleta de colores comun para todas las figuras.
ALGORITHM_COLORS = {
    "MILP - SCIP": "#355C7D",
    "MILP - CBC": "#5686B3",
    "MILP - HiGHS": "#91B5D4",
    "Local Search": "#D49A45",
    "VNS + Tabu": "#39866A",
    "Random Search": "#A0A4AB",
    "Genetic Algorithm": "#9275B5",
}

# Etiquetas abreviadas para figuras con espacio reducido.
ALGORITHM_SHORT_NAMES = {
    "MILP - SCIP": "SCIP",
    "MILP - CBC": "CBC",
    "MILP - HiGHS": "HiGHS",
    "Local Search": "LS",
    "VNS + Tabu": "VNS",
    "Random Search": "RS",
    "Genetic Algorithm": "GA",
}

# Configuracion visual de los estados de resolucion MILP.
MILP_STATE_STYLES = {
    "solver_optimal": {
        "label": "Solver optimal",
        "color": "#39866A",
    },
    "solver_feasible": {
        "label": "Feasible",
        "color": "#5686B3",
    },
    "recovered_feasible": {
        "label": "Recovered feasible",
        "color": "#D49A45",
    },
    "valid_uncertified": {
        "label": "Valid uncertified",
        "color": "#A0A4AB",
    },
    "no_valid_solution": {
        "label": "No valid solution",
        "color": "#C44747",
    },
}

# Configuracion visual de los componentes de penalizacion.
PENALTY_STYLES = {
    "demand": {
        "label": "Demand",
        "color": "#355C7D",
    },
    "assignments": {
        "label": "Assignments",
        "color": "#D49A45",
    },
    "working_streaks": {
        "label": "Working streaks",
        "color": "#9275B5",
    },
    "free_streaks": {
        "label": "Free streaks",
        "color": "#91B5D4",
    },
    "complete_weekends": {
        "label": "Complete weekends",
        "color": "#39866A",
    },
    "same_shift_weekends": {
        "label": "Same shift weekends",
        "color": "#76B7B2",
    },
    "unwanted_patterns": {
        "label": "Unwanted patterns",
        "color": "#B07D62",
    },
    "days_off": {
        "label": "Days off",
        "color": "#C65B62",
    },
    "shift_off": {
        "label": "Shift off",
        "color": "#A0A4AB",
    },
}

# ============================================================
# 3. CARGA DE LOS RESULTADOS EXPERIMENTALES
# ============================================================

def load_results():
    """
    Carga los resultados del benchmark definitivo y asigna un nombre descriptivo a cada método de resolución.

    Returns
    -------
    pd.DataFrame
        DataFrame con los resultados originales del benchmark y una columna adicional que identifica cada algoritmo.

    Raises
    ------
    FileNotFoundError
        Si no existe el archivo de resultados experimentales.

    ValueError
        Si se encuentra un método o configuración desconocidos.
    """

    # Comprobar que existe el archivo de entrada.
    if not INPUT_FILE.is_file():
        raise FileNotFoundError(
            f"No se encuentra el archivo: {INPUT_FILE}"
        )

    # Cargar los resultados experimentales en un DataFrame.
    # El formato JSONL almacena una ejecución por línea.
    df = pd.read_json(INPUT_FILE, lines=True)

    # Asignar un nombre descriptivo a cada algoritmo mediante la combinación de las columnas method y config.
    df["algorithm"] = [
        METHOD_NAMES.get((method, config))
        for method, config in zip(df["method"], df["config"])
    ]

    # Comprobar que todos los métodos y configuraciones están contemplados en el protocolo experimental.
    if df["algorithm"].isna().any():
        raise ValueError(
            "Se han encontrado metodos o configuraciones desconocidos."
        )

    return df

# ============================================================
# 4. VALIDACIÓN DE LOS RESULTADOS EXPERIMENTALES
# ============================================================

def validate_results(df):
    """
    Comprueba que los resultados del benchmark cumplen con el diseño experimental establecido.

    Se verifica la integridad de la matriz experimental, la ausencia de duplicados, el número de repeticiones,
    las semillas, el presupuesto temporal y la versión del código utilizada.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados experimentales cargados mediante load_results().

    Raises
    ------
    ValueError
        Si se detecta alguna inconsistencia respecto al protocolo experimental.
    """

    # --------------------------------------------------------
    # 4.1. Número total de ejecuciones
    # --------------------------------------------------------

    if len(df) != EXPECTED_RUNS:
        raise ValueError(
            f"Se esperaban {EXPECTED_RUNS} ejecuciones, "
            f"pero se han encontrado {len(df)}."
        )

    # --------------------------------------------------------
    # 4.2. Identificadores de ejecución
    # --------------------------------------------------------

    # Comprobar que todas las ejecuciones tienen identificador.
    if df["run_id"].isna().any():
        raise ValueError("Existen ejecuciones sin identificador.")

    # Cada ejecución debe tener un identificador único.
    if df["run_id"].duplicated().any():
        raise ValueError("Existen ejecuciones duplicadas.")

    # --------------------------------------------------------
    # 4.3. Instancias del benchmark
    # --------------------------------------------------------

    # Comparar las instancias registradas con las previstas.
    if set(df["instance"]) != set(EXPECTED_INSTANCES):
        raise ValueError(
            "Las instancias no coinciden con el protocolo."
        )

    # --------------------------------------------------------
    # 4.4. Presupuesto temporal
    # --------------------------------------------------------

    # Todas las ejecuciones deben disponer del mismo presupuesto temporal para garantizar una comparación
    # bajo las mismas condiciones experimentales.
    if not df["deadline"].eq(DEADLINE).all():
        raise ValueError(
            "Existen presupuestos temporales incorrectos."
        )

    # --------------------------------------------------------
    # 4.5. Versión del código
    # --------------------------------------------------------

    # Comprobar que todas las ejecuciones registran un mismo identificador de commit.
    if df["commit"].isna().any() or df["commit"].nunique() != 1:
        raise ValueError(
            "Las ejecuciones no registran un unico commit valido."
        )

    # --------------------------------------------------------
    # 4.6. Integridad de la matriz experimental
    # --------------------------------------------------------

    # Recorrer todas las combinaciones previstas de algoritmo e instancia.
    for algorithm, repetitions in EXPECTED_REPETITIONS.items():

        for instance in EXPECTED_INSTANCES:

            # Seleccionar las ejecuciones correspondientes a la combinación actual.
            subset = df[
                (df["algorithm"] == algorithm)
                & (df["instance"] == instance)
            ]

            # Comprobar el número de repeticiones registradas.
            if len(subset) != repetitions:
                raise ValueError(
                    f"Numero de repeticiones incorrecto: "
                    f"{algorithm}, {instance}."
                )

            # Comprobar que están presentes todos los índices de repetición previstos, sin omisiones.
            expected_indices = set(range(repetitions))

            if set(subset["repetition"]) != expected_indices:
                raise ValueError(
                    f"Indices de repeticion incorrectos: "
                    f"{algorithm}, {instance}."
                )

        # --------------------------------------------------------
    # 4.7. Validacion de las semillas experimentales
    # --------------------------------------------------------

    # Comprobar que todas las ejecuciones tienen
    # una semilla registrada.
    if df["seed"].isna().any():
        raise ValueError(
            "Existen ejecuciones sin semilla registrada."
        )

    # Comprobar que todos los algoritmos utilizan
    # la misma semilla para una determinada combinacion
    # de instancia y repeticion.
    seed_counts = (
        df.groupby(["instance", "repetition"])["seed"]
        .nunique()
    )

    if not seed_counts.eq(1).all():
        raise ValueError(
            "Existen semillas inconsistentes entre algoritmos."
        )

    # Calcular las semillas esperadas utilizando directamente
    # la funcion definida en el protocolo experimental.
    expected_seeds = pd.Series(
        [
            seed_for(instance, repetition)
            for instance, repetition in zip(
                df["instance"],
                df["repetition"],
            )
        ],
        index=df.index,
    )

    # Identificar las ejecuciones cuya semilla registrada
    # no coincide con la establecida en el protocolo.
    incorrect_seeds = df["seed"].ne(expected_seeds)

    # Mostrar las ejecuciones incorrectas en caso de error.
    if incorrect_seeds.any():

        mismatches = df.loc[
            incorrect_seeds,
            [
                "run_id",
                "instance",
                "repetition",
                "seed",
            ],
        ].copy()

        mismatches["expected_seed"] = expected_seeds.loc[
            incorrect_seeds
        ]

        raise ValueError(
            "Existen semillas que no coinciden con "
            "el protocolo experimental:\n"
            + mismatches.to_string(index=False)
        )

    print(
        f"Semillas verificadas segun el protocolo: "
        f"{len(df)}/{len(df)}"
    )

    # --------------------------------------------------------
    # 4.8. Parámetros experimentales
    # --------------------------------------------------------

    # Parámetros seleccionados mediante el análisis de sensibilidad y configuraciones de los solvers MILP.
    expected_params = {
        "Local Search": {"swap_probability": 0.50},
        "VNS + Tabu": {"cand_size": 200},
        "MILP - SCIP": {"solver_type": "SCIP"},
        "MILP - CBC": {"solver_type": "CBC"},
        "MILP - HiGHS": {"solver_type": "Highs"},
    }

    # Comprobar que todas las ejecuciones de cada algoritmo han utilizado los parámetros experimentales previstos.
    for algorithm, params in expected_params.items():

        subset = df[df["algorithm"] == algorithm]

        for run_id, actual_params in zip(
            subset["run_id"],
            subset["params"],
        ):

            # Comprobar que los parámetros están almacenados correctamente mediante un diccionario.
            if not isinstance(actual_params, dict):
                raise ValueError(
                    f"Formato de parametros incorrecto: {run_id}."
                )

            # Verificar individualmente cada parámetro esperado.
            for parameter, expected_value in params.items():

                if actual_params.get(parameter) != expected_value:
                    raise ValueError(
                        f"Parametro incorrecto en {run_id}: "
                        f"{parameter}."
                    )

    # --------------------------------------------------------
    # 4.9. Calidad y factibilidad de las soluciones
    # --------------------------------------------------------

    # Identificar las ejecuciones finalizadas correctamente.
    df["successful"] = df["status"].eq("OK")

    # Identificar las ejecuciones que han generado una solución válida para el problema de optimización.
    df["valid_solution"] = (
        df["successful"]
        & df["feasible"].eq(True)
        & np.isfinite(df["objective"])
    )

    # Comprobar que todas las ejecuciones declaradas exitosas disponen de una solución factible y un objetivo finito.
    if (df["successful"] & ~df["valid_solution"]).any():
        raise ValueError(
            "Existen ejecuciones OK sin una solucion valida."
        )

    # Las penalizaciones de nuestro problema no pueden tomar valores negativos.
    if (df.loc[df["valid_solution"], "objective"] < 0).any():
        raise ValueError(
            "Existen valores objetivo negativos."
        )

    # Comprobar que los tiempos de ejecución registrados son finitos y no negativos.
    if (
        not np.isfinite(df["elapsed"]).all()
        or df["elapsed"].lt(0).any()
    ):
        raise ValueError(
            "Existen tiempos de ejecucion incorrectos."
        )


# ============================================================
# 5. ESTADÍSTICAS DESCRIPTIVAS
# ============================================================

# ------------------------------------------------------------
# 5.1. Estadísticas de fiabilidad y tiempo
# ------------------------------------------------------------

def calculate_execution_statistics(df):
    """
    Calcula las estadísticas de fiabilidad y rendimiento temporal para cada combinación de algoritmo e instancia.

    Se utilizan todas las ejecuciones registradas, incluyendo aquellas que no han generado una solución válida.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados experimentales previamente validados.

    Returns
    -------
    pd.DataFrame
        Estadísticas de ejecución, fiabilidad y tiempo agrupadas por algoritmo e instancia.
    """

    # Agrupar las ejecuciones por algoritmo e instancia.
    execution_stats = (
        df.groupby(["algorithm", "instance"])
        .agg(
            # Número total de ejecuciones registradas.
            executions=("run_id", "count"),

            # Número de ejecuciones finalizadas correctamente.
            successful_runs=("successful", "sum"),

            # Número de ejecuciones con soluciones válidas.
            valid_solutions=("valid_solution", "sum"),

            # Medidas de tendencia central del tiempo.
            mean_time=("elapsed", "mean"),
            median_time=("elapsed", "median"),

            # Medida de dispersión del tiempo de ejecución.
            std_time=("elapsed", "std"),

            # Valores extremos del tiempo de ejecución.
            min_time=("elapsed", "min"),
            max_time=("elapsed", "max"),
        )
        .reset_index()
    )

    # Calcular la tasa de éxito de cada algoritmo e instancia.
    execution_stats["success_rate"] = (
        execution_stats["successful_runs"]
        / execution_stats["executions"]
        * 100
    )

    # Calcular el porcentaje de ejecuciones que han generado una solución válida para el problema de optimización.
    execution_stats["valid_rate"] = (
        execution_stats["valid_solutions"]
        / execution_stats["executions"]
        * 100
    )

    return execution_stats

# ------------------------------------------------------------
# 5.2. Estadísticas de calidad y estabilidad
# ------------------------------------------------------------

def calculate_quality_statistics(df):
    """
    Calcula las estadísticas de calidad y estabilidad de las soluciones para cada combinación de algoritmo e instancia.

    Únicamente se consideran las ejecuciones exitosas que han generado soluciones factibles con un valor objetivo
    finito.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados experimentales previamente validados.

    Returns
    -------
    pd.DataFrame
        Estadísticas descriptivas de la función objetivo agrupadas por algoritmo e instancia.
    """

    # Seleccionar únicamente las ejecuciones que han generado soluciones válidas para el problema de optimización.
    valid_df = df[df["valid_solution"]].copy()

    # Agrupar las soluciones válidas por algoritmo e instancia.
    quality_stats = (
        valid_df.groupby(["algorithm", "instance"])
        .agg(
            # Medidas de tendencia central.
            mean=("objective", "mean"),
            median=("objective", "median"),

            # Desviación típica muestral (ddof=1).
            std=("objective", "std"),

            # Mejor y peor valor objetivo observado.
            minimum=("objective", "min"),
            maximum=("objective", "max"),

            # Primer y tercer cuartil de la distribución.
            q1=("objective", lambda x: x.quantile(0.25)),
            q3=("objective", lambda x: x.quantile(0.75)),
        )
        .reset_index()
    )

    # Calcular el rango intercuartílico como medida adicional de dispersión de los valores objetivo.
    quality_stats["iqr"] = (
        quality_stats["q3"] - quality_stats["q1"]
    )

    # Ordenar los resultados por instancia y penalización media.
    # Al tratarse de un problema de minimización, los algoritmos con menor penalización media aparecen primero.
    quality_stats = (
        quality_stats.sort_values(
            ["instance", "mean", "algorithm"]
        )
        .reset_index(drop=True)
    )

    return quality_stats

# ------------------------------------------------------------
# 5.3. Integración de las estadísticas descriptivas
# ------------------------------------------------------------

def calculate_instance_statistics(df):
    """
    Integra las estadísticas de ejecución y calidad para cada combinación de algoritmo e instancia.

    La tabla resultante contiene información sobre la calidad de las soluciones, su estabilidad, la fiabilidad de los
    algoritmos y su rendimiento temporal.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados experimentales previamente validados.

    Returns
    -------
    pd.DataFrame
        Tabla completa de estadísticas descriptivas por algoritmo e instancia.
    """

    # Calcular las estadísticas de fiabilidad y tiempo utilizando todas las ejecuciones registradas.
    execution_stats = calculate_execution_statistics(df)

    # Calcular las estadísticas de calidad y estabilidad utilizando únicamente las soluciones válidas.
    quality_stats = calculate_quality_statistics(df)

    # Integrar ambas tablas mediante las columnas que identifican cada grupo experimental.
    summary = execution_stats.merge(
        quality_stats,
        on=["algorithm", "instance"],
        how="left",
        validate="one_to_one",
    )

    # Ordenar los resultados por instancia y penalización media ascendente, dado que el problema es de minimización.
    summary = (
        summary.sort_values(
            ["instance", "mean", "algorithm"]
        )
        .reset_index(drop=True)
    )

    return summary

# ============================================================
# 6. COMPARACIÓN GLOBAL DE ALGORITMOS
# ============================================================

# ------------------------------------------------------------
# 6.1. Relative Percentage Deviation (RPD)
# ------------------------------------------------------------

def calculate_rpd(df):
    """
    Calcula la desviación porcentual relativa (RPD) de cada solución válida respecto al mejor valor objetivo observado
    para su correspondiente instancia.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados experimentales previamente validados.

    Returns
    -------
    pd.DataFrame
        Ejecuciones válidas con el mejor valor objetivo observado por instancia y su correspondiente RPD.

    Raises
    ------
    ValueError
        Si algún valor de referencia es menor o igual a cero, ya que impediría aplicar la fórmula convencional.
    """

    # Seleccionar únicamente las ejecuciones que han generado soluciones válidas.
    valid_df = df[df["valid_solution"]].copy()

    # Obtener el mejor valor objetivo observado por instancia considerando todos los algoritmos y repeticiones.
    valid_df["best_known"] = (
        valid_df.groupby("instance")["objective"]
        .transform("min")
    )

    # Comprobar que los valores de referencia son positivos para evitar divisiones entre cero.
    if valid_df["best_known"].le(0).any():
        raise ValueError(
            "El RPD requiere valores de referencia positivos."
        )

    # Calcular la desviación porcentual relativa de cada solución respecto a su valor de referencia.
    valid_df["rpd"] = (
        (valid_df["objective"] - valid_df["best_known"])
        / valid_df["best_known"]
        * 100
    )

    return valid_df

# ------------------------------------------------------------
# 6.1.7. Estadísticas del RPD por algoritmo e instancia
# ------------------------------------------------------------

def calculate_rpd_statistics(rpd_df):
    """
    Calcula las estadísticas descriptivas del RPD para cada combinación de algoritmo e instancia.

    Parameters
    ----------
    rpd_df : pd.DataFrame
        Ejecuciones válidas con su valor objetivo de referencia y su desviación porcentual relativa.

    Returns
    -------
    pd.DataFrame
        Estadísticas del rendimiento relativo agrupadas por algoritmo e instancia.
    """

    # Agrupar las ejecuciones válidas por algoritmo e instancia.
    rpd_stats = (
        rpd_df.groupby(["algorithm", "instance"])
        .agg(
            # Valor objetivo de referencia de la instancia.
            best_known=("best_known", "first"),

            # Medidas de tendencia central del RPD.
            mean_rpd=("rpd", "mean"),
            median_rpd=("rpd", "median"),

            # Medida de dispersión del RPD.
            std_rpd=("rpd", "std"),

            # Mejor y peor desviación relativa observada.
            min_rpd=("rpd", "min"),
            max_rpd=("rpd", "max"),
        )
        .reset_index()
    )

    # Ordenar los algoritmos de menor a mayor RPD medio dentro de cada instancia.
    rpd_stats = (
        rpd_stats.sort_values(
            ["instance", "mean_rpd", "algorithm"]
        )
        .reset_index(drop=True)
    )

    return rpd_stats

# ------------------------------------------------------------
# 6.1.8. Rendimiento relativo global por algoritmo
# ------------------------------------------------------------

def calculate_global_rpd(rpd_stats):
    """
    Calcula el rendimiento relativo global de cada algoritmo considerando las estadísticas del RPD por instancia.

    Todas las instancias reciben el mismo peso, independientemente del número de ejecuciones válidas.

    Parameters
    ----------
    rpd_stats : pd.DataFrame
        Estadísticas del RPD agrupadas por algoritmo e instancia.

    Returns
    -------
    pd.DataFrame
        Estadísticas globales del rendimiento relativo de cada algoritmo.

    Raises
    ------
    ValueError
        Si algún algoritmo no dispone de resultados para todas las instancias experimentales.
    """

    # Agrupar las estadísticas por algoritmo.
    global_rpd = (
        rpd_stats.groupby("algorithm")
        .agg(
            # Número de instancias evaluadas.
            instances=("instance", "nunique"),

            # Medidas de tendencia central del rendimiento.
            global_mean_rpd=("mean_rpd", "mean"),
            global_median_rpd=("mean_rpd", "median"),

            # Variabilidad del rendimiento entre instancias.
            global_std_rpd=("mean_rpd", "std"),

            # Mejor y peor rendimiento medio por instancia.
            best_instance_rpd=("mean_rpd", "min"),
            worst_instance_rpd=("mean_rpd", "max"),
        )
        .reset_index()
    )

    # Comprobar que todos los algoritmos disponen de resultados válidos para las siete instancias.
    if not global_rpd["instances"].eq(
        len(EXPECTED_INSTANCES)
    ).all():
        raise ValueError(
            "Existen algoritmos sin resultados para "
            "todas las instancias."
        )

    # Ordenar los algoritmos de menor a mayor RPD global.
    global_rpd = (
        global_rpd.sort_values(
            ["global_mean_rpd", "algorithm"]
        )
        .reset_index(drop=True)
    )

    return global_rpd

# ------------------------------------------------------------
# 6.2. Ranking de algoritmos por instancia
# ------------------------------------------------------------

def calculate_instance_ranking(summary):
    """
    Calcula la posición relativa de cada algoritmo dentro de cada instancia experimental.

    Los algoritmos se ordenan según su penalización media.
    En caso de empate, se asigna la media de las posiciones correspondientes.

    Parameters
    ----------
    summary : pd.DataFrame
        Estadísticas descriptivas por algoritmo e instancia.

    Returns
    -------
    pd.DataFrame
        Ranking de los algoritmos para cada instancia.
    """

    # Seleccionar las variables necesarias para calcular la posición relativa de cada algoritmo.
    ranking = summary[
        ["algorithm", "instance", "mean"]
    ].copy()

    # Calcular el ranking dentro de cada instancia.
    # Al tratarse de un problema de minimización, las penalizaciones menores reciben mejores posiciones.
    ranking["rank"] = (
        ranking.groupby("instance")["mean"]
        .rank(
            method="average",
            ascending=True,
        )
    )

    # Ordenar los resultados por instancia y posición.
    ranking = (
        ranking.sort_values(
            ["instance", "rank", "algorithm"]
        )
        .reset_index(drop=True)
    )

    return ranking

# ------------------------------------------------------------
# 6.2.7. Ranking medio global
# ------------------------------------------------------------

def calculate_global_ranking(ranking):
    """
    Calcula el ranking medio global de cada algoritmo considerando sus posiciones en las distintas instancias.

    Todas las instancias reciben el mismo peso en el cálculo de las estadísticas globales.

    Parameters
    ----------
    ranking : pd.DataFrame
        Posiciones de los algoritmos por instancia.

    Returns
    -------
    pd.DataFrame
        Estadísticas globales de las posiciones obtenidas por cada algoritmo.

    Raises
    ------
    ValueError
        Si algún algoritmo no dispone de una posición válida para todas las instancias experimentales.
    """

    # Comprobar que todas las posiciones son válidas.
    if ranking["rank"].isna().any():
        raise ValueError(
            "Existen posiciones no validas en el ranking."
        )

    # Agrupar las posiciones obtenidas por cada algoritmo.
    global_ranking = (
        ranking.groupby("algorithm")
        .agg(
            # Número de instancias evaluadas.
            instances=("instance", "nunique"),

            # Medidas de tendencia central.
            mean_rank=("rank", "mean"),
            median_rank=("rank", "median"),

            # Variabilidad de las posiciones entre instancias.
            std_rank=("rank", "std"),

            # Mejor y peor posición obtenida.
            best_rank=("rank", "min"),
            worst_rank=("rank", "max"),
        )
        .reset_index()
    )

    # Comprobar que todos los algoritmos han sido evaluados en las siete instancias experimentales.
    if not global_ranking["instances"].eq(
        len(EXPECTED_INSTANCES)
    ).all():
        raise ValueError(
            "Existen algoritmos con rankings incompletos."
        )

    # Ordenar los algoritmos de menor a mayor posición media.
    global_ranking = (
        global_ranking.sort_values(
            ["mean_rank", "algorithm"]
        )
        .reset_index(drop=True)
    )

    return global_ranking

# ------------------------------------------------------------
# 6.3. Tasa de alcance de la mejor solución
# ------------------------------------------------------------

def calculate_hit_rate(df, rpd_df):
    """
    Calcula la frecuencia con la que cada algoritmo alcanza el mejor valor objetivo observado en cada instancia.

    Las ejecuciones fallidas se incluyen en el denominador, pero no se contabilizan como aciertos.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados completos del benchmark previamente validados.

    rpd_df : pd.DataFrame
        Ejecuciones válidas con su correspondiente valor objetivo de referencia y RPD.

    Returns
    -------
    pd.DataFrame
        Tasa de alcance de la mejor solución observada por algoritmo e instancia.
    """

    # Obtener el mejor valor objetivo observado para cada instancia experimental.
    best_values = (
        rpd_df.groupby("instance")["best_known"]
        .first()
    )

    # Crear una copia para no modificar los resultados originales del benchmark.
    hit_df = df.copy()

    # Asignar a cada ejecución el valor de referencia correspondiente a su instancia.
    hit_df["best_known"] = (
        hit_df["instance"].map(best_values)
    )

    # Identificar las ejecuciones válidas que alcanzan exactamente el mejor valor objetivo observado.
    hit_df["hit"] = (
        hit_df["valid_solution"]
        & hit_df["objective"].eq(hit_df["best_known"])
    )

    # Agrupar las ejecuciones por algoritmo e instancia.
    hit_stats = (
        hit_df.groupby(["algorithm", "instance"])
        .agg(
            executions=("run_id", "count"),
            valid_solutions=("valid_solution", "sum"),
            best_known=("best_known", "first"),
            hits=("hit", "sum"),
        )
        .reset_index()
    )

    # Calcular el porcentaje de ejecuciones que alcanzan el mejor valor objetivo observado.
    hit_stats["hit_rate"] = (
        hit_stats["hits"]
        / hit_stats["executions"]
        * 100
    )

    # Ordenar los algoritmos de mayor a menor tasa de alcance dentro de cada instancia.
    hit_stats = (
        hit_stats.sort_values(
            ["instance", "hit_rate", "algorithm"],
            ascending=[True, False, True],
        )
        .reset_index(drop=True)
    )

    return hit_stats

# ------------------------------------------------------------
# 6.3.7. Tasa de alcance global
# ------------------------------------------------------------

def calculate_global_hit_rate(hit_stats):
    """
    Calcula la tasa de alcance global y la cobertura de mejores soluciones de cada algoritmo.

    La tasa de alcance considera todas las ejecuciones, incluyendo aquellas que no han generado soluciones
    validas.

    Parameters
    ----------
    hit_stats : pd.DataFrame
        Estadisticas de alcance de la mejor solucion por algoritmo e instancia.

    Returns
    -------
    pd.DataFrame
        Estadisticas globales de alcance y cobertura de cada algoritmo.
    """

    # Agrupar las estadisticas por algoritmo.
    global_hit = (
        hit_stats.groupby("algorithm")
        .agg(
            # Numero de instancias evaluadas.
            instances=("instance", "nunique"),

            # Numero total de ejecuciones.
            executions=("executions", "sum"),

            # Numero total de soluciones validas.
            valid_solutions=("valid_solutions", "sum"),

            # Numero total de mejores soluciones alcanzadas.
            hits=("hits", "sum"),

            # Numero de instancias en las que se alcanza al menos una vez el mejor valor observado.
            instances_with_hit=(
                "hits",
                lambda x: x.gt(0).sum()
            ),
        )
        .reset_index()
    )

    # Calcular la tasa de alcance global considerando todas las ejecuciones experimentales.
    global_hit["global_hit_rate"] = (
        global_hit["hits"]
        / global_hit["executions"]
        * 100
    )

    # Calcular el porcentaje de instancias en las que se alcanza al menos una vez la mejor solucion.
    global_hit["instance_coverage"] = (
        global_hit["instances_with_hit"]
        / global_hit["instances"]
        * 100
    )

    # Ordenar los algoritmos de mayor a menor tasa de alcance global.
    global_hit = (
        global_hit.sort_values(
            ["global_hit_rate", "algorithm"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )

    return global_hit

# ------------------------------------------------------------
# 6.4. Integración de las métricas comparativas
# ------------------------------------------------------------

# 6.4.1. Tabla definitiva por algoritmo e instancia

def combine_instance_metrics(
    summary,
    rpd_stats,
    ranking,
    hit_stats,
):
    """
    Integra las estadísticas descriptivas y las métricas comparativas por algoritmo e instancia.

    Parameters
    ----------
    summary : pd.DataFrame
        Estadísticas descriptivas de ejecución y calidad.

    rpd_stats : pd.DataFrame
        Estadísticas del rendimiento relativo por instancia.

    ranking : pd.DataFrame
        Posiciones relativas de los algoritmos por instancia.

    hit_stats : pd.DataFrame
        Estadísticas de alcance de la mejor solución.

    Returns
    -------
    pd.DataFrame
        Tabla completa de resultados experimentales por algoritmo e instancia.
    """

    # Definir las columnas que identifican de forma única cada grupo experimental.
    keys = ["algorithm", "instance"]

    # Incorporar las estadísticas del rendimiento relativo.
    combined = summary.merge(
        rpd_stats,
        on=keys,
        how="left",
        validate="one_to_one",
    )

    # Incorporar únicamente la posición relativa, evitando duplicar la penalización media.
    combined = combined.merge(
        ranking[keys + ["rank"]],
        on=keys,
        how="left",
        validate="one_to_one",
    )

    # Incorporar las métricas de alcance, evitando duplicar el número de ejecuciones y el valor de referencia.
    combined = combined.merge(
        hit_stats[keys + ["hits", "hit_rate"]],
        on=keys,
        how="left",
        validate="one_to_one",
    )

    # Ordenar los resultados por instancia y posición.
    combined = (
        combined.sort_values(
            ["instance", "rank", "algorithm"]
        )
        .reset_index(drop=True)
    )

    return combined

# 6.4.2. Tabla definitiva de métricas globales

def combine_global_metrics(
    df,
    global_rpd,
    global_ranking,
    global_hit,
):
    """
    Integra las métricas globales de rendimiento relativo, ranking, alcance, fiabilidad y tiempo de ejecución.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados completos del benchmark previamente validados.

    global_rpd : pd.DataFrame
        Estadísticas globales del rendimiento relativo.

    global_ranking : pd.DataFrame
        Estadísticas globales de las posiciones relativas.

    global_hit : pd.DataFrame
        Estadísticas globales de alcance y cobertura.

    Returns
    -------
    pd.DataFrame
        Tabla comparativa global de los algoritmos.
    """

    # Calcular las estadísticas globales de ejecución utilizando todas las ejecuciones del benchmark.
    execution_stats = (
        df.groupby("algorithm")
        .agg(
            successful_runs=("successful", "sum"),
            mean_time=("elapsed", "mean"),
            median_time=("elapsed", "median"),
        )
        .reset_index()
    )

    # Utilizar las estadísticas globales de alcance como base de la tabla comparativa.
    combined = global_hit.merge(
        execution_stats,
        on="algorithm",
        how="left",
        validate="one_to_one",
    )

    # Calcular el porcentaje de ejecuciones exitosas.
    combined["success_rate"] = (
        combined["successful_runs"]
        / combined["executions"]
        * 100
    )

    # Calcular el porcentaje de ejecuciones que han generado una solución válida.
    combined["valid_rate"] = (
        combined["valid_solutions"]
        / combined["executions"]
        * 100
    )

    # Incorporar las estadísticas globales del RPD, evitando duplicar el número de instancias.
    combined = combined.merge(
        global_rpd.drop(columns=["instances"]),
        on="algorithm",
        how="left",
        validate="one_to_one",
    )

    # Incorporar las estadísticas globales del ranking.
    combined = combined.merge(
        global_ranking.drop(columns=["instances"]),
        on="algorithm",
        how="left",
        validate="one_to_one",
    )

    # Ordenar los algoritmos según su rendimiento
    # relativo global, de menor a mayor RPD.
    combined = (
        combined.sort_values(
            ["global_mean_rpd", "algorithm"]
        )
        .reset_index(drop=True)
    )

    return combined

# ============================================================
# 7. ANALISIS DE PENALIZACIONES Y TIEMPOS
# ============================================================

# ------------------------------------------------------------
# 7.1. Validacion y extraccion de penalizaciones
# ------------------------------------------------------------

def extract_penalties(df):
    """
    Extrae los componentes individuales de penalizacion de todas las soluciones validas del benchmark.

    Comprueba que los componentes sean correctos, numericos, finitos y no negativos, y que su suma
    coincida con el valor de la funcion objetivo.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados completos del benchmark previamente validados.

    Returns
    -------
    pd.DataFrame
        Identificadores de las ejecuciones validas, valor objetivo y componentes de penalizacion.

    Raises
    ------
    ValueError
        Si los componentes de penalizacion son incorrectos o inconsistentes con la funcion objetivo.
    """

    # Seleccionar exclusivamente las soluciones validas.
    valid_df = (
        df[df["valid_solution"]]
        .copy()
        .reset_index(drop=True)
    )

    # Comprobar la estructura de los diccionarios de penalizacion de cada ejecucion.
    for run_id, penalties in zip(
        valid_df["run_id"],
        valid_df["penalties"],
    ):

        if not isinstance(penalties, dict):
            raise ValueError(
                f"Diccionario de penalizaciones invalido: {run_id}"
            )

        if set(penalties.keys()) != set(PENALTY_COMPONENTS):
            raise ValueError(
                f"Componentes de penalizacion incorrectos: {run_id}"
            )

    # Transformar los diccionarios en columnas independientes.
    penalties_df = pd.DataFrame(
        valid_df["penalties"].tolist(),
        columns=PENALTY_COMPONENTS,
    )

    # Comprobar que todos los componentes son numericos.
    if not all(
        pd.api.types.is_numeric_dtype(penalties_df[column])
        for column in PENALTY_COMPONENTS
    ):
        raise ValueError(
            "Existen componentes de penalizacion no numericos."
        )

    # Comprobar que todas las penalizaciones son finitas.
    if not np.isfinite(penalties_df.to_numpy()).all():
        raise ValueError(
            "Existen componentes de penalizacion no finitos."
        )

    # Comprobar que todas las penalizaciones son no negativas.
    if penalties_df.lt(0).any().any():
        raise ValueError(
            "Existen componentes de penalizacion negativos."
        )

    # Calcular la suma de las penalizaciones de cada solucion.
    penalty_sum = penalties_df.sum(axis=1)

    # Comprobar la coherencia con la funcion objetivo.
    if not penalty_sum.eq(valid_df["objective"]).all():
        raise ValueError(
            "La suma de las penalizaciones no coincide "
            "con el valor objetivo."
        )

    # Seleccionar los identificadores de cada ejecucion.
    identifiers = valid_df[
        [
            "run_id",
            "algorithm",
            "instance",
            "repetition",
            "seed",
            "objective",
        ]
    ].copy()

    # Unir los identificadores con los componentes individuales de penalizacion.
    result = pd.concat(
        [identifiers, penalties_df],
        axis=1,
    )

    return result

# ------------------------------------------------------------
# 7.2. Estadisticas por componente de penalizacion
# ------------------------------------------------------------

def calculate_penalty_statistics(penalties_df):
    """
    Calcula las estadisticas descriptivas de cada componente de penalizacion por algoritmo e instancia.

    Tambien calcula la contribucion porcentual de cada componente respecto al valor objetivo medio.

    Parameters
    ----------
    penalties_df : pd.DataFrame
        Soluciones validas con sus componentes individuales de penalizacion previamente extraidos y validados.

    Returns
    -------
    pd.DataFrame
        Estadisticas descriptivas y contribuciones de cada componente por algoritmo e instancia.
    """

    # Transformar los componentes de penalizacion
    # de formato ancho a formato largo.
    long_df = penalties_df.melt(
        id_vars=[
            "run_id",
            "algorithm",
            "instance",
            "repetition",
            "seed",
            "objective",
        ],
        value_vars=PENALTY_COMPONENTS,
        var_name="component",
        value_name="penalty",
    )

    # Agrupar las penalizaciones por algoritmo,
    # instancia y componente de la funcion objetivo.
    penalty_stats = (
        long_df.groupby(
            ["algorithm", "instance", "component"]
        )
        .agg(
            # Numero de soluciones validas analizadas.
            valid_solutions=("run_id", "count"),

            # Medidas de tendencia central.
            mean_penalty=("penalty", "mean"),
            median_penalty=("penalty", "median"),

            # Medidas de dispersion.
            std_penalty=("penalty", "std"),
            min_penalty=("penalty", "min"),
            max_penalty=("penalty", "max"),

            # Valor objetivo medio del grupo experimental.
            mean_objective=("objective", "mean"),
        )
        .reset_index()
    )

    # Calcular la contribucion porcentual de cada
    # componente respecto al valor objetivo medio.
    # Si el objetivo medio es cero, la contribucion
    # porcentual no esta definida.
    penalty_stats["contribution_pct"] = (
        penalty_stats["mean_penalty"]
        / penalty_stats["mean_objective"].replace(0, np.nan)
        * 100
    )

    # Ordenar los componentes de mayor a menor
    # contribucion dentro de cada grupo experimental.
    penalty_stats = (
        penalty_stats.sort_values(
            ["instance", "algorithm", "contribution_pct"],
            ascending=[True, True, False],
        )
        .reset_index(drop=True)
    )

    return penalty_stats

# ------------------------------------------------------------
# 7.3. Extraccion y clasificacion de estados MILP
# ------------------------------------------------------------

def extract_milp_results(df):
    """
    Extrae las ejecuciones de los metodos MILP y clasifica sus resultados segun el estado del solver y la validez
    de las soluciones obtenidas.

    Conserva el codigo original del solver y distingue entre optimalidad reportada, soluciones factibles
    y soluciones recuperadas mediante HiGHS.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados completos del benchmark previamente validados.

    Returns
    -------
    pd.DataFrame
        Resultados individuales de las ejecuciones MILP con sus estados de resolucion clasificados.
    """

    # Seleccionar exclusivamente las ejecuciones MILP.
    milp_df = (
        df[df["method"].eq("milp")]
        .copy()
        .reset_index(drop=True)
    )

    # Traducir los codigos numericos de OR-Tools a sus correspondientes nombres.
    milp_df["solver_state"] = (
        milp_df["solver_status"]
        .map(SOLVER_STATES)
        .fillna("UNKNOWN")
    )

    # Identificar los estados no registrados.
    milp_df.loc[
        milp_df["solver_status"].isna(),
        "solver_state",
    ] = "NOT_RECORDED"

    # Identificar especificamente el codigo 99, conservando su naturaleza no estandar.
    milp_df.loc[
        milp_df["solver_status"].eq(99),
        "solver_state",
    ] = "UNKNOWN_99"

    # Inicializar la clasificacion de las soluciones.
    milp_df["solution_state"] = "NO_VALID_SOLUTION"

    # Identificar las soluciones validas cuya optimalidad ha sido reportada por el solver.
    milp_df.loc[
        milp_df["valid_solution"]
        & milp_df["solver_state"].eq("OPTIMAL"),
        "solution_state",
    ] = "SOLVER_OPTIMAL"

    # Identificar las soluciones factibles sin certificacion de optimalidad.
    milp_df.loc[
        milp_df["valid_solution"]
        & milp_df["solver_state"].eq("FEASIBLE"),
        "solution_state",
    ] = "FEASIBLE"

    # Identificar las soluciones validas recuperadas mediante el mecanismo especifico de HiGHS
    # cuando el solver devuelve el codigo 99.
    milp_df.loc[
        milp_df["valid_solution"]
        & milp_df["config"].eq("highs")
        & milp_df["solver_status"].eq(99),
        "solution_state",
    ] = "RECOVERED_FEASIBLE"

    # Identificar otras soluciones validas cuyo estado de resolucion no haya sido reconocido.
    milp_df.loc[
        milp_df["valid_solution"]
        & milp_df["solution_state"].eq("NO_VALID_SOLUTION"),
        "solution_state",
    ] = "VALID_UNCERTIFIED"

    # Seleccionar las variables relevantes para el analisis de las ejecuciones MILP.
    result = milp_df[
        [
            "run_id",
            "algorithm",
            "instance",
            "repetition",
            "seed",
            "status",
            "solver_status",
            "solver_state",
            "solution_state",
            "valid_solution",
            "objective",
            "elapsed",
            "solver_limit_seconds",
            "phase_seconds",
        ]
    ].copy()

    return result

# ------------------------------------------------------------
# 7.4. Estadisticas de resolucion de los metodos MILP
# ------------------------------------------------------------

def calculate_milp_statistics(milp_results):
    """
    Calcula las estadisticas de resolucion de los metodos MILP para cada solver e instancia.

    Distingue entre soluciones con optimalidad reportada, soluciones validas sin certificacion de optimalidad
    y ejecuciones sin una solucion valida.

    Parameters
    ----------
    milp_results : pd.DataFrame
        Resultados individuales de las ejecuciones MILP con sus estados previamente clasificados.

    Returns
    -------
    pd.DataFrame
        Estadisticas de resolucion por solver e instancia, incluyendo frecuencias y tasas porcentuales.
    """

    # Crear una copia para no modificar los resultados
    # individuales recibidos como argumento.
    milp_df = milp_results.copy()

    # Crear indicadores booleanos para cada categoria
    # de solucion.
    milp_df["solver_optimal"] = (
        milp_df["solution_state"].eq("SOLVER_OPTIMAL")
    )

    milp_df["solver_feasible"] = (
        milp_df["solution_state"].eq("FEASIBLE")
    )

    milp_df["recovered_feasible"] = (
        milp_df["solution_state"].eq("RECOVERED_FEASIBLE")
    )

    milp_df["valid_uncertified"] = (
        milp_df["solution_state"].eq("VALID_UNCERTIFIED")
    )

    milp_df["no_valid_solution"] = (
        milp_df["solution_state"].eq("NO_VALID_SOLUTION")
    )

    # Identificar las ejecuciones interrumpidas por el limite temporal del runner.
    milp_df["timeout"] = milp_df["status"].eq("TIMEOUT")

    # Agrupar las ejecuciones por solver e instancia.
    milp_stats = (
        milp_df.groupby(["algorithm", "instance"])
        .agg(
            executions=("run_id", "count"),
            valid_solutions=("valid_solution", "sum"),
            solver_optimal=("solver_optimal", "sum"),
            solver_feasible=("solver_feasible", "sum"),
            recovered_feasible=("recovered_feasible", "sum"),
            valid_uncertified=("valid_uncertified", "sum"),
            no_valid_solution=("no_valid_solution", "sum"),
            timeouts=("timeout", "sum"),
        )
        .reset_index()
    )

    # Calcular las tasas respecto al numero total de ejecuciones de cada grupo.
    milp_stats["optimal_rate"] = (
        milp_stats["solver_optimal"]
        / milp_stats["executions"]
        * 100
    )

    milp_stats["valid_rate"] = (
        milp_stats["valid_solutions"]
        / milp_stats["executions"]
        * 100
    )

    milp_stats["timeout_rate"] = (
        milp_stats["timeouts"]
        / milp_stats["executions"]
        * 100
    )

    # Comprobar que todas las ejecuciones pertenecen exactamente a una categoria de solucion.
    state_columns = [
        "solver_optimal",
        "solver_feasible",
        "recovered_feasible",
        "valid_uncertified",
        "no_valid_solution",
    ]

    state_sum = milp_stats[state_columns].sum(axis=1)

    if not state_sum.eq(milp_stats["executions"]).all():
        raise ValueError(
            "La clasificacion de estados MILP "
            "no coincide con el numero de ejecuciones."
        )

    # Ordenar los resultados por instancia y solver.
    milp_stats = (
        milp_stats.sort_values(["instance", "algorithm"])
        .reset_index(drop=True)
    )

    return milp_stats

# ------------------------------------------------------------
# 7.5. Extraccion y validacion de tiempos por fase
# ------------------------------------------------------------

def extract_milp_phase_times(milp_results):
    """
    Extrae y valida los tiempos internos de las distintas fases de ejecucion de los modelos MILP.

    Excluye las ejecuciones sin informacion temporal disponible y calcula la diferencia entre el tiempo
    registrado por el runner y el tiempo interno del modelo.

    Parameters
    ----------
    milp_results : pd.DataFrame
        Resultados individuales de las ejecuciones MILP.

    Returns
    -------
    pd.DataFrame
        Tiempos individuales por fase, incluyendo el tiempo adicional registrado por el runner y el porcentaje
        del tiempo interno dedicado a la resolucion.

    Raises
    ------
    ValueError
        Si los tiempos registrados presentan una estructura incorrecta, valores invalidos o inconsistencias.
    """

    # Identificar las ejecuciones que contienen informacion temporal en forma de diccionario.
    available_mask = milp_results["phase_seconds"].apply(
        lambda x: isinstance(x, dict)
    )

    # Comprobar que los registros sin diccionario corresponden realmente a valores ausentes.
    invalid_mask = (
        ~available_mask
        & milp_results["phase_seconds"].notna()
    )

    if invalid_mask.any():
        raise ValueError(
            "Se han encontrado registros temporales "
            "con un formato incorrecto."
        )

    # Seleccionar las ejecuciones con informacion temporal disponible, sin imputar valores ausentes.
    phase_df = (
        milp_results[available_mask]
        .copy()
        .reset_index(drop=True)
    )

    # Comprobar que todos los diccionarios contienen exactamente las fases temporales esperadas.
    for run_id, phases in zip(
        phase_df["run_id"],
        phase_df["phase_seconds"],
    ):
        if set(phases.keys()) != set(MILP_PHASES):
            raise ValueError(
                f"Fases temporales incorrectas: {run_id}"
            )

    # Transformar los diccionarios en columnas independientes del DataFrame.
    phase_times = pd.DataFrame(
        phase_df["phase_seconds"].tolist(),
        columns=MILP_PHASES,
    )

    # Comprobar que todos los tiempos son numericos.
    if not all(
        pd.api.types.is_numeric_dtype(phase_times[column])
        for column in MILP_PHASES
    ):
        raise ValueError(
            "Los tiempos por fase deben ser numericos."
        )

    # Comprobar que los tiempos son finitos.
    if not np.isfinite(phase_times.to_numpy()).all():
        raise ValueError(
            "Existen tiempos por fase no finitos."
        )

    # Los tiempos registrados no pueden ser negativos.
    if phase_times.lt(0).any().any():
        raise ValueError(
            "Existen tiempos por fase negativos."
        )

    # El tiempo interno total debe ser positivo.
    if phase_times["total"].le(0).any():
        raise ValueError(
            "El tiempo interno total debe ser positivo."
        )

    # Calcular la suma de las cuatro fases individuales.
    phase_sum = phase_times[
        ["read", "build", "solve", "extract"]
    ].sum(axis=1)

    # Comprobar la coherencia entre la suma de las fases y el tiempo interno total, admitiendo pequenas
    # diferencias debidas a la precision numerica.
    if not np.isclose(
        phase_sum,
        phase_times["total"],
        rtol=0,
        atol=1e-6,
    ).all():
        raise ValueError(
            "La suma de los tiempos por fase "
            "no coincide con el tiempo interno total."
        )

    # Seleccionar las variables identificativas y las medidas temporales del runner.
    identifiers = phase_df[
        [
            "run_id",
            "algorithm",
            "instance",
            "repetition",
            "seed",
            "status",
            "solution_state",
            "valid_solution",
            "elapsed",
            "solver_limit_seconds",
        ]
    ].copy()

    # Combinar los identificadores con los tiempos individuales de cada fase.
    result = pd.concat(
        [identifiers, phase_times],
        axis=1,
    )

    # Calcular la diferencia entre el tiempo externo del runner y el tiempo interno del modelo.
    result["runner_overhead"] = (
        result["elapsed"] - result["total"]
    )

    # Calcular el porcentaje del tiempo interno dedicado a la resolucion matematica.
    result["solve_pct"] = (
        result["solve"]
        / result["total"]
        * 100
    )

    return result

# ------------------------------------------------------------
# 7.6. Estadisticas temporales por fase de los metodos MILP
# ------------------------------------------------------------

def calculate_milp_phase_statistics(milp_phase_times):
    """
    Calcula las estadisticas temporales de las distintas
    fases de ejecucion de los modelos MILP.

    Agrupa los resultados por solver e instancia,
    considerando exclusivamente las ejecuciones con
    informacion temporal disponible.

    Parameters
    ----------
    milp_phase_times : pd.DataFrame
        Tiempos individuales por fase de las ejecuciones
        MILP previamente validados.

    Returns
    -------
    pd.DataFrame
        Estadisticas temporales por solver e instancia.
    """

    # Agrupar las ejecuciones por solver e instancia
    # y calcular los principales estadisticos temporales.
    phase_stats = (
        milp_phase_times.groupby(["algorithm", "instance"])
        .agg(
            measured_runs=("run_id", "count"),
            mean_read=("read", "mean"),
            mean_build=("build", "mean"),
            mean_solve=("solve", "mean"),
            mean_extract=("extract", "mean"),
            mean_total=("total", "mean"),
            median_total=("total", "median"),
            std_total=("total", "std"),
            mean_elapsed=("elapsed", "mean"),
            mean_overhead=("runner_overhead", "mean"),
            median_overhead=("runner_overhead", "median"),
            max_overhead=("runner_overhead", "max"),
            mean_solve_pct=("solve_pct", "mean"),
            std_solve_pct=("solve_pct", "std"),
        )
        .reset_index()
    )

    # Calcular la proporcion del tiempo acumulado
    # correspondiente a cada fase del modelo.
    for phase in ["read", "build", "solve", "extract"]:
        phase_stats[f"{phase}_contribution_pct"] = (
            phase_stats[f"mean_{phase}"]
            / phase_stats["mean_total"]
            * 100
        )

    # Comprobar que las contribuciones temporales
    # de las cuatro fases suman el 100%.
    contribution_columns = [
        "read_contribution_pct",
        "build_contribution_pct",
        "solve_contribution_pct",
        "extract_contribution_pct",
    ]

    contribution_sum = phase_stats[
        contribution_columns
    ].sum(axis=1)

    if not np.isclose(contribution_sum, 100).all():
        raise ValueError(
            "Las contribuciones temporales "
            "no suman el 100%."
        )

    # Ordenar los resultados por instancia y solver.
    phase_stats = (
        phase_stats.sort_values(["instance", "algorithm"])
        .reset_index(drop=True)
    )

    return phase_stats

# ============================================================
# 8. GENERACION DE FIGURAS DEL BENCHMARK
# ============================================================

# ------------------------------------------------------------
# 8.1. Configuracion visual comun
# ------------------------------------------------------------

def configure_plot_style():
    """
    Establece una configuracion visual comun para todas las figuras del analisis experimental.

    Define la tipografia, los tamanos de texto, los colores de fondo, las cuadriculas y la calidad de exportacion.
    """

    plt.rcParams.update({
        # Tipografia.
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "xtick.labelsize": 10,
        "ytick.labelsize": 10,
        "legend.fontsize": 9,

        # Fondos.
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",

        # Ejes.
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#B8BDC5",
        "axes.labelcolor": "#333333",
        "axes.axisbelow": True,

        # Cuadricula.
        "grid.color": "#DDE1E6",
        "grid.linestyle": "--",
        "grid.linewidth": 0.6,
        "grid.alpha": 0.7,

        # Leyendas.
        "legend.frameon": False,

        # Exportacion.
        "figure.dpi": 120,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.15,
        "svg.fonttype": "none",
    })

# ------------------------------------------------------------
# 8.2. Exportacion de figuras
# ------------------------------------------------------------

def save_figure(fig, filename):
    """
    Exporta una figura en formato PNG y SVG.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        Figura que se desea exportar.

    filename : str
        Nombre del archivo sin extension.
    """

    # Definir las rutas de los archivos de salida.
    png_path = FIGURES_DIR / f"{filename}.png"
    svg_path = FIGURES_DIR / f"{filename}.svg"

    # Exportar la figura en ambos formatos.
    fig.savefig(png_path)
    fig.savefig(svg_path)

    # Liberar la memoria utilizada por la figura.
    plt.close(fig)

    # Mostrar los archivos generados.
    print(f"Figura guardada en: {png_path}")
    print(f"Figura guardada en: {svg_path}")

# ------------------------------------------------------------
# 8.3. Mapa de calor del RPD medio por instancia
# ------------------------------------------------------------

def plot_rpd_heatmap(instance_metrics):
    """
    Genera un mapa de calor del RPD medio de cada algoritmo para las distintas instancias.

    Utiliza una normalizacion logaritmica simetrica para representar valores con diferentes ordenes
    de magnitud, incluyendo valores iguales a cero.

    Parameters
    ----------
    instance_metrics : pd.DataFrame
        Metricas comparativas de los algoritmos agrupadas por instancia.
    """

    # Transformar los resultados en una matriz:
    # filas = algoritmos, columnas = instancias.
    matrix = instance_metrics.pivot(
        index="algorithm",
        columns="instance",
        values="mean_rpd",
    )

    # Mantener el orden de representacion definido en la configuracion visual.
    matrix = matrix.reindex(
        index=ALGORITHM_ORDER,
        columns=EXPECTED_INSTANCES,
    )

    # Obtener los valores numericos de la matriz.
    values = matrix.to_numpy()

    # Comprobar que todos los grupos contienen un RPD medio valido.
    if not np.isfinite(values).all():
        raise ValueError(
            "Existen valores RPD ausentes o no finitos."
        )

    if (values < 0).any():
        raise ValueError(
            "Existen valores RPD negativos."
        )

    # Definir una escala lineal cerca de cero y logaritmica para los valores superiores.
    norm = SymLogNorm(
        linthresh=1,
        linscale=1,
        vmin=0,
        vmax=max(1, values.max()),
        base=10,
    )

    # Crear la figura y sus ejes.
    fig, ax = plt.subplots(
        figsize=(11, 5.5),
        constrained_layout=True,
    )

    # Representar la matriz mediante un mapa de calor.
    # Verde: menor RPD.
    # Rojo: mayor RPD.
    heatmap = ax.imshow(
        values,
        cmap="RdYlGn_r",
        norm=norm,
        aspect="auto",
    )

    # Configurar las etiquetas de las instancias.
    ax.set_xticks(
        np.arange(len(EXPECTED_INSTANCES))
    )

    ax.set_xticklabels(
        [
            Path(instance).stem
            for instance in EXPECTED_INSTANCES
        ]
    )

    # Configurar las etiquetas de los algoritmos.
    ax.set_yticks(
        np.arange(len(ALGORITHM_ORDER))
    )

    ax.set_yticklabels(ALGORITHM_ORDER)

    # Mostrar las etiquetas de las instancias en la parte superior de la figura.
    ax.xaxis.tick_top()
    ax.xaxis.set_label_position("top")

    ax.set_xlabel("Instance", labelpad=10)
    ax.set_ylabel("Algorithm")

    # Mostrar el valor real del RPD en cada celda.
    for i in range(values.shape[0]):
        for j in range(values.shape[1]):

            value = values[i, j]

            # Obtener el color de fondo de la celda.
            red, green, blue, _ = heatmap.cmap(
                norm(value)
            )

            # Estimar la luminosidad del fondo para seleccionar un texto legible.
            luminance = (
                0.299 * red
                + 0.587 * green
                + 0.114 * blue
            )

            text_color = (
                "black"
                if luminance > 0.5
                else "white"
            )

            ax.text(
                j,
                i,
                f"{value:.2f}",
                ha="center",
                va="center",
                color=text_color,
                fontsize=9,
            )

    # Crear separaciones entre las celdas.
    ax.set_xticks(
        np.arange(-0.5, values.shape[1], 1),
        minor=True,
    )

    ax.set_yticks(
        np.arange(-0.5, values.shape[0], 1),
        minor=True,
    )

    ax.grid(
        which="minor",
        color="white",
        linestyle="-",
        linewidth=1.5,
    )

    # Ocultar las marcas de los ejes.
    ax.tick_params(
        which="both",
        length=0,
    )

    # Ocultar los bordes exteriores.
    for spine in ax.spines.values():
        spine.set_visible(False)

    # Incorporar la barra de colores.
    colorbar = fig.colorbar(
        heatmap,
        ax=ax,
        fraction=0.045,
        pad=0.03,
    )

    colorbar.set_label(
        "Mean RPD (%) - symlog scale"
    )

    # Incorporar el titulo principal.
    fig.suptitle(
        "Mean RPD by algorithm and instance",
        fontsize=15,
        fontweight="bold",
    )

    # Exportar la figura en PNG y SVG.
    save_figure(
        fig,
        "benchmark_rpd_heatmap",
    )

# ------------------------------------------------------------
# 8.4. Comparacion global de los algoritmos
# ------------------------------------------------------------

def plot_global_comparison(global_metrics):
    """
    Genera una figura comparativa del rendimiento global de los algoritmos mediante dos paneles de barras.

    El primer panel representa el RPD medio global mediante una escala logaritmica.

    El segundo panel representa el ranking medio mediante una escala lineal.

    Parameters
    ----------
    global_metrics : pd.DataFrame
        Metricas comparativas globales de los algoritmos.
    """

    # Ordenar los algoritmos de menor a mayor RPD.
    rpd_data = (
        global_metrics.sort_values(
            ["global_mean_rpd", "algorithm"]
        )
        .reset_index(drop=True)
    )

    # Ordenar los algoritmos de menor a mayor ranking.
    rank_data = (
        global_metrics.sort_values(
            ["mean_rank", "algorithm"]
        )
        .reset_index(drop=True)
    )

    # Comprobar que los valores del RPD son positivos, ya que se utilizara una escala logaritmica.
    if not np.isfinite(
        rpd_data["global_mean_rpd"]
    ).all():
        raise ValueError(
            "Existen valores RPD globales no finitos."
        )

    if rpd_data["global_mean_rpd"].le(0).any():
        raise ValueError(
            "La escala logaritmica requiere "
            "valores RPD estrictamente positivos."
        )

    # Crear una figura con dos paneles horizontales.
    fig, axes = plt.subplots(
        1,
        2,
        figsize=(14, 5.5),
        constrained_layout=True,
    )

    # --------------------------------------------------------
    # Panel A: RPD medio global
    # --------------------------------------------------------

    ax = axes[0]

    # Obtener los colores correspondientes a cada algoritmo.
    colors = [
        ALGORITHM_COLORS[algorithm]
        for algorithm in rpd_data["algorithm"]
    ]

    # Representar las barras horizontales.
    # Se utiliza 1% como origen visible de las barras porque el cero no existe en una escala logaritmica.
    bars = ax.barh(
        rpd_data["algorithm"],
        rpd_data["global_mean_rpd"] - 1,
        left=1,
        color=colors,
        height=0.65,
    )

    # Configurar la escala logaritmica.
    ax.set_xscale("log")

    ax.set_xlim(
        1,
        rpd_data["global_mean_rpd"].max() * 1.8,
    )

    # Mostrar los mejores algoritmos en la parte superior.
    ax.invert_yaxis()

    # Incorporar los valores reales del RPD.
    ax.bar_label(
        bars,
        labels=[
            f"{value:.2f}"
            for value in rpd_data["global_mean_rpd"]
        ],
        padding=5,
        fontsize=9,
    )

    # Configurar las etiquetas y la cuadricula.
    ax.set_title("(a) Global mean RPD")
    ax.set_xlabel("Mean RPD (%) - log scale")
    ax.grid(axis="x", which="major")
    ax.tick_params(axis="y", length=0)

    # --------------------------------------------------------
    # Panel B: Ranking medio
    # --------------------------------------------------------

    ax = axes[1]

    # Mantener los colores definidos para cada algoritmo.
    colors = [
        ALGORITHM_COLORS[algorithm]
        for algorithm in rank_data["algorithm"]
    ]

    # Representar el ranking medio mediante barras.
    bars = ax.barh(
        rank_data["algorithm"],
        rank_data["mean_rank"],
        color=colors,
        height=0.65,
    )

    # Mostrar los mejores algoritmos en la parte superior.
    ax.invert_yaxis()

    # Incorporar los valores del ranking medio.
    ax.bar_label(
        bars,
        fmt="%.2f",
        padding=5,
        fontsize=9,
    )

    # Configurar los limites y las marcas del eje.
    ax.set_xlim(0, 8)
    ax.set_xticks(np.arange(1, 8))

    # Configurar las etiquetas y la cuadricula.
    ax.set_title("(b) Mean rank")
    ax.set_xlabel("Mean rank")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)

    # --------------------------------------------------------
    # Configuracion general y exportacion
    # --------------------------------------------------------

    fig.suptitle(
        "Overall algorithm performance",
        fontsize=15,
        fontweight="bold",
    )

    # Exportar la figura en ambos formatos.
    save_figure(
        fig,
        "benchmark_global_comparison",
    )

# ------------------------------------------------------------
# 8.5. Distribucion de los valores de la funcion objetivo
# ------------------------------------------------------------

# ------------------------------------------------------------
# 8.5. Distribucion de los valores de la funcion objetivo
# ------------------------------------------------------------

def plot_objective_distribution(df, focused=False):
    """
    Genera diagramas de caja y bigotes para comparar
    la distribucion de los valores de la funcion objetivo
    de los algoritmos en cada instancia.

    Considera exclusivamente las ejecuciones que han
    obtenido una solucion valida.

    Permite generar una figura con todos los algoritmos
    o una figura complementaria centrada en los metodos
    mas competitivos.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados individuales del benchmark previamente
        cargados y validados.

    focused : bool, default=False
        Si es True, representa exclusivamente los metodos
        MILP, Local Search y VNS + Tabu para facilitar
        el analisis detallado de sus distribuciones.
    """

    # Seleccionar exclusivamente las soluciones validas.
    valid_df = df[df["valid_solution"]].copy()

    # Seleccionar los algoritmos que se representaran
    # en funcion del tipo de figura solicitado.
    if focused:
        algorithms = [
            "MILP - SCIP",
            "MILP - CBC",
            "MILP - HiGHS",
            "Local Search",
            "VNS + Tabu",
        ]
    else:
        algorithms = ALGORITHM_ORDER

    # Crear una figura con ocho paneles, de los cuales
    # siete se utilizaran para representar las instancias.
    fig, axes = plt.subplots(
        2,
        4,
        figsize=(17, 8),
        constrained_layout=True,
    )

    # Transformar la matriz de ejes en una lista
    # unidimensional para facilitar su recorrido.
    axes = axes.flatten()

    # Obtener las etiquetas abreviadas de los algoritmos
    # seleccionados para la figura.
    labels = [
        ALGORITHM_SHORT_NAMES[algorithm]
        for algorithm in algorithms
    ]

    # Recorrer las siete instancias experimentales.
    for i, instance in enumerate(EXPECTED_INSTANCES):

        ax = axes[i]

        # Seleccionar los resultados de la instancia.
        instance_df = valid_df[
            valid_df["instance"].eq(instance)
        ]

        # Construir una lista con los valores individuales
        # de la funcion objetivo de cada algoritmo.
        data = [
            instance_df.loc[
                instance_df["algorithm"].eq(algorithm),
                "objective",
            ].to_numpy()
            for algorithm in algorithms
        ]

        # Comprobar que todos los algoritmos seleccionados
        # disponen de al menos una solucion valida.
        if any(len(values) == 0 for values in data):
            raise ValueError(
                f"Existen grupos sin soluciones validas "
                f"en la instancia {instance}."
            )

        # Representar los diagramas de caja y bigotes.
        # Los valores atipicos no se dibujan por separado
        # porque posteriormente se representan todas
        # las observaciones individuales.
        boxplot = ax.boxplot(
            data,
            positions=np.arange(1, len(data) + 1),
            patch_artist=True,
            widths=0.55,
            whis=1.5,
            showfliers=False,
            medianprops={
                "color": "#222222",
                "linewidth": 1.5,
            },
            whiskerprops={
                "color": "#555555",
                "linewidth": 1,
            },
            capprops={
                "color": "#555555",
                "linewidth": 1,
            },
        )

        # Aplicar la paleta de colores comun.
        for patch, algorithm in zip(
            boxplot["boxes"],
            algorithms,
        ):
            patch.set_facecolor(
                ALGORITHM_COLORS[algorithm]
            )

            patch.set_edgecolor("#555555")
            patch.set_alpha(0.85)

        # Mostrar todas las observaciones individuales.
        # Se utiliza una separacion horizontal determinista
        # para reducir la superposicion de los puntos.
        for position, values in enumerate(data, start=1):

            offsets = (
                np.linspace(-0.12, 0.12, len(values))
                if len(values) > 1
                else np.array([0.0])
            )

            ax.scatter(
                position + offsets,
                values,
                color="#333333",
                s=10,
                alpha=0.55,
                zorder=3,
            )

        # Incorporar las etiquetas de los algoritmos.
        ax.set_xticks(
            np.arange(1, len(algorithms) + 1)
        )

        ax.set_xticklabels(
            labels,
            fontsize=9,
        )

        # Configurar el titulo de cada panel.
        ax.set_title(
            f"Instance {Path(instance).stem}"
        )

        ax.set_ylabel("Objective value")

        # Incorporar una cuadricula horizontal.
        ax.grid(axis="y")

        # Ocultar las marcas del eje horizontal.
        ax.tick_params(
            axis="x",
            length=0,
        )

    # Utilizar el octavo panel para la leyenda comun.
    legend_ax = axes[-1]
    legend_ax.axis("off")

    # Crear los elementos de la leyenda utilizando
    # exclusivamente los algoritmos seleccionados.
    legend_handles = [
        plt.Line2D(
            [0],
            [0],
            marker="s",
            linestyle="none",
            markerfacecolor=ALGORITHM_COLORS[algorithm],
            markeredgecolor="none",
            markersize=10,
            label=(
                f"{ALGORITHM_SHORT_NAMES[algorithm]}: "
                f"{algorithm}"
            ),
        )
        for algorithm in algorithms
    ]

    # Mostrar la leyenda en el panel disponible.
    legend_ax.legend(
        handles=legend_handles,
        loc="center",
        title="Algorithms",
        fontsize=10,
        title_fontsize=11,
    )

    # Seleccionar el titulo y el nombre del archivo
    # segun el conjunto de algoritmos representado.
    if focused:
        title = (
            "Objective value distribution "
            "- competitive methods"
        )

        filename = (
            "benchmark_objective_distribution_focused"
        )

    else:
        title = (
            "Objective value distribution by instance"
        )

        filename = (
            "benchmark_objective_distribution"
        )

    # Incorporar el titulo general de la figura.
    fig.suptitle(
        title,
        fontsize=15,
        fontweight="bold",
    )

    # Exportar la figura en ambos formatos.
    save_figure(fig, filename)


# ------------------------------------------------------------
# 8.6. Comparacion de los tiempos de ejecucion
# ------------------------------------------------------------

def plot_execution_times(instance_metrics):
    """
    Genera una figura comparativa de los tiempos medios
    de ejecucion de los algoritmos por instancia.

    Representa la desviacion tipica mediante barras
    de error e incorpora el limite temporal establecido
    en el protocolo experimental.

    Considera todas las ejecuciones, incluyendo aquellas
    que no han obtenido una solucion valida.

    Parameters
    ----------
    instance_metrics : pd.DataFrame
        Metricas comparativas de los algoritmos
        agrupadas por instancia.
    """

    # Transformar los tiempos medios en una matriz:
    # filas = instancias, columnas = algoritmos.
    mean_times = instance_metrics.pivot(
        index="instance",
        columns="algorithm",
        values="mean_time",
    )

    # Transformar las desviaciones tipicas
    # en una matriz con la misma estructura.
    std_times = instance_metrics.pivot(
        index="instance",
        columns="algorithm",
        values="std_time",
    )

    # Mantener el orden establecido en el protocolo
    # y en la configuracion visual.
    mean_times = mean_times.reindex(
        index=EXPECTED_INSTANCES,
        columns=ALGORITHM_ORDER,
    )

    std_times = std_times.reindex(
        index=EXPECTED_INSTANCES,
        columns=ALGORITHM_ORDER,
    )

    # Comprobar que los tiempos medios son validos.
    if not np.isfinite(mean_times.to_numpy()).all():
        raise ValueError(
            "Existen tiempos medios no finitos."
        )

    if mean_times.lt(0).any().any():
        raise ValueError(
            "Existen tiempos medios negativos."
        )

    # Comprobar que las desviaciones tipicas
    # son validas.
    if not np.isfinite(std_times.to_numpy()).all():
        raise ValueError(
            "Existen desviaciones temporales no finitas."
        )

    if std_times.lt(0).any().any():
        raise ValueError(
            "Existen desviaciones temporales negativas."
        )

    # Crear la figura y sus ejes.
    fig, ax = plt.subplots(
        figsize=(13, 6),
        constrained_layout=True,
    )

    # Definir las posiciones centrales de las instancias.
    positions = np.arange(len(EXPECTED_INSTANCES))

    # Definir la anchura de las barras individuales.
    bar_width = 0.11

    # Obtener el numero de algoritmos representados.
    n_algorithms = len(ALGORITHM_ORDER)

    # Representar los tiempos de cada algoritmo.
    for i, algorithm in enumerate(ALGORITHM_ORDER):

        # Calcular el desplazamiento horizontal
        # para centrar las barras de cada grupo.
        offset = (
            i - (n_algorithms - 1) / 2
        ) * bar_width

        # Representar los tiempos medios y sus
        # correspondientes desviaciones tipicas.
        ax.bar(
            positions + offset,
            mean_times[algorithm],
            width=bar_width,
            yerr=std_times[algorithm],
            color=ALGORITHM_COLORS[algorithm],
            label=algorithm,
            edgecolor="white",
            linewidth=0.4,
            capsize=2,
            error_kw={
                "ecolor": "#444444",
                "elinewidth": 0.8,
                "capthick": 0.8,
            },
        )

    # Incorporar el limite temporal establecido
    # en el protocolo experimental.
    ax.axhline(
        y=DEADLINE,
        color="#C44747",
        linestyle="--",
        linewidth=1.5,
        label=f"Time limit ({DEADLINE} s)",
        zorder=4,
    )

    # Configurar las etiquetas de las instancias.
    ax.set_xticks(positions)

    ax.set_xticklabels(
        [
            Path(instance).stem
            for instance in EXPECTED_INSTANCES
        ]
    )

    # Configurar los limites del eje vertical,
    # dejando espacio para las barras de error.
    max_time = (
        mean_times + std_times
    ).to_numpy().max()

    ax.set_ylim(
        0,
        max(DEADLINE, max_time) * 1.12,
    )

    # Configurar las etiquetas de los ejes.
    ax.set_xlabel("Instance")
    ax.set_ylabel("Execution time (s)")

    # Incorporar una cuadricula horizontal.
    ax.grid(axis="y")

    ax.tick_params(
        axis="x",
        length=0,
    )

    # Incorporar el titulo principal.
    ax.set_title(
        "Mean execution time by instance",
        fontsize=15,
        fontweight="bold",
        pad=15,
    )

    # Mostrar la leyenda debajo de la figura.
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.13),
        ncol=4,
        fontsize=9,
    )

    # Exportar la figura en ambos formatos.
    save_figure(fig, "benchmark_execution_times",
    )

# ------------------------------------------------------------
# 8.7. Estados de resolucion de los metodos MILP
# ------------------------------------------------------------

def plot_milp_status(milp_stats):
    """
    Genera una figura comparativa de los estados de
    resolucion de los tres metodos MILP.

    Representa mediante barras apiladas el numero de
    ejecuciones correspondientes a cada estado de
    resolucion, para cada solver e instancia.

    Parameters
    ----------
    milp_stats : pd.DataFrame
        Estadisticas de resolucion de los metodos MILP
        agrupadas por algoritmo e instancia.
    """

    # Definir los tres solvers incluidos en el benchmark.
    milp_algorithms = [
        "MILP - SCIP",
        "MILP - CBC",
        "MILP - HiGHS",
    ]

    # Obtener las columnas correspondientes a los
    # diferentes estados de resolucion.
    state_columns = list(MILP_STATE_STYLES.keys())

    # Identificar los estados presentes en los resultados.
    # Los estados sin observaciones no se representaran
    # en la figura ni en la leyenda.
    active_states = [
        state
        for state in state_columns
        if milp_stats[state].sum() > 0
    ]

    # Crear tres paneles con una escala vertical comun.
    fig, axes = plt.subplots(
        1,
        3,
        figsize=(14, 5),
        sharey=True,
        constrained_layout=True,
    )

    # Definir las posiciones de las siete instancias.
    positions = np.arange(len(EXPECTED_INSTANCES))

    # Recorrer los tres solvers.
    for ax, algorithm in zip(axes, milp_algorithms):

        # Seleccionar los resultados del solver actual
        # y mantener el orden de las instancias.
        solver_data = (
            milp_stats[
                milp_stats["algorithm"].eq(algorithm)
            ]
            .set_index("instance")
            .reindex(EXPECTED_INSTANCES)
        )

        # Comprobar que todos los estados contienen
        # valores numericos, finitos y no negativos.
        state_values = solver_data[
            state_columns
        ].to_numpy()

        if not np.isfinite(state_values).all():
            raise ValueError(
                f"Estados no finitos para {algorithm}."
            )

        if (state_values < 0).any():
            raise ValueError(
                f"Estados negativos para {algorithm}."
            )

        # Comprobar que los estados de resolucion
        # contabilizan todas las ejecuciones.
        state_totals = solver_data[
            state_columns
        ].sum(axis=1)

        if not state_totals.eq(
            solver_data["executions"]
        ).all():
            raise ValueError(
                f"Estados inconsistentes para {algorithm}."
            )

        # Inicializar la altura acumulada de las barras.
        bottom = np.zeros(len(EXPECTED_INSTANCES))

        # Representar cada estado mediante un segmento
        # de la barra apilada.
        for state in active_states:

            values = solver_data[state].to_numpy()

            style = MILP_STATE_STYLES[state]

            bars = ax.bar(
                positions,
                values,
                bottom=bottom,
                width=0.65,
                color=style["color"],
                label=style["label"],
                edgecolor="white",
                linewidth=0.6,
            )

            # Mostrar el numero de ejecuciones dentro
            # de cada segmento no vacio.
            ax.bar_label(
                bars,
                labels=[
                    str(int(value)) if value > 0 else ""
                    for value in values
                ],
                label_type="center",
                color="white",
                fontsize=10,
                fontweight="bold",
            )

            # Actualizar la altura acumulada para
            # representar el siguiente estado.
            bottom += values

        # Configurar las etiquetas de las instancias.
        ax.set_xticks(positions)

        ax.set_xticklabels(
            [
                Path(instance).stem
                for instance in EXPECTED_INSTANCES
            ]
        )

        # Configurar el eje vertical segun el numero
        # de repeticiones establecido en el protocolo.
        repetitions = EXPECTED_REPETITIONS[algorithm]

        ax.set_ylim(
            0,
            repetitions * 1.12,
        )

        ax.set_yticks(
            np.arange(0, repetitions + 1)
        )

        # Configurar el titulo y las etiquetas.
        ax.set_title(algorithm)
        ax.set_xlabel("Instance")

        # Incorporar una cuadricula horizontal.
        ax.grid(axis="y")
        ax.tick_params(axis="x", length=0)

    # Incorporar la etiqueta vertical comun.
    axes[0].set_ylabel("Number of executions")

    # Obtener los elementos de la leyenda.
    handles, labels = (
        axes[0].get_legend_handles_labels()
    )

    # Incorporar una leyenda comun para los tres paneles.
    fig.legend(
        handles,
        labels,
        loc="outside lower center",
        ncol=len(active_states),
        fontsize=10,
    )

    # Incorporar el titulo general.
    fig.suptitle(
        "MILP solution status by instance",
        fontsize=15,
        fontweight="bold",
    )

    # Exportar la figura en ambos formatos.
    save_figure(
        fig,
        "benchmark_milp_status",
    )


# ------------------------------------------------------------
# 8.8. Composicion de la funcion objetivo
# ------------------------------------------------------------

def plot_penalty_composition(penalty_stats):
    """
    Genera una figura comparativa de los componentes
    de penalizacion de los algoritmos por instancia.

    Representa mediante barras horizontales apiladas
    la contribucion media de cada componente al valor
    total de la funcion objetivo.

    Considera exclusivamente las ejecuciones que han
    obtenido una solucion valida.

    Parameters
    ----------
    penalty_stats : pd.DataFrame
        Estadisticas de penalizacion agrupadas por
        algoritmo, instancia y componente.
    """

    # Crear ocho paneles, de los cuales siete
    # se utilizaran para representar las instancias.
    fig, axes = plt.subplots(
        2,
        4,
        figsize=(19, 9),
        constrained_layout=True,
    )

    # Transformar la matriz de ejes en una lista
    # unidimensional para facilitar su recorrido.
    axes = axes.flatten()

    # Definir las posiciones de los algoritmos.
    positions = np.arange(len(ALGORITHM_ORDER))

    # Obtener las etiquetas abreviadas.
    labels = [
        ALGORITHM_SHORT_NAMES[algorithm]
        for algorithm in ALGORITHM_ORDER
    ]

    # Identificar los componentes que presentan
    # alguna penalizacion positiva en el benchmark.
    active_components = [
        component
        for component in PENALTY_COMPONENTS
        if penalty_stats.loc[
            penalty_stats["component"].eq(component),
            "mean_penalty",
        ].gt(0).any()
    ]

    # Recorrer las siete instancias experimentales.
    for i, instance in enumerate(EXPECTED_INSTANCES):

        ax = axes[i]

        # Seleccionar las estadisticas correspondientes
        # a la instancia actual.
        instance_df = penalty_stats[
            penalty_stats["instance"].eq(instance)
        ]

        # Transformar los componentes de penalizacion
        # en una matriz:
        # filas = algoritmos;
        # columnas = componentes.
        penalty_matrix = instance_df.pivot(
            index="algorithm",
            columns="component",
            values="mean_penalty",
        )

        # Mantener el orden establecido en las constantes.
        penalty_matrix = penalty_matrix.reindex(
            index=ALGORITHM_ORDER,
            columns=PENALTY_COMPONENTS,
        )

        # Comprobar que todos los componentes contienen
        # valores numericos y finitos.
        if not np.isfinite(
            penalty_matrix.to_numpy()
        ).all():
            raise ValueError(
                f"Penalizaciones no finitas "
                f"en la instancia {instance}."
            )

        # Comprobar que no existen penalizaciones negativas.
        if penalty_matrix.lt(0).any().any():
            raise ValueError(
                f"Penalizaciones negativas "
                f"en la instancia {instance}."
            )

        # Obtener el valor medio de la funcion objetivo
        # de cada algoritmo.
        mean_objectives = (
            instance_df.groupby("algorithm")[
                "mean_objective"
            ]
            .first()
            .reindex(ALGORITHM_ORDER)
        )

        # Calcular la suma de las penalizaciones medias.
        penalty_totals = penalty_matrix.sum(axis=1)

        # Comprobar que la suma de los componentes
        # coincide con el valor medio de la funcion objetivo.
        if not np.allclose(
            penalty_totals.to_numpy(),
            mean_objectives.to_numpy(),
        ):
            raise ValueError(
                f"Composicion de penalizaciones "
                f"inconsistente en {instance}."
            )

        # Inicializar la posicion horizontal acumulada
        # de las barras apiladas.
        left = np.zeros(len(ALGORITHM_ORDER))

        # Representar los componentes de penalizacion.
        for component in active_components:

            # Obtener las penalizaciones medias
            # del componente actual.
            values = penalty_matrix[
                component
            ].to_numpy()

            # Obtener su configuracion visual.
            style = PENALTY_STYLES[component]

            # Representar el componente como un segmento
            # de la barra horizontal.
            ax.barh(
                positions,
                values,
                left=left,
                height=0.65,
                color=style["color"],
                label=style["label"],
                edgecolor="white",
                linewidth=0.4,
            )

            # Actualizar la posicion acumulada.
            left += values

        # Mostrar el valor objetivo medio al final
        # de cada barra apilada.
        for position, total in zip(
            positions,
            penalty_totals,
        ):
            ax.annotate(
                f"{total:.1f}",
                xy=(total, position),
                xytext=(4, 0),
                textcoords="offset points",
                va="center",
                ha="left",
                fontsize=8,
            )

        # Configurar las etiquetas de los algoritmos.
        ax.set_yticks(positions)

        ax.set_yticklabels(
            labels,
            fontsize=9,
        )

        # Mantener el orden de los algoritmos
        # de arriba hacia abajo.
        ax.invert_yaxis()

        # Configurar el limite horizontal, dejando
        # espacio para las etiquetas de los valores.
        max_penalty = penalty_totals.max()

        ax.set_xlim(
            0,
            max(1, max_penalty * 1.20),
        )

        # Configurar el titulo y la etiqueta del eje.
        ax.set_title(
            f"Instance {Path(instance).stem}"
        )

        ax.set_xlabel("Mean penalty")

        # Incorporar una cuadricula vertical.
        ax.grid(axis="x")

        ax.tick_params(
            axis="y",
            length=0,
        )

    # Utilizar el octavo panel para la leyenda comun.
    legend_ax = axes[-1]
    legend_ax.axis("off")

    # Crear los elementos de la leyenda utilizando
    # los componentes presentes en el benchmark.
    legend_handles = [
        plt.Line2D(
            [0],
            [0],
            marker="s",
            linestyle="none",
            markerfacecolor=(
                PENALTY_STYLES[component]["color"]
            ),
            markeredgecolor="none",
            markersize=10,
            label=PENALTY_STYLES[component]["label"],
        )
        for component in active_components
    ]

    # Mostrar la leyenda comun.
    legend_ax.legend(
        handles=legend_handles,
        loc="center",
        title="Penalty components",
        fontsize=10,
        title_fontsize=11,
    )

    # Incorporar el titulo general de la figura.
    fig.suptitle(
        "Mean objective value decomposition by instance",
        fontsize=15,
        fontweight="bold",
    )

    # Exportar la figura en ambos formatos.
    save_figure(
        fig,
        "benchmark_penalty_composition",
    )

# ============================================================
# FLUJO PRINCIPAL DEL ANÁLISIS
# ============================================================

def main():
    """
    Coordina el proceso de análisis del benchmark definitivo.

    Carga y valida los resultados experimentales, calcula las estadísticas descriptivas y exporta las tablas.
    """

    # Cargar los resultados originales del benchmark.
    df = load_results()

    # Validar la integridad de los resultados experimentales.
    validate_results(df)

    print("VALIDACION CORRECTA")
    print(f"Ejecuciones totales: {len(df)}")
    print(f"Soluciones validas: {df['valid_solution'].sum()}")

    # Calcular las estadísticas descriptivas completas.
    summary = calculate_instance_statistics(df)

    # Mostrar las dimensiones de la tabla generada.
    print("\nESTADISTICAS DESCRIPTIVAS")
    print(f"Grupos experimentales: {len(summary)}")
    print(f"Dimensiones: {summary.shape}")

    # Calcular el rendimiento relativo de las soluciones.
    rpd_df = calculate_rpd(df)

        # Calcular las estadísticas del rendimiento relativo para cada combinación de algoritmo e instancia.
    rpd_stats = calculate_rpd_statistics(rpd_df)

        # Calcular el rendimiento relativo global de los algoritmos dando el mismo peso a cada instancia.
    global_rpd = calculate_global_rpd(rpd_stats)

        # Calcular la posición relativa de cada algoritmo dentro de cada instancia experimental.
    ranking = calculate_instance_ranking(summary)

        # Calcular las posiciones medias de los algoritmos considerando todas las instancias experimentales.
    global_ranking = calculate_global_ranking(ranking)

        # Calcular la frecuencia con la que los algoritmos alcanzan la mejor solución observada.
    hit_stats = calculate_hit_rate(df, rpd_df)

        # Calcular las tasas globales de alcance y cobertura de las mejores soluciones observadas.
    global_hit = calculate_global_hit_rate(hit_stats)

        # Integrar todas las métricas experimentales por algoritmo e instancia.
    instance_metrics = combine_instance_metrics(
        summary,
        rpd_stats,
        ranking,
        hit_stats,
    )

    # Exportar la tabla completa por instancia.
    output_file = TABLES_DIR / "benchmark_por_instancia.csv"

    instance_metrics.to_csv(
        output_file,
        index=False,
        float_format="%.4f",
    )

    print("\nMETRICAS COMPARATIVAS POR INSTANCIA")
    print(f"Grupos experimentales: {len(instance_metrics)}")
    print(f"Dimensiones: {instance_metrics.shape}")
    print(f"\nTabla guardada en: {output_file}")

        # Integrar todas las métricas globales de los algoritmos evaluados.
    global_metrics = combine_global_metrics(
        df,
        global_rpd,
        global_ranking,
        global_hit,
    )

    # Exportar la tabla comparativa global.
    global_output_file = TABLES_DIR / "benchmark_global.csv"

    global_metrics.to_csv(
        global_output_file,
        index=False,
        float_format="%.4f",
    )

    print("\nMETRICAS COMPARATIVAS GLOBALES")
    print(f"Algoritmos evaluados: {len(global_metrics)}")
    print(f"Dimensiones: {global_metrics.shape}")
    print(f"\nTabla guardada en: {global_output_file}")

        # Extraer y validar los componentes individuales de penalizacion de las soluciones validas.
    penalties_df = extract_penalties(df)

    print("\nCOMPONENTES DE PENALIZACION")
    print(f"Soluciones analizadas: {len(penalties_df)}")
    print(f"Dimensiones: {penalties_df.shape}")

        # Calcular las estadisticas descriptivas de cada componente individual de penalizacion.
    penalty_stats = calculate_penalty_statistics(
        penalties_df
    )

    print("\nESTADISTICAS POR COMPONENTE")
    print(f"Grupos analizados: {len(penalty_stats)}")
    print(f"Dimensiones: {penalty_stats.shape}")

        # Comprobar que las contribuciones porcentuales suman 100 en los grupos con objetivo medio positivo.
    contribution_check = (
        penalty_stats[
            penalty_stats["mean_objective"].gt(0)
        ]
        .groupby(["algorithm", "instance"])
        ["contribution_pct"]
        .sum(min_count=1)
    )

    if not np.isclose(contribution_check, 100).all():
        raise ValueError(
            "Las contribuciones de penalizacion "
            "no suman el 100%."
        )

    print("Validacion de contribuciones: correcta")

    # Exportar los componentes individuales de penalizacion de cada solucion valida.
    penalties_output_file = (
        TABLES_DIR / "penalizaciones_por_ejecucion.csv"
    )

    penalties_df.to_csv(
        penalties_output_file,
        index=False,
        float_format="%.4f",
    )

    print(f"\nTabla guardada en: {penalties_output_file}")

    # Exportar las estadisticas descriptivas de los componentes por algoritmo e instancia.
    penalty_stats_output_file = (
        TABLES_DIR / "penalizaciones_por_instancia.csv"
    )

    penalty_stats.to_csv(
        penalty_stats_output_file,
        index=False,
        float_format="%.4f",
    )

    print(f"Tabla guardada en: {penalty_stats_output_file}")

        # Extraer y clasificar los resultados individuales de las ejecuciones de los metodos MILP.
    milp_results = extract_milp_results(df)

    print("\nRESULTADOS DE LOS METODOS MILP")
    print(f"Ejecuciones analizadas: {len(milp_results)}")
    print(f"Dimensiones: {milp_results.shape}")

        # Calcular las estadisticas de resolucion por solver e instancia.
    milp_stats = calculate_milp_statistics(milp_results)

    print("\nESTADISTICAS DE RESOLUCION MILP")
    print(f"Grupos analizados: {len(milp_stats)}")
    print(f"Dimensiones: {milp_stats.shape}")

        # Extraer y validar los tiempos internos de las ejecuciones MILP.
    milp_phase_times = extract_milp_phase_times(
        milp_results
    )

    print("\nTIEMPOS POR FASE DE LOS METODOS MILP")

    print(
        f"Ejecuciones con tiempos disponibles: "
        f"{len(milp_phase_times)}"
    )

    print(
        f"Ejecuciones sin tiempos disponibles: "
        f"{len(milp_results) - len(milp_phase_times)}"
    )

    print(f"Dimensiones: {milp_phase_times.shape}")

        # Calcular las estadisticas temporales por solver e instancia.
    milp_phase_stats = calculate_milp_phase_statistics(
        milp_phase_times
    )

    print("\nESTADISTICAS TEMPORALES POR FASE")
    print(f"Grupos analizados: {len(milp_phase_stats)}")
    print(f"Dimensiones: {milp_phase_stats.shape}")

    # Comprobar que todas las ejecuciones con informacion temporal han sido contabilizadas.
    if milp_phase_stats["measured_runs"].sum() != len(
        milp_phase_times
    ):
        raise ValueError(
            "El numero de ejecuciones temporales "
            "no coincide con los registros originales."
        )

        # Exportar los resultados individuales de las ejecuciones MILP, conservando los estados originales
    # del solver y la clasificacion de las soluciones.
    milp_results_output_file = (
        TABLES_DIR / "milp_por_ejecucion.csv"
    )

    milp_results.to_csv(
        milp_results_output_file,
        index=False,
        float_format="%.4f",
    )

    # Exportar las estadisticas de resolucion agrupadas por solver e instancia.
    milp_stats_output_file = (
        TABLES_DIR / "milp_por_instancia.csv"
    )

    milp_stats.to_csv(
        milp_stats_output_file,
        index=False,
        float_format="%.4f",
    )

    # Exportar los tiempos individuales de las distintas fases de ejecucion de los modelos MILP.
    milp_phase_times_output_file = (
        TABLES_DIR / "milp_tiempos_por_ejecucion.csv"
    )

    milp_phase_times.to_csv(
        milp_phase_times_output_file,
        index=False,
        float_format="%.4f",
    )

    # Exportar las estadisticas temporales agrupadas por solver e instancia.
    milp_phase_stats_output_file = (
        TABLES_DIR / "milp_tiempos_por_instancia.csv"
    )

    milp_phase_stats.to_csv(
        milp_phase_stats_output_file,
        index=False,
        float_format="%.4f",
    )

    # Mostrar las rutas de los archivos generados.
    print("\nTABLAS MILP EXPORTADAS")

    print(f"Tabla guardada en: {milp_results_output_file}")
    print(f"Tabla guardada en: {milp_stats_output_file}")
    print(f"Tabla guardada en: {milp_phase_times_output_file}")
    print(f"Tabla guardada en: {milp_phase_stats_output_file}")

        # Configurar el estilo visual de las figuras.
    configure_plot_style()

    print("\nCONFIGURACION VISUAL COMPLETADA")

        # Generar el mapa de calor del RPD medio.
    print("\nGENERACION DE FIGURAS DEL BENCHMARK")

    plot_rpd_heatmap(instance_metrics)

        # Generar la comparacion global de los algoritmos.
    plot_global_comparison(global_metrics)

        # Figura 3: distribucion de las soluciones.
    plot_objective_distribution(df)

    # Figura 3b: distribucion detallada de las
    # soluciones de los algoritmos mas competitivos.
    plot_objective_distribution(df, focused=True)

    # Figura 4: comparacion de tiempos de ejecucion.
    plot_execution_times(instance_metrics)

    # Figura 5: estados de resolucion MILP.
    plot_milp_status(milp_stats)

    # Figura 6: componentes de penalizacion.
    plot_penalty_composition(penalty_stats)

# ============================================================
# PUNTO DE ENTRADA
# ============================================================

if __name__ == "__main__":
    main()