"""A5: tamaños que superan cada cota histórica, sin cambiar el modelo físico."""
import math
import numpy as np
from kapsim import Circuito
from test_nucleo import base

def test_mas_de_192_nodos_y_768_incognitas():
    with Circuito() as c:
        c.nodo('g',referencia=True)
        for j in range(200):
            c.nodo(f'n{j}')
            c.agregar('R',f'R{j}',(f'n{j}','g'),[1])
        for j in range(800):c.agregar('constante',f'u{j}',p=[j/800])
        r=c.simular(tiempo_final=0,adaptativo=0)
        assert len(r.nombres)>1000
        assert abs(r['y:u799'][-1]-799/800)<1e-12

def test_pwl_larga_api_y_netlist(tmp_path):
    tiempos=np.linspace(0,1,513);valores=np.sin(tiempos)
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        c.agregar('constante','u',onda='pwl',a=tiempos,b=valores)
        r=c.simular(tiempo_final=1,paso_max=.01,adaptativo=0)
        assert np.max(abs(r['y:u']-np.interp(r['t'],tiempos,valores)))<1e-12
    p=tmp_path/'larga.ksim'
    p.write_text('ksim 1\nnodo g electrico referencia\nconstante u onda=pwl a='+','.join(map(str,tiempos))+' b='+','.join(map(str,valores))+'\nsolver final=1s paso_max=10ms adaptativo=0\n',encoding='utf-8')
    assert p.stat().st_size>4096
    with Circuito.leer(p) as c:
        r=c.simular()
        assert abs(r['y:u'][-1]-math.sin(1))<1e-12

def test_transferencia_orden_do_ce_y_fir_larga():
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1]);u=c.agregar('constante','u',p=[1])
        c.agregar('transferencia','F',entradas=[u],a=[1]+[0]*12,b=[1])
        c.agregar('transferencia_discreta','D',entradas=[u],a=[1],b=[1]+[0]*31+[.5],periodo=.01)
        r=c.simular(tiempo_final=1,paso_max=.002,adaptativo=0)
        assert abs(r['y:F'][-1]*math.factorial(12)-1)<1e-3
        assert r['y:D'][-1]==1.5

def test_retardo_64_muestras_y_snapshot():
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1]);u=c.agregar('constante','u',p=[2])
        c.agregar('retardo','D',p=[64,-.2],entradas=[u],periodo=.01)
        c.iniciar(tiempo_final=1,paso_max=.003,adaptativo=0);c.avanzar(.3);s=c.guardar()
        r=c.avanzar(1);c.restaurar(s);r2=c.avanzar(1)
        assert np.array_equal(r.datos,r2.datos)
        assert np.all(r['y:D'][r['t']<.64]==-.2)
        assert r['y:D'][-1]==2

def test_descriptor_10_puertos_40_estados():
    with Circuito() as c:
        c.nodo('g',referencia=True)
        e=np.zeros((50,50));k=e.copy();e[10:,10:]=np.eye(40);k[10:,10:]=np.eye(40)
        c.modelo('externo',['g']*10,['electrico']*10,e,k,np.zeros(50),diferenciales=[1]*40,ic=[1]*40)
        r=c.simular(tiempo_final=1,paso_max=.01,adaptativo=0)
        assert abs(r['x:externo:39'][-1]-math.exp(-1))<4e-6
