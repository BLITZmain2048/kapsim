"""Inicio del editor y preparación de la identidad antes de crear ventanas."""
import ctypes
import os
from pathlib import Path
import sys

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QSplashScreen

from .. import __version__
from .errores import ErroresGUI
from .identidad import MARCA, icono_app


APP_ID_WINDOWS = "KAPSIM.Studio.Editor"


def _identificar_en_windows(registro):
    if sys.platform == "win32":
        funcion = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        funcion.argtypes = (ctypes.c_wchar_p,)
        funcion.restype = ctypes.c_long
        resultado = funcion(APP_ID_WINDOWS)
        if resultado != 0:
            registro.warning("AppUserModelID rechazado por Windows: 0x%08x", resultado & 0xffffffff)


def _splash(dpr):
    ancho, alto = 440, 205
    imagen = QPixmap(round(ancho * dpr), round(alto * dpr))
    imagen.setDevicePixelRatio(dpr)
    imagen.fill(QColor("#111827"))
    pintor = QPainter(imagen)
    pintor.setPen(QColor("#167e87"))
    pintor.drawRect(0, 0, ancho - 1, alto - 1)
    logo = QIcon(str(MARCA / "kapsim_horizontal.svg")).pixmap(QSize(256, 64), dpr)
    pintor.drawPixmap((ancho - 256) // 2, 40, logo)
    pintor.setPen(QColor("#cbd5e1"))
    pintor.setFont(QFont("Segoe UI", 10))
    pintor.drawText(0, 122, ancho, 24, Qt.AlignmentFlag.AlignCenter, "Preparando el editor…")
    pintor.setPen(QColor("#7dd3cf"))
    pintor.drawText(0, 151, ancho, 24, Qt.AlignmentFlag.AlignCenter, f"Versión {__version__}")
    pintor.end()
    return QSplashScreen(imagen, Qt.WindowType.WindowStaysOnTopHint)


def _directorio_config():
    if ruta := os.environ.get("KAPSIM_GUI_CONFIG"):
        return Path(ruta)
    raiz = Path(__file__).resolve().parents[3]
    if (raiz / ".git").is_file():
        return raiz / "_temporales/perfil_gui"
    return None  # Conserva el perfil habitual fuera de un worktree Git.


def abrir_editor(archivo, registro, ruta_log):
    _identificar_en_windows(registro)
    app = QApplication.instance() or QApplication(["KAPSIM"])
    app.setApplicationName("KAPSIM")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(icono_app())
    app.setStyle("Fusion")
    errores = ErroresGUI(app, registro, ruta_log)
    try:
        with errores.capturar():
            splash = _splash(app.devicePixelRatio())
            splash.show()
            app.processEvents()
            try:
                from .ventana import Ventana
                ventana = Ventana(archivo, directorio=_directorio_config())
                ventana.show()
                splash.finish(ventana)
            except Exception:
                splash.close()
                errores.fallo_de_inicio()
                return 1
            return app.exec()
    finally:
        errores.deleteLater()
