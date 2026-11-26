"""§III.13: integración máquina, convertidor y controles; tolerancias previas."""
from pathlib import Path
import math
import sys
import numpy as np
import pytest
from kapsim import Circuito, transformar
from test_maquinas import base_maquina,energia_normalizada
from test_eventos import bitacora

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples/maquinas'))
from accionamientos import arranque_induccion,pmsm_foc,bldc_hall,parametros_sincrona


@pytest.mark.parametrize('campo',[False,True])
def test_dc_acoplado_balance_y_refinamiento(campo,medir):
    errores=[]
    for h in [.0002,.0001]:
        with base_maquina() as c:
            c.agregar('V','Va',('a','g'),[5]);c.agregar('R','Rb',('b','g'),[1]);c.agregar('R','Rc',('c','g'),[1])
            c.agregar('inercia','J',('w','ref'),[.05,0]);c.agregar('friccion','B',('w','ref'),[.01])
            ns=['a','g']
            if campo:
                c.nodo('f');c.agregar('V','Vf',('f','g'),[4]);ns+=['f','g']
            M=c.maquina('dc_campo' if campo else 'dc_fija','M',ns+['w','ref'],R=2,La=.05,Ke=.2,Rf=4,Lf=.1,Laf=.2)
            r=c.simular(tiempo_final=.3,paso_max=h,adaptativo=0)
            potencia=-r['v:f']*r['i:Vf'] if campo else None
            errores.append(energia_normalizada(r,M,J=.05,B=.01,campo=potencia))
            medir('DC campo' if campo else 'DC fija',f'error energía normalizado h={h}',errores[-1],'<1e-5 al refinar')
            assert M.leer(r,'velocidad')[-1]>1
    medir('DC campo' if campo else 'DC fija','balance acoplado normalizado h/2',errores[1],'<1e-5 y <0.35*error_h')
    assert errores[1]<1e-5 and errores[1]<.35*errores[0]


def test_induccion_arranque_y_circuito_equivalente(medir):
    errores=[];pares=[]
    for h in [.00005,.000025]:
        c,M=arranque_induccion()
        with c:
            r=c.simular(tiempo_final=2.5,paso_max=h,adaptativo=0)
            sel=r['t']>2.4;t=r['t'][sel];omega=M.leer(r,'velocidad')[sel]
            w=float(np.trapezoid(omega,t)/(t[-1]-t[0]));par=float(np.trapezoid(M.leer(r,'par')[sel],t)/(t[-1]-t[0]))
            ws=2*math.pi*50;sincrona=ws/2;s=(ws-2*w)/ws
            # Thévenin independiente de la máquina EMT, rotor referido al estator.
            zm=1j*ws*.1;zs=.5+1j*ws*.01;zth=zs*zm/(zs+zm);vth=(80/math.sqrt(2))*zm/(zs+zm)
            exacto=3*abs(vth)**2*(.5/s)/(sincrona*abs(zth+.5/s+1j*ws*.01)**2)
            error=abs(par/exacto-1)
            assert 0<w<sincrona and w>140 and error<.002
            residuo_mecanico=abs(par-.01*w)
            aceleracion=abs((omega[-1]-omega[0])/(t[-1]-t[0]))
            # Cinco ciclos al final; cada RMS se pondera por tiempo, sin media
            # aritmética de la malla ni deslizamiento nominal (§IV.13).
            bordes=np.arange(2.4,2.500001,.02)
            rms=[]
            ia=M.leer(r,'ia')
            for a,b in zip(bordes[:-1],bordes[1:]):
                ts=np.r_[a,r['t'][(r['t']>a)&(r['t']<b)],b]
                isq=np.interp(ts,r['t'],ia)**2
                rms.append(math.sqrt(np.trapezoid(isq,ts)/(b-a)))
            deriva_rms=abs(rms[-1]/rms[0]-1)
            assert residuo_mecanico<1e-6 and aceleracion<1e-3 and deriva_rms<1e-4
            for etiqueta,valor,limite in [
                ('omega media',w,'<omega síncrona, rad/s'),('deslizamiento medido',s,'0<s<1'),
                ('par medio ponderado',par,'N m'),('par equivalente',exacto,'N m'),
                ('aceleración media final',aceleracion,'<1e-3 rad/s²'),
                ('deriva envolvente RMS cinco ciclos',deriva_rms,'<1e-4 relativo'),
                ('residuo Te-Bomega',residuo_mecanico,'<1e-6 N m')]:
                medir('Inducción arranque directo',f'{etiqueta} h={h}',valor,limite)
            errores.append(energia_normalizada(r,M,J=.005,B=.01));pares.append(par)
            medir('Inducción arranque directo',f'error energía normalizado h={h}',errores[-1],'<1e-4 al refinar')
            medir('Inducción arranque directo',f'error par vs equivalente h={h}',error,'<0.002 relativo')
    medir('Inducción arranque directo','error energía normalizado h/2',errores[1],'<1e-4 y <0.35*error_h')
    assert errores[1]<1e-4 and errores[1]<.35*errores[0]
    assert abs(pares[0]/pares[1]-1)<.002


