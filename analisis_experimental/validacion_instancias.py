"""
Validación de instancias y comprobación del evaluador (tarea #20).

Este script comprueba el funcionamiento del evaluador de soluciones
del Nurse Rostering Problem sobre las siete instancias del proyecto.

Para cada instancia se construyen tres casos de control:

    1. Solución factible: todos los turnos están cubiertos por
       enfermeros que poseen las habilidades requeridas.

    2. Solución vacía: ningún enfermero tiene turnos asignados,
       por lo que se incumplen las restricciones de cobertura.

    3. Solución con asignación no cualificada: se introduce
       deliberadamente una asignación que incumple una restricción
       de habilidad, manteniendo la cobertura de los turnos.

Los resultados obtenidos mediante el evaluador se comparan con
los resultados esperados para cada caso de control.

En total, se realizan 21 pruebas de validación:
    7 instancias x 3 casos de control.

Los resultados se almacenan en un archivo CSV para facilitar
su revisión y garantizar la trazabilidad de las comprobaciones.

Ejecución desde la raíz del repositorio:
    python -m analisis_experimental.validacion_instancias
"""

import json
import csv
import time
from pathlib import Path

# Importar el evaluador común del proyecto y la constante OFF,
# que representa la ausencia de un turno asignado.
from files.schedule_evaluator import evaluate_schedule, OFF


# ============================================================
# 1. CONFIGURACIÓN DE RUTAS
# ============================================================

# Directorio raíz del repositorio.
# Se obtiene a partir de la ubicación del propio script para
# garantizar su portabilidad entre diferentes ordenadores.
ROOT_DIR = Path(__file__).resolve().parent.parent

# Directorio que contiene las instancias del problema.
INSTANCES_DIR = ROOT_DIR / "instances"

# Directorio destinado a los resultados experimentales.
RESULTS_DIR = ROOT_DIR / "analisis_experimental"


# ============================================================
# 2. CARGA DE INSTANCIAS
# ============================================================

def load_instance(path):
    """
    Carga una instancia del Nurse Rostering Problem.

    Lee el archivo JSON correspondiente y convierte su contenido
    en una estructura de datos de Python.

    Parameters
    ----------
    path : str or Path
        Ruta al archivo JSON que contiene la instancia.

    Returns
    -------
    dict
        Diccionario con la información de la instancia,
        incluyendo enfermeros, turnos, habilidades, horizonte
        temporal y demás datos del problema.
    """

    # Abrir el archivo en modo lectura con codificación UTF-8.
    with open(path, "r", encoding="utf-8") as file:

        # Deserializar el contenido JSON en un diccionario Python.
        return json.load(file)


# ============================================================
# 3. CONSTRUCCIÓN DE CASOS DE CONTROL
# ============================================================

def create_empty_schedule(instance):
    """
    Construye una planificación completamente vacía.

    La planificación se representa mediante una matriz en la que
    cada fila corresponde a un enfermero y cada columna a un día
    del horizonte temporal.

    Todas las posiciones se inicializan con la constante OFF,
    indicando que ningún enfermero tiene un turno asignado.

    Esta planificación se utiliza tanto como caso de control
    infactible como punto de partida para construir otros casos.

    Parameters
    ----------
    instance : dict
        Información de la instancia del problema.

    Returns
    -------
    list of list
        Matriz de dimensiones número de enfermeros por número
        de días, inicializada completamente con OFF.
    """

    # Obtener el horizonte temporal de la instancia.
    days = instance["number_of_days"]

    # Obtener la lista de enfermeros disponibles.
    nurses = instance["nurses"]

    # Crear una fila independiente para cada enfermero,
    # asignando inicialmente OFF a todos los días.
    return [[OFF for _ in range(days)] for _ in nurses]


