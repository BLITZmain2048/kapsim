"""Contratos 4A: documentos, procesos, seguridad local y equivalencia del motor."""
from pathlib import Path
import json,os,sys,time,subprocess,copy,io
import numpy as np
import pytest
import kapsim as ks
from kapsim.modelo.documento import Documento,validar
from kapsim.modelo.expresiones import Expresiones
from kapsim.modelo.netlist import importar,exportar
from kapsim.catalogo import CATALOGO
from kapsim.servicio import Gestor,decimar

RAIZ=Path(__file__).resolve().parents[1]

def rc():
    m=ks.Modelo();m.variables['k']=2
    m.agregar('V','V',valor=1,pos=(0,0));m.agregar('R','R',R='100*k',pos=(160,0));m.agregar('C','C',C=1e-6,pos=(320,0));m.agregar('tierra','G',pos=(320,160))
    m.conectar('V.p','R.p').conectar('R.n','C.p').conectar('V.n','C.n').conectar('C.n','G.p')
    m.etiqueta('g','G.p',referencia=True).etiqueta('out','C.p')
    m.documento.solver.update(tiempo_final=.001,paso_max=1e-5,adaptativo=0)
    return m

def test_roundtrip_migracion(tmp_path):
    m=rc();m.documento.metadatos={'autor':'prueba'};m.documento.componentes[1].rotacion=90;m.documento.componentes[1].espejo=True
    p=tmp_path/'rc.kapsim';m.guardar(p);mm=ks.abrir(p)
    assert mm.documento.a_dict()==m.documento.a_dict()
    d=m.documento.a_dict();d['version']=0;d['elementos']=d.pop('componentes');d['conexiones']=d.pop('cables')
    assert Documento.desde_dict(d).a_dict()==m.documento.a_dict()
    d['version']=99
    with pytest.raises(ValueError,match='Versión'):Documento.desde_dict(d)

@pytest.mark.parametrize('expresion',["__import__('os')",'x.__class__','[1][0]','open(1)','2**1000','exp(10000)','nan'])
def test_expresiones_hostiles(expresion):
    with pytest.raises(ValueError):Expresiones({}).evaluar(expresion)

def test_expresiones_dependencias():
    e=Expresiones({'a':2,'b':'sqrt(a*8)','c':'cos(pi)+log(e)'})
    assert e.evaluar('b+sin(pi/2)')==5
    assert abs(e.variable('c'))<1e-15
    with pytest.raises(ValueError):Expresiones({'a':'b','b':'a'}).variable('a')

def test_errores_nombran_puertos():
    m=rc();m.agregar('inercia','J')
    with pytest.raises(ValueError,match='J.p'):m.validar()
    m.conectar('C.p','J.p').conectar('J.n','G.p')
    with pytest.raises(ValueError,match='J.n'):m.validar()
    m=ks.Modelo();m.agregar('ganancia','A');m.agregar('ganancia','B');m.conectar('A.y','B.u0').conectar('B.y','A.u0')
    with pytest.raises(ValueError,match='Lazo algebraico'):m.validar()

def test_catalogo_total_y_simbolos():
    from kapsim import TIPOS
    assert set(TIPOS)<=set(CATALOGO)
    assert {'dc_fija','dc_campo','pmsm','induccion','sincrona','bldc','pr','ventilador','coulomb','reductor'}<=set(CATALOGO)
    for d in CATALOGO.values():
        assert d.simbolo and callable(d.compilar)
        ps={p.nombre:p.defecto for p in d.parametros}
        for condicional in ('neutro','rotor_bobinado'):
            if condicional in ps:ps[condicional]=1
        puertos=d.puertos_activos(ps)
        assert len({q.posicion for q in puertos})==len(puertos),d.identificador
        assert all(q.dominio in ('electrico','rotacional','senal') and all(x%10==0 for x in q.posicion) for q in d.puertos)

