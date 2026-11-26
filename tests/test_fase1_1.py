"""Regresiones independientes de la auditoría: §§I.7–I.10 y IV.4."""
import ctypes as ct
import math
from pathlib import Path
import numpy as np
import pytest
from kapsim import Circuito, modular_trifasico
from test_nucleo import base

def valores_en(r, senal, t):
    filas=np.flatnonzero(np.abs(r['t']-t)<1e-13)
    assert len(filas)
    return r[senal][filas[-1]]

def test_lc_reloj_inerte_500_periodos(medir):
    with base(('a',)) as c:
        c.agregar('C','C',('a','g'),[1,1]);c.agregar('L','L',('a','g'),[1,0])
        d=c.agregar('constante','d',p=[0]);c.agregar('pwm','P',entradas=[d],periodo=.1)
        r=c.simular(tiempo_final=1000*math.pi,paso_max=.02,adaptativo=0)
        deriva=np.max(abs(r['v:a']**2+r['i:L']**2-1))
        medir('A1 LC reloj inerte','deriva energía relativa 500 períodos',deriva,'<1e-9')
        assert deriva<1e-9
        assert np.count_nonzero(r['lado'])==0

def test_rc_orden_tres_pasos_reloj_inerte(medir):
    errores=[]
    for h in [.02,.01,.005]:
        with base() as c:
            c.agregar('V','V',('a','g'),[1]);c.agregar('R','R',('a','b'),[1]);c.agregar('C','C',('b','g'),[1])
            d=c.agregar('constante','d',p=[0]);c.agregar('pwm','P',entradas=[d],periodo=1)
            r=c.simular(tiempo_final=1,paso_max=h,adaptativo=0)
            errores.append(abs(r['v:b'][-1]-(1-math.exp(-1))))
            assert np.count_nonzero(r['lado'])==0
    orden=np.log2(np.array(errores[:-1])/errores[1:])
    for i,p in enumerate(orden):medir('A1 RC reloj inerte',f'orden {i}',p,'1.95..2.05')
    assert np.all((orden>1.95)&(orden<2.05))

@pytest.mark.parametrize('h',[.037,.019,.023,.061])
@pytest.mark.parametrize('invertir',[False,True])
def test_evento_canonico_zoh(h,invertir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        u=c.agregar('constante','u',p=[0,1,.3],onda='escalon')
        for nombre,T in ([('Z1',.1),('Z2',.3)][::-1] if invertir else [('Z1',.1),('Z2',.3)]):
            c.agregar('zoh',nombre,entradas=[u],periodo=T)
        r=c.simular(tiempo_final=.31,paso_max=h,adaptativo=0)
        assert valores_en(r,'y:Z1',.3)==0
        assert valores_en(r,'y:Z2',.3)==0
        previa=(abs(r['t']-.3)<1e-13)&(r['lado']==-1)
        assert np.all(r['y:u'][previa]==0)

def test_raices_simultaneas_un_instante(tmp_path):
    with base(('a','b','x','y')) as c:
        for suf,a,b in [('', 'a','b'),('2','x','y')]:
            c.agregar('V','V'+suf,(a,'g'),[1,1,math.pi/2,0],onda='seno_pico')
            c.agregar('diodo','D'+suf,(a,b));c.agregar('R','R'+suf,(b,'g'),[1])
        d=c.agregar('constante','d',p=[.8]);c.agregar('pwm','PWM',entradas=[d],periodo=1)
        c.simular(tiempo_final=.6,paso_max=.07,adaptativo=0)
        p=tmp_path/'modos.csv';c.eventos(p)
        e=np.genfromtxt(p,delimiter=',',names=True,dtype=None,encoding='utf-8',ndmin=1)
        t=[e['t'][(e['componente']==n)&(e['tipo']==1)&(e['confirmado']==0)][0] for n in ['D','D2']]
        assert t[0]==t[1]

def test_wrapper_cerrado_controlado():
    c=Circuito();c.cerrar()
    with pytest.raises(RuntimeError,match='cerrado'):c.nodo('a')

@pytest.mark.parametrize('valor',[math.nan,math.inf,-math.inf])
def test_modulador_no_finitos(valor):
    for indice in range(3):
        v=[0.,0.,0.];v[indice]=valor
        with pytest.raises(ValueError):modular_trifasico(v,4)
