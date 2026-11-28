"""Integración del panel API con el proceso y las acciones de Qt."""

import httpx
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QLineEdit, QTextBrowser

from kapsim.cliente import Cliente, ErrorAutenticacion
from kapsim.gui.ventana import Ventana
from kapsim.sesion_api import archivo_sesion


def abrir(qtbot, tmp_path):
    w = Ventana(directorio=tmp_path / 'preferencias', recuperar=False)
    qtbot.addWidget(w, before_close_func=lambda x: setattr(x, '_cerrar_sin_preguntar', True))
    w._cerrar_sin_preguntar = True
    w.show()
    return w


def test_panel_api_inicio_rotacion_copiado_detencion(qtbot, tmp_path, monkeypatch):
    w = abrir(qtbot, tmp_path)
    w.api.elegir_directorio(tmp_path / 'modelos')
    menu = next(m.menu() for m in w.menuBar().actions() if m.text() == 'Herramientas')
    ayuda = next(m.menu() for m in w.menuBar().actions() if m.text() == 'Ayuda')
    next(a for a in ayuda.actions() if 'Primeros pasos' in a.text()).trigger()
    assert 'API de KAPSIM en cinco minutos' in w.api.guia.findChild(QTextBrowser).toPlainText()
    w.api.guia.close()
    menu.actions()[0].trigger()
    panel = w.api.panel
    assert panel.isVisible()
    assert not panel.auto.isChecked() and not panel.detener.isEnabled()
    assert w.api.indicador.text() == 'API detenida'
    qtbot.mouseClick(panel.iniciar, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: w.api.estado == 'escuchando', timeout=25000)
    assert '127.0.0.1' in w.api.indicador.text()
    assert panel.token.echoMode() == QLineEdit.EchoMode.Password
    url, token = panel.url.text(), panel.token.text()
    try:
        qtbot.mouseClick(panel.copiar_url, Qt.MouseButton.LeftButton)
        assert QApplication.clipboard().text() == url
        qtbot.mouseClick(panel.copiar_token, Qt.MouseButton.LeftButton)
        assert QApplication.clipboard().text() == token
        for lenguaje in ('Python', 'MATLAB', 'curl', 'PowerShell'):
            panel.lenguaje.setCurrentText(lenguaje)
            qtbot.mouseClick(panel.copiar_ejemplo, Qt.MouseButton.LeftButton)
            texto = QApplication.clipboard().text()
            assert 'sesion.json' in texto and token not in texto

        navegadas = []
        monkeypatch.setattr(QDesktopServices, 'openUrl', lambda destino: navegadas.append(destino.toString()) or True)
        qtbot.mouseClick(panel.docs, Qt.MouseButton.LeftButton)
        assert navegadas == [url + '/ayuda-api']

        with Cliente(directorio=w.api.directorio) as api:
            assert api.salud()['estado'] == 'ok'
            qtbot.mouseClick(panel.regenerar, Qt.MouseButton.LeftButton)
            qtbot.waitUntil(lambda: panel.token.text() != token, timeout=12000)
            assert api.salud()['estado'] == 'ok'
        with Cliente(url, token) as api, pytest.raises(ErrorAutenticacion):
            api.salud()
    finally:
        QApplication.clipboard().clear()
        w.api.detener()
        qtbot.waitUntil(lambda: w.api.estado == 'detenida', timeout=25000)
    assert not archivo_sesion(w.api.directorio).exists()
    assert panel.url.text() == panel.token.text() == ''
    with pytest.raises((httpx.ConnectError, httpx.ConnectTimeout)):
        with httpx.Client(trust_env=False, timeout=2) as c:
            c.get(url + '/v1/info')


def test_auto_inicio_y_cierre_de_la_ventana(qtbot, tmp_path):
    w = abrir(qtbot, tmp_path)
    w.api.elegir_directorio(tmp_path / 'modelos')
    w.api.abrir()
    casilla = w.api.panel.auto
    qtbot.mouseClick(casilla, Qt.MouseButton.LeftButton, pos=QPoint(8, casilla.height() // 2))
    assert w.api.auto
    w.close()
    w = abrir(qtbot, tmp_path)
    qtbot.waitUntil(lambda: w.api.estado == 'escuchando', timeout=25000)
    directorio = w.api.directorio
    with Cliente(directorio=directorio) as api:
        doc = api.ejemplo('buck')
        doc['solver'].update(tiempo_final=100, paso_max=1e-7)
        id = api.simular(doc, esperar=False)
        qtbot.waitUntil(lambda: api.progreso(id)['estado'] == 'ejecutando', timeout=5000)
        w.close()
        qtbot.waitUntil(lambda: not archivo_sesion(directorio).exists(), timeout=25000)
