"""A6: Vdc conectado y saturación radial explícita (§IV.9)."""
import numpy as np
import pytest
from kapsim import modular_trifasico
from test_nucleo import base
from test_eventos import bitacora


def test_bus_variable_y_saturacion(medir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        entradas=[c.agregar('constante',f'r{k}',p=[v]) for k,v in enumerate([.9,-.9,0])]
        bus=c.agregar('constante','bus',onda='pwl',a=[0,1],b=[3,1])
        for k in range(3):
            c.agregar('modulador_trifasico',f'd{k}',p=[k,0],entradas=entradas+[bus])
        r=c.simular(tiempo_final=1,paso_max=.037,adaptativo=0)
        den=np.maximum(r['y:bus'],1.8)
        error=max(np.max(abs(r[f'y:d{k}']-(.5+v/den))) for k,v in enumerate([.9,-.9,0]))
        assert error<1e-12
        e=bitacora(c,'bus_variable')
        e=e[(e['componente']=='d0')&(e['tipo']==1)]
        assert len(e)==1 and abs(e['t'][0]-.6)<1e-10
        medir('Modulador Vdc señal','error salida saturada',error,'<1e-12')
        d,limitado=modular_trifasico([3,-1,0],2,saturar=True)
        assert limitado and np.allclose(d,[1,0,.25],atol=1e-15)


def test_bus_descargado_neutro():
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        ref=c.agregar('constante','u',p=[1]);bus=c.agregar('constante','bus',p=[0])
        c.agregar('modulador_trifasico','d',p=[0],entradas=[ref,ref,ref,bus])
        r=c.simular(tiempo_final=0)
        assert r['y:d'][-1]==.5


def test_bus_negativo_rechazado():
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        ref=c.agregar('constante','u',p=[1]);bus=c.agregar('constante','bus',p=[-1])
        c.agregar('modulador_trifasico','d',p=[0],entradas=[ref,ref,ref,bus])
        with pytest.raises(RuntimeError,match='Newton|inconsistente'):
            c.simular(tiempo_final=0,adaptativo=0)
