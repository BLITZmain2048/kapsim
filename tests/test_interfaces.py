"""Integración API/netlist, bloques auxiliares y semántica híbrida."""
from pathlib import Path
import ctypes as ct
import math
import numpy as np
import pytest
import subprocess
import os
from kapsim import Circuito, _lib
from test_nucleo import base, TEMP

@pytest.mark.parametrize('onda,p,esperada',[
    ('dc',[2],lambda t:np.full_like(t,2)),
    ('seno_pico',[3,50,.2,1],lambda t:3*np.sin(2*np.pi*50*t+.2)+1),
    ('seno_rms',[3,50,.2,1],lambda t:3*np.sqrt(2)*np.sin(2*np.pi*50*t+.2)+1),
])
def test_fuentes(onda,p,esperada):
    with base(('a',)) as c:
        c.agregar('V','V',('a','g'),p,onda=onda)
        c.agregar('R','R',('a','g'),[2])
        r=c.simular(tiempo_final=.03,paso_max=1e-4,adaptativo=0)
        assert np.max(abs(r['v:a']-esperada(r['t'])))<1e-12

def test_pwl_y_sensores_controlados():
    with base() as c:
        fuente=c.agregar('constante','u',onda='pwl',a=[0,.01,.02,.03],b=[0,2,-1,1])
        c.agregar('V','V',('a','g'),entradas=[fuente])
        amp=c.agregar('amperimetro','Am',('a','b'))
        c.agregar('R','R',('b','g'),[2])
        c.agregar('voltimetro','Vm',('b','g'))
        r=c.simular(tiempo_final=.03,paso_max=.0007,adaptativo=0)
        assert np.max(abs(r['v:b']-np.interp(r['t'],[0,.01,.02,.03],[0,2,-1,1])))<1e-12
        assert np.max(abs(r['y:Am']-r['v:b']/2))<1e-12
        assert np.max(abs(r['y:Vm']-r['v:b']))<1e-12

def test_saturacion_comparador_producto(medir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1]);u=c.agregar('constante','u',p=[1])
        ramp=c.agregar('integrador','rampa',p=[-.5],entradas=[u])
        c.agregar('saturacion','sat',p=[-.2,.2],entradas=[ramp])
        c.agregar('comparador','cmp',entradas=[ramp])
        c.agregar('producto','prod',entradas=[ramp,ramp])
        r=c.simular(tiempo_final=1,paso_max=.073,adaptativo=0)
        assert np.max(abs(r['y:sat']-np.clip(r['y:rampa'],-.2,.2)))<2e-10
        assert np.max(abs(r['y:prod']-r['y:rampa']**2))<1e-10
        tiempos=r['t'][r['lado']==1]
        error=max(min(abs(tiempos-t)) for t in [.3,.5,.7])
        medir('Saturación/comparador','error instantes',error,'<2e-10 s')
        assert error<2e-10

def test_switch_control_continuo():
    with base() as c:
        c.agregar('V','V',('a','g'),[1]);c.agregar('R','R',('b','g'),[1])
        uno=c.agregar('constante','u',p=[1]);ramp=c.agregar('integrador','rampa',entradas=[uno])
        c.agregar('interruptor','S',('a','b'),[0,0,0],entradas=[ramp])
        r=c.simular(tiempo_final=1,paso_max=.07,adaptativo=0)
        assert np.min(abs(r['t'][r['lado']==1]-.5))<2e-10
        assert r['v:b'][-1]==1

