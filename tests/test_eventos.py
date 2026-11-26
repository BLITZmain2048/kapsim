"""Eventos exactos, conducción unilateral y tercer modo DCM (§I.10)."""
import math
from pathlib import Path
import numpy as np
import pytest
from kapsim import Circuito
from circuitos import buck,boost,puente_h,rectificador,semiconductor
from test_nucleo import base,TEMP

def media(r,nombre,inicio,fin):
    t,y=r['t'],r[nombre]
    sel=(t>inicio)&(t<fin)
    return np.trapezoid(np.r_[np.interp(inicio,t,y),y[sel],np.interp(fin,t,y)],np.r_[inicio,t[sel],fin])/(fin-inicio)

def duracion(r, mascara, inicio=0., fin=None):
    """Tiempo de intervalos cuyo valor confirmado inicial satisface máscara.

    t-/t+ duplicados tienen Δt=0 y no sesgan el porcentaje.
    """
    t=r['t'];fin=t[-1] if fin is None else fin
    dt=np.maximum(0,np.minimum(t[1:],fin)-np.maximum(t[:-1],inicio))
    return float(np.sum(dt*(np.asarray(mascara[:-1])&np.asarray(mascara[1:]))))

def bitacora(c,nombre):
    ruta=TEMP/(nombre+'.eventos.csv')
    c.eventos(ruta)
    return np.genfromtxt(ruta,delimiter=',',names=True,dtype=None,encoding='utf-8',ndmin=1)

@pytest.mark.parametrize('centrado',[0,1])
def test_pwm_flancos(centrado,medir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        d=c.agregar('constante','d',p=[.23])
        c.agregar('pwm','PWM',p=[centrado],entradas=[d],periodo=.001)
        c.simular(tiempo_final=.01,paso_max=.00017,adaptativo=0)
        e=bitacora(c,'pwm'+str(centrado));e=e[(e['componente']=='PWM')&(e['tipo']==3)&(e['t']<.01)]
        on=e['t'][e['confirmado']==1];off=e['t'][e['confirmado']==0]
        assert len(on)==len(off)==10
        error=np.max(abs((off-on)-.00023))
        esperados=np.arange(10)*.001+(.000385 if centrado else 0)
        medir('PWM centrado='+str(centrado),'error ancho',error,'<1e-15 s; 20 flancos')
        assert np.max(abs(on-esperados))<1e-15
        assert error<1e-15

@pytest.mark.parametrize('duty',[0,1])
def test_pwm_extremos(duty):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1]);d=c.agregar('constante','d',p=[duty]);c.agregar('pwm','PWM',entradas=[d],periodo=.001)
        r=c.simular(tiempo_final=.01,paso_max=.00017,adaptativo=0)
        assert np.all(r['y:PWM'][r['lado']!=-1]==duty)

def test_tiempo_muerto_cancela():
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1]);d=c.agregar('constante','d',p=[.01]);p=c.agregar('pwm','PWM',entradas=[d],periodo=.001)
        c.agregar('tiempo_muerto','TD',p=[50e-6],entradas=[p])
        r=c.simular(tiempo_final=.003,paso_max=23e-6,adaptativo=0)
        assert np.max(abs(r['y:TD']))==0

def test_media_onda_conmutacion(medir):
    with rectificador() as c:
        r=c.simular(tiempo_final=.06,paso_max=5e-6,adaptativo=0)
        assert np.min(r['i:D'])> -1e-7
        e=bitacora(c,'media_onda');e=e[(e['componente']=='D')&(e['tipo']==1)&(e['confirmado']==0)]
        assert len(e)>=3
        # Solución analítica durante conducción de Rs-(R||C).
        w=2*math.pi*50;rs=.5;R=100;C=1e-4;tau=C/(1/rs+1/R)
        A=170/(1+rs/R)/math.sqrt(1+(w*tau)**2);phi=math.atan(w*tau)
        def g(t):
            vc=A*(math.sin(w*t-phi)+math.sin(phi)*math.exp(-t/tau))
            return 170*math.sin(w*t)-vc
        lo,hi=.005,.01
        for _ in range(60):
            mid=(lo+hi)/2
            if g(mid)>0:lo=mid
            else:hi=mid
        error=abs(e['t'][0]-(lo+hi)/2)
        medir('Media onda RC','error apagado inicial',error,'<2e-6 s')
        medir('Media onda RC','mínima corriente diodo',np.min(r['i:D']),'>-1e-7 A')
        assert error<2e-6

