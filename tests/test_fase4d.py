"""Contratos jerárquicos de fase 4D, equivalencia y edición transaccional."""
from pathlib import Path
import copy,json,uuid
import numpy as np,pytest
from kapsim import abrir,Modelo
from kapsim.modelo.documento import Documento,Componente,Cable,Etiqueta,validar
from kapsim.modelo.jerarquia import agrupar,aplanar,desagrupar
from kapsim.gui.documento import Sesion

R=Path(__file__).resolve().parents[1]

def test_migracion_v1_y_ambito():
 d=Documento.desde_dict({'formato':'kapsim','version':1,'etiquetas':[]});assert d.version==2
 with pytest.raises(ValueError,match='Versión'):Documento.desde_dict({'formato':'kapsim','version':99})
 assert Documento.desde_dict(d.a_dict()).a_dict()==d.a_dict()

def test_agrupar_buck_bit_a_bit_y_desagrupar():
 m=abrir(R/'examples/buck.kapsim');original=copy.deepcopy(m.documento)
 with m.compilar() as c:a=c.simular(**m.documento.solver)
 id=agrupar(m.documento,[c.id for c in m.documento.componentes if c.nombre in ('R','C')],'Carga')
 validar(m.documento)
 with m.compilar() as c:b=c.simular(**m.documento.solver)
 assert a.nombres==b.nombres;np.testing.assert_array_equal(a.datos,b.datos)
 desagrupar(m.documento,id)
 with m.compilar() as c:b=c.simular(**m.documento.solver)
 np.testing.assert_array_equal(a.datos,b.datos)

def test_navegacion_edicion_undo_raiz(qtbot,tmp_path):
 from kapsim.gui.ventana import Ventana
 w=Ventana(directorio=tmp_path,recuperar=False);qtbot.addWidget(w,before_close_func=lambda x:setattr(x,'_cerrar_sin_preguntar',True));w.show()
 s=w.sesion;s.establecer(abrir(R/'examples/buck.kapsim').documento);antes=s.raiz.a_dict();id=s.agrupar([c.id for c in s.doc.componentes if c.nombre in ('R','C')],'Carga')
 w.entrar_subsistema(id);assert s.ruta==[id];r=next(c for c in s.doc.componentes if c.nombre=='R');s.propiedad(r.id,'R',30);assert next(c for c in s.doc.componentes if c.id==r.id).parametros['R']==30
 s.pila.undo();w.volver_nivel(0);s.pila.undo();assert s.raiz.a_dict()==antes
 s.pila.redo();w.entrar_subsistema(id);assert len(s.doc.componentes)>=2
 assert w.guardar_en(tmp_path/'jerarquia.kapsim');dd=Documento.cargar(tmp_path/'jerarquia.kapsim');assert dd.a_dict()==s.raiz.a_dict()
 w._cerrar_sin_preguntar=True;w.close()

def etiquetas_modelo():
 m=Modelo();m.agregar('R','Carga');m.agregar('tierra','GND');m.agregar('V','VDC',valor=1);m.conectar('Carga.p','VDC.p').conectar('Carga.n','VDC.n').conectar('Carga.n','GND.p');m.agregar('constante','K',valor=3);m.agregar('goto','G',etiqueta='ref');m.agregar('from','F',etiqueta='ref');m.agregar('ganancia','A',K=2)
 m.conectar('K.y','G.u0').conectar('F.y','A.u0');m.documento.solver.update(tiempo_final=.001,paso_max=.001,adaptativo=0);return m

def test_goto_from_sin_estados_y_diagnostico():
 m=etiquetas_modelo();p=aplanar(m.documento);assert [c.nombre for c in p.componentes]==['Carga','GND','VDC','K','A'];validar(m.documento)
 with m.compilar() as c:r=c.simular(**m.documento.solver)
 np.testing.assert_array_equal(r['y:A'],np.full(len(r.t),6))
 next(c for c in m.documento.componentes if c.nombre=='F').parametros['etiqueta']='ausente'
 with pytest.raises(ValueError,match='From sin Goto'):validar(m.documento)

def test_goto_local_aislado_global_conecta():
 m=etiquetas_modelo();id=agrupar(m.documento,[c.id for c in m.documento.componentes if c.nombre in ('F','A')],'Control')
 with pytest.raises(ValueError,match='From sin Goto'):validar(m.documento)
 for c in m.documento.componentes:
  if c.tipo=='goto':c.parametros['alcance']='global'
 sub=next(c for c in m.documento.componentes if c.id==id);d=Documento.desde_dict(sub.contenido)
 next(c for c in d.componentes if c.tipo=='from').parametros['alcance']='global';sub.contenido=d.a_dict();validar(m.documento)

