"""
Análisis de sensibilidad de las metaheurísticas (tarea #26).

Este script procesa los resultados obtenidos durante los experimentos
de sensibilidad de los algoritmos de búsqueda local y VNS + Tabu Search.

Sus principales funciones son:
    1. Cargar y validar los resultados experimentales.
    2. Calcular estadísticas descriptivas por configuración e instancia.
    3. Generar tablas comparativas en formato CSV.
    4. Generar gráficas de sensibilidad en formatos PNG y SVG.

El script no ejecuta algoritmos de optimización, sino que analiza
los resultados previamente generados mediante sensibilidad.py.

Ejecución desde la raíz del repositorio:
    python -m analisis_experimental.analisis_sensibilidad
"""

from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


# ============================================================
# 1. CONFIGURACIÓN DE RUTAS
# ============================================================

# Directorio en el que se encuentra este script.
# Se utilizan rutas relativas a su ubicación para garantizar
# la portabilidad del código entre diferentes equipos.
BASE_DIR = Path(__file__).resolve().parent

# Archivo de entrada que contiene los resultados originales
# de las 36 ejecuciones del análisis de sensibilidad.
INPUT_FILE = BASE_DIR / "resultados_sensibilidad.jsonl"

# Directorios de salida para las estadísticas y representaciones gráficas.
TABLES_DIR = BASE_DIR / "tablas"
FIGURES_DIR = BASE_DIR / "figuras"

# Crear los directorios si todavía no existen.
# exist_ok=True evita errores si ya fueron creados anteriormente.
TABLES_DIR.mkdir(exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)


# ============================================================
# 2. CARGA Y VALIDACIÓN DE RESULTADOS
# ============================================================

def load_results():
    """
    Carga y valida los resultados del análisis de sensibilidad.

    Comprueba que se han registrado las 36 ejecuciones previstas,
    que no existen identificadores duplicados y que todas las
    ejecuciones han generado soluciones factibles con un valor
    objetivo disponible.

    También extrae el nombre y el valor del parámetro estudiado
    a partir del diccionario de parámetros de cada ejecución.

    Returns
    -------
    pd.DataFrame
        Resultados experimentales validados, incluyendo las
        columnas adicionales 'parameter' y 'value'.

    Raises
    ------
    ValueError
        Si los resultados no cumplen alguna de las condiciones
        de validación establecidas.
    """

    # Leer el archivo JSONL, en el que cada línea contiene
    # los resultados de una ejecución experimental.
    df = pd.read_json(INPUT_FILE, lines=True)

    # El diseño experimental contempla:
    # 2 algoritmos x 3 configuraciones x 2 instancias x 3 semillas.
    if len(df) != 36:
        raise ValueError("Se esperaban 36 ejecuciones.")

    # Cada ejecución debe tener un identificador único para
    # evitar contabilizar varias veces un mismo experimento.
    if df["run_id"].duplicated().any():
        raise ValueError("Existen ejecuciones duplicadas.")

    # Comprobar que todas las ejecuciones han finalizado
    # correctamente, sin errores ni estados TIMEOUT.
    if not df["status"].eq("OK").all():
        raise ValueError("Existen ejecuciones no exitosas.")

    # Solo se consideran válidas las soluciones que satisfacen
    # las restricciones duras del Nurse Rostering Problem.
    if not df["feasible"].eq(True).all():
        raise ValueError("Existen soluciones no factibles.")

    # Todas las soluciones deben disponer de un valor objetivo
    # para poder realizar las comparaciones estadísticas.
    if df["objective"].isna().any():
        raise ValueError("Existen valores objetivo ausentes.")

    # Extraer el nombre del parámetro estudiado.
    # Cada configuración de sensibilidad modifica un único parámetro.
    # Por ejemplo: {"swap_probability": 0.50}.
    df["parameter"] = df["params"].apply(
        lambda params: next(iter(params.keys()))
    )

    # Extraer el valor numérico del parámetro correspondiente.
    # En el ejemplo anterior, el valor extraído sería 0.50.
    df["value"] = df["params"].apply(
        lambda params: next(iter(params.values()))
    )

    return df


# ============================================================
# 3. ANÁLISIS ESTADÍSTICO
# ============================================================

