"""A5 / §II.8: rectificador + inversor PWM, 18 ramas unilaterales."""
import math
import numpy as np
from kapsim import Circuito
from circuitos import semiconductor


def accionamiento():
    c=Circuito()
    for n in ['g','p','n']+[f'{b}{j}' for j in range(3) for b in ['ac','linea','u','rl']]:
        c.nodo(n,referencia=n=='g')
    # Impedancias físicas de red y resistencias de medida del bus declaradas.
    # El neutro accesible de la carga está unido al polo negativo del bus.
    c.agregar('C','bus',('p','n'),[.001,0])
    c.agregar('R','descarga',('p','n'),[200])
    c.agregar('R','medida_p',('p','g'),[1e5])
    c.agregar('R','medida_n',('n','g'),[1e5])
    uno=c.agregar('constante','uno',p=[1])
    for j in range(3):
        fase=-2*math.pi*j/3
        c.agregar('V',f'V{j}',(f'ac{j}','g'),[20,50,fase,0],onda='seno_pico')
        c.agregar('R',f'red{j}',(f'ac{j}',f'linea{j}'),[.5])
        c.agregar('diodo',f'Dp{j}',(f'linea{j}','p'),[.01,0,.7])
        c.agregar('diodo',f'Dn{j}',('n',f'linea{j}'),[.01,0,.7])
        d=c.agregar('constante',f'd{j}',p=[.3,25,fase,.5],onda='seno_pico')
        pwm=c.agregar('pwm',f'PWM{j}',entradas=[d],periodo=.0002)
        neg=c.agregar('ganancia',f'neg{j}',p=[-1],entradas=[pwm])
        comp=c.agregar('suma',f'comp{j}',entradas=[uno,neg])
        gp=c.agregar('tiempo_muerto',f'gp{j}',p=[2e-6],entradas=[pwm])
        gn=c.agregar('tiempo_muerto',f'gn{j}',p=[2e-6],entradas=[comp])
        semiconductor(c,f'Qp{j}','p',f'u{j}',gp,True)
        semiconductor(c,f'Qn{j}',f'u{j}','n',gn,True)
        c.agregar('L',f'L{j}',(f'u{j}',f'rl{j}'),[.001,0])
        c.agregar('R',f'carga{j}',(f'rl{j}','n'),[4])
    return c


def test_18_unilaterales_pwm(medir):
    with accionamiento() as c:
        r=c.simular(tiempo_final=.04,paso_max=5e-6,adaptativo=0)
        assert np.all(np.isfinite(r.datos))
        bus=r['v:p']-r['v:n']
        assert np.max(bus)>25
        assert all(np.max(abs(r[f'i:L{j}']))>1 for j in range(3))
        ramas=[f'D{p}{j}' for j in range(3) for p in ['p','n']]
        ramas += [f'Q{p}{j}.{b}' for j in range(3) for p in ['p','n'] for b in ['canal','diodo']]
        assert len(ramas)==18
        minima=min(np.min(r['i:'+n]) for n in ramas)
        assert minima>-1e-7
        medir('Accionamiento 18 unilaterales','corriente inversa mínima',minima,'>-1e-7 A')
        medir('Accionamiento 18 unilaterales','máximo bus DC',np.max(bus),'>25 V')
