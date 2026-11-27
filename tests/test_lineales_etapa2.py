"""§I.5–I.10: ruta sin Newton y respaldo de restricciones derivadas."""
import numpy as np
import pytest
from circuitos import buck
from test_accionamiento import accionamiento

@pytest.mark.parametrize('constructor',[lambda:buck(100),accionamiento])
def test_lineal_no_ejecuta_newton(constructor):
    with constructor() as c:
        r=c.simular(tiempo_final=.01,paso_max=5e-6,adaptativo=0)
        assert np.all(np.isfinite(r.datos))
        assert c.estadisticas['iteraciones_newton']==0

@pytest.mark.parametrize('cache',[0,32])
def test_respaldo_dcm_con_factores_de_rango(cache):
    with buck(100) as c:
        c.iniciar(tiempo_final=.01,paso_max=5e-6,adaptativo=0,cache_max=cache)
        c.avanzar(.004);e=c.guardar();r1=c.avanzar(.01);s1=c.estadisticas
        c.iniciar(tiempo_final=.001,paso_max=1e-5,adaptativo=0,cache_max=1)
        c.restaurar(e);r2=c.avanzar(.01)
        assert np.array_equal(r1.datos,r2.datos)
        assert s1==c.estadisticas
        e.cerrar()
