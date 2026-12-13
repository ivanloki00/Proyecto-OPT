"""
Ejecución de los experimentos de sensibilidad (tarea #26).

Este script estudia la influencia de determinados parámetros sobre
el rendimiento de las dos metaheurísticas desarrolladas para el
Nurse Rostering Problem:

    - Búsqueda local: swap_probability.
    - VNS + Tabu Search: cand_size.

El diseño experimental contempla tres configuraciones por algoritmo,
dos instancias y tres repeticiones por configuración e instancia,
con un presupuesto temporal de 120 segundos por ejecución.

En total, se realizan 36 ejecuciones experimentales.

El script reutiliza el protocolo y el runner del proyecto para
garantizar unas condiciones de ejecución coherentes con las del
benchmark definitivo.

Los resultados se almacenan progresivamente en formato JSONL,
permitiendo reanudar los experimentos en caso de interrupción
sin repetir las ejecuciones previamente registradas.

Ejecución desde la raíz del repositorio:
    python -m analisis_experimental.sensibilidad
"""

import sys
import json
from pathlib import Path


# ============================================================
# 1. CONFIGURACIÓN DE RUTAS E IMPORTACIONES
# ============================================================

# Directorio raíz del repositorio.
# Se obtiene a partir de la ubicación del propio script para
# evitar utilizar rutas absolutas dependientes del ordenador.
ROOT_DIR = Path(__file__).resolve().parent.parent

# Directorio que contiene el protocolo y el runner del proyecto.
FILES_DIR = ROOT_DIR / "files"

# Directorio que contiene las instancias del problema.
INSTANCES_DIR = ROOT_DIR / "instances"

# Directorio destinado a los scripts y resultados experimentales.
RESULTS_DIR = ROOT_DIR / "analisis_experimental"

# Añadir el directorio files a las rutas de búsqueda de Python
# para poder importar los módulos internos del proyecto.
sys.path.insert(0, str(FILES_DIR))

# Reutilizar el protocolo experimental del equipo.
import protocol

# Importar las funciones necesarias para ejecutar un experimento
# individual y obtener el identificador del commit de Git.
from runner import run_one, git_commit


# ============================================================
# 2. DISEÑO EXPERIMENTAL
# ============================================================

# Configuraciones de parámetros que se evaluarán para cada algoritmo.
#
# Se aplica un análisis de sensibilidad de un factor cada vez:
# se modifica un único parámetro por algoritmo y se mantienen
# los restantes en sus valores por defecto.
CONFIGS = {

    # Búsqueda local:
    # estudiar la influencia de la probabilidad de utilizar
    # movimientos de intercambio entre enfermeros.
    "metaheuristic": {
        "swap_low": {"swap_probability": 0.25},
        "default": {"swap_probability": 0.50},
        "swap_high": {"swap_probability": 0.75},
    },

    # VNS + Tabu Search:
    # estudiar la influencia del tamaño del conjunto de
    # candidatos considerado durante la búsqueda tabú.
    "vns_tabu": {
        "cand_low": {"cand_size": 100},
        "default": {"cand_size": 200},
        "cand_high": {"cand_size": 400},
    },
}

# Instancias seleccionadas para el análisis de sensibilidad.
# Permiten estudiar el comportamiento de las configuraciones
# sobre dos problemas diferentes sin ejecutar todas las
# instancias del benchmark definitivo.
INSTANCES = ["01.json", "06.json"]

# Número de repeticiones por configuración e instancia.
# Las distintas semillas permiten estudiar la variabilidad
# asociada al carácter estocástico de las metaheurísticas.
REPETITIONS = 3

# Presupuesto temporal máximo por ejecución, expresado en segundos.
# Se utiliza el mismo presupuesto que en el benchmark definitivo
# para seleccionar los parámetros bajo condiciones comparables.
DEADLINE = 120

