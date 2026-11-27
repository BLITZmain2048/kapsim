"""Regresiones del arranque de escritorio sin consola y sus recursos."""
import logging
import struct
import sys
import threading

from PySide6.QtCore import QSize, QThread, QTimer
from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QDialog, QPlainTextEdit, QPushButton

from kapsim.diagnostico_gui import ejecutar_gui
from kapsim.gui import arranque
from kapsim.gui.errores import ErroresGUI
from kapsim.gui.identidad import MARCA, icono_app


def test_recursos_de_marca(qapp):
    tamanos_ico = [16, 24, 32, 48, 64, 128, 256]
    for nombre in ("kapsim", "documento"):
        datos = (MARCA / f"{nombre}.ico").read_bytes()
        assert struct.unpack_from("<HHH", datos) == (0, 1, len(tamanos_ico))
        for i, tamano in enumerate(tamanos_ico):
            ancho, alto, _, _, _, _, largo, offset = struct.unpack_from("<BBBBHHII", datos, 6 + 16 * i)
            assert (ancho or 256, alto or 256) == (tamano, tamano)
            imagen = QImage.fromData(datos[offset:offset + largo], "PNG")
            assert imagen.size() == QSize(tamano, tamano)
    for tamano in (*tamanos_ico, 512, 1024):
        assert QImage(str(MARCA / f"kapsim_{tamano}.png")).size() == QSize(tamano, tamano)
    for svg in MARCA.glob("*.svg"):
        assert QSvgRenderer(str(svg)).isValid()
    assert not icono_app().pixmap(QSize(16, 16)).isNull()


def test_registro_sin_consola_y_rotacion(tmp_path, monkeypatch):
    def editor(archivo, registro, ruta_log):
        assert archivo == "área de prueba.kapsim"
        assert ruta_log.parent == tmp_path / "KAPSIM/logs"
        print("texto de stdout")
        print("texto de stderr", file=sys.stderr)
        registro.info("x" * 600_000)
        registro.info("y" * 600_000)
        print("última línea", end="", flush=True)
        return 0

    monkeypatch.setattr(arranque, "abrir_editor", editor)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    with monkeypatch.context() as nuevo:
        nuevo.setattr(sys, "stdout", None)
        nuevo.setattr(sys, "stderr", None)
        assert ejecutar_gui("área de prueba.kapsim") == 0
        assert sys.stdout is sys.stderr is None
    archivo, = (tmp_path / "KAPSIM/logs").glob("*.log")
    original = archivo.with_suffix(".log.1").read_text("utf-8")
    assert "texto de stdout" in original and "texto de stderr" in original
    assert "última línea" in archivo.read_text("utf-8")


def test_excepciones_gui_y_en_hilos_se_muestran_y_copian(qapp, qtbot, caplog, monkeypatch):
    copiado = []

    class Portapapeles:
        setText = copiado.append

    monkeypatch.setattr(type(qapp), "clipboard", lambda: Portapapeles())
    errores = ErroresGUI(qapp, logging.getLogger("kapsim.prueba.identidad"), None)

    def fallar(mensaje):
        raise RuntimeError(mensaje)

    class HiloQt(QThread):
        def run(self):
            fallar("fallo en QThread")

    anterior = sys.excepthook, threading.excepthook
    hilo_qt = HiloQt()
    hilo_py = threading.Thread(target=fallar, args=("fallo en threading",))
    with errores.capturar():
        QTimer.singleShot(0, lambda: fallar("fallo en callback Qt"))
        hilo_qt.start()
        hilo_py.start()
        try:
            qtbot.waitUntil(lambda: len(caplog.records) == 3)

            def detalle_visible():
                dialogos = [w for w in qapp.topLevelWidgets()
                            if isinstance(w, QDialog) and w.windowTitle() == "KAPSIM · Error inesperado"]
                assert len(dialogos) == 1 and dialogos[0].isVisible()
                editor = dialogos[0].findChild(QPlainTextEdit)
                assert all(mensaje in editor.toPlainText()
                           for mensaje in ("fallo en QThread", "fallo en threading", "fallo en callback Qt"))

            qtbot.waitUntil(detalle_visible)
            dialogo = qapp.activeModalWidget()
            boton = next(b for b in dialogo.findChildren(QPushButton) if b.text() == "Copiar detalle")
            boton.click()
            assert copiado == [dialogo.findChild(QPlainTextEdit).toPlainText()]
            dialogo.reject()
        finally:
            hilo_qt.wait(3000)
            hilo_py.join(3)
            errores.deleteLater()
    assert (sys.excepthook, threading.excepthook) == anterior