@pytest.mark.parametrize('nombre',[p.stem for p in (RAIZ/'examples').glob('*.ksim')])
def test_equivalencia_convertidores(nombre,tmp_path):
    p=RAIZ/'examples'/(nombre+'.ksim');m=ks.abrir(p.with_suffix('.kapsim'))
    with ks.Circuito.leer(p) as viejo,m.compilar() as nuevo:
        # Horizonte original, misma malla y opciones, todas las columnas y caras.
        op=dict(m.documento.solver)
        a=viejo.simular(**op);b=nuevo.simular(**op)
        assert a.nombres==b.nombres
        np.testing.assert_array_equal(a.datos,b.datos)
    exportar(m,tmp_path/'salida.ksim')
    with ks.Circuito.leer(tmp_path/'salida.ksim') as c:
        b=c.simular(**op);np.testing.assert_array_equal(a.datos,b.datos)

@pytest.mark.parametrize('nombre',['arranque_induccion','pmsm_foc','bldc_hall','generador_sincrono'])
def test_equivalencia_maquinas(nombre):
    sys.path.insert(0,str(RAIZ/'examples/maquinas'));import accionamientos
    m=ks.abrir(RAIZ/'examples'/(nombre+'.kapsim'))
    with getattr(accionamientos,nombre)()[0] as original,m.compilar() as compilado:
        a=original.simular(**m.documento.solver);b=compilado.simular(**m.documento.solver)
        assert a.nombres==b.nombres
        np.testing.assert_array_equal(a.datos,b.datos)

def test_proceso_resultado_exportacion(tmp_path):
    m=rc()
    with Gestor(tmp_path) as g:
        id=g.crear(m.documento);r=g.esperar(id)
        assert g.estado(id)['progreso']==1
    assert abs(r['v:out'][-1]-(1-np.exp(-5)))<1e-4
    for sufijo in ('.npz','.csv','.NPZ'):r.exportar(tmp_path/('r'+sufijo))
    a=ks.Resultado.cargar(tmp_path/'r.npz');np.testing.assert_array_equal(a.datos,r.datos)
    np.testing.assert_array_equal(ks.Resultado.cargar(tmp_path/'r.NPZ').datos,r.datos)
    assert a.eventos==r.eventos and a.unidades==r.unidades
    with m.compilar() as c:np.testing.assert_array_equal(r.datos,c.simular(**m.documento.solver).datos)

def test_aislamiento_cancelacion_y_limites(tmp_path):
    with Gestor(tmp_path,simultaneas=1,max_cola=3,max_duracion=5) as g:
        id=g.crear(rc().documento,_fallo_prueba=True)
        with pytest.raises(RuntimeError,match='37'):g.esperar(id)
        m=rc();m.documento.solver.update(tiempo_final=100,paso_max=1e-7)
        id=g.crear(m.documento);time.sleep(.3);g.cancelar(id);assert g.estado(id)['estado']=='cancelada'
        assert not g.trabajos[id]['proceso'].is_alive()
        id=g.crear(m.documento,tiempo_limite=.1)
        with pytest.raises(RuntimeError,match='Tiempo límite'):g.esperar(id)
        with pytest.raises(ValueError,match='Duración'):g.crear(m.documento,6)
        id=g.crear(rc().documento);assert g.esperar(id).datos.shape[0]>2

def test_decimacion_picos_y_caras():
    t=np.arange(10000,dtype=float);y=np.zeros(10000);y[2345]=19;y[6789]=-7;t[5001]=t[5000]
    r=ks.Resultado(datos=np.c_[t,y],nombres=['t','y']);d=decimar(r,['y'],100)
    assert max(d['y'])==19 and min(d['y'])==-7 and sum(d.t==5000)==2

def test_barrido_alto_nivel():
    rs=ks.barrido(rc(),{'R.R':[100.,200.]},procesos=2)
    assert len(rs)==2 and rs[0]['v:out'][-1]>rs[1]['v:out'][-1]