# Número total de ejecuciones:
# 2 algoritmos x 3 configuraciones x 2 instancias x 3 repeticiones = 36.
#
# Presupuesto computacional nominal:
# 36 ejecuciones x 120 segundos = 4320 segundos (72 minutos).

# Archivo de salida en formato JSON Lines (JSONL).
# Cada línea contiene los resultados de una ejecución individual.
OUTPUT = RESULTS_DIR / "resultados_sensibilidad.jsonl"


# ============================================================
# 3. CONSTRUCCIÓN DE LA MATRIZ EXPERIMENTAL
# ============================================================

def build_matrix():
    """
    Construye la matriz completa de experimentos de sensibilidad.

    Genera todas las combinaciones de instancias, repeticiones,
    algoritmos y configuraciones de parámetros establecidas
    en el diseño experimental.

    Cada ejecución contiene la información necesaria para
    ser procesada por el runner del proyecto.

    Las semillas se generan mediante el protocolo experimental,
    de forma que las distintas configuraciones de una misma
    instancia y repetición utilicen la misma semilla.

    Returns
    -------
    list of dict
        Lista de diccionarios que representan las 36 ejecuciones
        previstas en el análisis de sensibilidad.
    """

    # Lista que almacenará todas las ejecuciones experimentales.
    runs = []

    # Recorrer las instancias seleccionadas.
    for instance in INSTANCES:

        # Generar las repeticiones correspondientes a cada instancia.
        for rep in range(REPETITIONS):

            # Recorrer los algoritmos incluidos en el análisis.
            for method, configs in CONFIGS.items():

                # Recorrer las configuraciones de parámetros
                # definidas para el algoritmo actual.
                for config, params in configs.items():

                    # Construir el diccionario con toda la
                    # información necesaria para una ejecución.
                    run = {

                        # Identificador único de la ejecución.
                        # Permite distinguir experimentos y evitar
                        # repetir aquellos que ya están registrados.
                        "run_id": (
                            f"{method}|{config}|{instance}|{rep}"
                        ),

                        # Identificador del algoritmo evaluado.
                        "method": method,

                        # Nombre de la configuración experimental.
                        "config": config,

                        # Diccionario con los parámetros específicos
                        # de la configuración que se está evaluando.
                        "params": params,

                        # Ruta de importación de la clase que implementa
                        # el algoritmo, obtenida del protocolo del equipo.
                        "clase": protocol.METHODS[method]["clase"],

                        # Nombre del archivo de la instancia.
                        "instance": instance,

                        # Ruta completa al archivo de la instancia
                        # que deberá cargar el runner.
                        "path": str(INSTANCES_DIR / instance),

                        # Índice de la repetición experimental.
                        "repetition": rep,

                        # Generar una semilla reproducible mediante
                        # la función definida en el protocolo.
                        #
                        # Al depender únicamente de la instancia y
                        # la repetición, las configuraciones comparadas
                        # utilizan las mismas semillas.
                        "seed": protocol.seed_for(instance, rep),

                        # Presupuesto temporal asignado a la ejecución.
                        "deadline": DEADLINE,
                    }

                    # Incorporar la ejecución a la matriz experimental.
                    runs.append(run)

    return runs


# ============================================================
# 4. RECUPERACIÓN DE EJECUCIONES PREVIAS
# ============================================================

