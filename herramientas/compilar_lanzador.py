"""Compila KAPSIM.exe para Windows con GCC y windres locales."""
import os
from pathlib import Path
import shutil
import subprocess


RAIZ = Path(__file__).resolve().parents[1]
FUENTES = Path("herramientas/lanzador_windows")
GFORTRAN = Path("C:/Program Files (x86)/GFortran/13.2/x64/bin")


def main():
    if os.name != "nt":
        raise SystemExit("El lanzador KAPSIM.exe requiere Windows y MinGW-w64.")
    gcc = shutil.which(os.environ.get("CC", "gcc"))
    if not gcc and not os.environ.get("CC") and (GFORTRAN / "gcc.exe").is_file():
        gcc = str(GFORTRAN / "gcc.exe")
    if not gcc:
        raise SystemExit("No se encontró GCC. Puede indicar su ruta mediante CC.")
    carpeta_gcc = Path(gcc).resolve().parent
    entorno = dict(os.environ, PATH=str(carpeta_gcc) + os.pathsep + os.environ["PATH"])
    windres = shutil.which(os.environ.get("WINDRES", "windres"), path=entorno["PATH"])
    if not windres:
        raise SystemExit("No se encontró windres. Indique su ruta con WINDRES.")
    (RAIZ / "build").mkdir(exist_ok=True)
    recurso = Path("build/kapsim_lanzador_res.o")
    subprocess.run([windres, str(FUENTES / "kapsim.rc"), "-O", "coff", "-o", str(recurso)],
                   check=True, cwd=RAIZ, env=entorno)
    salida = Path("build/KAPSIM-lanzador.exe")
    subprocess.run([gcc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Wpedantic",
                    "-finput-charset=UTF-8", "-fwide-exec-charset=UTF-16LE",
                    "-mwindows", "-municode", "-Wl,--no-insert-timestamp",
                    str(FUENTES / "kapsim.c"), str(recurso), "-o", str(salida),
                    "-lshell32", "-lshlwapi", "-luser32"],
                   check=True, cwd=RAIZ, env=entorno)
    (RAIZ / salida).replace(RAIZ / "KAPSIM.exe")
    print(RAIZ / "KAPSIM.exe")


if __name__ == "__main__":
    main()
