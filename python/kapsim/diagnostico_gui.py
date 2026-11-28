"""Diagnóstico del editor, disponible antes de importar Qt."""
import ctypes
import io
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
from tempfile import gettempdir
from threading import Lock
from time import time
import traceback


class _ManejadorGUI(RotatingFileHandler):
    def handleError(self, record):
        # El stderr redirigido escribe en este mismo manejador.
        if sys.__stderr__ is not None:
            traceback.print_exc(file=sys.__stderr__)


class _FlujoRegistro(io.TextIOBase):
    encoding = "utf-8"
    errors = "backslashreplace"

    def __init__(self, registro, nivel):
        self._registro = registro
        self._nivel = nivel
        self._pendiente = ""
        self._bloqueo = Lock()

    def writable(self):
        return True

    def write(self, texto):
        with self._bloqueo:
            *lineas, self._pendiente = (self._pendiente + texto).split("\n")
            for linea in lineas:
                if linea:
                    self._registro.log(self._nivel, "%s", linea.rstrip("\r"))
        return len(texto)

    def flush(self):
        with self._bloqueo:
            if self._pendiente:
                self._registro.log(self._nivel, "%s", self._pendiente)
                self._pendiente = ""


def _archivo_registro():
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/state")
    carpetas = (local / "KAPSIM/logs", Path(gettempdir()) / "KAPSIM/logs")
    for carpeta in carpetas:
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            # Un nombre por PID permite rotar también con varias GUI abiertas.
            ruta = carpeta / f"kapsim-{os.getpid()}.log"
            manejador = _ManejadorGUI(
                ruta, maxBytes=1024 * 1024,
                backupCount=3, encoding="utf-8", errors="backslashreplace",
            )
        except OSError:
            continue
        limite = time() - 14 * 24 * 60 * 60
        for anterior in carpeta.glob("kapsim-*.log*"):
            try:
                if anterior != ruta and anterior.stat().st_mtime < limite:
                    anterior.unlink()
            except OSError:
                pass  # Puede pertenecer a otro proceso que aún lo usa.
        return manejador
    return None


def _aviso_arranque(ruta):
    texto = "KAPSIM no pudo iniciar el editor. Compruebe el entorno de Python y PySide6."
    texto += f"\n\nRegistro de diagnóstico:\n{ruta}" if ruta else (
        "\n\nAbra KAPSIM.bat para consultar el error de inicio."
    )
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(None, texto, "KAPSIM · Error de inicio", 0x10)
    elif sys.stderr is not None:
        print(texto, file=sys.stderr)


def ejecutar_gui(archivo=None):
    """Mantiene los flujos de consola y registra los fallos de una sesión GUI."""
    registro = logging.Logger("kapsim.gui", logging.INFO)
    archivo_log = _archivo_registro()
    ruta_log = Path(archivo_log.baseFilename) if archivo_log else None
    if archivo_log:
        registro.addHandler(archivo_log)
    if sys.stderr is not None:
        consola = logging.StreamHandler(sys.stderr)
        consola.setLevel(logging.ERROR)
        registro.addHandler(consola)
    if not registro.handlers:
        registro.addHandler(logging.NullHandler())
    formato = logging.Formatter("%(asctime)s %(levelname)s [%(threadName)s] %(message)s")
    for manejador in registro.handlers:
        manejador.setFormatter(formato)

    salida_original, error_original = sys.stdout, sys.stderr
    flujos = []
    if sys.stdout is None:
        sys.stdout = _FlujoRegistro(registro, logging.INFO)
        flujos.append(sys.stdout)
    if sys.stderr is None:
        sys.stderr = _FlujoRegistro(registro, logging.WARNING)
        flujos.append(sys.stderr)
    try:
        registro.info("Iniciando el editor KAPSIM")
        from .gui.arranque import abrir_editor
        return abrir_editor(archivo, registro, ruta_log)
    except Exception:
        registro.exception("Fallo antes de iniciar la interfaz Qt")
        _aviso_arranque(ruta_log)
        return 1
    finally:
        for flujo in flujos:
            flujo.close()
        sys.stdout, sys.stderr = salida_original, error_original
        for manejador in registro.handlers:
            manejador.close()
