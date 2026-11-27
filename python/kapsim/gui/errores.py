"""Transporta excepciones Python a un diálogo en el hilo de la GUI."""
from contextlib import contextmanager
import sys
import threading
import traceback

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QVBoxLayout,
)


class ErroresGUI(QObject):
    excepcion = Signal(str)

    def __init__(self, app, registro, ruta_log):
        super().__init__(app)
        self._app = app
        self._registro = registro
        self._ruta_log = ruta_log
        self._dialogo = None
        self.excepcion.connect(self._mostrar, Qt.ConnectionType.QueuedConnection)

    @contextmanager
    def capturar(self):
        python_anterior = sys.excepthook
        hilo_anterior = threading.excepthook
        sys.excepthook = self._desde_python
        threading.excepthook = self._desde_hilo
        try:
            yield
        finally:
            sys.excepthook = python_anterior
            threading.excepthook = hilo_anterior

    def _detalle(self, excepcion):
        self._registro.error("Excepción sin gestionar", exc_info=excepcion)
        return "".join(traceback.format_exception(*excepcion)).rstrip()

    def _desde_python(self, tipo, valor, traza):
        # PySide llama a este hook también desde callbacks y overrides de QThread.
        self.excepcion.emit(self._detalle((tipo, valor, traza)))

    def _desde_hilo(self, error):
        if error.exc_type is not SystemExit:
            self._desde_python(error.exc_type, error.exc_value, error.exc_traceback)

    def fallo_de_inicio(self):
        self._crear_dialogo(self._detalle(sys.exc_info()), inicio=True).exec()

    @Slot(str)
    def _mostrar(self, detalle):
        if self._dialogo is None:
            self._dialogo = self._crear_dialogo(detalle)
            self._dialogo.finished.connect(self._cerrar)
            self._dialogo.open()
        else:
            self._dialogo.findChild(QPlainTextEdit).appendPlainText("\n" + detalle)

    @Slot()
    def _cerrar(self):
        self._dialogo.deleteLater()
        self._dialogo = None

    def _crear_dialogo(self, detalle, *, inicio=False):
        dialogo = QDialog(self._app.activeWindow())
        dialogo.setWindowTitle("KAPSIM · Error inesperado")
        dialogo.resize(530, 210)
        contenido = QVBoxLayout(dialogo)
        mensaje = ("El editor no pudo iniciar. Puede copiar el detalle para informar el problema."
                   if inicio else
                   "KAPSIM encontró un error. Puede copiar el detalle y cerrar este aviso.")
        aviso = QLabel(mensaje)
        aviso.setWordWrap(True)
        contenido.addWidget(aviso)
        if self._ruta_log:
            ruta = QLabel(f"Registro: {self._ruta_log}")
            ruta.setTextFormat(Qt.TextFormat.PlainText)
            ruta.setWordWrap(True)
            ruta.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            contenido.addWidget(ruta)
        traza = QPlainTextEdit(detalle)
        traza.setReadOnly(True)
        traza.setPlaceholderText("Detalle técnico")
        traza.setAccessibleName("Detalle técnico del error")
        contenido.addWidget(traza)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botones.button(QDialogButtonBox.StandardButton.Close).setText("Cerrar")
        botones.rejected.connect(dialogo.reject)
        copiar = botones.addButton("Copiar detalle", QDialogButtonBox.ButtonRole.ActionRole)
        copiar.clicked.connect(lambda: QApplication.clipboard().setText(traza.toPlainText()))
        contenido.addWidget(botones)
        return dialogo