def test_mascara_segura():
 m=etiquetas_modelo();id=agrupar(m.documento,[c.id for c in m.documento.componentes],'Control');c=m.documento.componentes[0];c.parametros['mascara']={'k':4};d=Documento.desde_dict(c.contenido);next(c for c in d.componentes if c.tipo=='ganancia').parametros['K']='k';c.contenido=d.a_dict()
 with m.compilar() as c:r=c.simular(**m.documento.solver)
 assert r['y:A'][-1]==12
 m.documento.componentes[0].parametros['mascara']={'k':"__import__('os')"}
 with pytest.raises(ValueError):m.compilar()

def test_desagrupar_un_nivel_equivalencia():
 from kapsim.modelo.jerarquia import agrupar,desagrupar
 m=abrir(R/'examples/buck.kapsim');d=m.documento
 with m.compilar() as c:a=c.simular(**d.solver)
 id=agrupar(d,[c.id for c in d.componentes if c.nombre in ('R','C')],'Carga');desagrupar(d,id)
 with m.compilar() as c:b=c.simular(**d.solver)
 assert a.nombres==b.nombres;np.testing.assert_array_equal(a.datos,b.datos)

def test_migracion_version_y_ambitos():
 from kapsim.modelo.documento import Etiqueta
 from kapsim.modelo.jerarquia import agrupar,aplanar
 d=abrir(R/'examples/buck.kapsim').documento;dato=d.a_dict();dato['version']=1;assert Documento.desde_dict(dato).version==2
 id=agrupar(d,[c.id for c in d.componentes if c.nombre in ('R','C')],'Carga')
 sub=next(c for c in d.componentes if c.id==id);contenido=Documento.desde_dict(sub.contenido);r=next(c for c in contenido.componentes if c.nombre=='R');contenido.etiquetas.append(Etiqueta('privada',{'componente':r.id,'puerto':'p'},alcance='local'));sub.contenido=contenido.a_dict()
 f=aplanar(d);assert any(l.nombre=='Carga.privada' for l in f.etiquetas)

def test_goto_sin_origen_y_doble_origen():
 m=etiquetas_modelo();m.documento.cables=[w for w in m.documento.cables if w.hasta.get('componente')!=next(c.id for c in m.documento.componentes if c.tipo=='goto')]
 with pytest.raises(ValueError,match='Goto sin origen'):validar(m.documento)
 m=etiquetas_modelo();m.agregar('goto','Otro',etiqueta='ref');m.conectar('K.y','Otro.u0')
 with pytest.raises(ValueError,match='Goto duplicado'):validar(m.documento)


def test_60_ventanas_temas_y_destruccion(qapp,tmp_path):
 from PySide6.QtCore import QCoreApplication,QEvent
 from kapsim.gui.ventana import Ventana
 import shiboken6
 from PySide6.QtWidgets import QWidget
 vivos=[]
 for j in range(60):
  w=Ventana(directorio=tmp_path/'perfil',recuperar=False);w._cerrar_sin_preguntar=True;w.show();w.tema(False);w.tema(True);qapp.processEvents();propios=[w,*w.findChildren(QWidget)];w.close();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete);qapp.processEvents()
  assert all(not shiboken6.isValid(x) for x in propios),j
  vivos.append(sum(shiboken6.isValid(x) for x in propios))
 assert vivos==[0]*60

def test_enteros_enormes_python_y_errores_contexto(tmp_path):
 for campo in ('parametro','solver','posicion'):
  d=abrir(R/'examples/buck.kapsim').documento
  if campo=='parametro':d.componentes[0].parametros['valor']=10**400
  elif campo=='solver':d.solver['paso_max']=10**400
  else:d.componentes[0].posicion=[10**400,0]
  with pytest.raises(ValueError,match='valor|solver.paso_max|posicion'):validar(d)
 raw=Documento().a_dict();raw['componentes']=[{'id':'x','tipo':{},'nombre':'X'}]
 with pytest.raises(ValueError,match=r'componentes\[0\].tipo'):Documento.desde_dict(raw)

def test_archivo_rest_sin_ruta_absoluta(tmp_path):
 from fastapi.testclient import TestClient
 from kapsim.servicio.api import crear_app
 app=crear_app(tmp_path,token='prueba')
 with TestClient(app,base_url='http://127.0.0.1',headers={'Authorization':'Bearer prueba'}) as c:
  for n in ['ausente.kapsim','CON.kapsim','NUL.kapsim']:
   r=c.post('/v1/simulaciones',json={'archivo':n});assert r.status_code in (400,422);assert str(tmp_path) not in r.text and 'Users' not in r.text
 assert (tmp_path/'errores_archivo.log').exists()


