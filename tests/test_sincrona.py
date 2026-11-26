"""§III.8.1: parámetros fundamentales y reciprocidad ponderada."""
import math
import numpy as np
import pytest
from test_maquinas import base_maquina,energia_normalizada


def parametros(orden=5):
    L=np.diag([.02,.015,1.,.003,.003]+([.004] if orden==6 else []))
    for i,j,v in [(0,2,.05),(0,3,.004),(1,4,.002),(2,3,.01)]+([(1,5,.002),(4,5,.0004)] if orden==6 else []):
        L[i,j]=v;L[j,i]=v*(1.5 if i<2<=j else 1.)
    if orden==6:L[1,1]=L[0,0]  # Opción rotor liso con segundo amortiguador q.
    R=np.array([.5,.5,2.,2.,2.]+([.8] if orden==6 else []))
    return L,R


@pytest.mark.parametrize('orden',[5,6])
def test_reciprocidad_y_datos_invalidos(orden):
    L,R=parametros(orden);G=np.diag([1.5,1.5]+[1.]*(orden-2))
    assert np.max(abs(G@L-(G@L).T))<1e-14
    assert min(np.linalg.eigvalsh(G@L))>0
    for mutacion in ['asimetria','energia_negativa','no_finito']:
        Lm=L.copy()
        if mutacion=='asimetria':Lm[2,0]=Lm[0,2]
        elif mutacion=='energia_negativa':Lm[0,0]=-1
        else:Lm[0,0]=math.nan
        with base_maquina() as c:
            c.nodo('f')
            with pytest.raises(ValueError,match='simétrica definida positiva'):
                c.maquina('sincrona','M',['a','b','c','f','g','w','ref'],R=.5,inductancias=Lm,resistencias=R)


def cortocircuito(h=2e-5,orden=5):
    c=base_maquina();c.nodo('f')
    c.agregar('V','Vf',('f','g'),[4]);c.agregar('R','medida',('a','g'),[1e8])
    c.agregar('velocidad','accionamiento',('w','ref'),[50*math.pi])
    gate=c.agregar('constante','falla',p=[0,1,.02],onda='escalon')
    for n in 'abc':
        c.nodo('falla_'+n);c.agregar('R','corto_'+n,('falla_'+n,'g'),[.01])
        c.agregar('interruptor','S'+n,(n,'falla_'+n),entradas=[gate])
    L,R=parametros(orden)
    M=c.maquina('sincrona','M',['a','b','c','f','g','w','ref'],R=.5,inductancias=L,resistencias=R,ic_campo=2)
    return c,M


def test_corto_subtransitorio_y_balance(medir):
    errores=[];picos=[]
    for h in [4e-5,2e-5]:
        c,M=cortocircuito(h)
        with c:
            r=c.simular(tiempo_final=.3,paso_max=h,adaptativo=0)
            t=r['t'];corr=M.leer(r,'ia')
            pc=M.leer(r,'perdidas')
            assert np.min(pc)>-1e-10
            # Cinco flujos, cinco corrientes, theta; campo = tercera corriente.
            ifield=r['x:M:7'];ikd=r['x:M:8'];ikq=r['x:M:9']
            pdamper=2*(ikd*ikd+ikq*ikq)
            assert np.max(pdamper[t>.02])>1e-2
            # Se incluye potencia del accionamiento que impone velocidad.
            pin_e=sum(r['v:'+n]*M.leer(r,'i'+n) for n in 'abc')+r['v:f']*ifield
            pin_m=-M.leer(r,'par')*M.leer(r,'velocidad')
            neto=pin_e+pin_m-pc;W=M.leer(r,'energia');dt=np.diff(t)
            integral=np.cumsum(.5*(neto[:-1]+neto[1:])*dt)
            escala=max(np.trapezoid(abs(pin_e)+abs(pin_m),t),np.max(abs(W-W[0])),1e-9)
            errores.append(np.max(abs(integral-(W[1:]-W[0])))/escala)
            medir('Síncrona cortocircuito',f'error energía normalizado h={h}',errores[-1],'<1e-3 al refinar')
            ventanas=[(.02,.04),(.06,.08),(.28,.3)]
            rms=[math.sqrt(np.trapezoid(corr[(t>=a)&(t<=b)]**2,t[(t>=a)&(t<=b)])/(b-a)) for a,b in ventanas]
            assert rms[0]>rms[1]>rms[2]
            picos.append(np.max(abs(corr)))
            medir('Síncrona cortocircuito',f'RMS inicial h={h}',rms[0],'>RMS intermedia>RMS final')
    medir('Síncrona cortocircuito','error energía normalizado h/2',errores[1],'<1e-3 y <0.7*error_h')
    assert errores[1]<1e-3 and errores[1]<.7*errores[0]
    assert abs(picos[1]/picos[0]-1)<.002


def test_rotor_liso_segundo_q_dinamico(medir):
    # La opción de seis circuitos se ejecuta, además de validar su matriz.
    from pathlib import Path
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples/maquinas'))
    from accionamientos import generador_sincrono
    c,M=generador_sincrono(6)
    with c:
        r=c.simular(tiempo_final=.1,paso_max=2e-5,adaptativo=0)
        t=r['t'];w=M.leer(r,'velocidad');te=M.leer(r,'par')
        # nf=6: corrientes f,kd,kq,kq2 en índices internos 8,9,10,11.
        campo=r['v:f']*r['x:M:8']
        pin=sum(r['v:'+n]*M.leer(r,'i'+n) for n in 'abc')+campo-te*w
        neto=pin-M.leer(r,'perdidas');W=M.leer(r,'energia')
        integral=np.cumsum(.5*(neto[:-1]+neto[1:])*np.diff(t))
        escala=max(np.trapezoid(abs(pin)+M.leer(r,'perdidas'),t),1e-9)
        error=float(np.max(abs(integral-W[1:]+W[0]))/escala)
        assert error<1e-4 and np.max(abs(r['x:M:11']))>1e-5
        assert np.min(M.leer(r,'perdidas'))>=0
        medir('Síncrona rotor liso 6 circuitos','error energía normalizado',error,'<1e-4')