def test_puente_diodos(medir):
    with rectificador(True) as c:
        r=c.simular(tiempo_final=.04,paso_max=5e-6,adaptativo=0)
        minima=min(np.min(r['i:'+d]) for d in ['D1','D2','D3','D4'])
        medir('Puente RC','mínima corriente diodo',minima,'>-1e-7 A')
        assert minima> -1e-7
        assert np.max(r['v:out']-r['v:neg'])>160
        assert all(np.max(r['i:'+d])>1 for d in ['D1','D2','D3','D4'])

@pytest.mark.parametrize('resistencia',[10.,100.])
def test_buck_ccm_dcm(resistencia,medir):
    with buck(resistencia) as c:
        r=c.simular(tiempo_final=.12,paso_max=2.5e-6,adaptativo=0)
        promedio=media(r,'v:out',.11,.12)
        K=2*.001/(resistencia*1e-4)
        M=.4 if resistencia==10 else (-.4**2+math.sqrt(.4**4+4*K*.4**2))/(2*K)
        error=abs(promedio-24*M)/(24*M)
        medir('Buck R='+str(resistencia),'error tensión media',error,'<1%')
        assert np.min(r['i:L'])> -1e-7
        assert np.min(r['i:D'])> -1e-7
        assert error<.01
        sel=r['t']>.11
        if resistencia==100:
            fraccion=duracion(r,abs(r['i:L'])<1e-7,.11,.12)/.01
            medir('Buck DCM','fracción temporal a corriente cero',fraccion,'>0.1')
            assert fraccion>.1
        else:
            assert np.min(r['i:L'][sel])>.1

def test_buck_arranque_promedio_y_carga(medir):
    with buck(2.,carga_escalon=True) as c:
        r=c.simular(tiempo_final=.04,paso_max=2.5e-6,adaptativo=0)
        assert r['v:out'][0]==0
        assert abs(media(r,'v:out',.038,.04)-9.6)<.2
        assert media(r,'i:L',.038,.04)>9
        # Referencia independiente: ecuaciones promediadas §II.5.4 con RK4.
        h=1e-5;x=np.zeros(2);errores=[]
        def f(x):return np.array([(.4*24-x[1])/.001,(x[0]-x[1]/2)/.0001])
        for k in range(1000):
            a=f(x);b=f(x+h*a/2);d=f(x+h*b/2);e=f(x+h*d);x+=h*(a+2*b+2*d+e)/6
            t=(k+1)*h
            if k%10==9 and t>.002:
                errores.append(abs(media(r,'v:out',t-.00005,t+.00005)-x[1]))
        error=max(errores)
        medir('Buck arranque','diferencia modelo promedio',error,'<0.5 V (rizado y promedio)')
        assert error<.5

@pytest.mark.parametrize('resistencia',[20.,200.])
def test_boost_ccm_dcm(resistencia,medir):
    with boost(resistencia) as c:
        r=c.simular(tiempo_final=.4,paso_max=2.5e-6,adaptativo=0)
        K=2*.001/(resistencia*1e-4)
        M=1/(1-.4) if resistencia==20 else (1+math.sqrt(1+4*.4**2/K))/2
        prom=media(r,'v:out',.39,.4);error=abs(prom-12*M)/(12*M)
        medir('Boost R='+str(resistencia),'error tensión media',error,'<1%')
        assert error<.01
        assert np.min(r['i:L'])> -1e-7
        sel=r['t']>.39
        if resistencia==200:
            fraccion=duracion(r,abs(r['i:L'])<1e-7,.39,.4)/.01
            medir('Boost DCM','fracción temporal a corriente cero',fraccion,'>0.05')
            assert fraccion>.05
        else:assert np.min(r['i:L'][sel])>1