def calculate_statistics(df):
    """
    Calcula estadísticas descriptivas de los resultados experimentales.

    Las ejecuciones se agrupan por algoritmo, parámetro, valor
    del parámetro e instancia. De esta forma, se comparan las
    configuraciones sin mezclar resultados de diferentes problemas.

    Parameters
    ----------
    df : pd.DataFrame
        Resultados experimentales previamente validados.

    Returns
    -------
    pd.DataFrame
        Tabla resumen con el número de repeticiones, media,
        mediana, desviación típica muestral, mínimo, máximo
        y tiempo medio de ejecución de cada grupo experimental.
    """

    summary = (
        # Agrupar las repeticiones correspondientes a una misma
        # configuración experimental sobre una misma instancia.
        df.groupby(
            ["method", "parameter", "value", "instance"]
        )

        # Calcular las estadísticas descriptivas de cada grupo.
        .agg(
            # Número de ejecuciones con valor objetivo disponible.
            repetitions=("objective", "count"),

            # Calidad media de las soluciones obtenidas.
            mean=("objective", "mean"),

            # Valor central de las soluciones obtenidas.
            median=("objective", "median"),

            # Desviación típica muestral (ddof=1).
            # Permite estudiar la variabilidad entre semillas.
            std=("objective", "std"),

            # Mejor solución encontrada, dado que se minimiza.
            minimum=("objective", "min"),

            # Peor solución encontrada.
            maximum=("objective", "max"),

            # Tiempo medio de ejecución, expresado en segundos.
            mean_time=("elapsed", "mean"),
        )

        # Convertir las variables de agrupación en columnas
        # ordinarias para facilitar la exportación y visualización.
        .reset_index()
    )

    return summary


# ============================================================
# 4. GENERACIÓN DE REPRESENTACIONES GRÁFICAS
# ============================================================

