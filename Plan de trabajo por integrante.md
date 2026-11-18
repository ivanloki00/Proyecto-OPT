# Plan de trabajo por integrante

**Proyecto:** Asignacion de turnos (NRP)  
**Tablero:** [Proyecto OPT - Entrega 15 dic 2026](https://github.com/users/ivanloki00/projects/4)  
**Issues incluidos:** sub-issues #10-#33  
**Fecha de referencia:** 18 de noviembre de 2026

Este documento resume el alcance individual de los sub-issues asignados. El issue de GitHub es la referencia para el detalle, las fechas, los criterios de aceptacion y el seguimiento del estado.

## Reparto y estimacion

Cada integrante tiene cuatro sub-issues y una estimacion de 10 puntos relativos. La escala usada en las descripciones es **S = 1, M = 2, L = 3**. Los puntos sirven para comparar aproximadamente la complejidad; no equivalen a horas ni sustituyen la planificacion individual. Las fechas son ventanas objetivo y se mantienen como aparecen en GitHub.

| Integrante | Issues asignados | Carga estimada |
|---|---|---:|
| Camilo3565 | #10, #12, #14, #15 | 4 issues / 10 puntos |
| ChenyaoLidiaLin | #11, #16, #17, #18 | 4 issues / 10 puntos |
| isaachb01 | #21, #22, #23, #32 | 4 issues / 10 puntos |
| mloptab | #20, #24, #25, #26 | 4 issues / 10 puntos |
| SVidal05 | #19, #27, #28, #29 | 4 issues / 10 puntos |
| Ivan (ivanloki00) | #13, #30, #31, #33 | 4 issues / 10 puntos |

## Camilo3565 — especificacion y formulacion MILP

1. **[#10 — Mapear requisitos, evaluador y MILP actual](https://github.com/ivanloki00/Proyecto-OPT/issues/10)**  
   Trazar las dos restricciones duras y las nueve penalizaciones hasta su definicion, formula, codigo y pruebas. Identificar con precision que incorpora MILP-1 y que reglas faltan.  
   **Entregable:** matriz de trazabilidad y lista de discrepancias o decisiones pendientes.  
   **Fecha objetivo:** 17-18 nov. **Complejidad:** M (2).

2. **[#12 — Linealizar y probar rachas de trabajo y descanso](https://github.com/ivanloki00/Proyecto-OPT/issues/12)**  
   Modelar las penalizaciones por longitud de rachas de trabajo y descanso, incluidos los limites del horizonte. Explicar las variables auxiliares y conservar las restricciones duras existentes.  
   **Entregable:** formulacion lineal y pruebas comparadas con el evaluador para rachas cortas, permitidas, largas y en los bordes.  
   **Fecha objetivo:** 20-23 nov. **Complejidad:** L (3).

3. **[#14 — Modelar patrones no deseados y peticiones](https://github.com/ivanloki00/Proyecto-OPT/issues/14)**  
   Modelar ocurrencias de patrones de turnos, incluidas ventanas solapadas, y penalizaciones de solicitudes de dias o turnos libres.  
   **Entregable:** terminos MILP y pruebas que reproduzcan exactamente los conteos del evaluador, incluso para peticiones fuera del horizonte.  
   **Fecha objetivo:** 24-25 nov. **Complejidad:** L (3).

4. **[#15 — Integrar el objetivo completo y comparar con el evaluador](https://github.com/ivanloki00/Proyecto-OPT/issues/15)**  
   Integrar las nueve penalizaciones con sus pesos oficiales y contrastar el objetivo del solver con `evaluate_schedule`. Validar tambien estados del solver y tiempos en las siete instancias.  
   **Entregable:** pruebas de igualdad entre objetivo MILP y evaluador, mas resultados trazables de las instancias.  
   **Fecha objetivo:** 26-27 nov. **Complejidad:** M (2).

## ChenyaoLidiaLin — pruebas y busqueda local

1. **[#11 — Crear casos pequenos con resultados calculables a mano](https://github.com/ivanloki00/Proyecto-OPT/issues/11)**  
   Crear instancias pequenas que aislen las reglas duras y las penalizaciones. Calcular manualmente la factibilidad, el desglose y el total antes de fijar las expectativas de las pruebas.  
   **Entregable:** casos automatizados explicados, incluidos bordes del horizonte y patrones solapados.  
   **Fecha objetivo:** 18-19 nov. **Complejidad:** M (2).

2. **[#16 — Construir una inicializacion factible explicable](https://github.com/ivanloki00/Proyecto-OPT/issues/16)**  
   Construir horarios cubriendo turnos con personal cualificado, respetando la unicidad diaria y evitando decisiones que bloqueen la cobertura posterior. Hacer explicito el fallo si no se encuentra una solucion.  
   **Entregable:** inicializador reproducible y comprobacion independiente de factibilidad.  
   **Fecha objetivo:** 20-22 nov. **Complejidad:** L (3).

3. **[#17 — Implementar movimientos locales y reparacion segura](https://github.com/ivanloki00/Proyecto-OPT/issues/17)**  
   Implementar reasignaciones o intercambios pequenos. Comprobar restricciones duras antes de aceptar cada movimiento y validar de nuevo cualquier reparacion.  
   **Entregable:** operadores probados que conservan la mejor solucion factible y permiten medir el cambio de calidad con el evaluador comun.  
   **Fecha objetivo:** 23-25 nov. **Complejidad:** L (3).

4. **[#18 — Cerrar bucle de busqueda, semillas y ficha de parametros](https://github.com/ivanloki00/Proyecto-OPT/issues/18)**  
   Definir aceptacion de vecinos, conservacion del mejor horario, semilla y parada por deadline. Documentar el efecto esperado de cada parametro sin llamar "optimos" a valores aun no experimentados.  
   **Entregable:** ejecucion reproducible y fichas de parametros comprensibles para otra persona del equipo.  
   **Fecha objetivo:** 26-27 nov. **Complejidad:** M (2).

## isaachb01 — pipeline experimental y reproduccion

1. **[#21 — Fijar matriz experimental, semillas y metricas](https://github.com/ivanloki00/Proyecto-OPT/issues/21)**  
   Definir metodos, instancias, configuraciones, presupuesto, semillas, repeticiones, metricas y formato de salida antes de ejecutar el benchmark.  
   **Entregable:** protocolo escrito y comparaciones con presupuestos equivalentes y tratamiento explicito de fallos.  
   **Fecha objetivo:** 1 dic. **Complejidad:** M (2).

2. **[#22 — Implementar runner y persistencia de resultados](https://github.com/ivanloki00/Proyecto-OPT/issues/22)**  
   Implementar el runner para recorrer la matriz y guardar cada ejecucion con su metodo, instancia, semilla, parametros, estado, factibilidad, penalizaciones y tiempos. Permitir reanudar sin sobrescribir resultados.  
   **Entregable:** comando documentado, piloto y resultados vinculados a la version del codigo.  
   **Fecha objetivo:** 1-2 dic. **Complejidad:** L (3).

3. **[#23 — Conectar baselines y hacer una ejecucion piloto](https://github.com/ivanloki00/Proyecto-OPT/issues/23)**  
   Localizar y conectar los baselines que esten disponibles, comprobar que usan la interfaz y el evaluador comunes, y ejecutar un piloto reducido.  
   **Entregable:** salidas comparables, errores documentados y estimacion del coste de la matriz completa.  
   **Fecha objetivo:** 3 dic. **Complejidad:** M (2).

4. **[#32 — Congelar version y reproducir desde entorno limpio](https://github.com/ivanloki00/Proyecto-OPT/issues/32)**  
   Reproducir pruebas y resultados principales desde un entorno limpio usando las dependencias declaradas. Comparar la reproduccion con las cifras del informe y explicar diferencias.  
   **Entregable:** registro del commit, entorno, comandos, logs, resultados y correcciones verificadas.  
   **Fecha objetivo:** 13-14 dic. **Complejidad:** L (3).

## mloptab — validacion y analisis experimental

1. **[#20 — Validar siete instancias y documentar el runner](https://github.com/ivanloki00/Proyecto-OPT/issues/20)**  
   Ejecutar la validacion independiente sobre las siete instancias. Registrar factibilidad, violaciones, desglose de penalizaciones, tiempos y errores, y documentar dependencias y comandos reproducibles.  
   **Entregable:** tabla completa por instancia y guia para repetir la ejecucion.  
   **Fecha objetivo:** 29-30 nov. **Complejidad:** M (2).

2. **[#24 — Ejecutar la matriz completa de benchmarks](https://github.com/ivanloki00/Proyecto-OPT/issues/24)**  
   Ejecutar el protocolo aprobado para los metodos, instancias, semillas y repeticiones definidos. Conservar datos crudos, logs y resultados fallidos; no reducir repeticiones sin documentar y aprobar el cambio de protocolo.  
   **Entregable:** registros trazables de ejecuciones previstas, completadas, fallidas y pendientes.  
   **Fecha objetivo:** 4-6 dic. **Complejidad:** L (3).

3. **[#25 — Resumir resultados y crear tablas/figuras](https://github.com/ivanloki00/Proyecto-OPT/issues/25)**  
   Analizar factibilidad, objetivos, desglose y tiempos por metodo e instancia. Generar tablas y figuras reproducibles, informar el numero de observaciones y explicar dispersion, faltantes y limites.  
   **Entregable:** resumen regenerable desde los datos crudos y consistente con una comprobacion independiente.  
   **Fecha objetivo:** 6-7 dic. **Complejidad:** L (3).

4. **[#26 — Elegir parametros finales y documentar sensibilidad](https://github.com/ivanloki00/Proyecto-OPT/issues/26)**  
   Comparar parametros probados por calidad, factibilidad, variabilidad y tiempo. Elegir valores por evidencia y declarar que rangos no se exploraron y si se usaron instancias de evaluacion para ajustar.  
   **Entregable:** valores por defecto justificados y fichas de sensibilidad reproducibles.  
   **Fecha objetivo:** 8 dic. **Complejidad:** M (2).

## SVidal05 — integracion de calidad e informe

1. **[#19 — Probar interfaz, estados del solver y limite de tiempo](https://github.com/ivanloki00/Proyecto-OPT/issues/19)**  
   Probar la interfaz obligatoria de ambos algoritmos, el formato de solucion y los casos con y sin solucion. Medir el tiempo extremo a extremo, incluyendo lectura, inicializacion, modelo o busqueda y extraccion, frente al limite de 120 segundos.  
   **Entregable:** pruebas y registro de estados, errores, formato y tiempos.  
   **Fecha objetivo:** 28-29 nov. **Complejidad:** M (2).

2. **[#27 — Redactar problema, formulacion y metodologia](https://github.com/ivanloki00/Proyecto-OPT/issues/27)**  
   Redactar problema, notacion, restricciones, penalizaciones, algoritmos y protocolo experimental, enlazando ecuaciones con codigo y pruebas. Separar lo implementado y validado de lo pendiente.  
   **Entregable:** borrador tecnico revisado por quienes implementaron los modelos.  
   **Fecha objetivo:** 1-4 dic. **Complejidad:** L (3).

3. **[#28 — Redactar estado del arte, limitaciones y auditoria de IA](https://github.com/ivanloki00/Proyecto-OPT/issues/28)**  
   Sintetizar fuentes academicas verificables, distinguir contenidos impartidos en clase de extensiones de la literatura y redactar limitaciones. Documentar el uso real de IA, sus errores y las comprobaciones y correcciones humanas.  
   **Entregable:** estado del arte con referencias comprobables y auditoria fiel al historial del equipo.  
   **Fecha objetivo:** 2-5 dic. **Complejidad:** L (3).

4. **[#29 — Incorporar resultados y cerrar formato IEEE](https://github.com/ivanloki00/Proyecto-OPT/issues/29)**  
   Integrar resultados, tablas, figuras, discusion y conclusiones a partir de los datos aprobados. Comprobar consistencia de cifras y referencias, aplicar la plantilla IEEE y respetar el maximo de 10 paginas.  
   **Entregable:** informe final revisado por una persona distinta de quien lo integro.  
   **Fecha objetivo:** 8-11 dic. **Complejidad:** M (2).

## Ivan (ivanloki00) — modelado de fines de semana, explicabilidad y entrega

1. **[#13 — Modelar fines de semana completos y mismo turno](https://github.com/ivanloki00/Proyecto-OPT/issues/13)**  
   Modelar las reglas de fines de semana completos y de mismo turno sabado/domingo, respetando el calendario que comienza en lunes y los indicadores de cada enfermero.  
   **Entregable:** contribuciones MILP comprobadas frente al evaluador para dias trabajados/libres, flags activados/desactivados y bordes del horizonte.  
   **Fecha objetivo:** 23-24 nov. **Complejidad:** M (2).

2. **[#30 — Crear mapa codigo-ecuacion-prueba y fichas de parametros](https://github.com/ivanloki00/Proyecto-OPT/issues/30)**  
   Trazar las reglas duras y las nueve penalizaciones hasta codigo, formula y prueba. Preparar fichas de parametros con ubicacion, valor, rango probado, efecto esperado y evidencia, diferenciando parametros de constantes del problema.  
   **Entregable:** guia que una persona ajena a la implementacion pueda seguir para explicar una regla y validar un cambio.  
   **Fecha objetivo:** 9-10 dic. **Complejidad:** L (3).

3. **[#31 — Hacer revision cruzada y ensayo tecnico](https://github.com/ivanloki00/Proyecto-OPT/issues/31)**  
   Organizar explicaciones cruzadas de componentes ajenos y un ensayo de preguntas sobre factibilidad, objetivo, solver, parametros, resultados y limitaciones. Registrar dudas y comprobar que se resuelven en una segunda ronda.  
   **Entregable:** ensayo realizado, lista de aprendizaje y verificacion de que cada integrante puede justificar decisiones principales.  
   **Fecha objetivo:** 11-12 dic. **Complejidad:** L (3).

4. **[#33 — Verificar paquete final y completar entrega](https://github.com/ivanloki00/Proyecto-OPT/issues/33)**  
   Revisar el checklist de la rubrica y confirmar que informe, codigo, pruebas, resultados e instrucciones corresponden a la version reproducida. Comprobar el canal y la hora limite, y conservar evidencia del envio.  
   **Entregable:** paquete coherente con la version congelada y entrega confirmada antes del cierre.  
   **Fecha objetivo:** 15 dic. **Complejidad:** M (2).

## Coordinacion entre tareas

- Los issues #10 y #11 aportan la especificacion y los casos de referencia para modelar y probar el MILP y la busqueda local.
- Las salidas validadas de modelos e interfaz alimentan el protocolo y el piloto (#19-#23); el benchmark completo (#24) depende del runner y del protocolo aprobados.
- El analisis (#25-#26) alimenta el informe (#29) y las fichas de explicabilidad (#30).
- La revision cruzada (#31) debe usar como referencia codigo, pruebas, resultados e informe; la reproduccion limpia (#32) precede a la verificacion y envio final (#33).
- Si un bloqueo amenaza la fecha de una tarea posterior, debe comunicarse en el issue correspondiente con evidencia, impacto y propuesta de ajuste.