def test_api_local_seguridad_y_websocket(tmp_path):
    from fastapi.testclient import TestClient
    from kapsim.servicio.api import crear_app
    app=crear_app(tmp_path,token='prueba',max_bytes=20000,max_duracion=10)
    with TestClient(app,base_url='http://127.0.0.1') as c:
        assert c.get('/v1/info').status_code==401
        assert c.get('/docs',headers={'Authorization':'Bearer malo'}).status_code==401
        c.headers['Authorization']='Bearer prueba'
        assert c.get('/v1/info').status_code==200
        assert c.get('/v1/info',headers={'Host':'evil.example'}).status_code==400
        assert c.get('/v1/info',headers={'Origin':'http://evil.example'}).status_code==403
        assert 'access-control-allow-origin' not in c.get('/v1/info').headers
        assert c.get('/docs').status_code==200 and c.get('/openapi.json').status_code==200
        assert len(c.get('/v1/catalogo').json())==len(CATALOGO)
        doc=rc().documento.a_dict()
        assert c.post('/v1/validar',json=doc).json()['valido']
        assert c.post('/v1/simulaciones',json={'archivo':'../modelo.kapsim'}).status_code==400
        assert c.post('/v1/simulaciones',json={'documento':doc,'tiempo_limite':11}).status_code==422
        assert c.post('/v1/validar',content=b'x'*20001).status_code==413
        id=c.post('/v1/simulaciones',json={'documento':doc,'tiempo_limite':10}).json()['id']
        with c.websocket_connect('/v1/simulaciones/'+id+'/ws',headers={'Authorization':'Bearer prueba','Host':'127.0.0.1'}) as ws:
            for _ in range(100):
                s=ws.receive_json()
                if s.get('estado') in ('completada','error'):break
            assert s['estado']=='completada'
        for formato in ('json','csv','npz'):
            r=c.get(f'/v1/simulaciones/{id}/resultados?formato={formato}&senales=v:out');assert r.status_code==200
        doc['solver'].update(tiempo_final=100,paso_max=1e-7)
        id=c.post('/v1/simulaciones',json={'documento':doc}).json()['id']
        assert c.post('/v1/simulaciones/'+id+'/cancelar').json()['estado']=='cancelada'

def test_importar_documentos_no_carga_dll():
    codigo="import kapsim; from kapsim import Modelo; from kapsim.servicio.api import crear_app; import sys; assert 'kapsim._motor' not in sys.modules"
    subprocess.run([sys.executable,'-B','-c',codigo],check=True)


def test_ejemplo_documentacion_ejecutable(tmp_path):
    texto=(RAIZ/'docs/API_PYTHON.md').read_text('utf-8')
    bloque=texto.split('```python',1)[1].split('```',1)[0]
    archivo=tmp_path/'ejemplo.py';archivo.write_text(bloque,'utf-8')
    subprocess.run([sys.executable,'-B',str(archivo)],cwd=tmp_path,check=True)
    assert ks.abrir(tmp_path/'rc.kapsim').variables['k']==2

def test_trabajador_foc_corto_bit_a_bit(tmp_path):
    m=ks.abrir(RAIZ/'examples/pmsm_foc.kapsim');m.documento.solver['tiempo_final']=.002
    with m.compilar() as c:a=c.simular(**m.documento.solver)
    with Gestor(tmp_path) as g:b=g.esperar(g.crear(m.documento))
    np.testing.assert_array_equal(a.datos,b.datos)

def test_limite_cola_y_enlaces_de_archivos(tmp_path):
    from fastapi.testclient import TestClient
    from kapsim.servicio.api import crear_app
    m=rc();m.documento.solver.update(tiempo_final=100,paso_max=1e-7)
    with Gestor(tmp_path/'trabajos',simultaneas=1,max_cola=1) as g:
        id=g.crear(m.documento)
        with pytest.raises(ValueError,match='pendientes'):g.crear(m.documento)
        g.cancelar(id)
    app=crear_app(tmp_path/'api',token='abc',simultaneas=1,max_cola=1)
    with TestClient(app,base_url='http://127.0.0.1',headers={'Authorization':'Bearer abc'}) as c:
        for ruta in ['C:/Windows/x.kapsim','../x.kapsim','sub/../../x.kapsim','x.txt']:
            assert c.post('/v1/simulaciones',json={'archivo':ruta}).status_code==400
        from starlette.websockets import WebSocketDisconnect
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect('/v1/simulaciones/inexistente/ws',headers={'Authorization':'Bearer mal','Host':'127.0.0.1'}):pass