def generate_figures(summary):
    """
    Genera las gráficas del análisis de sensibilidad.

    Se crea una figura por algoritmo, con una subgráfica para
    cada instancia estudiada.

    Cada punto representa la penalización media obtenida para
    una configuración. Las barras de error representan una
    desviación típica muestral por encima y por debajo de la media.

    La configuración seleccionada para el benchmark definitivo
    se destaca mediante un marcador verde.

    Parameters
    ----------
    summary : pd.DataFrame
        Tabla de estadísticas descriptivas obtenida mediante
        calculate_statistics().

    Returns
    -------
    None
        Las figuras se guardan directamente en el directorio
        de salida en formatos PNG y SVG.
    """

    # Configuración gráfica de cada algoritmo.
    # Los valores seleccionados corresponden a las configuraciones
    # con menor penalización media en las dos instancias estudiadas.
    settings = {
        "metaheuristic": {
            "title": "Local Search",
            "parameter": "swap_probability",
            "selected": 0.50,
        },
        "vns_tabu": {
            "title": "VNS + Tabu Search",
            "parameter": "cand_size",
            "selected": 200,
        },
    }

    # Generar una figura independiente para cada algoritmo.
    for method, config in settings.items():

        # Seleccionar únicamente las estadísticas del método actual.
        data = summary[summary["method"] == method]

        # Obtener las instancias estudiadas, sin duplicados
        # y ordenadas por su identificador.
        instances = sorted(data["instance"].unique())

        # Crear una figura con una subgráfica por instancia.
        # Los ejes verticales son independientes para facilitar
        # la visualización de diferencias entre configuraciones.
        fig, axes = plt.subplots(
            1, len(instances),
            figsize=(10, 4.5),
            sharey=False,
        )

        # Representar los resultados de cada instancia.
        for ax, instance in zip(axes, instances):

            # Filtrar los resultados de la instancia actual
            # y ordenar las configuraciones por valor del parámetro.
            subset = (
                data[data["instance"] == instance]
                .sort_values("value")
            )

            # Utilizar posiciones equidistantes en el eje horizontal.
            # Cada posición representa una configuración evaluada,
            # independientemente de la distancia numérica entre valores.
            x = list(range(len(subset)))

            # Representar la penalización media de cada configuración
            # junto con su desviación típica muestral.
            # Las barras de error describen la variabilidad observada,
            # no constituyen intervalos de confianza.
            ax.errorbar(
                x,
                subset["mean"],
                yerr=subset["std"],
                fmt="o-",
                color="#64748b",
                linewidth=1.8,
                markersize=6,
                capsize=5,
            )

            # Identificar la configuración seleccionada para
            # el benchmark definitivo.
            selected = subset[
                subset["value"] == config["selected"]
            ]

            # Destacar la configuración seleccionada si está
            # presente entre los resultados de la instancia.
            if not selected.empty:

                # Obtener su posición en el eje horizontal.
                position = subset["value"].tolist().index(
                    config["selected"]
                )

                # Superponer un marcador verde sobre su valor medio.
                # zorder=5 permite mostrarlo por encima de la línea.
                ax.scatter(
                    position,
                    selected["mean"].iloc[0],
                    color="#16a34a",
                    s=90,
                    zorder=5,
                    label="Selected configuration",
                )

            # Establecer las posiciones de las etiquetas del eje X.
            ax.set_xticks(x)

            # Formatear los valores según el tipo de parámetro:
            # dos decimales para probabilidades y números enteros
            # para el tamaño del conjunto de candidatos.
            if method == "metaheuristic":
                labels = [
                    f"{v:.2f}" for v in subset["value"]
                ]
            else:
                labels = [
                    f"{v:.0f}" for v in subset["value"]
                ]

            ax.set_xticklabels(labels)

            # Mostrar el identificador de la instancia sin
            # la extensión .json.
            ax.set_title(
                f"Instance {Path(instance).stem}"
            )

            # Etiquetar los ejes con el parámetro estudiado
            # y el valor de la función objetivo.
            ax.set_xlabel(config["parameter"])
            ax.set_ylabel("Objective value")

            # Añadir una cuadrícula horizontal para facilitar
            # la comparación visual de las penalizaciones.
            ax.grid(
                axis="y",
                linestyle="--",
                alpha=0.25,
            )

            # Eliminar los bordes superior y derecho para
            # obtener una representación gráfica más limpia.
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)

            # Incorporar la leyenda de la configuración seleccionada.
            ax.legend(frameon=False, fontsize=8)

        # Añadir un título general que identifique el algoritmo.
        fig.suptitle(
            f"Sensitivity analysis - {config['title']}",
            fontsize=14,
            fontweight="bold",
        )

        # Ajustar automáticamente la distribución de los elementos
        # para evitar solapamientos entre títulos, ejes y etiquetas.
        fig.tight_layout()

        # Exportar la figura en formato PNG con alta resolución,
        # adecuado para presentaciones y documentación.
        fig.savefig(
            FIGURES_DIR / f"sensibilidad_{method}.png",
            dpi=300,
            bbox_inches="tight",
        )

        # Exportar también en formato vectorial SVG, que permite
        # ampliar la figura sin pérdida de calidad.
        fig.savefig(
            FIGURES_DIR / f"sensibilidad_{method}.svg",
            bbox_inches="tight",
        )

        # Cerrar la figura para liberar los recursos de memoria
        # utilizados por Matplotlib.
        plt.close(fig)


# ============================================================
# 5. FLUJO PRINCIPAL DEL ANÁLISIS
# ============================================================

def main():
    """
    Coordina el proceso completo de análisis de sensibilidad.

    Carga y valida los resultados originales, calcula las
    estadísticas descriptivas, exporta la tabla resumen,
    genera las figuras y muestra los resultados por terminal.

    Returns
    -------
    None
    """

    # Cargar los resultados y comprobar su validez antes
    # de realizar cualquier análisis estadístico.
    df = load_results()

    # Calcular las estadísticas de cada configuración e instancia.
    summary = calculate_statistics(df)

    # Exportar las estadísticas a un archivo CSV.
    # Se conservan cuatro decimales y se omite el índice
    # interno del DataFrame.
    summary.to_csv(
        TABLES_DIR / "sensibilidad_por_instancia.csv",
        index=False,
        float_format="%.4f",
    )

    # Generar las representaciones gráficas de ambos algoritmos.
    generate_figures(summary)

    # Mostrar información sobre la validación de los resultados.
    print("VALIDACION CORRECTA")
    print(f"Ejecuciones: {len(df)}")

    # Mostrar las estadísticas por terminal, redondeadas
    # a dos decimales para facilitar su lectura.
    # Este redondeo no modifica la tabla original.
    print("\nESTADISTICAS DE SENSIBILIDAD\n")
    print(summary.round(2).to_string(index=False))

    # Informar de la ubicación de los archivos generados.
    print("\nTablas guardadas en:", TABLES_DIR)
    print("Figuras guardadas en:", FIGURES_DIR)



if __name__ == "__main__":
    main()