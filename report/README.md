# Informe IEEE — guía de integración y verificación (#29)

## Archivos de esta rama

- `IEEE_report_draft.tex`: borrador académico en inglés, expresamente **no final**.
- `analyze_results.py`: inspecciona el JSONL del benchmark sin ejecutar algoritmos y genera tablas descriptivas; únicamente usa librería estándar.

## Ejecutar cuando estén los datos definitivos

Desde la raíz del repositorio, con Python 3.10:

```powershell
python report/analyze_results.py files/results.jsonl --markdown report/FINAL_RESULTS.md
```

El script verificará: instancias 01–07, presupuesto declarado exactamente 120 s, unicidad de IDs, incoherencias entre estado y objetivo, configuración/instancia sin ejecuciones, repeticiones ausentes y discrepancias de commits. Por cada método/configuración/instancia, muestra número de ejecuciones, proporción factible, mejor, mediana, media, desviación estándar de los **éxitos** y mediana de tiempo de todas las ejecuciones.

**Importante:** una tabla de medias que omite fallos no representa las clasificaciones oficiales. Debe acompañarse de tasas de éxito y conservar los fallos como (+\infty) en análisis de ranking cuando corresponda. Si existen avisos, el script produce informe pero termina con código de salida 1; con errores bloqueantes, código 2. No interpreta ausencia de datos como ejecuciones completadas.

## Datos que faltan antes de cerrar #29

1. **Integración congelada:** `files/metaheuristic.py` debe contener el método definitivo; las ejecuciones deben conservar `commit` verificable.
2. **Experimentos completos:** 7 instancias, 120 s por ejecución incluidos carga e inicialización, configuraciones finales y repeticiones documentadas.
3. **Comparabilidad:** máquinas/CPU/RAM, Python, OR-Tools, semillas, hilos y parámetros. No comparar ejecuciones de 20 s con las de 120 s.
4. **Pruebas estadísticas:** elegir prueba adecuada con resultados válidos y emparejados, justificar el contraste, presentar resultado real y limitaciones.
5. **Documento:** abstract de 150–250 palabras, notación y linealización S1–S9 revisadas por Camilo, pseudocódigo confirmado por Lidia, estado del arte y uso de IA revisados individualmente, autoría correcta, referencias y compilación real en la plantilla IEEE, máximo 10 páginas.
6. **Guiones exigidos:** verificar con Isaac la disponibilidad de `experiments_metaheuristic.py` y `experiments_milp.py` o su formato equivalente aceptado por el profesor. La existencia de `files/runner.py` no acredita por sí sola el cumplimiento formal de nombres de entrega.

## Datos que NO son resultados finales

- `files/piloto_final.jsonl`: 20 s, 22/11/2026, versiones históricas.
- `metaheuristics_results.txt`: ejecuciones individuales, instancia 01, 120 s. Muestra los costes 205 (LS), 641 (Random Search), 550 (GA), pero **no contiene evidencia suficiente** de comparabilidad y significación estadística.
- QA de Python 3.10 del issue #19: validez de interfaz y factibilidad en los escenarios comprobados; no es benchmark homogéneo.

**No cerrar #29** hasta disponer de las evidencias del benchmark y la compilación revisada del PDF.