def test_bloques_discretos_y_replay():
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1]);u=c.agregar('constante','u',p=[1])
        c.agregar('transferencia_discreta','F',entradas=[u],a=[1,-.5],b=[.5],periodo=.01)
        c.agregar('zoh','Z',entradas=[u],periodo=.01)
        c.agregar('retardo','D',p=[2,0],entradas=[u],periodo=.01)
        duty=c.agregar('constante','d',p=[.3]);pwm=c.agregar('pwm','PWM',entradas=[duty],periodo=.003)
        c.agregar('tiempo_muerto','td',p=[.0001],entradas=[pwm])
        c.agregar('pi','PI',p=[.1,1,2,0,1,0],entradas=[u],periodo=.002)
        c.iniciar(tiempo_final=.1,paso_max=.0007,adaptativo=0)
        c.avanzar(.021);estado=c.guardar();r1=c.avanzar(.1);c.restaurar(estado);r2=c.avanzar(.1)
        assert np.array_equal(r1.datos,r2.datos)
        for k in range(11):
            sel=(r2['t']==k*.01)&(r2['lado']==1)
            assert abs(r2['y:F'][sel][0]-(1-.5**(k+1)))<1e-12
            assert r2['y:D'][sel][0]==(0 if k<2 else 1)

def test_lazos_algebraicos():
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1]);a=c.agregar('ganancia','A',p=[1]);b=c.agregar('ganancia','B',p=[1],entradas=[a]);c.conectar(b,a)
        with pytest.raises(ValueError,match='Lazo algebraico'):
            c.compilar()

def test_euler_primer_orden(medir):
    errores=[]
    for h in [.02,.01]:
        with base() as c:
            c.agregar('V','V',('a','g'),[1]);c.agregar('R','R',('a','b'),[1]);c.agregar('C','C',('b','g'),[1])
            r=c.simular(tiempo_final=1,paso_max=h,metodo='euler',adaptativo=0)
            errores.append(abs(r['v:b'][-1]-(1-math.exp(-1))))
    p=math.log2(errores[0]/errores[1]);medir('Euler implícito','orden observado',p,'.95 < p < 1.05')
    assert .95<p<1.05

def test_netlist_parser(tmp_path):
    # El directorio temporal de pytest se fuerza al proyecto desde pytest.ini.
    ruta=tmp_path/'rc.ksim'
    ruta.write_text('''ksim 1
nodo g electrico referencia
nodo a electrico
nodo b electrico
V V a g valor=1V
R R a b valor=1kohm
C C b g valor=1uF
solver metodo=trapezoidal adaptativo=0 paso_max=10us final=1ms
salida v:b i:V
''',encoding='utf-8')
    with Circuito.leer(ruta) as c:
        r=c.simular()
        assert abs(r['v:b'][-1]-(1-math.exp(-1)))<4e-6
        csv=tmp_path/'r.csv';c.csv(csv)
        assert csv.read_text().splitlines()[0]=='t,lado,v:b,i:V'
    ruta.write_text(ruta.read_text().replace('1uF','1banana'),encoding='utf-8')
    with pytest.raises(ValueError,match='unidad'):
        Circuito.leer(ruta)

def test_modulacion_trifasica():
    v=(ct.c_double*3)(2,-1,-1);d=(ct.c_double*3)()
    assert _lib.ks_modular_trifasico(v,4,d)==0
    assert np.allclose(d,[.875,.125,.125],atol=1e-15)
    assert _lib.ks_modular_trifasico(v,2,d)==-1

def test_extension_descriptor():
    # La firma pública es apta para ctypes, sin compilar una extensión Python.
    class Modelo(ct.Structure):
        _fields_=[('tamano',ct.c_uint32),('puertos',ct.c_int),('internas',ct.c_int),('dominios',ct.c_int*8),('diferenciales',ct.c_int*32),('iniciales',ct.c_double*32),('E',ct.POINTER(ct.c_double)),('K',ct.POINTER(ct.c_double)),('b',ct.POINTER(ct.c_double)),('no_lineal',ct.c_void_p),('contexto',ct.c_void_p)]
    _lib.ks_agregar_modelo.argtypes=[ct.c_void_p,ct.c_char_p,ct.POINTER(ct.c_int),ct.POINTER(Modelo)]
    _lib.ks_agregar_modelo.restype=ct.c_int
    with base(('a',)) as c:
        c.agregar('V','V',('a','g'),[1])
        m=Modelo();m.tamano=ct.sizeof(m);m.puertos=2
        E=(ct.c_double*4)(0,0,0,0);K=(ct.c_double*4)(.5,-.5,-.5,.5);b=(ct.c_double*2)(0,0)
        m.E,m.K,m.b=E,K,b
        nodos=(ct.c_int*2)(c._nodo('a'),c._nodo('g'))
        c._comprobar(_lib.ks_agregar_modelo(c.ptr,b'Resistencia_externa',nodos,ct.byref(m)))
        r=c.simular(tiempo_final=.01,paso_max=.001,adaptativo=0)
        assert abs(r['i:V'][-1]+.5)<1e-12