def test_scr_enclavamiento(medir):
    with base() as c:
        c.agregar('V','Vac',('a','g'),[10,50,0,0],onda='seno_pico')
        duty=c.agregar('constante','d',p=[.05]);gate=c.agregar('pwm','gate',entradas=[duty],periodo=.02)
        c.agregar('scr','SCR',('a','b'),[0,0,0],entradas=[gate]);c.agregar('R','R',('b','g'),[10])
        r=c.simular(tiempo_final=.015,paso_max=1e-5,adaptativo=0)
        assert np.interp(.005,r['t'],r['i:SCR'])>.99
        assert abs(np.interp(.012,r['t'],r['i:SCR']))<1e-9
        e=bitacora(c,'scr');off=e[(e['componente']=='SCR')&(e['confirmado']==0)]
        error=abs(off['t'][-1]-.01)
        medir('SCR','error extinción',error,'<2e-10 s')
        assert error<2e-10

def test_puente_h_tiempo_muerto(medir):
    with puente_h() as c:
        r=c.simular(tiempo_final=.009,paso_max=2e-6,adaptativo=0)
        i=r['i:L'];ambos=(r['y:G1']==0)&(r['y:G2']==0)
        pos=ambos&(i>1e-3);neg=ambos&(i< -1e-3)
        tp,tn=duracion(r,pos),duracion(r,neg)
        medir('Puente H','tiempo muerto con corriente positiva',tp,'30 µs ± 2 µs')
        medir('Puente H','tiempo muerto con corriente negativa',tn,'20 µs ± 2 µs')
        assert abs(tp-30e-6)<2e-6
        assert abs(tn-20e-6)<2e-6
        error=max(np.max(abs(r['i:Q2.diodo'][pos]-i[pos])),np.max(abs(r['i:Q3.diodo'][pos]-i[pos])),np.max(abs(r['i:Q1.diodo'][neg]+i[neg])),np.max(abs(r['i:Q4.diodo'][neg]+i[neg])))
        minima=min(np.min(r['i:Q'+str(j)+'.diodo']) for j in range(1,5))
        medir('Puente H','error asignación diodos',error,'<1e-6 A; ambos sentidos')
        assert error<1e-6
        assert minima> -1e-7

@pytest.mark.parametrize('igbt',[False,True])
@pytest.mark.parametrize('corriente',[0.,1.,-1.])
def test_canal_diodo_cero(igbt,corriente):
    with base(('a',)) as c:
        c.agregar('I','I',('g','a'),[corriente]);c.agregar('R','R',('a','g'),[1e6])
        gate=c.agregar('constante','gate',p=[1]);semiconductor(c,'Q','a','g',gate,igbt)
        r=c.simular(tiempo_final=.001,paso_max=1e-4,adaptativo=0)
        canal,diodo=r['i:Q.canal'][-1],r['i:Q.diodo'][-1]
        if corriente==0:assert abs(canal)+abs(diodo)<1e-12
        elif igbt and corriente<0:assert abs(canal)<1e-9 and diodo>.99
        else:assert abs(canal-corriente)<1e-6 and abs(diodo)<1e-9

def test_refinamiento_boost_dcm(medir):
    K=2*.001/(200*1e-4)
    referencia=12*(1+math.sqrt(1+4*.4**2/K))/2
    errores=[]
    for h in [2.5e-6,1.25e-6,6.25e-7]:
        with boost(200) as c:
            r=c.simular(tiempo_final=.4,paso_max=h,adaptativo=0)
            errores.append(abs(media(r,'v:out',.39,.4)-referencia)/referencia)
    medir('Boost DCM refinado','error relativo h/2',errores[1],'<0.75*error_h; umbral original 1%')
    for k,error in enumerate(errores):
        medir('Boost DCM refinado',f'error relativo nivel {k}',error,'<1%; referencia promediada A.1')
    assert errores[1]<.75*errores[0]
    assert errores[2]<.75*errores[1]
    assert max(errores)<.01
