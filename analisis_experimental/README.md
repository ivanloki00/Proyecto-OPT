# Validación y análisis experimental

## Entorno de ejecución

- Sistema operativo: Windows.
- Versión de Python: 3.10.11.
- Entorno virtual: `.venv`.
- Dependencias principales: OR-Tools, Click, func_timeout y pytest.

### Preparación del entorno

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install ortools click func_timeout pytest
python -m pip check
```

## Validación del evaluador

Se ejecutaron las pruebas unitarias y los casos calculados manualmente mediante los siguientes comandos, desde la raíz del repositorio:

```powershell
python -m pytest files/test_schedule_evaluator.py -v
python -m pytest files/test_schedule_evaluator_hand_cases.py -v
```

Resultados: 21 pruebas principales y 128 subpruebas superadas.

## Validación de las siete instancias

Se ha desarrollado el script `validacion_instancias.py`, que genera tres soluciones de control por instancia:

- Solución factible mediante una estrategia constructiva voraz.
- Solución infactible por ausencia de cobertura.
- Solución infactible por una asignación sin la habilidad requerida.

Para reproducir la validación:

```powershell
python -m analisis_experimental.validacion_instancias
```

Los resultados se almacenan en `resultados_validacion.csv`, incluyendo factibilidad, número de violaciones, penalización total, desglose de penalizaciones, tiempo de evaluación y resultado de la comprobación.

Se han superado las 21 pruebas de control correspondientes a las siete instancias.

Las soluciones factibles construidas no pretenden ser óptimas. Su finalidad es verificar el comportamiento del evaluador.

## Runner experimental

El runner permite ejecutar el protocolo piloto o la matriz experimental completa, especificar el directorio de instancias y seleccionar el archivo de salida JSONL.

Los argumentos disponibles pueden consultarse mediante:

```powershell
python files/runner.py --help
```

El runner guarda cada ejecución individualmente e identifica las ejecuciones ya registradas mediante su `run_id`, permitiendo continuar experimentos interrumpidos utilizando el mismo archivo de salida.

Los resultados del piloto y del benchmark definitivo deben almacenarse en archivos separados.