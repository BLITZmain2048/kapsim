"""§III.4, §IV.11–12: signos pasivos, recurrencias y conversiones de placa."""
import math
import numpy as np
import pytest
from kapsim import Circuito
from kapsim.unidades import rpm_a_rad_s,rad_s_a_rpm,fase_pico,ke_desde_v_krpm,flujo_pmsm_desde_placa
from test_nucleo import base


@pytest.mark.parametrize('tipo',['ventilador','coulomb'])
@pytest.mark.parametrize('signo',[-1,1])
def test_cargas_pasivas(tipo,signo,medir):
    with base(('a',),'rotacional') as c:
        c.agregar('inercia','J',('a','g'),[.5,signo*10])
        c.carga_rotacional('carga','a','g',tipo,k=.02 if tipo=='ventilador' else .2,epsilon=.05)
        r=c.simular(tiempo_final=1,paso_max=.0005,adaptativo=0)
        w=r['w:a'];par=.02*w*abs(w) if tipo=='ventilador' else .2*np.tanh(w/.05)
        assert np.min(par*w)>=0 and abs(w[-1])<10
        if tipo=='ventilador':assert abs(w[-1]-signo*10/(1+.02*10/.5))<1e-7
        error=abs(np.trapezoid(par*w,r['t'])+.25*w[-1]**2-25)/25
        medir(f'Carga {tipo}, signo {signo}','error energía normalizado',error,'<1e-7')
        assert error<1e-7


def test_reductor_potencia_e_inercia_reflejada(medir):
    with base(('a','b'),'rotacional') as c:
        c.agregar('inercia','Jm',('a','g'),[1,0]);c.agregar('inercia','Jc',('b','g'),[4,0])
        c.agregar('par','T',('g','a'),[3]);c.reductor('G',['a','g','b','g'],2)
        r=c.simular(tiempo_final=1,paso_max=.01,adaptativo=0)
        assert np.max(abs(r['w:a']-1.5*r['t']))<1e-11
        assert np.max(abs(r['w:a']-2*r['w:b']))<1e-11
        # Corrientes locales del descriptor G: x:G:0,1 son pares entrantes.
        error=np.max(abs(r['w:a']*r['x:G:0']+r['w:b']*r['x:G:1']))
        medir('Reductor g=2','error potencia',error,'<1e-11 W')
        assert error<1e-11


def test_pll_recurrencia_y_limites(medir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        entradas=[c.agregar('constante',f'u{j}',p=[20,50,-2*math.pi*j/3+math.pi/2+.3,0],onda='seno_pico') for j in range(3)]
        Ts=.0001;nom=2*math.pi*50;kp=80;ki=1600
        c.pll('PLL',entradas,Ts,nom,kp,ki,1,nom-20,nom+20,theta0=.1)
        r=c.simular(tiempo_final=.05,paso_max=.000037,adaptativo=0)
        theta=.1;I=0;error=0
        for k in range(501):
            t=k*Ts;epsilon=math.sin(nom*t+.3-theta)
            raw=nom+kp*epsilon+I;omega=min(nom+20,max(nom-20,raw))
            sel=(r['t']==t)&(r['lado']!=-1)
            assert sum(sel)==1
            error=max(error,abs(r['y:PLL.angulo'][sel][0]-theta),abs(r['y:PLL.frecuencia'][sel][0]-omega))
            if omega==raw or omega==nom+20 and epsilon<0 or omega==nom-20 and epsilon>0:I+=Ts*ki*epsilon
            theta=(theta+Ts*omega)%(2*math.pi)
        medir('PLL SRF','error recurrencia muestra a muestra',error,'<1e-10')
        assert error<1e-10
        assert np.max(r['y:PLL.frecuencia'])<=nom+20+1e-10


def test_pr_respuesta_resonante(medir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1]);w=2*math.pi*50
        e=c.agregar('constante','e',p=[1,50,0,0],onda='seno_pico')
        c.pr('PR',e,kp=2,kr=3,omega0=w,ancho=20)
        r=c.simular(tiempo_final=.6,paso_max=1e-5,adaptativo=0)
        sel=r['t']>.5
        error=np.max(abs(r['y:PR'][sel]-5*np.sin(w*r['t'][sel])))
        medir('PR finito','error salida en resonancia tras establecimiento',error,'<0.002')
        assert error<.002


def test_conversiones_de_placa():
    assert abs(rpm_a_rad_s(60)-2*math.pi)<1e-14
    assert abs(rad_s_a_rpm(2*math.pi)-60)<1e-12
    assert abs(fase_pico(math.sqrt(3/2)*10,'linea','rms')-10)<1e-14
    assert abs(fase_pico(math.sqrt(3),'linea','pico','corriente','triangulo')-1)<1e-14
    ke=ke_desde_v_krpm(10,'fase','pico')
    assert abs(ke*rpm_a_rad_s(1000)-10)<1e-14
    psi=flujo_pmsm_desde_placa(10,2)
    assert abs(math.sqrt(1.5)*2*rpm_a_rad_s(1000)*psi-10)<1e-14
    with pytest.raises(ValueError):ke_desde_v_krpm(10,'linea','rms','trapezoidal')
    with pytest.raises(ValueError):rpm_a_rad_s(math.nan)
