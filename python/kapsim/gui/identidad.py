"""Recursos de marca, cabecera de inicio y créditos del editor."""
from importlib import metadata
from pathlib import Path

from PySide6.QtCore import QSize, Qt, qVersion
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

from .. import __version__


MARCA = Path(__file__).resolve().parent / "recursos/marca"
DEPENDENCIAS = (
    ("PySide6", ("PySide6-Essentials", "PySide6"), "LGPL v3, GPL o licencia comercial"),
    ("Qt", (), "LGPL v3 para los módulos Qt usados"),
    ("Shiboken6", ("shiboken6",), "LGPL v3, GPL o licencia comercial"),
    ("pyqtgraph", ("pyqtgraph",), "MIT"),
    ("NumPy", ("numpy",), "BSD de 3 cláusulas"),
    ("FastAPI", ("fastapi",), "MIT"),
    ("uvicorn", ("uvicorn",), "BSD de 3 cláusulas"),
    ("websockets", ("websockets",), "BSD de 3 cláusulas"),
    ("HTTPX", ("httpx",), "BSD de 3 cláusulas"),
)


def icono_app():
    return QIcon(str(MARCA / "kapsim.svg"))


def _cabecera(titulo, subtitulo):
    panel = QWidget()
    fila = QHBoxLayout(panel)
    fila.setContentsMargins(0, 0, 0, 0)
    fila.setSpacing(14)
    marca = QLabel()
    marca.setPixmap(icono_app().pixmap(QSize(52, 52), panel.devicePixelRatioF()))
    fila.addWidget(marca, alignment=Qt.AlignmentFlag.AlignTop)
    texto = QVBoxLayout()
    texto.setSpacing(1)
    texto.addWidget(QLabel(titulo))
    texto.addWidget(QLabel(subtitulo))
    fila.addLayout(texto, 1)
    return panel


def cabecera_inicio():
    return _cabecera("<h1>KAPSIM</h1>", "Electrónica de potencia · Máquinas · Control")


def _version_instalada(paquetes):
    for paquete in paquetes:
        try:
            return metadata.version(paquete)
        except metadata.PackageNotFoundError:
            continue
    return "sin instalar"


def mostrar_acerca_de(padre):
    dialogo = QDialog(padre)
    dialogo.setWindowTitle("Acerca de KAPSIM")
    dialogo.setWindowIcon(icono_app())
    contenido = QVBoxLayout(dialogo)
    contenido.setContentsMargins(22, 20, 22, 16)
    contenido.setSpacing(12)
    contenido.addWidget(_cabecera("<h1>KAPSIM</h1>", f"Versión {__version__}"))
    creditos = QLabel("Desarrollo y diseño por el equipo del proyecto KAPSIM.\n"
                      "Simulación de electrónica de potencia, máquinas y control.")
    creditos.setWordWrap(True)
    contenido.addWidget(creditos)
    contenido.addWidget(QLabel("<b>Dependencias y licencias</b>"))
    tabla = QFormLayout()
    tabla.setHorizontalSpacing(18)
    tabla.setVerticalSpacing(5)
    for nombre, paquetes, licencia in DEPENDENCIAS:
        version = _version_instalada(paquetes) if paquetes else qVersion()
        detalle = QLabel(f"{version} · {licencia}")
        detalle.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        tabla.addRow(nombre, detalle)
    contenido.addLayout(tabla)
    botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    botones.button(QDialogButtonBox.StandardButton.Close).setText("Cerrar")
    botones.rejected.connect(dialogo.reject)
    contenido.addWidget(botones)
    dialogo.exec()
    dialogo.deleteLater()
