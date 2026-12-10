# Issue #28 — Estado del arte, limitaciones y auditoría de IA

**Borrador para informe IEEE — 06/12/2026.** Revisión documental de `Investigación bibliográfica y enfoque recomendado.md` del repositorio y contraste externo de las referencias. **No equivale a certificar que cada integrante leyó íntegramente los trabajos ni a una auditoría completa de sus conversaciones con IA.** Requiere revisión del equipo.

## 1. Estado del arte (texto propuesto para el informe)

La planificación de turnos de enfermería (*Nurse Rostering Problem*, NRP) consiste en asignar personal a turnos respetando restricciones de cobertura y habilidades, mientras se minimizan incumplimientos de condiciones laborales y preferencias. Se trata de un problema de optimización combinatoria con restricciones duras y blandas, estudiado mediante programación matemática y métodos heurísticos. La revisión de Burke et al. [1] organiza los principales enfoques específicos de enfermería y sus dificultades; Ernst et al. [2] sitúan la planificación de personal en un contexto más amplio de aplicaciones, modelos y algoritmos.

Los modelos de programación entera representan explícitamente decisiones de asignación y permiten incorporar condiciones de factibilidad y penalizaciones, aunque el tamaño y la complejidad de las variables auxiliares pueden dificultar la resolución bajo presupuestos temporales. Frente a ellos, la búsqueda local explora modificaciones de un horario existente y puede mejorar su calidad sin demostrar optimalidad global. En la bibliografía también existen enfoques híbridos; Burke, Li y Qu [3] combinan programación entera con *Variable Neighbourhood Search* (VNS). **Se cita como antecedente de la literatura, no como algoritmo implementado por nuestro grupo.**

Para enmarcar la evaluación, las competiciones de NRP son una referencia relevante. La segunda competición internacional, estudiada por Ceschia et al. [4], ofrece un contexto de comparación de algoritmos bajo reglas comunes. No se debe afirmar que nuestro proyecto reproduce exactamente las restricciones, conjuntos de datos ni el protocolo de esa competición.

**Aportación concreta del proyecto.** Se estudian varias aproximaciones independientes a siete instancias de 28 días: (a) un MILP con OR-Tools que modela explícitamente las dos condiciones duras y nueve familias de penalización; (b) una búsqueda local basada en construcción factible, movimientos de intercambio y reasignación y posible reparación de cobertura. También se ha incorporado una VNS con búsqueda tabú en otra_metaheuristica, y el protocolo activa Random Search y Genetic Algorithm como baselines. Todas las configuraciones se deben evaluar con el mismo validador. En particular, el MILP **no** se utiliza como generador inicial de la búsqueda local en la implementación actual, por lo que no corresponde describir el enfoque como método híbrido MILP+VNS/ALNS. El documento preliminar `Investigación bibliográfica y enfoque recomendado.md` propone tales extensiones como hipótesis de diseño, pero no acredita que se hayan desarrollado.

## 2. Limitaciones del trabajo (texto propuesto)

1. **Simplificación de la cobertura.** La condición dura exige al menos una persona cualificada por turno y día. La demanda preferida de cada turno se representa mediante una penalización por desviación; no es una exigencia de cobertura dura. Esta diferencia limita la interpretación de los horarios como planes de dotación clínica real.
2. **Restricciones blandas no garantizadas.** Mínimos/máximos de asignaciones, rachas, fines de semana, patrones y preferencias se penalizan. La factibilidad no implica ausencia de incumplimientos de estas condiciones.
3. **Horizonte y muestra.** Siete instancias con horizonte común de 28 días y dotaciones de 49–50 personas. No basta para generalizar a otros hospitales o configuraciones.
4. **Presupuesto temporal.** Con 120 s, un modelo MILP puede devolver incumbentes factibles sin certificar optimalidad o no devolver ninguno. La búsqueda local no certifica óptimo global; sus resultados pueden depender de la semilla y los parámetros.
5. **Comparabilidad experimental.** Las pruebas de QA realizadas a 10 s y las ejecuciones aisladas a 120 s no son el benchmark estadístico homogéneo. Las conclusiones cuantitativas deben basarse en `files/protocol.py` y los resultados definitivos trazables de `files/runner.py`.
6. **Estado de integración y repetibilidad.** En el momento de este borrador, `files/metaheuristic.py` sigue siendo una plantilla en `main` y Local Search está en `tarea_3_local_search/metaheuristic.py` y VNS + Tabú en `otra_metaheuristica/metaheuristic.py`. Debe verificarse la integración definitiva, las dependencias, el commit y el entorno.
7. **Alternativas no implementadas.** No atribuir al grupo ALNS, CP-SAT, generación de columnas ni un método híbrido MILP+VNS por el simple hecho de aparecer en su investigación bibliográfica.

