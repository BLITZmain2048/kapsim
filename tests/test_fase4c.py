"""Pruebas 4C con eventos Qt, servicio real, medidas y datos sin remuestreo."""
import os,copy,json,math
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
import numpy as np,pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from kapsim import abrir,Modelo
from kapsim.gui.ventana import Ventana
from kapsim.gui.osciloscopio import Osciloscopio,medir,senal,paneles_documento
from kapsim.resultado import Resultado

RAIZ=Path(__file__).resolve().parents[1]
@pytest.fixture
def ventana(qtbot,tmp_path):
 w=Ventana(directorio=tmp_path,recuperar=False);qtbot.addWidget(w,before_close_func=lambda w:setattr(w,'_cerrar_sin_preguntar',True));w.show();yield w
 w._cerrar_sin_preguntar=True;w.close()

@pytest.mark.parametrize('archivo',sorted((RAIZ/'examples').glob('*.kapsim')),ids=lambda p:p.stem)
def test_simular_ejemplo_desde_gui_identico_api(ventana,qtbot,archivo):
 w=ventana;assert w.abrir_archivo(archivo,confirmar=False);w.simulacion.ejecutar.trigger()
 qtbot.waitUntil(lambda:bool(w.simulacion.resultados) or (not w.simulacion.ids and w.problemas.count()>0),timeout=120000)
 assert w.simulacion.resultados,w.problemas.item(0).text() if w.problemas.count() else 'Sin resultado'
 qtbot.waitUntil(lambda:not w.simulacion.timer.isActive(),timeout=120000)
 nuevo=w.simulacion.resultados[0][1]
 with abrir(archivo).compilar() as c:original=c.simular(**w.sesion.doc.solver)
 assert original.nombres==nuevo.nombres;np.testing.assert_array_equal(nuevo.datos,original.datos)
 assert w.simulacion.ventanas and w.simulacion.ventanas[-1].trazas

def test_medidas_analiticas_y_cursores(ventana,qtbot,tmp_path):
 t=np.linspace(0,1,1001);y=2*t+1;m=medir(t,y,.25,.75)
 assert abs(m['media']-2)<1e-14 and abs(m['rms']-math.sqrt(49/12))<1e-14
 res=Resultado(datos=np.column_stack([t,y]),nombres=['t','y:rampa']);d=Modelo().documento
 osc=Osciloscopio(res,d,[{'nombre':'Rampa','senales':['y:rampa']},{'nombre':'Segundo panel','senales':['y:rampa']}],parent=ventana);osc.show();qtbot.wait(50)
 osc.plots[0].setXRange(.25,.75,padding=0);osc.mover_cursor(0,.25);osc.mover_cursor(1,.75);osc.actualizar_medidas()
 assert abs(osc.delta_t-.5)<1e-14 and abs(osc.delta_y-1)<1e-14
 assert abs(osc.ultima_medida['rms']-math.sqrt(49/12))<1e-12
 assert osc.cursores[2].value()==.25 and osc.cursores[3].value()==.75
 osc.exportar_png(str(tmp_path/'osc.png'));osc.exportar_csv(str(tmp_path/'osc.csv'));assert (tmp_path/'osc.png').stat().st_size>1000 and len((tmp_path/'osc.csv').read_text('utf-8').splitlines())==2003;osc.close()

def test_minmax_dibujado_conserva_picos(ventana):
 t=np.linspace(0,1,10001);y=np.zeros_like(t);y[1357]=1000;y[9531]=-900;r=Resultado(datos=np.column_stack([t,y]),nombres=['t','y:pulso']);o=Osciloscopio(r,Modelo().documento,[{'nombre':'Picos','senales':['y:pulso']}],parent=ventana)
 yy=o.plots[0].listDataItems()[0].getData()[1];assert yy.max()==1000 and yy.min()==-900;o.close()

def test_scope_conectable_no_altera_motor(ventana):
 m=abrir(RAIZ/'examples/buck.kapsim');antes=copy.deepcopy(m.documento)
 m.agregar('osciloscopio','Scope');m.conectar('PWM.y','Scope.u0');ps=paneles_documento(m.documento);assert any(p['senales']==['y:PWM'] for p in ps)
 with Modelo(antes).compilar() as a,m.compilar() as b:
  x=a.simular(**antes.solver);y=b.simular(**m.documento.solver);assert x.nombres==y.nombres;np.testing.assert_array_equal(x.datos,y.datos)

