"""Prepara la pantalla para la entrevista de defensa, en cualquier ordenador.

Uso, desde la carpeta del proyecto (o con la ruta completa al archivo):

    python abrir_defensa.py              comprueba, pasa los tests y abre todo
    python abrir_defensa.py --instalar   instala antes ortools, numpy, click y scipy si faltan
    python abrir_defensa.py --sin-tests  no ejecuta los tests
    python abrir_defensa.py --sin-vscode abre todo sin VS Code aunque esté instalado

Qué abre (lo que pide el profesor):
  1. IDE: VS Code con la carpeta del proyecto y los archivos clave en pestañas.
     Si no hay VS Code, la carpeta en el explorador de archivos; el código
     comentado y explicado se ve igualmente en la app.
  2. Entorno en vivo: comprueba Python y OR-Tools, pasa los 30 tests y, si no hay
     VS Code, abre una terminal en la carpeta del proyecto. Los comandos para
     ejecutar en directo están en la pestaña «Defensa» de la app.
  3. Informe: el PDF en español (y su LaTeX, main_es.tex, en VS Code).
  4. IA: la app (docs/defensa/explorador/explorador.html), pestaña «IA».

Solo usa la biblioteca estándar y no modifica ningún archivo del proyecto.
"""
import argparse
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
APP = RAIZ / "docs" / "defensa" / "explorador" / "explorador.html"
PDF = RAIZ / "docs" / "informe" / "informe_IEEE_es.pdf"
ARCHIVOS = [  # se abren como pestañas en VS Code, el último queda delante
    "README.md",
    "docs/informe/latex/main_es.tex",
    "src/runner.py",
    "src/protocol.py",
    "src/schedule_evaluator.py",
    "metaheuristicas/vns_tabu/metaheuristic.py",
    "src/milp.py",
]
TESTS = ["test_schedule_evaluator", "test_schedule_evaluator_hand_cases",
         "test_milp_hand_cases", "test_milp"]
SISTEMA = platform.system()  # Windows, Darwin (macOS) o Linux


def paso(texto):
    print(f"\n== {texto}")


def abrir_con_sistema(ruta):
    """Abre un archivo o carpeta con el programa predeterminado del sistema."""
    if SISTEMA == "Windows":
        os.startfile(ruta)  # noqa: S606 (solo existe en Windows)
    elif SISTEMA == "Darwin":
        subprocess.Popen(["open", str(ruta)])
    else:
        subprocess.Popen(["xdg-open", str(ruta)])


def buscar_vscode():
    """Ruta al comando de VS Code, o None si no está instalado."""
    for nombre in ("code", "code.cmd"):
        if shutil.which(nombre):
            return shutil.which(nombre)
    candidatas = []
    if SISTEMA == "Windows":
        for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("ProgramFiles"),
                     os.environ.get("ProgramFiles(x86)")):
            if base:
                candidatas.append(Path(base) / "Programs" / "Microsoft VS Code" / "bin" / "code.cmd")
                candidatas.append(Path(base) / "Microsoft VS Code" / "bin" / "code.cmd")
    elif SISTEMA == "Darwin":
        candidatas.append(Path("/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"))
    return next((str(c) for c in candidatas if c.exists()), None)


def buscar_navegador():
    """Chrome o Edge en Windows, para poder pasar parámetros en la URL del HTML."""
    if SISTEMA != "Windows":
        return None
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                 os.environ.get("LOCALAPPDATA")):
        if not base:
            continue
        for rel in (r"Google\Chrome\Application\chrome.exe",
                    r"Microsoft\Edge\Application\msedge.exe"):
            if (Path(base) / rel).exists():
                return str(Path(base) / rel)
    return None


