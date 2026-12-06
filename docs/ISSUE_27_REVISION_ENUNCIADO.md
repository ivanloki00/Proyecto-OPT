# Revisión del issue #27 frente al enunciado oficial (06/12/2026)

Fuente primaria: cuaderno `Project - OPT 2026` suministrado por el profesor (exportación `project_opt_2026.py`), apartado *Implementation requirements* y apartado *Project report*. Esta revisión complementa `ISSUE_27_FORMULACION_METODOLOGIA.md`, no lo sustituye.

## Correspondencia confirmada

- El enunciado define como factible un horario con una persona cualificada por turno/día y como máximo un turno diario por profesional. El código MILP y el evaluador emplean estas dos reglas obligatorias.
- El objetivo suma desviaciones frente al horario ideal, incluida demanda y preferencias. Se describen nueve familias en el proyecto; nuestro borrador identifica S1–S9.
- El modelo MILP se implementa en `files/milp.py` con OR-Tools `pywraplp`.
- El protocolo del profesor fija 120 segundos por ejecución, incluyendo lectura, inicialización, construcción y búsqueda. El protocolo del equipo sigue ese presupuesto.
- **Orden de argumentos:** aunque el texto narrativo del cuaderno dice primero ruta y luego tiempo, la plantilla oficial `files/metaheuristic.py` contiene `def __init__(self,time_deadline,problem_path,**kwargs)`, y un ejemplo `Metaheuristic(20, 'instance1.txt', ...)`. Por tanto, es correcto conservar el orden **tiempo, ruta** y no modificar las cabeceras obligatorias.

## Ajustes pendientes para convertir el borrador #27 en informe definitivo

1. **Formalizar S3–S9:** el borrador define las nueve penalizaciones y la conjunción auxiliar, pero el artículo debe presentar las familias de restricciones lineales con nombre, todos los índices, dominio de auxiliares y explicación en lenguaje natural. En particular, explicar explícitamente el recuento de rachas cortas/largas, los indicadores de fin de semana y la detección de patrones.
2. **Métodos y ejemplos:** el artículo requiere descripción detallada de fases y operadores de la metaheurística, ejemplos/trazas y pseudocódigo. El borrador describe construcción, `swap`, `reassign` y aceptación, pero aún no aporta trazas/pseudocódigo final.
3. **Herramientas de entrega y experimentación:** el profesor pide `experiments_metaheuristic.py` y `experiments_milp.py` ejecutables y replicables. El equipo trabaja con `files/protocol.py` y `files/runner.py`; comprobar si se requieren wrappers con esos nombres y documentar las configuraciones finalmente ejecutadas. Debe confirmarlo el responsable experimental antes de afirmar cumplimiento.
4. **Idioma y formato:** el artículo final se presenta en **inglés**, plantilla IEEE y **máximo diez páginas**, con resumen de **150–250 palabras**. El borrador de trabajo está en español y no debe presentarse directamente.
5. **Estadística:** la sección experimental del informe debe apoyar sus conclusiones con pruebas de significación. Esperar los resultados definitivos trazables antes de redactar afirmaciones comparativas.
6. **Entorno y torneo:** se usará **Python 3.10**, ejecución secuencial de un hilo, RAM máxima de 8 GB y sin persistencia de información entre ejecuciones. Nuestros tests del #19 se ejecutaron con Python 3.13: hace falta una validación de compatibilidad real antes de certificar torneo.
7. **Integración:** en `main`, el `files/metaheuristic.py` sigue siendo plantilla, mientras el algoritmo probado está en `tarea_3_local_search/metaheuristic.py`; no confundir cierre de desarrollo de Lidia con incorporación final al paquete de entrega.
8. **Auditoría de IA:** la sección obligatoria del artículo debe indicar qué hizo la IA, qué se aceptó/corrigió y cómo se verificó, sin inventar casos para otros integrantes.

## Revisión solicitada

- Camilo: formulación completa de indicadores S3–S9 y compatibilidad OR-Tools/Python 3.10.
- Lidia e Iván: archivo de entrega, cabeceras y pseudocódigo fiel a implementación.
- Isaac y responsables de benchmarks: nombres de scripts finales, repeticiones, configuraciones y evidencia estadística.
- Sergio: integración del texto en IEEE, revisión crítica de las pruebas, trazabilidad bibliográfica y defensa oral.
