"""Edición y representación de texto y áreas en la hoja activa."""
from functools import partial
import uuid

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QGraphicsItem,
    QPlainTextEdit, QSpinBox,
)


def validar_anotaciones(anotaciones, punto):
    if not isinstance(anotaciones, list) or len(anotaciones) > 128:
        raise ValueError('Se admiten hasta 128 anotaciones por hoja.')
    for a in anotaciones:
        if (not isinstance(a, dict) or set(a) != {'id','tipo','texto','posicion','tamano'}
                or not isinstance(a['id'], str) or not a['id']
                or a['tipo'] not in ('texto', 'area')
                or not isinstance(a['texto'], str) or len(a['texto']) > 1024
                or not punto(a['posicion']) or not punto(a['tamano'])
                or min(a['tamano']) < 20 or max(a['tamano']) > 10000):
            raise ValueError('Texto, área o geometría de anotación inválidos.')


class AnotacionItem(QGraphicsItem):
    def __init__(self, datos):
        super().__init__()
        self.datos = datos
        self.id = datos['id']
        self.setData(0, self.id)
        self.setData(1, 'anotacion')
        self.setZValue(-10 if datos['tipo'] == 'area' else 1)
        self.setPos(*datos['posicion'])
        self.setFlags(QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemIsMovable)
        self._rect = QRectF(0, 0, *datos['tamano'])

    def boundingRect(self):
        return self._rect.adjusted(-3, -3, 3, 3)

    def shape(self):
        forma = QPainterPath()
        forma.addRect(self._rect)
        if self.datos['tipo'] == 'area':
            # El interior sigue disponible para cablear y seleccionar componentes.
            interior = self._rect.adjusted(10, 29, -10, -10)
            if interior.isValid():
                hueco = QPainterPath()
                hueco.addRect(interior)
                return forma.subtracted(hueco)
        return forma

    def paint(self, pintor, opcion, widget=None):
        oscuro = self.scene().oscuro
        area = self.datos['tipo'] == 'area'
        tinta = QColor('#d5e4fe' if oscuro else '#233b58')
        if area or self.isSelected():
            borde = QColor('#60a5fa' if self.isSelected() else '#6887ac')
            pintor.setPen(QPen(borde, 1.4, Qt.DashLine if self.isSelected() else Qt.SolidLine))
            pintor.setBrush(QColor(96, 165, 250, 28) if area else Qt.NoBrush)
            pintor.drawRoundedRect(self._rect, 8, 8)
        pintor.setPen(tinta)
        fuente = QFont(QApplication.font().family(), 11)
        fuente.setBold(area)
        pintor.setFont(fuente)
        interior = self._rect.adjusted(10, 5, -10, -5)
        if area:
            interior.setHeight(min(interior.height(), 24))
        pintor.save()
        pintor.setClipRect(interior, Qt.IntersectClip)
        pintor.drawText(interior, Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, self.datos['texto'])
        pintor.restore()

    def mouseReleaseEvent(self, evento):
        super().mouseReleaseEvent(evento)
        escena = self.scene()
        if escena:
            QTimer.singleShot(0, escena, escena.confirmar_movimiento)


def editar_anotacion(w, tipo, *, existente=None, posicion=None):
    area = tipo == 'area'
    datos = existente or {
        'id': uuid.uuid4().hex, 'tipo': tipo, 'texto': '',
        'posicion': list(posicion or w.lienzo.centro()),
        'tamano': [320, 200] if area else [220, 84],
    }
    dialogo = QDialog(w)
    dialogo.setWindowTitle(('Editar ' if existente else 'Insertar ') + ('área de fondo' if area else 'texto libre'))
    dialogo.setObjectName('editar_anotacion')
    dialogo.resize(410, 230)
    form = QFormLayout(dialogo)
    texto = QPlainTextEdit(datos['texto'])
    texto.setObjectName('texto')
    form.addRow('Título' if area else 'Texto', texto)
    ancho, alto = QSpinBox(), QSpinBox()
    for control, valor, etiqueta, nombre in (
        (ancho, datos['tamano'][0], 'Ancho', 'ancho'),
        (alto, datos['tamano'][1], 'Alto', 'alto'),
    ):
        control.setObjectName(nombre)
        control.setRange(20, 10000)
        control.setValue(round(valor))
        form.addRow(etiqueta, control)
    botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    form.addRow(botones)
    botones.rejected.connect(dialogo.reject)
    botones.accepted.connect(dialogo.accept)
    aceptar = botones.button(QDialogButtonBox.Ok)
    def comprobar():
        contenido = texto.toPlainText()
        aceptar.setEnabled((area or bool(contenido.strip())) and len(contenido) <= 1024)
    texto.textChanged.connect(comprobar)
    comprobar()
    if dialogo.exec() == QDialog.Accepted:
        nota = {**datos, 'texto': texto.toPlainText(), 'tamano': [ancho.value(), alto.value()]}
        try:
            w.sesion.anotar(nota)
            w.lienzo.seleccionar([nota['id']])
        except ValueError as error:
            w.aviso(str(error))
    dialogo.deleteLater()


def instalar_anotaciones(w, editar):
    menu = editar.addMenu('Anotaciones')
    for tipo, texto in (('texto', 'Insertar texto libre…'), ('area', 'Insertar área de fondo…')):
        menu.addAction(w.accion('anotacion_' + tipo, texto, None, partial(editar_anotacion, w, tipo), 'etiqueta'))