def comprobar_dependencias(instalar):
    paso("Python y dependencias")
    print(f"Python {platform.python_version()} en {sys.executable}")
    if sys.version_info < (3, 10):
        print("AVISO: el proyecto se probó con Python 3.10 o superior.")
    # ortools y numpy: métodos y tests. click: tester.py. scipy: análisis estadístico de los experimentos.
    faltan = [m for m in ("ortools", "numpy", "click", "scipy") if importlib.util.find_spec(m) is None]
    if not faltan:
        import ortools  # noqa: PLC0415
        print(f"OK: ortools {ortools.__version__}, numpy, click y scipy instalados.")
        return True
    opcionales = [m for m in faltan if m in ("click", "scipy")]
    if faltan == opcionales and not instalar:
        print("OK: ortools y numpy instalados. Faltan " + ", ".join(opcionales)
              + " (click para tester.py, scipy para el análisis): "
              + f"{sys.executable} -m pip install " + " ".join(opcionales))
        return True
    orden = [sys.executable, "-m", "pip", "install", *faltan]
    print("Faltan: " + ", ".join(faltan))
    if not instalar:
        print("Instálalos con:  " + " ".join(orden))
        print("(o vuelve a ejecutar este script con --instalar)")
        return False
    print("Instalando: " + " ".join(orden))
    return subprocess.call(orden) == 0


def pasar_tests():
    paso("Tests (30 casos, unos segundos)")
    r = subprocess.run([sys.executable, "-m", "unittest", *TESTS], cwd=RAIZ / "src",
                       capture_output=True, text=True)
    resumen = [l for l in r.stderr.splitlines() if l.startswith(("Ran ", "OK", "FAILED"))]
    print("\n".join(resumen) or r.stderr[-800:])
    if r.returncode != 0:
        print("AVISO: algún test falla; revisa la salida con:\n  cd src && python -m unittest "
              + " ".join(TESTS))
    return r.returncode == 0


def abrir_vscode(code):
    paso("VS Code")
    rutas = [str(RAIZ)] + [str(RAIZ / f) for f in ARCHIVOS if (RAIZ / f).exists()]
    subprocess.Popen([code, *rutas])
    print("Abierto con: " + ", ".join(ARCHIVOS))
    print("Terminal integrada de VS Code: Ctrl+ñ (o Ctrl+`). Ya está en la carpeta del proyecto.")


def abrir_sin_vscode():
    paso("Sin VS Code")
    print("No se ha encontrado VS Code. Se abre la carpeta del proyecto y una terminal;")
    print("el código comentado y explicado se ve en la app (pestañas de cada archivo).")
    abrir_con_sistema(RAIZ)
    if SISTEMA == "Windows":
        subprocess.Popen('start "Defensa NRP" cmd /k', shell=True, cwd=RAIZ)
    elif SISTEMA == "Darwin":
        subprocess.Popen(["open", "-a", "Terminal", str(RAIZ)])
    else:
        for term in ("x-terminal-emulator", "gnome-terminal", "konsole", "xterm"):
            if shutil.which(term):
                subprocess.Popen([term], cwd=RAIZ)
                break


def abrir_app(con_vscode):
    paso("App de la defensa y PDF del informe")
    url = APP.as_uri() + ("" if con_vscode else "?enlaces=web") + "#Defensa"
    nav = buscar_navegador()
    if nav:
        subprocess.Popen([nav, url])
    else:
        webbrowser.open(url)
    print(f"App: {APP}")
    if not con_vscode:
        print("Los enlaces azules de la app abrirán los archivos dentro de la propia app.")
    if PDF.exists():
        abrir_con_sistema(PDF)
        print(f"PDF: {PDF}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--instalar", action="store_true", help="instala ortools, numpy, click y scipy si faltan")
    ap.add_argument("--sin-tests", action="store_true", help="no ejecuta los tests")
    ap.add_argument("--sin-vscode", action="store_true", help="no abre VS Code aunque exista")
    args = ap.parse_args()

    if not APP.exists():
        sys.exit(f"No encuentro {APP}. Ejecuta este script desde la carpeta completa del proyecto.")
    print(f"Proyecto: {RAIZ}")

    deps = comprobar_dependencias(args.instalar)
    if deps and not args.sin_tests:
        pasar_tests()

    code = None if args.sin_vscode else buscar_vscode()
    if code:
        abrir_vscode(code)
    else:
        abrir_sin_vscode()
    abrir_app(bool(code))

    paso("Listo")
    print("Comandos para la parte en vivo: pestaña «Defensa» de la app (botón Copiar).")
    if not deps:
        print("Antes de ejecutar nada en vivo, instala las dependencias (ver arriba).")


if __name__ == "__main__":
    main()
