"""Reinicio de Euler cuando el punto medio no es representable."""
from pathlib import Path
import numpy as np
import pytest
from kapsim import Circuito

@pytest.mark.parametrize('nombre',['buck','boost'])
def test_final_un_ulp(nombre):
    ruta=Path(__file__).resolve().parents[1]/'examples'/(nombre+'.ksim')
    with Circuito.leer(ruta) as c:
        fino=c.simular(tiempo_final=np.nextafter(.04,0),paso_max=2.5e-6,adaptativo=0)
        completo=c.simular(tiempo_final=.04,paso_max=2.5e-6,adaptativo=0)
        assert completo.t[-1]==.04 and np.all(np.diff(completo.t)>=0)
        np.testing.assert_array_equal(completo.datos[:-1],fino.datos)
        assert c.estadisticas['pasos_rechazados']==0