def test_uniones_y_etiquetas():
    m=rc();u=m.union((80,160));m.conectar('V.n',u).conectar(u,'G.p');m.validar()
    m=ks.Modelo();m.agregar('constante','A');m.agregar('constante','B');m.conectar('A.y','B.y')
    with pytest.raises(ValueError,match='Varias salidas'):m.validar()

def test_catalogo_externo_y_maquina_campo():
    # Tres puertos externos prueban que la descripción no fija el tamaño de la ABI.
    m=ks.Modelo();m.agregar('externo','X',dominios=['electrico']*3,E=[[0]*3 for _ in range(3)],K=[[1,0,0],[0,1,0],[0,0,1]],b=[0,0,0])
    for j in range(3):m.etiqueta(['g','a','b'][j],'X.p'+str(j),referencia=j==0)
    with m.compilar() as c:assert c.simular(tiempo_final=.001,adaptativo=0).t[-1]==.001


def test_exportacion_extensiones_sin_maquinas(tmp_path):
    m=ks.Modelo();m.agregar('velocidad','W',valor=10);m.agregar('ventilador','F',k=.01);m.agregar('coulomb','B',k=.2);m.agregar('referencia_rotacional','G')
    for n in ('W','F','B'):
        m.etiqueta('eje',n+'.p','rotacional');m.etiqueta('ref',n+'.n','rotacional',True)
    m.etiqueta('ref','G.p','rotacional',True)
    exportar(m,tmp_path/'m.ksim')
    with m.compilar() as a,ks.Circuito.leer(tmp_path/'m.ksim') as b:
        np.testing.assert_array_equal(a.simular(tiempo_final=.01,adaptativo=0).datos,b.simular(tiempo_final=.01,adaptativo=0).datos)
    mm=importar(tmp_path/'m.ksim')
    with mm.compilar() as c:assert c.simular(tiempo_final=.01,adaptativo=0).t[-1]==.01
    x=ks.Modelo();x.agregar('externo','X',dominios=['electrico']*3,E=[[0]*3 for _ in range(3)],K=[[1,0,0],[0,1,0],[0,0,1]],b=[0,0,0])
    for j in range(3):x.etiqueta(['g','a','b'][j],'X.p'+str(j),referencia=j==0)
    exportar(x,tmp_path/'x.ksim');xx=importar(tmp_path/'x.ksim')
    with x.compilar() as a,xx.compilar() as b,ks.Circuito.leer(tmp_path/'x.ksim') as c:
        aa=a.simular(tiempo_final=.001,adaptativo=0).datos
        np.testing.assert_array_equal(aa,b.simular(tiempo_final=.001,adaptativo=0).datos)
        np.testing.assert_array_equal(aa,c.simular(tiempo_final=.001,adaptativo=0).datos)


def test_token_archivo_restringido(tmp_path):
    from kapsim.servicio.api import guardar_token
    token='token-local-de-prueba'
    archivo=guardar_token(tmp_path,token)
    assert json.loads(archivo.read_text('utf-8'))['token']==token
    if os.name=='nt':
        # No deben sobrevivir ACE explícitas de una sesión/archivo preexistente.
        subprocess.run(['icacls',str(archivo),'/grant','*S-1-1-0:(R)'],capture_output=True,check=True)
        guardar_token(tmp_path,token)
        entorno=os.environ.copy();entorno['KAPSIM_ACL_PRUEBA']=str(archivo)
        comando='(Get-Acl -LiteralPath $env:KAPSIM_ACL_PRUEBA).Access | ForEach-Object { $_.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value }'
        sids=subprocess.check_output(['powershell','-NoProfile','-NonInteractive','-Command',comando],env=entorno,text=True).strip().splitlines()
        assert len(set(sids))==1 and sids[0].startswith('S-1-')

    if os.name=='nt':
        salida=subprocess.check_output(['icacls',str(archivo)],text=True)
        assert '(I)' not in salida
    else:assert archivo.stat().st_mode & 0o077==0