def create_feasible_schedule(instance):
    """
    Construye una planificación destinada a ser factible.

    Se utiliza un procedimiento constructivo voraz (greedy)
    que recorre los días y los turnos de la instancia.

    Para cada turno, se selecciona el primer enfermero que:

        - Posee la habilidad requerida por el turno.
        - No tiene otro turno asignado durante ese mismo día.

    El objetivo es construir una solución que satisfaga las
    restricciones duras comprobadas por el evaluador, sin
    optimizar las penalizaciones de las restricciones blandas.

    Parameters
    ----------
    instance : dict
        Información de la instancia del problema.

    Returns
    -------
    list of list
        Matriz de asignaciones de turnos a enfermeros y días.

    Raises
    ------
    ValueError
        Si el procedimiento constructivo no encuentra un
        enfermero cualificado disponible para algún turno.
    """

    # Partir de una planificación sin turnos asignados.
    schedule = create_empty_schedule(instance)

    # Obtener los elementos necesarios para construir la solución.
    nurses = instance["nurses"]
    shifts = instance["shifts"]
    days = instance["number_of_days"]

    # Recorrer todos los días del horizonte temporal.
    for day in range(days):

        # Registrar los enfermeros que ya tienen un turno
        # asignado durante el día actual.
        #
        # El conjunto se reinicia al comenzar cada nuevo día,
        # ya que un enfermero puede trabajar en días diferentes.
        assigned_nurses = set()

        # Recorrer todos los tipos de turno que deben cubrirse.
        for shift in shifts:

            # Obtener el identificador del turno.
            shift_id = shift["shift_id"]

            # Obtener la habilidad necesaria para realizarlo.
            required_skill = shift["needed_skill"]

            # Buscar el primer enfermero disponible y cualificado.
            # enumerate proporciona tanto el índice del enfermero
            # como el diccionario con sus características.
            for i, nurse in enumerate(nurses):

                # Comprobar simultáneamente que el enfermero:
                # 1. No tiene otro turno asignado ese día.
                # 2. Posee la habilidad requerida.
                if (
                    i not in assigned_nurses
                    and required_skill in nurse["skills"]
                ):

                    # Asignar el turno al enfermero seleccionado.
                    schedule[i][day] = shift_id

                    # Registrar al enfermero como ocupado durante
                    # el día actual para evitar asignaciones múltiples.
                    assigned_nurses.add(i)

                    # Finalizar la búsqueda una vez cubierto el turno.
                    break

            # El bloque else de un bucle for se ejecuta cuando
            # el bucle termina sin haber ejecutado ningún break.
            #
            # En este caso, significa que el procedimiento no ha
            # encontrado un enfermero disponible y cualificado.
            else:
                raise ValueError(
                    f"No qualified nurse available for "
                    f"{shift_id} on day {day}"
                )

    return schedule


def create_unqualified_schedule(instance):
    """
    Construye una planificación con una violación de habilidad.

    Se parte de una solución construida mediante el procedimiento
    factible y se introduce deliberadamente una asignación de
    turno a un enfermero que no posee la habilidad requerida.

    La nueva asignación se realiza durante el primer día sobre
    un enfermero que inicialmente tenía asignado OFF.

    De esta forma, se pretende introducir exactamente una
    violación de habilidad sin eliminar ninguna asignación
    existente ni generar asignaciones múltiples en un mismo día.

    Parameters
    ----------
    instance : dict
        Información de la instancia del problema.

    Returns
    -------
    list of list
        Matriz de asignaciones con una violación de habilidad
        introducida intencionadamente.

    Raises
    ------
    ValueError
        Si no es posible construir el caso de control mediante
        una asignación no cualificada durante el primer día.
    """

    # Partir de una planificación destinada a ser factible.
    schedule = create_feasible_schedule(instance)

    # Obtener los enfermeros y turnos de la instancia.
    nurses = instance["nurses"]
    shifts = instance["shifts"]

    # Recorrer los turnos para identificar una habilidad requerida.
    for shift in shifts:

        required_skill = shift["needed_skill"]

        # Buscar un enfermero que no posea dicha habilidad.
        for i, nurse in enumerate(nurses):

            # El enfermero debe cumplir dos condiciones:
            #
            # 1. No poseer la habilidad requerida por el turno.
            # 2. No tener ningún turno asignado durante el día 0.
            #
            # La segunda condición evita sustituir una asignación
            # válida y provocar una violación adicional de cobertura.
            if (
                required_skill not in nurse["skills"]
                and schedule[i][0] == OFF
            ):

                # Introducir deliberadamente una asignación inválida.
                schedule[i][0] = shift["shift_id"]

                # Devolver inmediatamente la planificación para
                # introducir únicamente una asignación no cualificada.
                return schedule

    # Si no se encuentra ninguna combinación adecuada,
    # no es posible construir el caso de control previsto.
    raise ValueError(
        "Could not create an unqualified assignment"
    )