def load_completed():
    """
    Recupera los identificadores de las ejecuciones ya registradas.

    Si existe un archivo de resultados, se leen sus líneas y se
    almacenan los identificadores de las ejecuciones anteriores.

    Esta funcionalidad permite reanudar el análisis de sensibilidad
    después de una interrupción sin repetir los experimentos
    cuyos resultados ya se han guardado.

    Se consideran registradas todas las ejecuciones presentes
    en el archivo, independientemente de su estado de finalización.

    Returns
    -------
    set
        Conjunto de identificadores de ejecuciones registradas
        previamente. Si el archivo no existe, devuelve un
        conjunto vacío.
    """

    # Utilizar un conjunto para almacenar identificadores únicos
    # y realizar búsquedas eficientes durante la reanudación.
    completed = set()

    # Comprobar si existen resultados de ejecuciones anteriores.
    if OUTPUT.exists():

        # Abrir el archivo en modo lectura con codificación UTF-8.
        with OUTPUT.open(encoding="utf-8") as file:

            # Cada línea del archivo JSONL representa una ejecución.
            for line in file:

                # Ignorar posibles líneas vacías.
                if line.strip():

                    # Convertir la línea JSON en un diccionario Python.
                    result = json.loads(line)

                    # Registrar el identificador de la ejecución.
                    completed.add(result["run_id"])

    return completed


# ============================================================
# 5. EJECUCIÓN Y REGISTRO DE LOS EXPERIMENTOS
# ============================================================

def main():
    """
    Coordina la ejecución completa del análisis de sensibilidad.

    Construye la matriz experimental, identifica las ejecuciones
    pendientes y las procesa secuencialmente mediante el runner
    del proyecto.

    Después de cada ejecución, guarda los resultados en el
    archivo JSONL y muestra información sobre el progreso.

    También obtiene el identificador del commit de Git para
    asociar los nuevos resultados a la versión del código
    utilizada durante la ejecución.

    Returns
    -------
    None
        Los resultados se almacenan directamente en el archivo
        resultados_sensibilidad.jsonl.
    """

    # Construir la matriz con todas las ejecuciones previstas.
    runs = build_matrix()

    # Recuperar los identificadores de las ejecuciones anteriores.
    completed = load_completed()

    # Seleccionar únicamente las ejecuciones que todavía
    # no tienen un resultado registrado.
    pending = [
        run for run in runs
        if run["run_id"] not in completed
    ]

    # Obtener el identificador del commit actual de Git.
    # Permite mantener la trazabilidad de la versión del código
    # asociada a los nuevos resultados experimentales.
    commit = git_commit()

    # Mostrar información inicial sobre el estado del experimento.
    print(f"Commit: {commit}")
    print(f"Ejecuciones totales: {len(runs)}")
    print(f"Ejecuciones completadas: {len(completed)}")
    print(f"Ejecuciones pendientes: {len(pending)}")

    # Ejecutar secuencialmente los experimentos pendientes.
    # La numeración comienza en 1 para facilitar el seguimiento.
    for i, run in enumerate(pending, start=1):

        # Ejecutar el algoritmo mediante el runner del proyecto,
        # utilizando la configuración, instancia, semilla y
        # presupuesto temporal definidos en la matriz experimental.
        result = run_one(run, commit)

        # Guardar el resultado inmediatamente después de finalizar
        # cada ejecución, en lugar de esperar a que termine
        # todo el análisis de sensibilidad.
        #
        # El modo append ("a") conserva los resultados anteriores
        # y añade los nuevos al final del archivo.
        with OUTPUT.open("a", encoding="utf-8") as file:

            # Serializar el diccionario de resultados en formato JSON.
            # El salto de línea permite almacenar cada ejecución
            # como un registro independiente en el archivo JSONL.
            #
            # ensure_ascii=False conserva los caracteres Unicode.
            file.write(
                json.dumps(result, ensure_ascii=False) + "\n"
            )

        # Mostrar el progreso de las ejecuciones pendientes,
        # incluyendo el identificador del experimento, su estado,
        # el valor objetivo y el tiempo empleado en segundos.
        print(
            f"[{i}/{len(pending)}] "
            f"{run['run_id']} -> "
            f"{result['status']} "
            f"obj={result['objective']} "
            f"t={result['elapsed']:.3f}s",

            # Forzar la actualización inmediata de la terminal
            # para poder supervisar los experimentos en tiempo real.
            flush=True,
        )


if __name__ == "__main__":
    main()