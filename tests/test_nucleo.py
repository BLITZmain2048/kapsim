"""Casos analíticos, energía, control y diagnósticos (§II.8, §VI.6)."""
from pathlib import Path
import math
import numpy as np
import pytest
from kapsim import Circuito, transformar, inversa

TEMP = Path(__file__).resolve().parents[1] / '_temporales'
TEMP.mkdir(exist_ok=True)

def base(nombres=('a', 'b'), dominio='electrico'):
    c = Circuito()
    c.nodo('g', dominio, referencia=True)
    for n in nombres:
        c.nodo(n, dominio)
    return c

@pytest.mark.parametrize('tipo', ['C', 'L'])
def test_escalon_y_orden(tipo, medir):
    errores = []
    for h in [.02, .01, .005]:
        with base() as c:
            c.agregar('V', 'Vs', ('a', 'g'), [0, 3, 0], onda='escalon')
            c.agregar('R', 'R', ('a', 'b'), [2])
            c.agregar(tipo, tipo, ('b', 'g'), [.5 if tipo == 'C' else 2, 0])
            r = c.simular(tiempo_final=1, paso_max=h, adaptativo=0)
            exacta = (3 if tipo == 'C' else 1.5) * (1 - math.exp(-1))
            errores.append(abs(r['v:b' if tipo == 'C' else 'i:L'][-1] - exacta))
    orden = math.log2(errores[0] / errores[1])
    medir(tipo+' escalón', 'error h=.01', errores[1], '<5e-4 SI')
    medir(tipo+' escalón', 'orden observado', orden, '1.9 < p < 2.1')
    assert errores[1] < 5e-4
    orden2=math.log2(errores[1]/errores[2])
    medir(tipo+' escalón','orden h/2→h/4',orden2,'1.95 < p < 2.05')
    assert 1.95 < orden < 2.05
    assert 1.95 < orden2 < 2.05

def test_lc_energia_frecuencia(medir):
    with base(('a',)) as c:
        c.agregar('C', 'C', ('a', 'g'), [1, 1])
        c.agregar('L', 'L', ('a', 'g'), [1, 0])
        r = c.simular(tiempo_final=100*math.pi, paso_max=.01, adaptativo=0)
        t, v, i = r['t'], r['v:a'], r['i:L']
        energia = (v*v+i*i)/2
        cruces = np.flatnonzero((v[:-1] > 0) & (v[1:] <= 0))
        ceros = t[cruces] - v[cruces] * np.diff(t)[cruces] / np.diff(v)[cruces]
        omega = 2*math.pi/np.mean(np.diff(ceros))
        deriva = np.max(np.abs(energia - .5))/.5
        medir('LC 50 períodos', 'deriva relativa energía', deriva, '<1e-9')
        medir('LC 50 períodos', 'error relativo frecuencia', abs(omega-1), '<1e-5')
        assert deriva < 1e-9
        assert abs(omega-1) < 1e-5
        assert c.estadisticas['aciertos_cache'] > 100

@pytest.mark.parametrize('n', [2., -2.])
def test_transformador(n, medir):
    with base() as c:
        c.agregar('V','Vs',('a','g'),[10])
        c.agregar('transformador','T',('a','g','b','g'),[n])
        c.agregar('R','R',('b','g'),[5])
        r=c.simular(tiempo_final=.01,paso_max=.001,adaptativo=0)
        assert abs(r['v:b'][-1]-10/n)<1e-12
        # Los dos devanados tienen corrientes entrando por terminal punteado.
        p=r['v:a']*r['i:T']+r['v:b']*r['i2:T']
        medir('Transformador n='+str(n),'balance potencia',np.max(np.abs(p)),'<1e-10 W')
        assert np.max(np.abs(p))<1e-10

@pytest.mark.parametrize('k', [.7, -.7])
def test_inductores_acoplados(k, medir):
    with base() as c:
        c.agregar('V','V1',('a','g'),[1])
        c.agregar('V','V2',('b','g'),[0])
        l1=c.agregar('L','L1',('a','g'),[2])
        l2=c.agregar('L','L2',('b','g'),[8])
        c.acoplar(l1,l2,k)
        r=c.simular(tiempo_final=1,paso_max=.01,adaptativo=0)
        mut=k*4
        d1=8/(16-mut*mut)
        d2=-mut/(16-mut*mut)
        err=max(np.max(abs(r['i:L1']-d1*r['t'])),np.max(abs(r['i:L2']-d2*r['t'])))
        e=(2*r['i:L1']**2+2*mut*r['i:L1']*r['i:L2']+8*r['i:L2']**2)/2
        trabajo=np.trapezoid(r['i:L1'],r['t'])
        medir('Acoplamiento k='+str(k),'error corriente',err,'<1e-10 A')
        assert err<1e-10
        assert abs(e[-1]-trabajo)<1e-10

def test_shockley_newton(medir):
    with base() as c:
        c.agregar('V','V',('a','g'),[5])
        c.agregar('R','R',('a','b'),[100])
        c.agregar('shockley','D',('b','g'),[1e-12,1,.02585,2])
        r=c.simular(tiempo_final=.01,paso_max=.001,adaptativo=0)
        vj=.6
        for _ in range(100):
            vj=.02585*math.log1p((5-vj)/(102*1e-12))
        exacta=(5-vj)/102
        err=abs(r['i:D'][-1]-exacta)
        medir('Shockley Rs=2','error vs punto fijo',err,'<1e-10 A')
        assert err<1e-10
        assert c.estadisticas['iteraciones_newton']>0

