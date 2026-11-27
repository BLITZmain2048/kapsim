"""Editor nativo Qt de KAPSIM; no importa ni inicia el motor numérico."""
import sys
from PySide6.QtWidgets import QApplication

def principal(archivo=None):
    """Abre el editor, opcionalmente con un documento, y ejecuta el bucle Qt."""
    app=QApplication.instance() or QApplication(['KAPSIM']);app.setApplicationName('KAPSIM');app.setStyle('Fusion')
    from .ventana import Ventana
    ventana=Ventana(archivo);ventana.show();return app.exec()
