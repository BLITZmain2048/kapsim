"""Evidencia numérica de validación: los límites se fijan antes de ejecutar."""
import json
from pathlib import Path
import pytest

MEDIDAS = []

@pytest.fixture
def medir():
    def guardar(caso, magnitud, valor, limite):
        MEDIDAS.append(dict(caso=caso, magnitud=magnitud, valor=float(valor), limite=str(limite)))
    return guardar

def pytest_sessionfinish(session, exitstatus):
    raiz = Path(__file__).resolve().parents[3]
    ruta = raiz / '03_entregables' / 'validacion_fase1_1.json'
    ruta.write_text(json.dumps({'salida_pytest': int(exitstatus), 'pruebas_ejecutadas': session.testscollected, 'fallos': session.testsfailed, 'medidas': MEDIDAS}, ensure_ascii=False, indent=2), encoding='utf-8')