def test_pmsm_inversor_foc(medir):
    c,M=pmsm_foc()
    with c:
        r=c.simular(tiempo_final=.2,paso_max=1e-5,adaptativo=0)
        sel=r['t']>.18;w=M.leer(r,'velocidad')
        error=np.max(abs(w[sel]-50));assert error<2
        id_rms=math.sqrt(np.trapezoid(M.leer(r,'id')[sel]**2,r['t'][sel])/(r['t'][sel][-1]-r['t'][sel][0]))
        assert id_rms<.2
        assert all(np.min(r['y:duty'+str(j)])>=-1e-10 and np.max(r['y:duty'+str(j)])<=1+1e-10 for j in range(3))
        assert np.all(np.isfinite(r.datos))
        medir('PMSM inversor PWM FOC','error velocidad tras establecimiento',error,'<2 rad/s')
        medir('PMSM inversor PWM FOC','RMS id',id_rms,'<0.2 A')


def test_bldc_hall_angulos_balance_refinamiento(medir):
    errores=[];velocidades=[]
    for h in [2e-5,1e-5]:
        c,M=bldc_hall()
        with c:
            r=c.simular(tiempo_final=.1,paso_max=h,adaptativo=0)
            e=bitacora(c,'hall_'+str(h));hall=e[(np.char.find(e['componente'].astype(str),'hall_')>=0)&(e['tipo']==1)]
            assert len(hall)>=6
            for evento in hall:
                j='abc'.index(evento['componente'][-1]);theta=np.interp(evento['t'],r['t'],M.leer(r,'angulo_electrico'))
                assert abs(math.sin(theta+(0 if j==0 else -2 if j==1 else 2)*math.pi/3))<1e-8
            errores.append(energia_normalizada(r,M,J=.002,B=.001))
            medir('BLDC Hall 180 grados',f'error energía normalizado h={h}',errores[-1],'<1e-3 al refinar')
            velocidades.append(M.leer(r,'velocidad')[-1])
            assert velocidades[-1]>50
    medir('BLDC Hall 180 grados','error energía normalizado h/2',errores[1],'<1e-3 y <0.7*error_h')
    assert errores[1]<1e-3 and errores[1]<.7*errores[0]
    assert abs(velocidades[0]/velocidades[1]-1)<.002


def test_ic_abc_y_secuencia_cero():
    with base_maquina() as c:
        for n in 'abc':c.agregar('V','V'+n,(n,'g'),[0])
        c.agregar('velocidad','bloqueo',('w','ref'),[0])
        M=c.maquina('pmsm','M',['a','b','c','w','ref'],theta0=.4,pares_polos=3,ic_abc=[1,-.5,-.5])
        r=c.simular(tiempo_final=0)
        dq=transformar([1,-.5,-.5],1.2)
        assert abs(M.leer(r,'id')[0]-dq[0])+abs(M.leer(r,'iq')[0]-dq[1])<1e-12
    with base_maquina() as c:
        for n in 'abc':c.agregar('V','V'+n,(n,'g'),[0])
        c.agregar('velocidad','bloqueo',('w','ref'),[0])
        M=c.maquina('pmsm','M',['a','b','c','g','w','ref'],neutro=1,cero=1,R=1,L0=.1,ic_abc=[1,1,1])
        r=c.simular(tiempo_final=.1,paso_max=.0001,adaptativo=0)
        for n in 'abc':assert np.max(abs(M.leer(r,'i'+n)-np.exp(-10*r['t'])))<4e-8


def test_tiempo_muerto_inicial_sin_reloj():
    with base_maquina() as c:
        for n in 'abc':c.agregar('R','R'+n,(n,'g'),[1])
        c.agregar('friccion','B',('w','ref'),[1])
        uno=c.agregar('constante','uno',p=[1]);c.agregar('tiempo_muerto','TD',p=[.0002],entradas=[uno])
        r=c.simular(tiempo_final=.001,paso_max=.000037,adaptativo=0)
        assert r['y:TD'][-1]==1
        assert np.all(r['y:TD'][r['t']<.0002]==0)