def test_presentacion_si_y_lectura_sin_mutar(qtbot,tmp_path):
 from kapsim.gui.unidades import ingenieria,leer_ingenieria
 from kapsim.gui.ventana import Ventana
 assert ingenieria(.001,'H')=='1 mH';assert ingenieria(.0001,'F')=='100 µF';assert ingenieria(0,'ohm',ideal=True)=='ideal'
 assert leer_ingenieria('1 mH','H')==.001;assert abs(leer_ingenieria('100 µF','F')-1e-4)<1e-18
 w=Ventana(directorio=tmp_path,recuperar=False);w._cerrar_sin_preguntar=True;w.sesion.establecer(abrir(R/'examples/buck.kapsim').documento);c=next(c for c in w.sesion.doc.componentes if c.tipo=='L');w.lienzo.seleccionar([c.id]);antes=w.sesion.doc.a_dict();campo=w.campos['L'];assert 'mH' in campo.text();campo.editingFinished.emit();assert w.sesion.doc.a_dict()==antes
 campo.setText('2 mH');campo.editingFinished.emit();assert next(x for x in w.sesion.doc.componentes if x.id==c.id).parametros['L']==.002;w.close()

def test_linea_continua_autoescala_visible_y_selector(qapp,qtbot):
 from kapsim.gui.osciloscopio import Osciloscopio,nombre_visible
 from kapsim.gui.seleccion_senales import SelectorSenales
 from kapsim.resultado import Resultado
 from PySide6.QtCore import Qt
 t=np.linspace(0,1,10001);y=np.where(t<.5,.6,.03);r=Resultado(datos=np.column_stack([t,y,t]),nombres=['t','y:M.par','y:M.velocidad'],unidades={'t':'s','y:M.par':'Nm','y:M.velocidad':'rad/s'});o=Osciloscopio(r,Documento(),[{'nombre':'Par','senales':['y:M.par']}]);o.show();qtbot.wait(50);o.plots[0].setXRange(.6,1,padding=0);qtbot.wait(100)
 curva=o.plots[0].listDataItems()[0];assert curva.opts['connect']=='all' and curva.curve.opts['segmentedLineMode']=='off';assert o.plots[0].viewRange()[1][1]<.1,o.plots[0].viewRange()
 assert o.trazas[0][0]=='Par M [N·m]';o.mover_cursor(0,.16);o.mover_cursor(1,.18);assert '20 ms' in o.lectura.text();assert ' s ' not in o.lectura.text()
 d=SelectorSenales(r,o.paneles);d.items['y:M.velocidad'].setCheckState(0,Qt.Checked);d.guardar_actual();assert 'y:M.velocidad' in d.paneles[0]['senales'];o.agregar_traza('y:M.velocidad');assert len(o.trazas)==2;d.close();o.close()

def test_streaming_original_completo_y_gui(qtbot,tmp_path):
 from kapsim.servicio import Gestor
 from kapsim.gui.ventana import Ventana
 m=abrir(R/'examples/buck.kapsim')
 with Gestor(tmp_path/'servicio') as g:
  id=g.crear(m.documento);completo=g.esperar(id);partes=[];cursor=0
  while True:
   r,n=g.parcial(id,cursor,max_filas=333)
   if r is None:break
   partes.append(r.datos);cursor=n
  np.testing.assert_array_equal(np.vstack(partes),completo.datos)
 w=Ventana(directorio=tmp_path/'gui',recuperar=False);w._cerrar_sin_preguntar=True;w.sesion.establecer(abrir(R/'examples/pmsm_foc.kapsim').documento);w.simulacion.iniciar()
 qtbot.waitUntil(lambda:w.simulacion.preview is not None,timeout=60000);assert not w.simulacion.resultados;assert 'parcial' in w.simulacion.preview_dock.windowTitle().lower();assert w.simulacion.preview.trazas
 w.simulacion.cancelar();qtbot.waitUntil(lambda:not w.simulacion.ids,timeout=10000);assert not w.simulacion.resultados;assert 'cancelada' in w.simulacion.preview_dock.windowTitle();w.close()