def test_ciclo_de_modos_diagnosticado():
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        vm=c.agregar('voltimetro','Vm',('a','g'))
        umbral=c.agregar('constante','umbral',p=[.5])
        comp=c.agregar('comparador','Cmp',entradas=[vm,umbral])
        uno=c.agregar('constante','uno',p=[1])
        suma=c.agregar('suma','Orden',p=[1,-1],entradas=[uno,comp])
        c.agregar('V','V',('a','g'),entradas=[suma])
        with pytest.raises(RuntimeError,match='Ciclo de modos'):
            c.simular(tiempo_final=1)

def test_apertura_inductiva_diagnosticada():
    with base(('a','b','x')) as c:
        c.agregar('V','V',('a','g'),[1])
        gate=c.agregar('constante','orden',p=[1,0,.001],onda='escalon')
        c.agregar('interruptor','S',('a','b'),entradas=[gate])
        c.agregar('L','L_apertura',('b','x'),[.001])
        c.agregar('R','R',('x','g'),[1])
        with pytest.raises(RuntimeError,match='inconsistente.*L_apertura'):
            c.simular(tiempo_final=.002,paso_max=1e-5,adaptativo=0)

def test_snapshot_conserva_historial_tras_reiniciar():
    with base() as c:
        c.agregar('V','V',('a','g'),[1]);c.agregar('R','R',('a','b'),[1]);c.agregar('C','C',('b','g'),[1])
        c.iniciar(tiempo_final=1,paso_max=.01,adaptativo=0)
        c.avanzar(.4);estado=c.guardar();r1=c.avanzar(1)
        c.iniciar(tiempo_final=.2,paso_max=.02,adaptativo=0)
        c.restaurar(estado)
        r2=c.avanzar(1)
        assert np.array_equal(r1.datos,r2.datos)

def test_unidad_dimension_incorrecta(tmp_path):
    ruta=tmp_path/'unidad.ksim'
    ruta.write_text('ksim 1\nnodo g electrico referencia\nnodo a electrico\nR R a g valor=1V\n',encoding='utf-8')
    with pytest.raises(ValueError,match='unidad'):
        Circuito.leer(ruta)

def test_ejemplos_netlist():
    ejemplos=Path(__file__).resolve().parents[1]/'examples'
    for ruta in ejemplos.glob('*.ksim'):
        with Circuito.leer(ruta) as c:
            c.compilar()

def test_opciones_no_finitas():
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        with pytest.raises(RuntimeError,match='no finita|inválida'):
            c.simular(tiempo_final=.1,rtol=float('nan'))

def test_shockley_netlist_parametros(tmp_path):
    ruta=tmp_path/'shockley.ksim'
    ruta.write_text('''ksim 1
nodo g electrico referencia
nodo a electrico
nodo b electrico
V V a g valor=5V
R R a b valor=100ohm
shockley D b g is=1e-12A n=1 vt=0.02585V rs=2ohm
solver final=1ms paso_max=100us adaptativo=0
''',encoding='utf-8')
    with Circuito.leer(ruta) as c:
        r=c.simular()
        assert .04<r['i:D'][-1]<.05

