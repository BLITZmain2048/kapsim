"""§III.13: referencias analíticas, energía y refinamiento EMT monolítico."""
import math
import numpy as np
import pytest
from kapsim import Circuito, transformar


def base_maquina():
    c=Circuito();c.nodo('g',referencia=True);c.nodo('ref','rotacional',True);c.nodo('w','rotacional')
    for n in ['a','b','c']:c.nodo(n)
    return c


def alimentacion(c,amplitud=40.,frecuencia=50.):
    for j,n in enumerate(['a','b','c']):
        c.agregar('V','V'+n,(n,'g'),[amplitud,frecuencia,-2*math.pi*j/3+math.pi/2,0],onda='seno_pico')


def energia_normalizada(r,M,J=0.,B=0.,campo=None,rotor=False):
    pin=sum(r['v:'+n]*M.leer(r,'i'+n) for n in ['a','b','c'])
    if campo is not None:pin=pin+campo
    w=M.leer(r,'velocidad');W=M.leer(r,'energia')+.5*J*w*w
    perdidas=M.leer(r,'perdidas')+B*w*w
    t=r['t'];dt=np.diff(t)
    trabajo=np.cumsum(.5*(pin[:-1]+pin[1:]-perdidas[:-1]-perdidas[1:])*dt)
    escala=max(float(np.sum(.5*(abs(pin[:-1])+abs(pin[1:]))*dt)),float(np.max(abs(W-W[0]))),1e-9)
    return float(np.max(abs(trabajo-(W[1:]-W[0])))/escala)


@pytest.mark.parametrize('campo',[False,True])
def test_dc_bloqueado_analitico(campo,medir):
    with base_maquina() as c:
        c.agregar('V','Va',('a','g'),[3]);c.agregar('R','Rb',('b','g'),[1]);c.agregar('R','Rc',('c','g'),[1])
        c.agregar('velocidad','bloqueo',('w','ref'),[0])
        nodos=['a','g']
        if campo:
            c.nodo('f');c.agregar('V','Vf',('f','g'),[4]);nodos+=['f','g']
        M=c.maquina('dc_campo' if campo else 'dc_fija','M',nodos+['w','ref'],R=2,La=.5,Rf=4,Lf=.4,Laf=.2,Ke=.2)
        r=c.simular(tiempo_final=1,paso_max=.001,adaptativo=0)
        ia=M.leer(r,'ia');exacta=1.5*(1-np.exp(-4*r['t']))
        error=np.max(abs(ia-exacta));assert error<1e-6
        medir('DC campo' if campo else 'DC fija','error RL bloqueado',error,'<1e-6 A')


def test_pmsm_vacio_fcem_y_posicion(medir):
    with base_maquina() as c:
        c.agregar('R','referencia_medida',('a','g'),[1e8])
        c.agregar('velocidad','accionamiento',('w','ref'),[100])
        M=c.maquina('pmsm','M',['a','b','c','w','ref'],pares_polos=3,Ld=.005,Lq=.009,psi_m=.07)
        periodo=2*math.pi/300
        r=c.simular(tiempo_final=2*math.pi/100,paso_max=periodo/1000,adaptativo=0)
        rms=math.sqrt(np.trapezoid((r['v:a']-r['v:b'])**2,r['t'])/r['t'][-1])
        esperada=math.sqrt(1.5)*3*100*.07
        error=abs(rms/esperada-1);assert error<2e-6
        assert abs(M.leer(r,'angulo_electrico')[-1]-6*math.pi)<1e-11
        assert max(np.max(abs(M.leer(r,'i'+n))) for n in 'abc')<1e-9
        medir('PMSM vacío','error E_LL,rms',error,'<2e-6 relativo')


@pytest.mark.parametrize('Lq',[.005,.008])
def test_pmsm_par_energia_refinamiento(Lq,medir):
    errores=[]
    for h in [4e-5,2e-5]:
        with base_maquina() as c:
            alimentacion(c,20,30);c.agregar('inercia','J',('w','ref'),[.02,0]);c.agregar('friccion','B',('w','ref'),[.001])
            M=c.maquina('pmsm','M',['a','b','c','w','ref'],R=.5,Ld=.005,Lq=Lq,psi_m=.1)
            r=c.simular(tiempo_final=.04,paso_max=h,adaptativo=0)
            id,iq=M.leer(r,'id'),M.leer(r,'iq')
            exacta=3*(.1*iq+(.005-Lq)*id*iq)
            assert np.max(abs(M.leer(r,'par')-exacta))<1e-10
            errores.append(energia_normalizada(r,M,J=.02,B=.001))
            medir('PMSM Lq='+str(Lq),f'error energía normalizado h={h}',errores[-1],'<1e-4 al refinar')
    medir('PMSM Lq='+str(Lq),'error energético normalizado h/2',errores[1],'<1e-4 y <0.35*error_h')
    assert errores[1]<1e-4 and errores[1]<.35*errores[0]


def induccion(marco='estacionario',bobinado=False):
    c=base_maquina();alimentacion(c,80,50)
    c.agregar('inercia','J',('w','ref'),[.02,0]);c.agregar('friccion','B',('w','ref'),[.01])
    ns=['a','b','c']
    if bobinado:
        for j in range(3):
            n=f'r{j}';c.nodo(n);c.agregar('V','corto'+n,(n,'g'),[0]);ns.append(n)
    M=c.maquina('induccion','M',ns+['w','ref'],R=1,Rr=.8,Ld=.105,Lr=.105,Lm=.1,pares_polos=2,marco=marco,omega_marco=2*math.pi*50,rotor_bobinado=int(bobinado))
    return c,M


def test_induccion_marcos_y_rotor_bobinado(medir):
    salidas=[]
    for marco,bobinado in [('estacionario',False),('sincrono',False),('rotor',False),('estacionario',True)]:
        c,M=induccion(marco,bobinado)
        with c:
            r=c.simular(tiempo_final=.04,paso_max=2e-5,adaptativo=0)
            salidas.append(np.column_stack([M.leer(r,n) for n in ['ia','ib','ic','par','velocidad']]))
    for a in salidas[1:3]:
        error=np.max(abs(a-salidas[0]),axis=0)/np.maximum(np.max(abs(salidas[0]),axis=0),1e-9)
        assert np.max(error)<3e-5
        medir('Inducción equivalencia de marcos','error máximo normalizado',np.max(error),'<3e-5')
    assert np.max(abs(salidas[3]-salidas[0]))<1e-9


@pytest.mark.parametrize('forma',['sinusoidal','trapezoidal'])
def test_bldc_reposo_par_finito_y_energia(forma,medir):
    with base_maquina() as c:
        for n,v in zip('abc',[-10,5,5]):c.agregar('V','V'+n,(n,'g'),[v])
        c.agregar('velocidad','bloqueo',('w','ref'),[0])
        M=c.maquina('bldc','M',['a','b','c','w','ref'],R=1,Ld=.01,Ke=.2,theta0=math.pi/4,forma=forma)
        r=c.simular(tiempo_final=.05,paso_max=1e-5,adaptativo=0)
        assert np.all(np.isfinite(r.datos)) and M.leer(r,'par')[-1]>2
        error=energia_normalizada(r,M);assert error<1e-6
        medir('BLDC '+forma,'error energético normalizado bloqueado',error,'<1e-6')