def test_mecanica_libre(medir):
    with base(('a',),'rotacional') as c:
        c.agregar('inercia','J',('a','g'),[.2,17])
        r=c.simular(tiempo_final=10,paso_max=.01,adaptativo=0)
        err=np.max(abs(r['w:a']-17))
        medir('Inercia libre','error velocidad',err,'<1e-10 rad/s')
        assert err<1e-10

def test_mecanica_eje(medir):
    with base(dominio='rotacional') as c:
        c.agregar('inercia','J1',('a','g'),[1,1])
        c.agregar('inercia','J2',('b','g'),[2,0])
        c.agregar('eje','E',('a','b'),[3,.2,.3])
        r=c.simular(tiempo_final=10,paso_max=.002,adaptativo=0)
        w1,w2,x=r['w:a'],r['w:b'],r['x:E:0']
        energia=.5*w1*w1+w2*w2+1.5*x*x
        disipacion=.2*(w1-w2)**2
        error=abs(energia[-1]+np.trapezoid(disipacion,r['t'])-energia[0])
        medir('Dos inercias','error balance energía',error,'<1e-5 J')
        assert np.min(disipacion)>=0
        assert error<1e-5

def test_pi_recurrencia(medir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        ref=c.agregar('constante','r',p=[2])
        med=c.agregar('constante','m',p=[.3])
        ff=c.agregar('constante','ff',p=[.1])
        c.agregar('pi','PI',p=[.8,3,4,-1,1,.2],entradas=[ref,med,ff],periodo=.01)
        r=c.simular(tiempo_final=.2,paso_max=.003,adaptativo=0)
        I=.2;errores=[]
        for k in range(21):
            instante=k*.01
            filas=(r['t']==instante)&(r['lado']!=-1)
            assert np.count_nonzero(filas)==1
            raw=.8*1.7+I+.1
            salida=min(1,max(-1,raw))
            errores.append(abs(r['y:PI'][filas][0]-salida))
            I+=.01*(3*1.7+4*(salida-raw))
        medir('PI discreto','error muestra a muestra',max(errores),'<1e-12')
        assert max(errores)<1e-12

@pytest.mark.parametrize('metodo',[0,1,2])
def test_integrador_discreto(metodo):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        u=c.agregar('constante','u',p=[2])
        c.agregar('integrador_discreto','Id',p=[.4,metodo],entradas=[u],periodo=.1)
        r=c.simular(tiempo_final=1,paso_max=.03,adaptativo=0)
        assert abs(r['y:Id'][-1]-2.4)<1e-12

def test_bloques_continuos(medir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        u=c.agregar('constante','u',p=[1])
        c.agregar('integrador','Int',p=[.2],entradas=[u])
        c.agregar('transferencia','TF',entradas=[u],a=[1,1],b=[1])
        r=c.simular(tiempo_final=1,paso_max=.01,adaptativo=0)
        assert abs(r['y:Int'][-1]-1.2)<1e-11
        err=abs(r['y:TF'][-1]-(1-math.exp(-1)))
        medir('Transferencia 1/(s+1)','error salida',err,'<4e-6')
        assert err<4e-6

def test_transformaciones(medir):
    rng=np.random.default_rng(431)
    maxerr=0
    for _ in range(100):
        v,i=rng.normal(size=(2,3));theta=rng.uniform(-50,50)
        vd,idq=transformar(v,theta),transformar(i,theta)
        maxerr=max(maxerr,float(np.max(abs(inversa(vd,theta)-v))),abs(v@i-1.5*(vd[:2]@idq[:2])-3*vd[2]*idq[2]))
    medir('Clarke/Park','error potencia/inversa',maxerr,'<1e-12')
    assert maxerr<1e-12

def test_diagnosticos():
    with base() as c:
        c.agregar('V','Vs',('a','g'),[1]);c.agregar('C','C',('a','g'),[1])
        with pytest.raises(ValueError,match='Lazo.*C'):
            c.compilar()
    with base() as c:
        c.agregar('R','flotante',('a','b'),[1])
        with pytest.raises(ValueError,match='Isla.*a'):
            c.compilar()
    with base(('a',)) as c:
        c.agregar('L','L_abierto',('a','g'),[1,1])
        with pytest.raises(ValueError,match='Inductor abierto.*L_abierto'):
            c.compilar()

def test_dominios_y_acoplamiento_invalidos():
    with base() as c:
        c.nodo('w','rotacional')
        c.agregar('R','mezcla',('a','w'),[1])
        with pytest.raises(ValueError,match='dominios'):
            c.compilar()
    with base() as c:
        l1=c.agregar('L','L1',('a','g'),[1]);l2=c.agregar('L','L2',('b','g'),[1])
        with pytest.raises(ValueError,match='Acoplamiento'):
            c.acoplar(l1,l2,1)

def test_adaptativo_rechaza_y_restaura(medir):
    with base() as c:
        c.agregar('V','V',('a','g'),[1]);c.agregar('R','R',('a','b'),[1]);c.agregar('C','C',('b','g'),[1])
        c.iniciar(tiempo_final=1,paso_max=.3,rtol=1e-9,atol_potencial=1e-11)
        c.avanzar(.4)
        estado=c.guardar()
        r1=c.avanzar(1)
        c.restaurar(estado)
        r2=c.avanzar(1)
        assert np.array_equal(r1.datos,r2.datos)
        assert c.estadisticas['pasos_rechazados']>0
        err=abs(r2['v:b'][-1]-(1-math.exp(-1)))
        medir('Adaptativo','error RC',err,'<2e-6 V')
        assert err<2e-6