# ============================================================
# 4. EVALUACIÓN DE LOS CASOS DE CONTROL
# ============================================================

def evaluate_control_cases(instance, instance_name):
    """
    Evalúa los tres casos de control de una instancia.

    Para cada planificación se establece previamente el estado
    de factibilidad esperado y el número de violaciones de
    restricciones duras que debería detectar el evaluador.

    Los resultados obtenidos se comparan con los esperados
    para determinar si cada prueba se ha superado correctamente.

    También se registra la penalización total, el desglose de
    penalizaciones y el tiempo empleado por el evaluador.

    Parameters
    ----------
    instance : dict
        Información de la instancia que se desea validar.

    instance_name : str
        Identificador de la instancia evaluada.

    Returns
    -------
    list of dict
        Lista con los resultados de los tres casos de control,
        incluyendo los valores esperados, los observados y
        el indicador de superación de cada prueba.
    """

    # Cada caso de control se representa mediante una tupla:
    #
    # (
    #     nombre del caso,
    #     planificación,
    #     factibilidad esperada,
    #     número esperado de violaciones duras
    # )
    cases = [

        # Caso 1: planificación que debe satisfacer todas
        # las restricciones duras comprobadas por el evaluador.
        (
            "feasible",
            create_feasible_schedule(instance),
            True,
            0
        ),

        # Caso 2: planificación completamente vacía.
        #
        # Al no existir ninguna asignación, se espera una
        # violación de cobertura por cada turno y cada día.
        #
        # El número esperado de violaciones se calcula a partir
        # de las dimensiones de la instancia, evitando fijar
        # manualmente el valor 140.
        (
            "empty",
            create_empty_schedule(instance),
            False,
            instance["number_of_days"] * len(instance["shifts"]),
        ),

        # Caso 3: planificación con una asignación no cualificada.
        #
        # Se espera una única violación de habilidad y, por tanto,
        # una solución infactible.
        (
            "unqualified",
            create_unqualified_schedule(instance),
            False,
            1
        ),
    ]

    # Lista que almacenará los resultados de los casos de control.
    results = []

    # Evaluar individualmente cada planificación.
    for name, schedule, expected_feasible, expected_violations in cases:

        # Registrar el instante inicial mediante un reloj de
        # alta resolución adecuado para medir intervalos temporales.
        start = time.perf_counter()

        # Evaluar la planificación mediante el evaluador común
        # del proyecto, utilizado también en los experimentos.
        evaluation = evaluate_schedule(schedule, instance)

        # Calcular el tiempo empleado exclusivamente por el
        # evaluador, sin incluir la construcción de la planificación.
        elapsed = time.perf_counter() - start

        # Una prueba se considera superada únicamente cuando:
        #
        # 1. La factibilidad observada coincide con la esperada.
        # 2. El número de violaciones coincide con el esperado.
        passed = (
            evaluation.feasible == expected_feasible
            and len(evaluation.violations) == expected_violations
        )

        # Construir el registro de resultados de la prueba.
        result = {

            # Identificador de la instancia evaluada.
            "instance": instance_name,

            # Nombre del caso de control.
            "case": name,

            # Estado de factibilidad obtenido mediante el evaluador.
            "feasible": evaluation.feasible,

            # Estado de factibilidad esperado.
            "expected_feasible": expected_feasible,

            # Número de violaciones de restricciones duras detectadas.
            "hard_violations": len(evaluation.violations),

            # Número de violaciones que debería detectar el evaluador.
            "expected_violations": expected_violations,

            # Valor de la función objetivo devuelto por el evaluador.
            "total_penalty": evaluation.total_penalty,

            # Tiempo de evaluación expresado en segundos.
            "evaluation_time": elapsed,

            # Indicador de superación del caso de control.
            "passed": passed,
        }

        # Incorporar al registro el desglose de las penalizaciones
        # proporcionado por el evaluador.
        #
        # update añade las entradas del diccionario de penalizaciones
        # al diccionario de resultados.
        result.update(evaluation.penalties)

        # Almacenar el resultado completo de la prueba.
        results.append(result)

    return results


