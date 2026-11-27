"""Evidencia numérica de validación: los límites se fijan antes de ejecutar."""
import json
import os
from datetime import datetime,timezone
import uuid
from pathlib import Path
import pytest

# Un fallo nativo de una regresión se registra por pytest/faulthandler sin diálogo.
if os.name=='nt':
    import ctypes
    ctypes.windll.kernel32.SetErrorMode(0x8003)

MEDIDAS = []

@pytest.fixture
def medir():
    def guardar(caso, magnitud, valor, limite):
        MEDIDAS.append(dict(caso=caso, magnitud=magnitud, valor=float(valor), limite=str(limite)))
    return guardar

def pytest_sessionfinish(session, exitstatus):
    raiz = Path(__file__).resolve().parents[3]
    predeterminada=raiz/'02_trabajo/fase4a/verificaciones'/(datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8])/'validacion.json'
    ruta=Path(os.environ.get('KAPSIM_VALIDACION',str(predeterminada)))
    ruta.parent.mkdir(parents=True,exist_ok=True)
    ruta.write_text(json.dumps({'salida_pytest': int(exitstatus), 'pruebas_ejecutadas': session.testscollected, 'fallos': session.testsfailed, 'medidas': MEDIDAS}, ensure_ascii=False, indent=2), encoding='utf-8')