## 3. Auditoría del uso de herramientas de IA — borrador verificable

**Regla de transparencia:** registrar únicamente usos confirmados, con responsable y evidencia disponible. El hecho de que una propuesta o fragmento aparezca en un documento no prueba por sí solo qué herramienta lo generó ni que se implementara. Los ejemplos de *prompts* solo podrán citarse si proceden de una conversación conservada, no de reconstrucciones inventadas.

### 3.1 Uso confirmado en el trabajo de QA y documentación de SVidal05

En el historial de trabajo con ChatGPT, SVidal05 ha utilizado asistencia de IA para:
- revisar las firmas y estados de `files/milp.py` y la compatibilidad con el torneo;
- proponer una batería de tests automatizados para el issue #19 y crearla en una rama separada;
- interpretar salidas de PowerShell y detectar una incompatibilidad de tests tras la refactorización de Local Search;
- preparar un nuevo test independiente, que el estudiante **ejecutó** en su equipo y contrastó con el evaluador común (5/5 tests OK; 7/7 instancias factibles a 10 s, 06/12/2026);
- redactar borradores técnicos para los issues #27 y #28, contrastando métodos y detalles contra código y bibliografía.

**Verificaciones y correcciones humanas documentables:** el estudiante instaló dependencias, ejecutó suites y programas reales en Windows/Python 3.13, comunicó errores y resultados, contrastó factibilidad y tiempos y confirmó la actualización de ramas mediante Git. Ejemplo importante de límite: tras la refactorización del 05/12, los tests antiguos dependían de funciones que habían desaparecido; fue necesario separar la interfaz pública de detalles internos. Los resultados nuevos no se presentaron como si validaran el archivo de entrega final. Otra corrección: un error de carga de tests previo era consecuencia de probar una versión desactualizada de la rama y no un defecto comprobado del algoritmo.

**Evidencia consultable en el repositorio:** PR #40 (tests y registro QA), PR #41 (borrador de formulación), issue #19 y registro `files/ISSUE_19_QA_RESULTS.md` en la rama del PR #40. La prueba `tarea_3_local_search/test_issue19_local_search_qa.py` contrasta resultados contra el evaluador externo.

### 3.2 Registro del resto del equipo: completar, no inferir

| Persona o área | ¿Se confirmó algún uso específico de IA? | Qué documentar antes de entregar |
|---|---|---|
| Camilo — MILP | No comprobado aquí | Herramientas, prompts reales si los conserva, código sugerido y revisión/correcciones |
| Lidia — Local Search | No comprobado aquí | Herramientas, prompts reales, refactorización, pruebas y revisiones humanas |
| Isaac — runner/protocolo | No comprobado aquí | Herramientas, intervenciones, verificaciones y correcciones |
| Resto del equipo — baselines, resultados e integración | No comprobado aquí | Declaraciones individuales, con evidencia de revisiones |

### 3.3 Plantilla mínima de evidencia individual

Completar **solo** cuando cada persona lo confirme:

- Integrante / fecha aproximada / tarea o issue.
- Herramienta y finalidad concreta (por ejemplo, explicación de una API o propuesta de tests).
- Prompt auténtico y fragmento de respuesta, si la rúbrica lo requiere y están disponibles.
- Qué se aceptó, adaptó, descartó o corrigió.
- Validación propia (tests, comprobación matemática, revisión bibliográfica o ejecución reproducible).
- Referencia a commit, PR, registro experimental o documento.

Se debe comprobar la exigencia exacta de la rúbrica antes de escoger el formato definitivo. La IA no debe citarse como fuente científica primaria ni sustituir a los autores académicos.

## 4. Bibliografía contrastada (para convertir a IEEE)

