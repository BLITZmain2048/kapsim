"""A7 / §VI.6: referencias independientes y medidas ponderadas por tiempo."""
import ctypes as ct
import math
import numpy as np
import pytest
from kapsim import _lib, transformar, inversa
from test_nucleo import base


@pytest.mark.parametrize('metodo,esperada',[(0,.45),(1,.55),(2,.50)])
def test_integradores_con_rampa(metodo,esperada,medir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        u=c.agregar('constante','rampa',onda='pwl',a=[0,1],b=[0,1])
        c.agregar('integrador_discreto','Id',p=[0,metodo],entradas=[u],periodo=.1)
        r=c.simular(tiempo_final=1,paso_max=.037,adaptativo=0)
        # Sumatoria independiente de los rectángulos izquierdo/derecho/trapecios.
        for k in range(11):
            y=r['y:Id'][(r['t']==k*.1)&(r['lado']!=-1)]
            assert len(y)==1
            exacta=.01*k*(k+(-1 if metodo==0 else 1 if metodo==1 else 0))/2
            assert abs(y[0]-exacta)<2e-14
        medir(f'Integrador rampa método {metodo}','error final',abs(r['y:Id'][-1]-esperada),'<2e-14')


@pytest.mark.parametrize('abc,angulo,dq',[
    ([1,-.5,-.5],0,[1,0,0]),
    ([1,-.5,-.5],math.pi/2,[0,-1,0]),
    ([0,math.sqrt(3)/2,-math.sqrt(3)/2],0,[0,1,0]),
    ([2,2,2],.39,[0,0,2]),
    ([1,0,0],0,[2/3,0,1/3]),
])
def test_clarke_park_anclas(abc,angulo,dq):
    assert np.max(abs(transformar(abc,angulo)-dq))<1e-14
    assert np.max(abs(inversa(dq,angulo)-abc))<1e-14


@pytest.mark.parametrize('empalme',[-40.,40.])
def test_shockley_empalme_c1(empalme,medir):
    f=_lib.ks_exponencial_limitada
    f.argtypes=[ct.c_double,ct.POINTER(ct.c_double),ct.POINTER(ct.c_double)];f.restype=ct.c_int
    def evaluar(x):
        v,d=ct.c_double(),ct.c_double()
        assert f(x,ct.byref(v),ct.byref(d))==0
        return v.value,d.value
    paso=1e-5;v0,d0=evaluar(empalme);errores=[]
    assert abs(d0/math.exp(empalme)-1)<1e-14
    for signo in [-1,1]:
        v,d=evaluar(empalme+signo*paso)
        secante=(v-v0)/(signo*paso)
        errores.extend([abs(secante/d0-1),abs(d/d0-1)])
        # Diferencia centrada dentro de cada rama, sin cruzar el empalme.
        x=empalme+signo*paso;eps=paso/4
        fd=(evaluar(x+eps)[0]-evaluar(x-eps)[0])/(2*eps)
        assert abs(fd/d-1)<2e-8
    error=max(errores)
    medir(f'Shockley empalme {empalme}','error relativo derivadas laterales',error,'<2.1e-5 (Taylor, Δx=1e-5)')
    assert error<2.1e-5


def test_orden_trapezoidal_pwm_conectado_tramo_suave(medir):
    errores=[]
    for h in [.02,.01,.005]:
        with base(('a','s','b')) as c:
            c.agregar('V','V',('a','g'),[1])
            d=c.agregar('constante','d',p=[.8]);p=c.agregar('pwm','PWM',entradas=[d],periodo=1)
            c.agregar('interruptor','S',('a','s'),[0,0,0],entradas=[p])
            c.agregar('R','R',('s','b'),[1]);c.agregar('C','C',('b','g'),[1,0])
            r=c.simular(tiempo_final=.6,paso_max=h,adaptativo=0)
            errores.append(abs(r['v:b'][-1]-(1-math.exp(-.6))))
    for k in range(2):
        orden=math.log2(errores[k]/errores[k+1])
        medir('RC con PWM conectado',f'orden refinamiento {k}',orden,'1.95 < p < 2.05')
        assert 1.95<orden<2.05
