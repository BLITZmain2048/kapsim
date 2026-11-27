"""Exporta o imprime únicamente la hoja abierta."""
from pathlib import Path

from PySide6.QtCore import QIODevice, QRectF, QSaveFile, QSize, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import QFileDialog, QGraphicsItem

from .lienzo import Escena


FORMATOS = {'PNG de alta resolución (*.png)': '.png', 'SVG (*.svg)': '.svg', 'PDF (*.pdf)': '.pdf'}


def hoja_para_exportar(sesion):
    escena = Escena(sesion, oscuro=False, exportando=True)
    items = escena.items()
    if not items:
        escena.deleteLater()
        raise ValueError('La hoja está vacía.')
    # Las cachés de pantalla convierten símbolos y rótulos en mapas de bits.
    for item in items:
        item.setCacheMode(QGraphicsItem.NoCache)
    return escena, escena.itemsBoundingRect().adjusted(-24, -24, 24, 24)


def pintar(escena, origen, dispositivo, destino):
    p = QPainter()
    if not p.begin(dispositivo):
        raise OSError('Qt no pudo iniciar el dibujo.')
    try:
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        escena.render(p, destino, origen, Qt.KeepAspectRatio)
    finally:
        if not p.end():
            raise OSError('Qt no pudo finalizar el dibujo.')


def configurar_pagina(dispositivo, origen):
    dispositivo.setPageSize(QPageSize(QPageSize.A4))
    dispositivo.setPageOrientation(QPageLayout.Landscape if origen.width() > origen.height()
                                  else QPageLayout.Portrait)


def exportar(sesion, ruta, titulo='KAPSIM'):
    ruta = Path(ruta)
    extension = ruta.suffix.lower()
    if extension not in FORMATOS.values():
        raise ValueError('Seleccione PNG, SVG o PDF.')
    escena, origen = hoja_para_exportar(sesion)
    archivo = QSaveFile(str(ruta))
    try:
        if not archivo.open(QIODevice.WriteOnly):
            raise OSError(archivo.errorString())
        escala = 4096 / max(origen.width(), origen.height())
        tamano = QSize(max(1, round(origen.width() * escala)),
                       max(1, round(origen.height() * escala)))
        destino = QRectF(0, 0, tamano.width(), tamano.height())
        if extension == '.png':
            imagen = QImage(tamano, QImage.Format_RGB32)
            imagen.fill(Qt.white)
            imagen.setDotsPerMeterX(11811)
            imagen.setDotsPerMeterY(11811)
            pintar(escena, origen, imagen, destino)
            if not imagen.save(archivo, 'PNG'):
                raise OSError('Qt no pudo codificar el archivo PNG.')
        elif extension == '.svg':
            svg = QSvgGenerator()
            svg.setOutputDevice(archivo)
            svg.setTitle(titulo)
            svg.setResolution(300)
            svg.setSize(tamano)
            svg.setViewBox(destino)
            pintar(escena, origen, svg, destino)
        else:
            pdf = QPdfWriter(archivo)
            pdf.setTitle(titulo)
            pdf.setResolution(300)
            configurar_pagina(pdf, origen)
            pintar(escena, origen, pdf, QRectF(0, 0, pdf.width(), pdf.height()))
            del pdf
        if not archivo.commit():
            raise OSError(archivo.errorString())
    finally:
        if archivo.isOpen():
            archivo.cancelWriting()
        escena.deleteLater()


def nombre_hoja(w):
    actual = w.sesion.raiz
    nombres = []
    for id in w.sesion.ruta:
        c = next(c for c in actual.componentes if c.id == id)
        nombres.append(c.nombre)
        actual = c.contenido
    base = w.sesion.archivo.stem if w.sesion.archivo else 'Esquema'
    return ' – '.join((base, *nombres))


def dialogo_exportar(w):
    titulo = nombre_hoja(w)
    filtros = ';;'.join(FORMATOS)
    ruta, filtro = QFileDialog.getSaveFileName(
        w, 'Exportar hoja', str(Path.cwd() / titulo), filtros,
        options=QFileDialog.DontUseNativeDialog,
    )
    if ruta:
        try:
            p = Path(ruta)
            if p.suffix.lower() not in FORMATOS.values():
                p = p.with_suffix(FORMATOS.get(filtro, '.png'))
            exportar(w.sesion, p, titulo)
            w.aviso(f'Hoja exportada a {p.name}')
        except (OSError, ValueError) as error:
            w.aviso(f'No se pudo exportar la hoja. {error}')


def dialogo_imprimir(w, clase_impresora, clase_dialogo):
    escena = None
    try:
        escena, origen = hoja_para_exportar(w.sesion)
        impresora = clase_impresora(clase_impresora.HighResolution)
        impresora.setDocName(nombre_hoja(w))
        configurar_pagina(impresora, origen)
        if clase_dialogo(impresora, w).exec():
            pintar(escena, origen, impresora, QRectF(0, 0, impresora.width(), impresora.height()))
            w.aviso('Hoja enviada a impresión.')
    except (ValueError, OSError) as error:
        w.aviso(f'No se pudo imprimir la hoja. {error}')
    finally:
        if escena:
            escena.deleteLater()


def instalar_exportacion(w, archivo):
    archivo.addAction(w.accion('exportar_hoja', 'Exportar hoja…', None,
                               lambda: dialogo_exportar(w), 'guardar'))
    try:
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter
    except ImportError:
        return
    def imprimir():
        if QGuiApplication.platformName() in ('offscreen', 'minimal'):
            w.aviso('Abra KAPSIM en una sesión gráfica para elegir una impresora.')
            return
        dialogo_imprimir(w, QPrinter, QPrintDialog)
    archivo.addAction(w.accion('imprimir_hoja', 'Imprimir hoja…', 'Ctrl+P',
                               imprimir, 'guardar'))