def test_error_motor_senala_componente(ventana,qtbot):
 m=Modelo();a=m.agregar('V','V1',valor=1);b=m.agregar('C','C1');m.agregar('tierra','G1');m.conectar('V1.p','C1.p').conectar('V1.n','C1.n').conectar('C1.n','G1.p');m.documento.solver.update(tiempo_final=.01)
 ventana.sesion.establecer(m.documento);ventana.simulacion.iniciar()
 qtbot.waitUntil(lambda:ventana.problemas.count()>0 and 'Motor:' in ventana.problemas.item(0).text(),timeout=20000)
 assert ventana.problemas.item(0).data(Qt.UserRole) in (a,b);assert ventana.lienzo.escena.errores;assert not ventana.simulacion.resultados
 qtbot.wait(200);ventana.validar_en_vivo();assert any('Motor:' in ventana.problemas.item(i).text() for i in range(ventana.problemas.count()))
 ventana.sesion.propiedad(a,'valor',2);assert ventana._error_motor is None
 otro=Modelo();q=otro.agregar('mosfet','Q1');ventana.sesion.establecer(otro.documento);ventana.simulacion.error('Error en la rama Q1.diodo');assert ventana.problemas.item(0).data(Qt.UserRole)==q

def test_cancelacion_gui_sin_procesos(ventana,qtbot):
 m=abrir(RAIZ/'examples/pmsm_foc.kapsim');m.documento.solver.update(tiempo_final=2,paso_max=1e-6);ventana.sesion.establecer(m.documento);s=ventana.simulacion;s.iniciar()
 qtbot.waitUntil(lambda:s.gestor.estado(s.ids[0])['estado']=='ejecutando',timeout=15000);ids=list(s.ids);s.cancelar()
 qtbot.waitUntil(lambda:all(s.gestor.estado(i)['estado']=='cancelada' for i in ids),timeout=10000)
 assert all(not s.gestor.trabajos[i]['proceso'].is_alive() for i in ids)

def test_barrido_gui_trazas_superpuestas(ventana,qtbot):
 ventana.abrir_archivo(RAIZ/'examples/rectificador.kapsim',confirmar=False);ventana.sesion.editar('Sonda de barrido',lambda d:d.osciloscopios.append({'nombre':'Corriente derivada','senales':['i@R']}));ventana.simulacion.iniciar_barrido('R.R',[20,40])
 qtbot.waitUntil(lambda:len(ventana.simulacion.resultados)==2,timeout=30000)
 o=ventana.simulacion.ventanas[-1];assert len(o.trazas)>=2 and any('R.R=20' in n for n,*_ in o.trazas) and any('R.R=40' in n for n,*_ in o.trazas)

 for etiqueta,res in ventana.simulacion.resultados:
  valor=float(etiqueta.split('=')[-1]);y,_=senal(res,res.documento,'i@R');np.testing.assert_array_equal(y,res['v:out']/valor)

def test_configuracion_persistente_con_deshacer(ventana,qtbot,tmp_path):
 doc=Modelo().documento;doc.osciloscopios=[{'nombre':'Rampa','senales':['y:rampa']}];ventana.sesion.establecer(doc)
 t=np.linspace(0,1,101);res=Resultado(datos=np.column_stack([t,t]),nombres=['t','y:rampa']);s=ventana.simulacion;s.resultados=[('Prueba',res)];s.documento=copy.deepcopy(doc);s.mostrar();o=s.ventanas[-1]
 o.mover_cursor(0,.2);o.mover_cursor(1,.8);o.guardar_config();assert ventana.sesion.doc.osciloscopios[0]['cursores']==[.2,.8]
 assert ventana.guardar_en(tmp_path/'paneles.kapsim');assert json.loads((tmp_path/'paneles.kapsim').read_text('utf-8'))['osciloscopios'][0]['cursores']==[.2,.8]
 ventana.sesion.pila.undo();assert o.cursores[0].value()==.25;ventana.sesion.pila.redo();assert o.cursores[0].value()==.2

