"""Casos conocidos de las plantillas armónicas y sus datos incompletos."""
import numpy as np
import pytest

from kapsim.analisis import (
    avisos_armonicos, comparar_norma, evaluar_semana_nts, plantilla_armonica,
)
from kapsim.gui.osciloscopio_analisis import PanelEspectro
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QComboBox, QDialogButtonBox, QLabel, QLineEdit


IEEE = 'IEEE519-2022'
CHILE = 'NTSyCS-CL-2020'


def espectro(datos, fundamental=100, il=100):
    rms = np.zeros(50)
    rms[0] = fundamental
    for h, valor in datos.items():
        rms[h-1] = valor
    return {'orden': np.arange(1, 51), 'rms_ieee': rms, 'il': il}


def test_pares_y_total_en_corriente():
    armonicos = espectro({2: 1.5, 8: 3.5, 11: 1.5})
    ieee = comparar_norma(armonicos, IEEE, nivel_kv=13.8, relacion_isc_il=15)
    chile = comparar_norma(armonicos, CHILE, nivel_kv=13.8, relacion_isc_il=15)
    assert [ieee['evaluacion'][h-2]['limite_pct'] for h in (2, 8, 11)] == [2, 4, 2]
    assert [chile['evaluacion'][h-2]['limite_pct'] for h in (2, 8, 11)] == [1, 1, 2]
    assert ieee['evaluacion'][0]['estado'] == 'cumple'
    assert chile['evaluacion'][0]['estado'] == 'no cumple'
    assert ieee['total']['valor_pct'] == pytest.approx(np.sqrt(16.75))
    assert ieee['total']['estado'] == 'cumple'
    assert ieee['evaluacion_estadistica']['estado'] == 'no evaluable'


def test_nivel_razon_y_factor_de_pulsos():
    bajo = plantilla_armonica(CHILE, nivel_kv=99.9, relacion_isc_il=20)
    alto = plantilla_armonica(CHILE, nivel_kv=100, relacion_isc_il=20, pulsos=12)
    assert bajo['ordenes'][5]['limite_pct'] == 7
    assert alto['ordenes'][5]['limite_pct'] == pytest.approx(3.5*np.sqrt(2))
    assert alto['ordenes'][6]['limite_pct'] == pytest.approx(.875*np.sqrt(2))
    assert alto['total_pct'] == pytest.approx(4*np.sqrt(2))
    assert plantilla_armonica(IEEE, nivel_kv=69, relacion_isc_il=50)['ordenes'][5]['limite_pct'] == 10
    assert plantilla_armonica(IEEE, nivel_kv=161, relacion_isc_il=50)['ordenes'][5]['limite_pct'] == 5
    assert plantilla_armonica(IEEE, nivel_kv=69, relacion_isc_il=900, generacion=True)['total_pct'] == 5


def test_tension_nominal_fundamental_y_limites():
    r = espectro({5: 4.5, 29: .2}, fundamental=90)
    u = comparar_norma(r, IEEE, nivel_kv=1)
    assert u['evaluacion'][3]['valor_pct'] == 5
    assert u['evaluacion'][3]['estado'] == 'cumple'
    bajo = comparar_norma(r, CHILE, nivel_kv=110, v_ref=100)
    alto = comparar_norma(r, CHILE, nivel_kv=110.01, v_ref=100)
    assert (bajo['total_pct'], alto['total_pct']) == (8, 3)
    assert bajo['evaluacion'][3]['estado'] == 'cumple'
    assert alto['evaluacion'][3]['estado'] == 'no cumple'
    assert alto['ordenes'][29]['limite_pct'] == pytest.approx(.2 + .5*25/29)
    assert alto['total']['estado'] == 'no cumple'
    assert 'febrero de 2026' in alto['verificar'][0]


def test_dudosa_y_vacia_nunca_aprueban(monkeypatch):
    r = espectro({})
    t3 = comparar_norma(r, IEEE, nivel_kv=138, relacion_isc_il=50)
    assert t3['evaluacion'][23-2]['estado'] == 'no evaluable'
    assert 'dudosa' in t3['evaluacion'][23-2]['motivo']
    assert t3['total']['estado'] == 'no evaluable'
    t4 = comparar_norma(r, IEEE, nivel_kv=161.01, relacion_isc_il=50)
    assert all(x['estado'] == 'no evaluable' and 'Tabla 4' in x['motivo']
               for x in t4['evaluacion'])
    assert t4['total']['estado'] == 'no evaluable'
    assert len(avisos_armonicos(IEEE)) == 3
    from kapsim.analisis import limites
    fuentes = limites.fuentes_armonicas()
    fuentes['normas'][0]['corriente']['tablas'][1]['filas'][2]['h'][3] = 1.25
    monkeypatch.setattr(limites, 'fuentes_armonicas', lambda: fuentes)
    marcado = comparar_norma(r, IEEE, nivel_kv=138, relacion_isc_il=50)
    assert marcado['evaluacion'][23-2]['estado'] == 'no evaluable'


def test_semana_95_por_ciento():
    t = np.arange(1008)*600
    x = {h: np.zeros(len(t)) for h in range(2, 51)}
    x['THD'] = np.zeros(len(t))
    x[5][:50] = 7
    assert evaluar_semana_nts(t, x, nivel_kv=110)['estado'] == 'cumple'
    x[5][50] = 7
    assert evaluar_semana_nts(t, x, nivel_kv=110)['estado'] == 'no cumple'
    del x[29]
    assert evaluar_semana_nts(t, x, nivel_kv=110)['estado'] == 'no evaluable'
    t[-1] += 600
    assert evaluar_semana_nts(t, x, nivel_kv=110)['estado'] == 'no evaluable'


def test_selector_normativo_y_fila_no_evaluable(qtbot):
    class Scope:
        oscuro = False

    panel = PanelEspectro(Scope())
    qtbot.addWidget(panel)
    comprobado = []
    def elegir():
        d = QApplication.activeModalWidget()
        selector = next(c for c in d.findChildren(QComboBox) if c.findData(IEEE) != -1)
        selector.setCurrentIndex(selector.findData(IEEE))
        nivel, _, razon = d.findChildren(QLineEdit)[:3]
        nivel.setText('138')
        razon.setText('50')
        comprobado.extend(l.text() for l in d.findChildren(QLabel))
        d.findChild(QDialogButtonBox).accepted.emit()
    QTimer.singleShot(0, elegir)
    panel.editar_limites()
    assert panel.norma == IEEE and 'Tabla 3' in ' '.join(comprobado)
    ops = espectro({})
    h = ops['orden']
    panel.fuente = ('Corriente [A]', 'A')
    panel.resultado = dict(ops, hz=h*50, rms=ops['rms_ieee'], pct_fundamental=None, pico=None)
    _, filas, texto = panel._filas()
    assert 'no evaluable' in filas[22][-1] and 'dudosa' in filas[22][-1]
    assert 'Evaluación estadística' in texto
