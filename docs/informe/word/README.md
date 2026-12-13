# Informe en Word (formato IEEE de conferencia, A4)

`informe_IEEE.docx` (en `docs/informe/`) se genera a partir de `../latex/main.tex` y de las
tablas y figuras que produce `../latex/make_assets.py`, así que el Word y el LaTeX tienen el
mismo contenido.

```
cd docs/informe/word
npm install          # solo la primera vez (dependencia: docx)
node build_docx.js      # versión en inglés (la de la entrega) -> ../informe_IEEE.docx
node build_docx.js es   # versión en español (main_es.tex)    -> ../informe_IEEE_es.docx
```

La versión en español usa las tablas y figuras de `../latex/make_assets_es.py`.

- `build_docx.js`: lee `main.tex` (secciones, ecuaciones, tablas, figuras, pseudocódigo y
  bibliografía), numera y resuelve `\ref`, `\eqref` y `\cite`, y maqueta a dos columnas
  siguiendo `../plantilla.pdf` (Times, título 24 pt, resumen 9 pt en negrita, secciones
  «I. INTRODUCTION» en versalita, tablas con título encima y figuras con pie debajo).
- `latexlite.js`: convierte el subconjunto de LaTeX que usamos en texto de Word (cursivas,
  subíndices, símbolos…).

**Regenerar sobrescribe el .docx.** Los cambios de contenido se hacen en `main.tex` y se
regenera; si se retoca el Word a mano, hay que hacerlo al final. Los textos pendientes
(apellidos de los autores y la sección de IA) salen resaltados en amarillo.