# ============================================================
# 5. EXPORTACIÓN DE RESULTADOS
# ============================================================

def save_results(results):
    """
    Exporta los resultados de validación a un archivo CSV.

    Cada fila representa un caso de control de una instancia
    e incluye los resultados esperados, los obtenidos y el
    indicador de superación de la prueba.

    Parameters
    ----------
    results : list of dict
        Lista de resultados obtenidos durante la validación.

    Returns
    -------
    None
        Los resultados se guardan directamente en el archivo
        resultados_validacion.csv.
    """

    # Definir la ruta del archivo de salida.
    output_path = RESULTS_DIR / "resultados_validacion.csv"

    # Abrir el archivo en modo escritura.
    #
    # El modo "w" sustituye los resultados de una validación
    # anterior por los obtenidos en la ejecución actual.
    #
    # newline="" evita la aparición de líneas vacías adicionales
    # al escribir archivos CSV, especialmente en Windows.
    with open(output_path, "w", newline="", encoding="utf-8") as file:

        # Crear un escritor CSV basado en diccionarios.
        #
        # Los nombres de las columnas se obtienen a partir
        # de las claves del primer resultado registrado.
        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys())
        )

        # Escribir la cabecera con los nombres de las columnas.
        writer.writeheader()

        # Escribir todos los resultados de validación.
        writer.writerows(results)

    # Informar de la ubicación del archivo generado.
    print(f"\nResultados guardados en: {output_path}")


# ============================================================
# 6. FLUJO PRINCIPAL DE VALIDACIÓN
# ============================================================

def main():
    """
    Coordina el proceso completo de validación de instancias.

    Localiza los archivos JSON disponibles, construye y evalúa
    los tres casos de control de cada instancia y almacena
    los resultados obtenidos.

    Finalmente, exporta los resultados a un archivo CSV y
    muestra un resumen del número de pruebas superadas.

    Returns
    -------
    None
    """

    # Localizar todos los archivos JSON del directorio de instancias.
    #
    # sorted garantiza un orden consistente de procesamiento
    # y facilita la comparación de resultados entre ejecuciones.
    instance_paths = sorted(INSTANCES_DIR.glob("*.json"))

    # Lista que almacenará los resultados de todas las instancias.
    all_results = []

    # Procesar individualmente cada instancia.
    for path in instance_paths:

        # Cargar los datos de la instancia actual.
        instance = load_instance(path)

        # Construir y evaluar sus tres casos de control.
        #
        # path.stem devuelve el nombre del archivo sin la
        # extensión .json, por ejemplo, "01".
        results = evaluate_control_cases(instance, path.stem)

        # Incorporar los resultados de la instancia a la lista global.
        all_results.extend(results)

        # Mostrar el identificador de la instancia evaluada.
        print(f"\nInstancia: {path.stem}")

        # Mostrar los resultados de cada caso de control.
        for result in results:

            # Traducir el indicador booleano a un estado legible.
            status = "PASS" if result["passed"] else "FAIL"

            # Mostrar el nombre del caso, el estado de la prueba,
            # las violaciones detectadas y la penalización total.
            print(
                f"  {result['case']:15} "
                f"| {status} "
                f"| Violaciones: {result['hard_violations']:3} "
                f"| Penalización: {result['total_penalty']}"
            )

    # Exportar los resultados de todas las instancias.
    save_results(all_results)

    # Contabilizar las pruebas superadas.
    #
    # En Python, True equivale numéricamente a 1 y False a 0,
    # por lo que la suma permite contar los resultados positivos.
    passed = sum(result["passed"] for result in all_results)

    # Mostrar el resumen global de la validación.
    print(f"\nPruebas superadas: {passed}/{len(all_results)}")



if __name__ == "__main__":
    main()