"""Extrae de las conversaciones con Claude Code las salidas más relevantes (~10 %).

Lee los registros locales de Claude Code de este proyecto
(~/.claude/projects/<proyecto>/*.jsonl), reconstruye cada turno (petición del
usuario y textos que devolvió el agente, sin llamadas a herramientas) y guarda en
ia_salidas.json la selección de SELECCION, con su petición, su fecha y una nota
de por qué es relevante. Las salidas se copian literalmente; solo se ocultan
correos ajenos a la UPV y posibles claves.

Uso, desde la raíz del repositorio:
    python docs/defensa/explorador/exportar_ia.py [carpeta_de_registros]

Después hay que regenerar el explorador con build.py.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOGS = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    Path.home() / ".claude" / "projects" / "c--Users-Ivan-Ciencia-de-Datos-4--OPT-Proyecto")

# (inicio del turno, comienzo del bloque de salida o "" para la respuesta final, categoría, nota)
SELECCION = [
 ("2026-12-12T16:05:32", "Corrijo dos", "Verificación", "El agente corrige afirmaciones propias que no había verificado antes de escribir el mapa código → ecuación → test."),
 ("2026-12-12T16:05:32", "", "Código y herramientas", "Mapa código → ecuación → test y fichas de parámetros (issue #30), con los 30 tests en verde."),
 ("2026-12-13T20:05:40", "Terminó", "Experimentos", "Ejecución general tras reorganizar carpetas: 43 de 49 bien; las 6 restantes son del MILP con 15 s."),
 ("2026-12-13T20:05:40", "", "Experimentos", "Diagnóstico de esos fallos: no son errores del código, sino del tiempo corto de la prueba."),
 ("2026-12-13T21:22:24", "No está instalado", "Código y herramientas", "Decisión de no instalar dependencias sin permiso: el tester usa un temporizador propio si falta func_timeout."),
 ("2026-12-13T21:22:24", "", "Código y herramientas", "Ajuste del código a los requisitos de entrega del enunciado sin reescribir el trabajo de los compañeros."),
 ("2026-12-13T22:05:27", "Hay un fallo", "Fallos detectados", "Error de formato en una tabla generada ($$) detectado al compilar."),
 ("2026-12-13T22:05:27", "", "Informe", "Primeras tablas y figuras del informe, generadas desde los resultados reales del benchmark."),
 ("2026-12-13T22:33:56", "Antes de compilar", "Verificación", "Comprobación con los datos de afirmaciones del texto (demanda frente a asignaciones, TIMEOUT de SCIP)."),
 ("2026-12-13T23:28:01", "The generic", "Fallos detectados", "Fallo (iii) del informe: el traductor de tablas cambiaba «on» dentro de «caption»."),
 ("2026-12-14T00:14:05", "Three things", "Fallos detectados", "Fallo (v) del informe: el Word generado mostraba glifos erróneos (∈, ∀) y partía las ecuaciones."),
 ("2026-12-14T00:27:44", "", "Informe", "Se descarta la versión Word y se mantiene LaTeX como fuente única."),
 ("2026-12-14T00:28:55", "La ejecución sigue", "Comprobación de ejecuciones", "Ejecuciones del ajuste marcadas como TIMEOUT por la suspensión del portátil, no por el algoritmo."),
 ("2026-12-14T10:57:39", "I've removed", "Comprobación de ejecuciones", "Se repiten solo las 4 ejecuciones afectadas y se conservan las 74 válidas (con copia de seguridad)."),
 ("2026-12-14T10:57:39", "", "Experimentos", "Resultado del ajuste de VNS-Tabu (13 configuraciones): se mantienen los valores por defecto."),
 ("2026-12-14T11:23:03", "", "Informe", "Antes de seguir, el agente pide permiso para instalar paquetes de LaTeX y resume qué exige el enunciado."),
 ("2026-12-14T11:29:18", "", "Verificación", "Revisión de los cambios de Sergio contra el código antes de hacer pull."),
 ("2026-12-14T11:33:10", "I found no", "Verificación", "Búsqueda de credenciales en archivos e historial antes de hacer público el repositorio."),
 ("2026-12-14T16:52:31", "Antes de tocar nada, calculo", "Fallos detectados", "Fallo (vi) del informe: se rehacen los tests con un bloque por instancia en vez de por ejecución."),
 ("2026-12-14T16:52:31", "La comprobación desmiente", "Fallos detectados", "El propio agente desmiente una frase suya sobre la convergencia en la 01 (30–80 s, no «pocos segundos»)."),
 ("2026-12-14T17:40:19", "", "Verificación", "Pull de los comentarios de los compañeros: se compara el código antes y después y la lógica no cambia."),
 ("2026-12-14T17:51:09", "", "Informe", "Autores completos; el agente declara su suposición (Chenyao = «Lidia») para que se confirme."),
 ("2026-12-14T17:57:35", "Punto 2", "Verificación", "Comprobación de los comandos matemáticos de LaTeX: no hay caracteres Unicode en las ecuaciones."),
 ("2026-12-14T17:57:35", "", "Fallos detectados", "Fallo (vii) del informe: errores de presentación encontrados por Iván en la revisión final."),
 ("2026-12-14T18:33:05", "El nombre", "Fallos detectados", "Error del agente al editar el generador: pisó una variable (HERE) y lo corrigió."),
 ("2026-12-14T18:39:51", "No cambia nada", "Informe", "Un intento de recolocar tablas que no funciona; se deshace en lugar de forzarlo."),
 ("2026-12-14T20:24:29", "No he cambiado", "Verificación", "Se revisan a alta resolución unos supuestos errores del PDF y se descartan con evidencia."),
 ("2026-12-13T19:44:40", "", "Código y herramientas", "Reorganización de carpetas a partir del mapa de imports, sin cambiar la lógica."),
 ("2026-12-14T16:51:26", "", "Comprobación de ejecuciones", "Dónde están los resultados de las ejecuciones largas y cómo se reproducen."),
 ("2026-12-14T18:30:47", "", "Verificación", "Los informes usan los datos completos de convergencia, no una ejecución parcial."),
 ("2026-12-14T19:17:58", "", "Informe", "Se elimina una tabla redundante comprobando que su información sigue en el texto."),
 ("2026-12-15T20:45:45", "", "Verificación", "El milp.py entregado es idéntico al del repositorio y no depende de otros archivos."),
 ("2026-12-15T21:32:56", "", "Código y herramientas", "La app deja de depender de rutas fijas y funciona en cualquier ordenador."),
 ("2026-12-15T21:45:30", "Según el enunciado", "Planificación", "Requisitos de entrega del enunciado frente al zip generado: mismo código, comentarios desactualizados."),
]

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
SECRET = re.compile(r"(ghp_|gho_|github_pat_|sk-|AKIA)[A-Za-z0-9_\-]{10,}")


def limpiar(texto):
    texto = EMAIL.sub(lambda m: m.group(0) if m.group(0).endswith("upv.es") else "[correo]", texto)
    return SECRET.sub("[clave oculta]", texto)


def peticion(texto):
    """Deja la petición legible: el texto pegado se resume entre corchetes."""
    texto = re.sub(r"<pasted_content[^>]*>(.*?)</pasted_content[^>]*>",
                   lambda m: "[texto pegado: " + " ".join(m.group(1).split())[:300] + "…]", texto, flags=re.S)
    return limpiar(texto.strip())


def turnos():
    vistos, lista = set(), []
    for f in sorted(LOGS.glob("*.jsonl")):
        actual = None
        for linea in open(f, encoding="utf-8"):
            try:
                d = json.loads(linea)
            except json.JSONDecodeError:
                continue
            if d.get("isSidechain"):
                continue
            if d.get("type") == "user" and not d.get("isMeta"):
                m = d["message"].get("content")
                txt = m if isinstance(m, str) else "\n".join(
                    b.get("text", "") for b in m if isinstance(b, dict) and b.get("type") == "text") if isinstance(m, list) else ""
                if not txt or txt.startswith("<") or "This session is being continued" in txt:
                    continue
                clave = (d.get("timestamp", "")[:19], txt[:80])
                actual = None if clave in vistos else {"ts": clave[0], "user": txt, "out": []}
                if actual:
                    vistos.add(clave)
                    lista.append(actual)
            elif d.get("type") == "assistant" and actual is not None:
                for b in d["message"].get("content", []):
                    if isinstance(b, dict) and b.get("type") == "text" and b["text"].strip():
                        actual["out"].append(b["text"])
    return lista


def main():
    todos = turnos()
    por_ts = {t["ts"]: t for t in todos}
    total = sum(len(t["out"]) for t in todos)
    salida = []
    for ts, inicio, cat, nota in SELECCION:
        t = por_ts[ts]
        bloques = [b for b in t["out"] if b.startswith(inicio)] if inicio else t["out"][-1:]
        if len(bloques) != 1:
            raise SystemExit(f"No encuentro una única salida para {ts} / {inicio!r}")
        salida.append({"fecha": ts.replace("T", " ")[:16], "categoria": cat, "nota": nota,
                       "peticion": peticion(t["user"]), "salida": limpiar(bloques[0])})
    meta = {"herramienta": "Claude Code (Claude Opus)", "turnos": len(todos),
            "salidas_totales": total, "seleccionadas": len(salida)}
    (HERE / "ia_salidas.json").write_text(
        json.dumps({"meta": meta, "items": salida}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(salida)} de {total} salidas ({100 * len(salida) / total:.0f} %) -> ia_salidas.json")


if __name__ == "__main__":
    main()
