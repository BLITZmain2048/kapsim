"""Inicio con ejemplos y recientes, sin cargar la DLL."""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QLabel, QListView, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

from ..modelo.documento import Documento
from .documento import Sesion
from .identidad import cabecera_inicio
from .lienzo import Escena


NOMBRES_EJEMPLOS = {
    'accionamiento18': 'Accionamiento trifásico',
    'arranque_induccion': 'Arranque de inducción',
    'bldc_hall': 'BLDC con sensores Hall',
    'boost': 'Convertidor boost',
    'buck': 'Convertidor buck',
    'buck_esquema': 'Buck · esquema de edición',
    'control_trifasico': 'Control trifásico',
    'generador_sincrono': 'Generador síncrono',
    'pmsm_foc': 'PMSM con control vectorial (FOC)',
    'puente_h': 'Puente H',
    'rectificador': 'Rectificador de media onda',
    'rectificador_puente': 'Rectificador en puente',
}


def carpeta_ejemplos():
    for p in Path(__file__).resolve().parents:
        if (p / 'examples').is_dir():
            return p / 'examples'
    return Path(__file__).resolve().parents[1] / 'ejemplos'


def nombre_ejemplo(ruta):
    return NOMBRES_EJEMPLOS.get(ruta.stem, ruta.stem.replace('_', ' ').capitalize())


@lru_cache(maxsize=64)
def _miniatura(ruta, modificado_ns, oscuro):
    # El identificador de modificación invalida la imagen si cambia el ejemplo.
    sesion = Sesion()
    sesion.doc = Documento.cargar(ruta)
    escena = Escena(sesion)
    escena.oscuro = oscuro
    escena.fondo = '#111827' if oscuro else '#f3f6fa'
    escena.reconstruir()
    imagen = QPixmap(260, 145)
    imagen.fill(QColor(escena.fondo))
    pintor = QPainter(imagen)
    try:
        pintor.setRenderHint(QPainter.Antialiasing)
        escena.render(pintor, QRectF(0, 0, 260, 145),
                      escena.itemsBoundingRect().adjusted(-20, -20, 20, 20))
    finally:
        pintor.end()
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    imagen.save(buffer, 'PNG')
    datos = bytes(buffer.data())
    buffer.close()
    return datos


def vista_previa(ruta, oscuro=False):
    pixmap = QPixmap()
    pixmap.loadFromData(_miniatura(ruta, ruta.stat().st_mtime_ns, oscuro), 'PNG')
    return QIcon(pixmap)


def actualizar_miniaturas(lista, oscuro):
    if lista.property('oscuro') == oscuro:
        return
    for i in range(lista.count()):
        item = lista.item(i)
        item.setIcon(vista_previa(Path(item.data(Qt.UserRole)), oscuro))
    lista.setProperty('oscuro', oscuro)


def crear_inicio(ventana):
    panel = QWidget()
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(30, 24, 30, 24)
    layout.addWidget(cabecera_inicio())
    layout.addWidget(QLabel('<h3>Ejemplos y plantillas</h3>'))
    lista = QListWidget()
    ventana.lista_ejemplos = lista
    lista.setViewMode(QListView.IconMode)
    lista.setResizeMode(QListView.Adjust)
    lista.setIconSize(QSize(260, 145))
    lista.setGridSize(QSize(285, 185))
    lista.setWordWrap(True)
    ejemplos = carpeta_ejemplos()
    archivos = sorted(ejemplos.glob('*.kapsim'))
    accionamiento = ejemplos / 'editor/accionamiento18.kapsim'
    if accionamiento.is_file():
        archivos.append(accionamiento)
    for ruta in archivos:
        item = QListWidgetItem(nombre_ejemplo(ruta))
        item.setData(Qt.UserRole, str(ruta))
        lista.addItem(item)
    actualizar_miniaturas(lista, ventana.oscuro)
    lista.itemDoubleClicked.connect(lambda item: ventana.abrir_archivo(item.data(Qt.UserRole)))
    layout.addWidget(lista, 1)
    layout.addWidget(QLabel('<h3>Archivos recientes</h3>'))
    for archivo in ventana.preferencias.value('recientes', [], type=list)[:4]:
        boton = QPushButton(str(archivo))
        boton.clicked.connect(lambda marcado=False, ruta=archivo: ventana.abrir_archivo(ruta))
        layout.addWidget(boton)
    boton = QPushButton('Crear esquema vacío  ·  Ctrl+N')
    boton.clicked.connect(ventana.nuevo)
    layout.addWidget(boton)
    return panel