def test_api_barridos_y_ejemplos(tmp_path):
    from fastapi.testclient import TestClient
    from kapsim.servicio.api import crear_app
    app=crear_app(tmp_path,token='abc',ejemplos=RAIZ/'examples')
    with TestClient(app,base_url='http://127.0.0.1',headers={'Authorization':'Bearer abc'}) as c:
        ejemplos=c.get('/v1/ejemplos').json();assert len(ejemplos)==10
        assert c.get('/v1/ejemplos/pmsm_foc').json()['version']==2
        r=c.post('/v1/barridos',json={'documento':rc().documento.a_dict(),'barrido':{'R.R':[100,200]}})
        assert r.status_code==202 and len(r.json()['ids'])==2
        for id in r.json()['ids']:app.state.gestor.esperar(id)
        a,b=[app.state.gestor.resultado(id) for id in r.json()['ids']]
        assert a['v:out'][-1]>b['v:out'][-1]


def test_unidades_importador_y_lazo_transferencia(tmp_path):
    archivo=tmp_path/'mal.ksim';archivo.write_text('ksim 1\nnodo g electrico referencia\nnodo a electrico\nR R a g valor=2A\n','utf-8')
    with pytest.raises(ValueError,match='Unidad incompatible'):importar(archivo)
    m=ks.Modelo();m.agregar('transferencia','T',a=[1,1],b=[1,2]);m.conectar('T.y','T.u0')
    with pytest.raises(ValueError,match='Lazo algebraico'):m.validar()

def test_barrido_atomico_y_limite_previo(tmp_path):
    with Gestor(tmp_path,max_cola=1) as g:
        with pytest.raises(ValueError,match='espacios'):g.crear_lote([rc().documento,rc().documento])
        assert not g.trabajos
    with pytest.raises(ValueError,match='64'):ks.barrido(rc(),{'R.R':range(1000000)})


def test_diagnostico_trabajador_y_dialogos_desactivados(tmp_path):
    programa="""import sys,faulthandler,ctypes
from kapsim.servicio import _preparar_diagnostico
f=_preparar_diagnostico(sys.argv[1]);assert faulthandler.is_enabled()
if sys.platform=='win32':
 ctypes.windll.kernel32.GetErrorMode.restype=ctypes.c_uint
 assert ctypes.windll.kernel32.GetErrorMode() & 0x8003 == 0x8003
faulthandler.disable();f.close()
"""
    subprocess.run([sys.executable,'-B','-c',programa,str(tmp_path)],check=True)
    assert (tmp_path/'fallo_nativo.log').exists()


def test_cierre_trabajador_no_publica_exito_antes_de_liberar(tmp_path):
    programa="""from pathlib import Path
import sys,numpy as np
from kapsim.modelo import Modelo
from kapsim.resultado import Resultado
from kapsim.servicio import _trabajador
class Cola:
 def __init__(self):self.m=[]
 def put(self,m,**kw):self.m.append(m)
class Cancelar:
 def is_set(self):return False
class Motor:
 def __enter__(self):return self
 def __exit__(self,*a):raise RuntimeError('Fallo simulado durante el cierre')
 def observar_progreso(self,*a,**kw):pass
 def simular(self,**kw):return Resultado(datos=np.array([[0.,0.],[.001,0.]]),nombres=['t','lado'])
 def eventos(self,ruta):Path(ruta).write_text('t,componente,tipo,anterior,confirmado,paso,error\\n')
 @property
 def estadisticas(self):return {}
Modelo.compilar=lambda self:Motor()
q=Cola();_trabajador(Modelo().documento.a_dict(),sys.argv[1],q,Cancelar())
assert q.m[-1]['tipo']=='error' and not any(m['tipo']=='fin' for m in q.m)
assert 'cierre' in q.m[-1]['error']
"""
    p=subprocess.run([sys.executable,'-B','-c',programa,str(tmp_path)],capture_output=True,text=True)
    assert p.returncode==0,(p.returncode,p.stdout,p.stderr)
