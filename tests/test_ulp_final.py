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


def test_ulp_adaptativo_euler_y_trapecio():
    from kapsim import Circuito
    raiz=Path(__file__).resolve().parents[1]
    for nombre in ('buck','boost'):
        for metodo in ('euler','trapezoidal'):
            with Circuito.leer(raiz/'examples'/(nombre+'.ksim')) as c:
                r=c.simular(tiempo_final=.04,paso_max=2.5e-6,adaptativo=1,metodo=metodo)
                assert r.t[-1]==.04 and np.isfinite(r.datos).all()


def test_buck_cableado_editor_igual_al_original():
    from kapsim import abrir,Circuito
    raiz=Path(__file__).resolve().parents[1];m=abrir(raiz/'examples/editor/buck_esquema.kapsim')
    with m.compilar() as nuevo,Circuito.leer(raiz/'examples/buck.ksim') as viejo:
        a=nuevo.simular(**m.documento.solver);b=viejo.simular();assert a.nombres==b.nombres
        np.testing.assert_array_equal(a.datos,b.datos)


@pytest.mark.parametrize('final',[.1,.3,.7,1/3])
def test_evento_un_ulp_antes_del_final(final):
    from kapsim import Modelo
    m=Modelo();m.agregar('V','V',onda='escalon',valor=0,despues=1,t0=float(np.nextafter(final,0)))
    m.agregar('R','R',R=100);m.agregar('C','C',C=1e-6);m.agregar('tierra','G')
    m.conectar('V.p','R.p').conectar('R.n','C.p').conectar('C.n','V.n').conectar('V.n','G.p')
    with m.compilar() as c:
        r=c.simular(tiempo_final=final,paso_max=final/4,adaptativo=0)
        assert r.t[-1]==final and np.isfinite(r.datos).all()


def test_accionamiento_editor_igual_al_banco():
    from kapsim import abrir
    from test_accionamiento import accionamiento
    raiz=Path(__file__).resolve().parents[1];m=abrir(raiz/'examples/editor/accionamiento18.kapsim')
    with m.compilar() as a,accionamiento() as b:
        x=a.simular(**m.documento.solver);y=b.simular(**m.documento.solver)
        assert x.nombres==y.nombres;np.testing.assert_array_equal(x.datos,y.datos)


def test_accionamiento_editor_igual_al_banco():
    from kapsim import abrir
    from test_accionamiento import accionamiento
    raiz=Path(__file__).resolve().parents[1];m=abrir(raiz/'examples/editor/accionamiento18.kapsim')
    with m.compilar() as nuevo,accionamiento() as viejo:
        a=nuevo.simular(**m.documento.solver);b=viejo.simular(**m.documento.solver)
        assert a.nombres==b.nombres;np.testing.assert_array_equal(a.datos,b.datos)