**[1]** E. K. Burke, P. De Causmaecker, G. Vanden Berghe y H. Van Landeghem, “The State of the Art of Nurse Rostering,” *Journal of Scheduling*, vol. 7, no. 6, pp. 441–499, 2004. DOI: [10.1023/B:JOSH.0000046076.75950.0b](https://doi.org/10.1023/B:JOSH.0000046076.75950.0b).

**[2]** A. T. Ernst, H. Jiang, M. Krishnamoorthy y D. Sier, “Staff scheduling and rostering: A review of applications, methods and models,” *European Journal of Operational Research*, vol. 153, no. 1, pp. 3–27, 2004. DOI: [10.1016/S0377-2217(03)00095-X](https://doi.org/10.1016/S0377-2217(03)00095-X).

**[3]** E. K. Burke, J. Li y R. Qu, “A hybrid model of integer programming and variable neighbourhood search for highly-constrained nurse rostering problems,” *European Journal of Operational Research*, vol. 203, no. 2, pp. 484–493, 2010. DOI: [10.1016/j.ejor.2009.07.036](https://doi.org/10.1016/j.ejor.2009.07.036).

**[4]** S. Ceschia, N. Dang, P. De Causmaecker, S. Haspeslagh y A. Schaerf, “The Second International Nurse Rostering Competition,” *Annals of Operations Research*, vol. 274, pp. 171–186, 2019. DOI: [10.1007/s10479-018-2816-0](https://doi.org/10.1007/s10479-018-2816-0).

**[5]** J. Van den Bergh, J. Beliën, P. De Bruecker, E. Demeulemeester y L. De Boeck, “Personnel scheduling: A literature review,” *European Journal of Operational Research*, vol. 226, no. 3, pp. 367–385, 2013. DOI: [10.1016/j.ejor.2012.11.029](https://doi.org/10.1016/j.ejor.2012.11.029).

**Verificación bibliográfica:** contrastados título, autores y metadatos esenciales mediante páginas académicas/editora o índices como DBLP, RePEc y universidades, no mediante la salida de un generador de texto. Esta comprobación de metadatos **no** significa lectura íntegra de los cinco trabajos. Revisar estilo final de referencias y cualquier cita directa antes de integrar.

## 5. Tareas pendientes para cerrar el issue #28

- [ ] Cada integrante revisa su sección de uso de IA y aporta ejemplos auténticos exigidos por la rúbrica.
- [ ] Confirmar que todas las afirmaciones bibliográficas se apoyan en resúmenes o textos realmente consultados, y recortar referencias que no se utilicen en el informe final.
- [ ] Verificar la rúbrica de IA de la asignatura y su nivel de exigencia respecto a prompts, porcentajes y evidencias.
- [ ] Adaptar el texto al espacio disponible en el informe IEEE (máximo diez páginas) y corregir referencias cruzadas.
- [ ] Confirmar integración y versión final de código antes de fijar limitaciones definitivas.

**No cerrar #28 ni afirmar auditoría completa hasta que el equipo valide estas declaraciones.**


## Actualización 10/12/2026 (main 7dd6fbc)

La VNS alternativa combina cuatro vecindarios, evaluación incremental, agitación, búsqueda tabú con aspiración y reinicios. No es el híbrido MILP+VNS de [3]: su construcción no llama al MILP. La documentación de la implementación menciona trabajos de Lü y Hao, Ceschia et al. y Burke et al. como inspiración; verificar metadatos y alcance de esos trabajos antes de añadirlos a la bibliografía final. Los experimentos de parámetros documentados se limitan a dos instancias sintéticas y presupuestos cortos; no acreditan superioridad en las siete instancias oficiales. El margen histórico de 0,1 s motivó una hipótesis de riesgo temporal. Posteriormente Isaac comunicó TIMEOUT y Sergio lo reprodujo a 20 y 120 s. Tras ampliar el margen y actualizar el runner, las tres corridas selectivas de 120 s fueron satisfactorias; véase el registro QA. Esto no demuestra ausencia universal de TIMEOUT.

### Registro adicional de IA — SVidal05

En esta sesión se utilizó ChatGPT con acceso al repositorio para inspeccionar el código y actualizar documentación de las ramas propias. Se contrastaron las compactaciones MILP, el protocolo de 343 ejecuciones y la alternativa VNS con los archivos de main. Los cambios documentales se hicieron mediante commits asistidos por IA; no se ejecutaron nuevos experimentos ni se modificaron algoritmos de compañeros. La revisión humana de estas nuevas aportaciones sigue pendiente. No atribuir esta revisión al estudiante como validación ya realizada.
