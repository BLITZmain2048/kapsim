from .config import *
import copy,random,time,subprocess,io
from functools import partialmethod
import numpy as np
import pytest
from kapsim import abrir
from kapsim.modelo.documento import Documento
from kapsim.gui.ventana import Ventana
from kapsim.servicio import Gestor
from kapsim.servicio.api import crear_app
from fastapi.testclient import TestClient

def test_300_acciones(qtbot):
 w=Ventana(directorio=B/'gui_azar',recuperar=False);qtbot.addWidget(w);w._cerrar_sin_preguntar=True
 w.abrir_archivo(B/'kapsim/examples/buck.kapsim',confirmar=False)
 rng=random.Random(477);hist=[copy.deepcopy(w.sesion.doc.a_dict())];idx=0;actions=[]
 for i in range(300):
  op=rng.choice(['mover','rotar','espejar','undo','redo','guardar_abrir'])
  if op=='undo':
   w.sesion.pila.undo();idx=max(0,idx-1);assert w.sesion.doc.a_dict()==hist[idx]
  elif op=='redo':
   w.sesion.pila.redo();idx=min(len(hist)-1,idx+1);assert w.sesion.doc.a_dict()==hist[idx]
  elif op=='guardar_abrir':
   p=B/'azar.kapsim';assert w.guardar_en(p);assert Documento.cargar(p).a_dict()==hist[idx]
   other=Ventana(directorio=B/'gui_reabrir',recuperar=False);other._cerrar_sin_preguntar=True;assert other.abrir_archivo(p,confirmar=False);assert other.sesion.doc.a_dict()==hist[idx];other.close()
  else:
   c=rng.choice(w.sesion.doc.componentes);before=w.sesion.doc.a_dict()
   if op=='mover':w.sesion.mover({c.id:[rng.randrange(-100,100)*10,rng.randrange(-100,100)*10]})
   else:w.sesion.transformar([c.id],op)
   after=w.sesion.doc.a_dict()
   if after!=before:hist=hist[:idx+1]+[copy.deepcopy(after)];idx+=1
  actions.append(op)
 save('GUI_AZAR.json',{'acciones':actions,'comparaciones':300,'estado':'PASA'})
 w.close()

@pytest.mark.parametrize('path',sorted((B/'kapsim/examples').glob('*.kapsim')),ids=lambda p:p.stem)
def test_cuatro_vias(path,qtbot,monkeypatch):
 name=path.stem;folder=B/'equivalencia'/name;folder.mkdir(parents=True,exist_ok=True)
 # La equivalencia comprueba las matrices, y el banco de extremos comprueba los plazos.
 plazo=240 if name=='pmsm_foc' else 120
 py=abrir(path).simular(tiempo_limite=plazo);np.savez_compressed(folder/'python.npz',data=py.datos)
 subprocess.run([sys.executable,'-B','-m','kapsim.cli','run',str(path),'-o',str(folder/'cli.npz'),'--tiempo-limite',str(plazo)],check=True,timeout=plazo+60)
 cli=np.load(folder/'cli.npz',allow_pickle=False)['datos'];assert np.array_equal(py.datos,cli)
 app=crear_app(folder/'rest',token='revision-local-no-publicado',ejemplos=B/'kapsim/examples')
 with TestClient(app,base_url='http://127.0.0.1',headers={'Authorization':'Bearer revision-local-no-publicado'}) as client:
  r=client.post('/v1/simulaciones',json={'documento':json.loads(path.read_text('utf8')),'tiempo_limite':plazo});assert r.status_code==202,r.text;ident=r.json()['id']
  fin=time.monotonic()+plazo+30
  while time.monotonic()<fin:
   s=client.get('/v1/simulaciones/'+ident).json()
   if s['estado'] in ['completada','error','tiempo_agotado']:break
   time.sleep(.025)
  assert s['estado']=='completada',s
  r=client.get('/v1/simulaciones/'+ident+'/resultados?formato=npz&puntos=0');rest=np.load(io.BytesIO(r.content),allow_pickle=False)['datos'];assert np.array_equal(py.datos,rest)
 w=Ventana(directorio=folder/'gui',recuperar=False);qtbot.addWidget(w);w._cerrar_sin_preguntar=True;w.abrir_archivo(path,confirmar=False)
 with monkeypatch.context() as ajustes:
  ajustes.setattr(Gestor,'crear_lote',partialmethod(Gestor.crear_lote,tiempo_limite=plazo))
  w.simulacion.iniciar()
 espera=(plazo+60)*1000
 qtbot.waitUntil(lambda:bool(w.simulacion.resultados),timeout=espera)
 qtbot.waitUntil(lambda:not w.simulacion.timer.isActive(),timeout=espera)
 gui=w.simulacion.resultados[0][1].datos;assert np.array_equal(py.datos,gui)
 w.resize(1600,1000);w.show();qtbot.wait(100);w.grab().save(str(folder/'captura.png'));w.close()
 save(f'equivalencia/{name}/resultado.json',{'filas':len(py.datos),'columnas':py.datos.shape[1],'Python_CLI_REST_GUI':'identicos bit a bit'})