def test_sonda_maquina_y_renombre(ventana,monkeypatch):
 from PySide6.QtWidgets import QInputDialog
 m=abrir(RAIZ/'examples/arranque_induccion.kapsim');ventana.sesion.establecer(m.documento);id=next(c.id for c in m.documento.componentes if c.nombre=='M')
 monkeypatch.setattr(QInputDialog,'getItem',lambda *a,**k:('y:M.par',True));ventana.simulacion.sonda(id);assert ventana.sesion.doc.osciloscopios[-1]['senales']==['y:M.par']
 ventana.sesion.propiedad(id,'nombre','Motor');assert ventana.sesion.doc.osciloscopios[-1]['senales']==['y:Motor.par'];ventana.sesion.pila.undo();assert ventana.sesion.doc.osciloscopios[-1]['senales']==['y:M.par']

def test_esquema_y_metadatos_de_vista_seguros():
 from kapsim.catalogo import CATALOGO
 from kapsim.gui.documento import validar_para_editor
 from kapsim.modelo.documento import Documento,validar
 es=json.loads((RAIZ/'python/kapsim/modelo/esquema_v2.json').read_text('utf-8'));assert set(es['properties']['componentes']['items']['properties']['tipo']['enum'])==set(CATALOGO)
 d=Documento(metadatos={'referencias_visuales':{'g':[float('nan'),0]}})
 with pytest.raises(ValueError):validar_para_editor(d)
 d=Documento(osciloscopios=[{'nombre':'Mal','senales':[],'cursores':[0,float('inf')]}])
 with pytest.raises(ValueError):validar(d)


def test_contraste_temas_y_titulo_unico(ventana,qtbot):
 from PySide6.QtCore import QPointF
 id=ventana.sesion.insertar('R',(0,0));ventana.lienzo.centerOn(0,0);ventana.lienzo.resetTransform();valores=[]
 for oscuro in (True,False,True):
  ventana.tema(oscuro);qtbot.wait(30);p=ventana.lienzo.mapFromScene(QPointF(-25,0));im=ventana.lienzo.viewport().grab().toImage();valores.append(im.pixelColor(p).lightness())
 assert valores[0]>100 and valores[1]<130 and valores[2]>100,valores
 ventana.abrir_archivo(RAIZ/'examples/puente_h.kapsim',confirmar=False)
 for g in ventana.sesion.doc.metadatos['grupos']:
  assert sum(1 for i in ventana.lienzo.escena.items() if hasattr(i,'text') and i.text()==g['texto'])==1


def test_titulos_grupo_unicos_y_panel_colapsado(ventana,qtbot):
 from PySide6.QtWidgets import QGraphicsSimpleTextItem
 assert ventana.abrir_archivo(RAIZ/'examples/puente_h.kapsim',confirmar=False);ventana.validar_en_vivo();qtbot.wait(20)
 assert not ventana.dock_problemas.isVisible()
 for grupo in ventana.sesion.doc.metadatos['grupos']:
  assert len([i for i in ventana.lienzo.escena.items() if isinstance(i,QGraphicsSimpleTextItem) and i.text()==grupo['texto']])==1


def test_cache_de_simbolo_se_invalida_al_cambiar_tema(ventana,qtbot):
 from PySide6.QtCore import QPointF
 id=ventana.sesion.insertar('R',(0,0));ventana.lienzo.resetTransform();ventana.lienzo.centerOn(0,0);luces=[]
 for oscuro in (True,False,True):
  ventana.tema(oscuro);qtbot.wait(30);p=ventana.lienzo.mapFromScene(QPointF(-25,0));imagen=ventana.lienzo.viewport().grab().toImage()
  luces.append(imagen.pixelColor(p).lightness())
 assert luces[0]>150 and luces[1]<120 and luces[2]>150,luces


def test_rotulos_siguen_arrastre_y_deshacer(ventana):
 from PySide6.QtCore import QPointF
 id=ventana.sesion.insertar('R',(0,0));item=ventana.lienzo.escena.componentes[id];textos=[i for i in item.childItems() if hasattr(i,'text')];assert len(textos)==2
 antes=[i.scenePos() for i in textos];item.setPos(100,60)
 assert all(i.scenePos()==p+QPointF(100,60) for i,p in zip(textos,antes))
 ventana.lienzo.escena.confirmar_movimiento();ventana.sesion.pila.undo();actual=[i.scenePos() for i in ventana.lienzo.escena.componentes[id].childItems() if hasattr(i,'text')];assert actual==antes