def test_mascara_contexto_y_copia_de_subsistema(qtbot,tmp_path):
 from kapsim.gui.ventana import Ventana
 m=abrir(R/'examples/buck.kapsim');id=m.agrupar(['R','C'],'Carga');sub=m.subsistema('Carga');sub.documento.variables['k']=2;c=next(x for x in sub.documento.componentes if x.nombre=='R');c.parametros['R']='10*k';next(x for x in m.documento.componentes if x.id==id).parametros['mascara']={'k':3}
 f=aplanar(m.documento);assert next(x for x in f.componentes if x.nombre=='R').parametros['R']==30
 m.parametro('Carga/R.R','20*k');assert next(x for x in aplanar(m.documento).componentes if x.nombre=='R').parametros['R']==60
 w=Ventana(directorio=tmp_path,recuperar=False);w._cerrar_sin_preguntar=True;w.sesion.establecer(m.documento);w.entrar_subsistema(id);assert w.sesion.contexto()['k']==3;assert not w.sesion.problemas();w.volver_nivel(0)
 nuevos=w.sesion.pegar(w.sesion.copiar([id]));assert len(nuevos)==1
 flat=aplanar(w.sesion.raiz);ids=[x.id for x in flat.componentes];assert len(ids)==len(set(ids));w.close()

def test_real_abi_extremo_y_cache_local(qtbot,tmp_path):
 import kapsim as ks
 with ks.Circuito() as c:
  with pytest.raises(ValueError,match='p\\[0\\]'):c.agregar('constante','K',p=[10**400])
 from kapsim._motor import opciones
 with pytest.raises(ValueError,match='solver.paso_max'):opciones(paso_max=10**400)
 from kapsim.gui.ventana import Ventana
 w=Ventana(directorio=tmp_path,recuperar=False);w._cerrar_sin_preguntar=True;id=w.sesion.insertar('R',(0,0));item=w.lienzo.escena.componentes[id];w.sesion.mover({id:[100,100]});assert w.lienzo.escena.componentes[id] is item;w.sesion.pila.undo();assert w.lienzo.escena.componentes[id] is item;w.close()

def test_mascara_herencia_gui_y_api(qapp):
 m=abrir(R/'examples/buck.kapsim');m.variables['factor']=3;id=m.agrupar(['R','C'],'Carga');c=next(c for c in m.documento.componentes if c.id==id);c.parametros['mascara']={'k':'2*factor'};h=m.subsistema('Carga');h.variables['k']=1;h.parametro('R.R','10*k');p=aplanar(m.documento);assert next(c for c in p.componentes if c.nombre=='R').parametros['R']==60
 s=Sesion();s.establecer(m.documento);s.navegar([id]);assert s.contexto()['k']==6;assert not s.problemas();r=next(c for c in s.doc.componentes if c.nombre=='R');s.propiedad(r.id,'R','20*k');assert next(c for c in aplanar(s.raiz).componentes if c.nombre=='R').parametros['R']==120
 m.parametro('Carga/R.R',40);assert next(c for c in aplanar(m.documento).componentes if c.nombre=='R').parametros['R']==40

def test_copiar_jerarquia_renueva_ids_y_ambito(qapp):
 m=etiquetas_modelo();ids=[c.id for c in m.documento.componentes if c.nombre in ('K','A','G','F')];id=agrupar(m.documento,ids,'Control');s=Sesion();s.establecer(m.documento);nuevos=s.pegar(s.copiar([id]));assert len(nuevos)==1
 p=aplanar(s.raiz);assert len({c.id for c in p.componentes})==len(p.componentes);validar(s.raiz)
 with Modelo(s.raiz).compilar() as c:r=c.simular(**m.documento.solver)
 assert np.all(r['y:Control.A']==6) and np.all(r['y:Control1.A']==6)

def test_vertices_segmentos_ortogonales_y_deshacer(qapp):
 from kapsim.gui.documento import mover_segmento,mover_vertice
 for fn,i in [(mover_segmento,0),(mover_segmento,1),(mover_vertice,1)]:
  ps=fn([[0,0],[100,0],[100,100]],i,[50,40]);assert ps[0]==[0,0] and ps[-1]==[100,100];assert all(a[0]==b[0] or a[1]==b[1] for a,b in zip(ps,ps[1:]))
 s=Sesion();s.establecer(abrir(R/'examples/buck.kapsim').documento);w=next(w for w in s.doc.cables if len(w.puntos)>2 and w.puntos[0]!=w.puntos[1] and w.puntos[1]!=w.puntos[2]);antes=s.raiz.a_dict();s.editar_cable(w.id,mover_segmento(w.puntos,0,[w.puntos[0][0]+20,w.puntos[0][1]+40]));despues=s.raiz.a_dict();assert antes!=despues;s.pila.undo();assert s.raiz.a_dict()==antes;s.pila.redo();assert s.raiz.a_dict()==despues
 with Modelo(Documento.desde_dict(antes)).compilar() as a,Modelo(s.raiz).compilar() as b:
  np.testing.assert_array_equal(a.simular(**s.raiz.solver).datos,b.simular(**s.raiz.solver).datos)