def test_relojes_coinciden_con_escalon():
    with base(('a',)) as c:
        c.agregar('V','V',('a','g'),[0,1,.001],onda='escalon')
        c.agregar('R','R',('a','g'),[1]);vm=c.agregar('voltimetro','Vm',('a','g'))
        c.agregar('pi','PI',p=[1,0,0,-10,10,0],entradas=[None,vm],periodo=.001)
        r=c.simular(tiempo_final=.002,paso_max=.00013,adaptativo=0)
        paso=(r['t']==.001)&(r['lado']==1)
        assert r['v:a'][paso][0]==1
        assert r['y:PI'][paso][0]==0  # El controlador muestrea t-.
        assert r['y:PI'][-1]==-1

def test_continuacion_exponencial_shockley(medir):
    # Ensayo numérico de la continuación C1; no es una condición física de uso.
    with base() as c:
        c.agregar('V','V',('a','g'),[2]);c.agregar('R','R',('a','b'),[1e-6])
        c.agregar('shockley','D',('b','g'),[1e-12,1,.02585,0])
        r=c.simular(tiempo_final=.001,paso_max=1e-4,adaptativo=0)
        g=1e-12*math.exp(40)/.02585
        vj=(2+1e-6*(g*39*.02585+1e-12))/(1+1e-6*g)
        esperada=(2-vj)/1e-6
        error=abs(r['i:D'][-1]-esperada)/esperada
        medir('Shockley continuación C1','error relativo',error,'<1e-10')
        assert error<1e-10


def test_bloques_clarke_park_y_modulador(medir):
    with base(('a',)) as c:
        c.agregar('R','R',('a','g'),[1])
        abc=[c.agregar('constante',f'abc{j}',p=[v]) for j,v in enumerate([.7,-.3,.1])]
        uno=c.agregar('constante','uno',p=[1])
        theta=c.agregar('integrador','theta',p=[.3],entradas=[uno])
        ab0=[c.agregar('clarke',f'cl{j}',p=[j],entradas=abc) for j in range(3)]
        dq0=[c.agregar('park',f'dq{j}',p=[j],entradas=[*ab0,theta]) for j in range(3)]
        for j in range(3):c.agregar('inversa_park',f'abc_reconstruido{j}',p=[j],entradas=[*dq0,theta])
        refs=[c.agregar('constante',f'ref{j}',p=[v]) for j,v in enumerate([2,-1,-1])]
        for j in range(3):c.agregar('modulador_trifasico',f'd{j}',p=[j,4],entradas=refs)
        r=c.simular(tiempo_final=1,paso_max=.01,adaptativo=0)
        error=max(np.max(abs(r[f'y:abc_reconstruido{j}']-v)) for j,v in enumerate([.7,-.3,.1]))
        medir('Bloques Clarke/Park','error ida y vuelta',error,'<1e-10')
        assert error<1e-10
        for j,v in enumerate([.875,.125,.125]):assert np.max(abs(r[f'y:d{j}']-v))<1e-12

def test_cli_sin_curva_para_circuitos_invalidos(tmp_path):
    raiz=Path(__file__).resolve().parents[1]
    exe=Path(os.environ.get('KAPSIM_CLI',raiz/'build'/('kapsim.exe' if os.name=='nt' else 'kapsim')))
    for fixture in (raiz/'tests/fixtures').glob('*.ksim'):
        salida=tmp_path/(fixture.stem+'.csv')
        proceso=subprocess.run([str(exe),'run',str(fixture),'-o',str(salida)],capture_output=True,encoding='utf-8',errors='replace')
        assert proceso.returncode==1
        assert proceso.stderr
        assert not salida.exists()
    salida=tmp_path/'control.csv'
    proceso=subprocess.run([str(exe),'run',str(raiz/'examples/control_trifasico.ksim'),'-o',str(salida)],capture_output=True)
    assert proceso.returncode==0
    assert salida.is_file() and Path(str(salida)+'.eventos.csv').is_file()