def test_arrastrar_segmento_en_lienzo(qtbot,tmp_path):
 from kapsim.gui.ventana import Ventana
 from PySide6.QtCore import QPointF,Qt
 w=Ventana(directorio=tmp_path,recuperar=False);w._cerrar_sin_preguntar=True;w.resize(1600,1000);w.show();w.abrir_archivo(R/'examples/buck.kapsim',confirmar=False);w.lienzo.ajustar();qtbot.wait(30)
 candidatos=[]
 for item in w.lienzo.escena.cables.values():
  for j in range(item.path().elementCount()-1):
   a,b=item.path().elementAt(j),item.path().elementAt(j+1);longitud=abs(a.x-b.x)+abs(a.y-b.y);p=QPointF((a.x+b.x)/2,(a.y+b.y)/2)
   if longitud>120 and w.lienzo.puerto_en(p) is None:candidatos.append((longitud,item,p,a.y==b.y))
 _,item,p,horizontal=max(candidatos,key=lambda x:x[0]);w.lienzo.seleccionar([item.id]);antes=w.sesion.raiz.a_dict();v=w.lienzo.viewport();qtbot.mousePress(v,Qt.LeftButton,pos=w.lienzo.mapFromScene(p));assert w.lienzo.edicion_cable
 q=p+QPointF(0,40) if horizontal else p+QPointF(40,0);qtbot.mouseMove(v,w.lienzo.mapFromScene(q));qtbot.mouseRelease(v,Qt.LeftButton,pos=w.lienzo.mapFromScene(q));assert w.sesion.raiz.a_dict()!=antes;w.sesion.pila.undo();assert w.sesion.raiz.a_dict()==antes;w.close()

def test_enteros_enormes_ctypes():
 from kapsim import Circuito
 from kapsim._motor import opciones
 with Circuito() as c:
  with pytest.raises(ValueError,match='p\\[0\\]'):c.agregar('constante','K',p=[10**400])
 with pytest.raises(ValueError,match='solver.paso_max'):opciones(paso_max=10**400)

def test_puerto_interno_actualiza_interfaz(qapp):
 s=Sesion();id=s.insertar('subsistema',(0,0));s.navegar([id]);p=s.insertar('puerto_subsistema',(0,0));bloque=s.raiz.componentes[0];assert bloque.parametros['interfaz'][0]['interno']==p
 s.propiedad(p,'nombre_externo','Referencia');s.propiedad(p,'dominio','electrico');s.propiedad(p,'direccion','bidireccional');q=s.raiz.componentes[0].parametros['interfaz'][0];assert (q['nombre'],q['dominio'],q['direccion'])==('Referencia','electrico','bidireccional')
 s.borrar([p]);assert not s.raiz.componentes[0].parametros['interfaz'];s.pila.undo();assert len(s.raiz.componentes[0].parametros['interfaz'])==1


def test_tres_niveles_bit_a_bit_y_migracion_diez():
 m=abrir(R/'examples/buck.kapsim')
 with m.compilar() as c:a=c.simular(**m.documento.solver)
 a1=agrupar(m.documento,[c.id for c in m.documento.componentes if c.nombre in ('R','C')],'Uno');agrupar(m.documento,[a1],'Dos');agrupar(m.documento,[c.id for c in m.documento.componentes if c.nombre=='Dos'],'Tres');validar(m.documento)
 with m.compilar() as c:b=c.simular(**m.documento.solver)
 assert a.nombres==b.nombres;np.testing.assert_array_equal(a.datos,b.datos)
 for nombre in ['buck','boost','rectificador','rectificador_puente','puente_h','arranque_induccion','pmsm_foc','generador_sincrono','bldc_hall','control_trifasico']:
  p=R/'examples'/(nombre+'.kapsim')
  assert p.exists(),nombre
  d=abrir(p).documento;validar(d);raw=d.a_dict();raw['version']=1;v=Documento.desde_dict(raw);assert v.version==2;validar(v)


def test_goto_sin_receptor_diagnosticado():
 m=etiquetas_modelo();f=next(c.id for c in m.documento.componentes if c.tipo=='from');m.documento.componentes=[c for c in m.documento.componentes if c.id!=f];m.documento.cables=[w for w in m.documento.cables if f not in (w.desde.get('componente'),w.hasta.get('componente'))]
 with pytest.raises(ValueError,match='Goto sin From'):validar(m.documento)
