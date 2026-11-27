"""Pruebas del editor con eventos Qt reales y documentos persistentes."""
from pathlib import Path
import copy,json,os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import pytest
from PySide6.QtCore import Qt,QPoint,QPointF
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication,QMessageBox,QDialog,QPlainTextEdit,QDialogButtonBox
from kapsim.gui.ventana import Ventana
from kapsim.gui.documento import Sesion,extremo_xy,guardar_borrador
from kapsim.modelo.documento import Documento,extraer_nodos

@pytest.fixture
def editor(qtbot,tmp_path):
    w=Ventana(directorio=tmp_path,recuperar=False);qtbot.addWidget(w,before_close_func=lambda ventana:setattr(ventana,'_cerrar_sin_preguntar',True));w.show();w.resize(1400,850);w.lienzo.centerOn(100,0);qtbot.wait(30)
    yield w
    w._cerrar_sin_preguntar=True;w.close()

def ext(id,p):return {'componente':id,'puerto':p}
def insertar(w,tipo,pos):return w.sesion.insertar(tipo,pos)
def doc_comp(w,id):return next(c for c in w.sesion.doc.componentes if c.id==id)
def punto(w,xy):return w.lienzo.mapFromScene(QPointF(*xy))
def clic(qtbot,w,xy):qtbot.mouseClick(w.lienzo.viewport(),Qt.LeftButton,pos=punto(w,xy))

def test_insertar_deshacer_rehacer_y_nombres(editor,qtbot):
    w=editor;a=insertar(w,'R',(13,17));b=insertar(w,'R',(200,0))
    assert doc_comp(w,a).posicion==[10,20] and doc_comp(w,a).nombre=='R1' and doc_comp(w,b).nombre=='R2'
    w.acciones['deshacer'].trigger();assert len(w.sesion.doc.componentes)==1
    w.acciones['rehacer'].trigger();assert len(w.sesion.doc.componentes)==2
    w.lienzo.seleccionar([a]);w.duplicar();assert len({c.nombre for c in w.sesion.doc.componentes})==3
    assert not w.sesion.pila.isClean() and '*' in w.windowTitle()

def test_cable_mouse_quiebres_dominio_y_cancelacion(editor,qtbot):
    w=editor;a=insertar(w,'R',(0,0));b=insertar(w,'C',(200,0));j=insertar(w,'inercia',(200,160));w.lienzo.centerOn(100,50)
    clic(qtbot,w,[40,0]);assert w.lienzo.inicio==ext(a,'n')
    qtbot.mouseMove(w.lienzo.viewport(),punto(w,[100,80]));assert w.lienzo.previa.path().elementCount()>1
    clic(qtbot,w,[100,80]);clic(qtbot,w,[160,0]);assert len(w.sesion.doc.cables)==1
    ps=w.sesion.doc.cables[0].puntos;assert len(ps)>=4 and all(x[0]==y[0] or x[1]==y[1] for x,y in zip(ps,ps[1:]))
    clic(qtbot,w,[-40,0]);clic(qtbot,w,[160,160]);assert len(w.sesion.doc.cables)==1 and 'No se puede' in w.statusBar().currentMessage()
    clic(qtbot,w,[-40,0]);qtbot.keyClick(w.lienzo,Qt.Key_Escape);assert w.lienzo.inicio is None

def test_derivacion_union_un_solo_comando(editor,qtbot):
    w=editor;a=insertar(w,'R',(0,0));b=insertar(w,'C',(240,0));c=insertar(w,'R',(120,160));w.lienzo.centerOn(100,60)
    w.sesion.conectar(ext(a,'n'),ext(b,'p'),[[40,0],[200,0]])
    antes=w.sesion.pila.count();clic(qtbot,w,[80,160]);clic(qtbot,w,[120,0])
    assert len(w.sesion.doc.uniones)==1 and len(w.sesion.doc.cables)==3 and w.sesion.pila.count()==antes+1
    u=w.sesion.doc.uniones[0];assert u.id in w.lienzo.escena.uniones
    w.sesion.pila.undo();assert not w.sesion.doc.uniones and len(w.sesion.doc.cables)==1
    w.sesion.pila.redo();assert len(w.sesion.doc.cables)==3

def test_mover_multiple_rota_espeja_y_extremos(editor,qtbot):
    w=editor;a=insertar(w,'R',(0,0));b=insertar(w,'C',(200,0));w.sesion.conectar(ext(a,'n'),ext(b,'p'),[[40,0],[160,0]])
    w.lienzo.seleccionar([a,b]);w.lienzo.setFocus();w.sesion.mover({a:[20,30],b:[220,30]})
    assert w.sesion.doc.cables[0].puntos[0]==extremo_xy(w.sesion.doc,ext(a,'n'))
    qtbot.keyClick(w.lienzo,Qt.Key_R);assert all(doc_comp(w,id).rotacion==90 for id in (a,b))
    qtbot.keyClick(w.lienzo,Qt.Key_M);assert all(doc_comp(w,id).espejo for id in (a,b))
    w.sesion.pila.undo();assert not doc_comp(w,a).espejo
    w.sesion.pila.undo();assert doc_comp(w,a).rotacion==0

def test_arrastre_componentes(editor,qtbot):
    w=editor;a=insertar(w,'R',(0,0));b=insertar(w,'C',(200,0));w.lienzo.centerOn(100,0);w.lienzo.seleccionar([a,b])
    inicio=punto(w,[0,0]);fin=inicio+QPoint(40,30)
    qtbot.mousePress(w.lienzo.viewport(),Qt.LeftButton,pos=inicio);qtbot.mouseMove(w.lienzo.viewport(),fin,delay=30);qtbot.mouseRelease(w.lienzo.viewport(),Qt.LeftButton,pos=fin);qtbot.wait(10)
    assert doc_comp(w,a).posicion!=[0,0]
    assert [doc_comp(w,b).posicion[i]-doc_comp(w,a).posicion[i] for i in (0,1)]==[200,0]
    assert all(x%10==0 for x in doc_comp(w,a).posicion)

def test_copiar_pegar_conexiones_y_labels(editor):
    w=editor;a=insertar(w,'R',(0,0));b=insertar(w,'C',(200,0));w.sesion.conectar(ext(a,'n'),ext(b,'p'),[[40,0],[160,0]]);w.sesion.etiquetar(ext(a,'n'),'out','electrico')
    w.lienzo.seleccionar([a,b]);w.copiar();w.pegar()
    assert len(w.sesion.doc.componentes)==4 and len(w.sesion.doc.cables)==2
    assert len({c.id for c in w.sesion.doc.componentes})==4
    assert {e.nombre for e in w.sesion.doc.etiquetas}=={'out','out_2'}
    ids=w.lienzo.seleccion();w.sesion.borrar(ids);assert len(w.sesion.doc.componentes)==2 and len(w.sesion.doc.cables)==1
    w.sesion.pila.undo();assert len(w.sesion.doc.cables)==2

def test_inspector_expresiones_seguras_y_atajos(editor,qtbot):
    w=editor;a=insertar(w,'R',(0,0));w.sesion.editar('Variables',lambda d:setattr(d,'variables',{'k':4}));w.lienzo.seleccionar([a]);linea=w.campos['R'];linea.setFocus();linea.selectAll();qtbot.keyClicks(linea,'sqrt(k)');assert doc_comp(w,a).rotacion==0
    linea.editingFinished.emit();assert doc_comp(w,a).parametros['R']=='sqrt(k)'
    linea=w.campos['R'];linea.setText("__import__('os')");linea.editingFinished.emit();assert linea.property('invalido') and doc_comp(w,a).parametros['R']=='sqrt(k)'
    linea.setText('0');linea.editingFinished.emit();assert linea.property('invalido')
    linea.setText('2');linea.editingFinished.emit();assert doc_comp(w,a).parametros['R']==2

def test_problemas_y_seleccion(editor,qtbot):
    w=editor;a=insertar(w,'R',(0,0));w.validar_en_vivo();assert 'R1.p' in w.problemas.item(0).text()
    w.seleccionar_problema(w.problemas.item(0));assert a in w.lienzo.seleccion()

def test_guardado_incompleto_recientes_y_recuperacion(editor,tmp_path):
    w=editor;a=insertar(w,'R',(0,0));w.autoguardar();assert w.archivo_recuperacion.exists()
    copia=Documento.cargar(w.archivo_recuperacion);assert copia.componentes[0].id==a
    archivo=tmp_path/'incompleto.kapsim';assert w.guardar_en(archivo) and w.sesion.pila.isClean()
    w.sesion.establecer(Documento());assert w.abrir_archivo(archivo,confirmar=False) and w.sesion.doc.componentes[0].id==a
    assert str(archivo.resolve()) in w.preferencias.value('recientes',[],type=list)

def test_cierre_confirmado_y_recuperar(editor,monkeypatch):
    w=editor;insertar(w,'R',(0,0));w.autoguardar();monkeypatch.setattr(QMessageBox,'question',lambda *a,**kw:QMessageBox.Cancel);assert not w.confirmar_cambios()
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**kw:QMessageBox.Discard);assert w.confirmar_cambios()
    otro=Ventana(directorio=w.ruta_config,recuperar=False);otro._cerrar_sin_preguntar=True
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**kw:QMessageBox.Yes);otro.ofrecer_recuperacion();assert len(otro.sesion.doc.componentes)==1 and not otro.sesion.pila.isClean();otro.close()

def test_temas_iconos_y_ajustar(editor):
    from kapsim.gui.tema import icono
    from PySide6.QtGui import QFontDatabase
    w=editor;insertar(w,'pmsm',(0,0));w.tema(False);assert not w.lienzo.escena.oscuro;w.tema(True);w.lienzo.ajustar()
    assert w.lienzo.transform().m11()>0 and QFontDatabase.families()
    assert not icono('guardar').isNull()

def test_biblioteca_busqueda(editor):
    w=editor;w.busqueda.setText('shockley');visibles=[]
    for j in range(w.biblioteca.topLevelItemCount()):
        c=w.biblioteca.topLevelItem(j)
        for k in range(c.childCount()):
            if not c.isHidden() and not c.child(k).isHidden():visibles.append(c.child(k).data(0,Qt.UserRole))
    assert visibles==['shockley']

def test_importacion_ksim(editor):
    raiz=Path(__file__).resolve().parents[1];assert editor.abrir_archivo(raiz/'examples/buck.ksim',confirmar=False)
    assert editor.sesion.archivo is None and not editor.sesion.pila.isClean()
    assert len(editor.sesion.doc.componentes)>5


def test_zoom_cursor_y_paneo(editor,qtbot):
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QWheelEvent
    w=editor;v=w.lienzo;pos=v.viewport().rect().center()+QPoint(50,20);antes=v.mapToScene(pos);z=v.transform().m11()
    evento=QWheelEvent(QPointF(pos),QPointF(v.viewport().mapToGlobal(pos)),QPoint(),QPoint(0,120),Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False)
    QApplication.sendEvent(v.viewport(),evento);despues=v.mapToScene(pos)
    assert v.transform().m11()>z and abs(antes.x()-despues.x())<2 and abs(antes.y()-despues.y())<2
    centro=v.centro();qtbot.mousePress(v.viewport(),Qt.MiddleButton,pos=pos);qtbot.mouseMove(v.viewport(),pos+QPoint(60,20));qtbot.mouseRelease(v.viewport(),Qt.MiddleButton,pos=pos+QPoint(60,20))
    assert v.centro()!=centro
    qtbot.keyPress(v,Qt.Key_Space);assert v.espacio;qtbot.keyRelease(v,Qt.Key_Space);assert not v.espacio

def test_arrastrar_biblioteca_y_doble_clic(editor,qtbot):
    from PySide6.QtCore import QMimeData
    from PySide6.QtGui import QDropEvent
    from kapsim.gui.lienzo import MIME
    w=editor;mime=QMimeData();mime.setData(MIME,b'L');p=w.lienzo.viewport().rect().center()
    evento=QDropEvent(QPointF(p),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier);w.lienzo.dropEvent(evento)
    assert evento.isAccepted() and w.sesion.doc.componentes[0].tipo=='L'
    categoria=w.biblioteca.topLevelItem(0);i=next(categoria.child(j) for j in range(categoria.childCount()) if categoria.child(j).data(0,Qt.UserRole)=='R')
    w.biblioteca.itemDoubleClicked.emit(i,0);assert len(w.sesion.doc.componentes)==2

def test_dialogo_variables_y_solver(editor,qtbot):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog,QPlainTextEdit,QDialogButtonBox,QLineEdit
    w=editor
    def variables():
        d=QApplication.activeModalWidget();campo=d.findChild(QPlainTextEdit);campo.setPlainText('k = 2\nLbase = 1e-3*k');botones=d.findChild(QDialogButtonBox);assert botones.button(QDialogButtonBox.Ok).isEnabled();botones.accepted.emit()
    QTimer.singleShot(30,variables);w.variables();assert w.sesion.doc.variables['k']=='2'
    w.sesion.pila.undo();assert not w.sesion.doc.variables;w.sesion.pila.redo()
    def solver():
        d=QApplication.activeModalWidget();lineas=d.findChildren(QLineEdit);lineas[0].setText('.15');d.findChild(QDialogButtonBox).accepted.emit()
    QTimer.singleShot(30,solver);w.opciones();assert w.sesion.doc.solver['tiempo_final']==.15

def test_etiquetas_borrar_y_guardar_como(editor,qtbot,monkeypatch,tmp_path):
    from PySide6.QtWidgets import QInputDialog,QFileDialog
    w=editor;a=insertar(w,'R',(0,0));monkeypatch.setattr(QInputDialog,'getText',lambda *a,**k:('out',True));w.etiqueta(ext(a,'p'));assert len(w.sesion.doc.etiquetas)==1
    w.sesion.borrar({'etiqueta:0'});assert not w.sesion.doc.etiquetas;w.sesion.pila.undo()
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:(str(tmp_path/'nuevo'),''));assert w.guardar(como=True) and (tmp_path/'nuevo.kapsim').exists()

def test_seleccion_rectangulo_y_supr(editor,qtbot):
    w=editor;a=insertar(w,'R',(0,0));b=insertar(w,'C',(200,0));w.lienzo.centerOn(100,0)
    ini=punto(w,[-70,-45]);fin=punto(w,[240,45]);qtbot.mousePress(w.lienzo.viewport(),Qt.LeftButton,pos=ini);qtbot.mouseMove(w.lienzo.viewport(),fin,delay=20);qtbot.mouseRelease(w.lienzo.viewport(),Qt.LeftButton,pos=fin)
    assert {a,b}<=w.lienzo.seleccion();w.lienzo.setFocus();qtbot.keyClick(w.lienzo,Qt.Key_Delete);assert not w.sesion.doc.componentes
    w.acciones['deshacer'].trigger();assert len(w.sesion.doc.componentes)==2

def test_interaccion_no_carga_dll(editor):
    import subprocess,sys,os
    programa="from PySide6.QtWidgets import QApplication; app=QApplication([]); from kapsim.gui.ventana import Ventana; import sys; w=Ventana(recuperar=False); assert 'kapsim._motor' not in sys.modules; w._cerrar_sin_preguntar=True; w.close()"
    subprocess.run([sys.executable,'-B','-c',programa],check=True)


def test_salida_portapapeles_proceso_nuevo(tmp_path):
    import subprocess,sys,os
    programa="""import ctypes,faulthandler,sys
if sys.platform=='win32':ctypes.windll.kernel32.SetErrorMode(0x8003)
f=open(sys.argv[1],'w');faulthandler.enable(file=f)
from PySide6.QtWidgets import QApplication
app=QApplication([])
from kapsim.gui.ventana import Ventana
w=Ventana(directorio=sys.argv[2],recuperar=False)
a=w.sesion.insertar('R',(0,0));w.lienzo.seleccionar([a]);w.copiar();w.pegar()
assert len(w.sesion.doc.componentes)==2
assert 'kapsim._motor' not in sys.modules
w._cerrar_sin_preguntar=True;w.close()
"""
    for i in range(3):
        p=subprocess.run([sys.executable,'-B','-c',programa,str(tmp_path/('fallo'+str(i)+'.log')),str(tmp_path/('perfil'+str(i)))],capture_output=True,text=True)
        assert p.returncode==0,(p.returncode,p.stdout,p.stderr)


def test_flechas_desde_receptor_y_a_traves_de_union(editor):
    from kapsim.gui.lienzo import direccion_cable
    w=editor;a=insertar(w,'ganancia',(0,0));b=insertar(w,'ganancia',(240,0));k=insertar(w,'constante',(120,160))
    w.sesion.conectar(ext(a,'u0'),ext(b,'u0'),[[-40,0],[200,0]])
    original=w.sesion.doc.cables[0].id;w.sesion.derivar(ext(k,'y'),original,[100,0],[[160,160],[100,0]])
    for cable in w.sesion.doc.cables:
        if cable.desde==ext(a,'u0'):assert direccion_cable(w.sesion.doc,cable)==-1
        elif cable.desde==ext(k,'y'):assert direccion_cable(w.sesion.doc,cable)==1
    cable=next(c for c in w.sesion.doc.cables if c.desde==ext(k,'y'))
    cable.desde,cable.hasta=cable.hasta,cable.desde
    assert direccion_cable(w.sesion.doc,cable)==-1

def test_ruteo_ortogonal_tras_movimientos_y_giros(editor):
    from kapsim.gui.documento import ruteo_extremos
    rutas=[[[40,0],[40,0],[40,80],[160,80],[160,0]],[[40,0],[100,0],[100,0],[160,0],[160,0]],[[40,0],[40,80],[160,80]],[[40,0],[100,0],[100,80],[160,80]]]
    for ruta in rutas:
        for a,b in [([20,30],[210,90]),([160,80],[160,80]),([-80,120],[50,-40])]:
            ps=ruteo_extremos(ruta,a,b)
            assert ps[0]==a and ps[-1]==b and all(x[0]==y[0] or x[1]==y[1] for x,y in zip(ps,ps[1:]))

def test_portapapeles_geometria_invalida_no_modifica(editor):
    w=editor;a=insertar(w,'R',(0,0));datos=w.sesion.copiar({a});datos['componentes'][0]['posicion']=[float('nan'),0]
    QApplication.clipboard().setText('KAPSIM/1\n'+json.dumps(datos));w.pegar();assert len(w.sesion.doc.componentes)==1 and 'geometría' in w.statusBar().currentMessage()


def test_atajos_estandar_y_puerto_condicional(editor,qtbot):
    w=editor;a=insertar(w,'R',(0,0));w.lienzo.seleccionar([a]);w.lienzo.setFocus()
    qtbot.keyClick(w.lienzo,Qt.Key_C,Qt.ControlModifier);qtbot.keyClick(w.lienzo,Qt.Key_V,Qt.ControlModifier);assert len(w.sesion.doc.componentes)==2
    qtbot.keyClick(w.lienzo,Qt.Key_Z,Qt.ControlModifier);assert len(w.sesion.doc.componentes)==1
    qtbot.keyClick(w.lienzo,Qt.Key_Y,Qt.ControlModifier);assert len(w.sesion.doc.componentes)==2
    m=insertar(w,'pmsm',(200,0));w.sesion.propiedad(m,'neutro',1);w.sesion.conectar(ext(a,'n'),ext(m,'n'),[[40,0],[240,-40]])
    cable=w.sesion.doc.cables[-1].id;w.sesion.propiedad(m,'neutro',0);item=w.lienzo.escena.cables[cable]
    assert not item.path().isEmpty() and any('pmsm1.n' in t for t,_ in w.sesion.problemas())

def test_todo_catalogo_se_dibuja(editor):
    from kapsim.catalogo import CATALOGO
    from kapsim.modelo.documento import Componente
    import uuid
    d=Documento(componentes=[Componente(uuid.uuid4().hex,tipo,'C'+str(j),posicion=[160*(j%8),180*(j//8)]) for j,tipo in enumerate(CATALOGO)])
    editor.sesion.establecer(d);editor.lienzo.ajustar();QApplication.processEvents();assert len(editor.lienzo.escena.componentes)==len(CATALOGO)


def test_hidpi_proceso_separado(tmp_path):
    import subprocess,sys,os
    programa="""import sys
from PySide6.QtWidgets import QApplication
app=QApplication([])
from kapsim.gui.ventana import Ventana
w=Ventana(directorio=sys.argv[1],recuperar=False);w.show();w.resize(900,600);app.processEvents()
assert w.devicePixelRatioF()>=1.9
w.sesion.insertar('R',(20,30));assert w.sesion.doc.componentes[0].posicion==[20,30]
assert not w.grab().isNull()
w._cerrar_sin_preguntar=True;w.close()
"""
    env=os.environ.copy();env['QT_SCALE_FACTOR']='2';env['QT_QPA_PLATFORM']='offscreen'
    p=subprocess.run([sys.executable,'-B','-c',programa,str(tmp_path)],env=env,capture_output=True,text=True)
    assert p.returncode==0,(p.returncode,p.stderr)


def test_hidpi_en_proceso_aislado(tmp_path):
    import subprocess,sys,os
    env=os.environ.copy();env['QT_SCALE_FACTOR']='2';env['QT_QPA_PLATFORM']='offscreen'
    programa="""import sys
from PySide6.QtWidgets import QApplication
app=QApplication([])
from kapsim.gui.ventana import Ventana
w=Ventana(directorio=sys.argv[1],recuperar=False);w.resize(800,600)
a=w.sesion.insertar('R',(20,30));w.lienzo.seleccionar([a])
p=w.grab();assert p.devicePixelRatio()>=1.9
assert w.sesion.doc.componentes[0].posicion==[20,30]
assert p.save(sys.argv[2])
w._cerrar_sin_preguntar=True;w.close()
"""
    p=subprocess.run([sys.executable,'-B','-c',programa,str(tmp_path/'perfil'),str(tmp_path/'hidpi.png')],env=env,capture_output=True,text=True)
    assert p.returncode==0,(p.returncode,p.stderr)

def test_lienzo_crece_para_documentos_grandes(editor):
    id=editor.sesion.insertar('R',(30000,20000));r=editor.lienzo.escena.sceneRect();assert r.contains(QPointF(30000,20000))
    editor.lienzo.ajustar();assert abs(editor.lienzo.centro()[0]-30000)<1000


def test_parametros_acoplados_en_transaccion(editor,qtbot):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QPlainTextEdit,QDialogButtonBox
    from kapsim.gui.documento import puertos
    w=editor;id=insertar(w,'externo',(0,0));antes=w.sesion.pila.count()
    def escribir():
        d=QApplication.activeModalWidget();e=d.findChild(QPlainTextEdit);valores=json.loads(e.toPlainText());valores.update(dominios=['electrico']*3,E=[[0]*3 for _ in range(3)],K=[[1,0,0],[0,1,0],[0,0,1]],b=[0,0,0]);e.setPlainText(json.dumps(valores));b=d.findChild(QDialogButtonBox);assert b.button(QDialogButtonBox.Ok).isEnabled();b.accepted.emit()
    QTimer.singleShot(30,escribir);w.parametros_conjuntos(id);assert len(puertos(doc_comp(w,id),w.sesion.doc))==3 and w.sesion.pila.count()==antes+1
    w.sesion.pila.undo();assert len(puertos(doc_comp(w,id),w.sesion.doc))==2


@pytest.mark.parametrize('archivo',sorted((Path(__file__).resolve().parents[1]/'examples').glob('*.kapsim')),ids=lambda p:p.stem)
def test_abrir_diez_ejemplos_sin_problemas(editor,archivo):
    assert editor.abrir_archivo(archivo,confirmar=False)
    editor.validar_en_vivo()
    assert not editor.sesion.problemas(),[editor.problemas.item(i).text() for i in range(editor.problemas.count())]


def test_circuito_por_gestos_historial_y_equivalencia(editor,qtbot,tmp_path):
    """Del lienzo al motor, con historial íntegro y documento equivalente por API."""
    from kapsim import Modelo,abrir
    from kapsim.gui.documento import extremo_xy
    import numpy as np
    w=editor;inicial=copy.deepcopy(w.sesion.doc.a_dict());ids={}
    for tipo,pos in [('V',(0,0)),('R',(180,0)),('C',(360,0)),('tierra',(360,160))]:
        w.insertar(tipo);c=w.sesion.doc.componentes[-1];ids[tipo]=c.id;w.sesion.mover({c.id:pos})
    w.lienzo.seleccionar([ids['R']]);w.lienzo.setFocus();qtbot.keyClick(w.lienzo,Qt.Key_R)
    w.campos['R'].setText('200');w.campos['R'].editingFinished.emit()
    w.lienzo.seleccionar([ids['V']]);w.campos['valor'].setText('1');w.campos['valor'].editingFinished.emit()
    w.lienzo.centerOn(180,80)
    for a,pa,b,pb in [('V','p','R','p'),('R','n','C','p'),('V','n','C','n'),('C','n','tierra','p')]:
        clic(qtbot,w,extremo_xy(w.sesion.doc,ext(ids[a],pa)))
        clic(qtbot,w,extremo_xy(w.sesion.doc,ext(ids[b],pb)))
    w.sesion.etiquetar(ext(ids['tierra'],'p'),'g','electrico',True)
    w.sesion.etiquetar(ext(ids['C'],'p'),'out','electrico')
    w.sesion.editar('Solver de prueba',lambda d:d.solver.update(tiempo_final=.001,paso_max=1e-5,adaptativo=0))
    assert not w.sesion.problemas()
    terminado=copy.deepcopy(w.sesion.doc.a_dict())
    while w.sesion.pila.canUndo():w.sesion.pila.undo()
    assert w.sesion.doc.a_dict()==inicial
    while w.sesion.pila.canRedo():w.sesion.pila.redo()
    assert w.sesion.doc.a_dict()==terminado
    ruta=tmp_path/'rc_gui.kapsim';assert w.guardar_en(ruta);assert w.abrir_archivo(ruta,confirmar=False)
    assert w.sesion.doc.a_dict()==terminado
    api=Modelo();api.agregar('V','V1',valor=1);api.agregar('R','R1',R=200);api.agregar('C','C1');api.agregar('tierra','G1')
    api.conectar('V1.p','R1.p').conectar('R1.n','C1.p').conectar('V1.n','C1.n').conectar('C1.n','G1.p')
    api.etiqueta('g','G1.p',referencia=True).etiqueta('out','C1.p');api.documento.solver.update(w.sesion.doc.solver)
    with abrir(ruta).compilar() as a,api.compilar() as b:
        x=a.simular(**w.sesion.doc.solver);y=b.simular(**api.documento.solver)
        assert x.nombres==y.nombres;np.testing.assert_array_equal(x.datos,y.datos)


def test_cuadricula_en_ajuste_extremo_y_pmsm(editor,qtbot):
    from kapsim.gui.lienzo import paso_cuadricula
    for zoom in (1,.1,.001,1e-7):
        paso=paso_cuadricula(zoom)
        assert 8<=paso*zoom<=100
        assert (1600/zoom/paso+3)*(1000/zoom/paso+3)<30000
    ruta=Path(__file__).resolve().parents[1]/'examples/pmsm_foc.kapsim'
    assert editor.abrir_archivo(ruta,confirmar=False)
    editor.lienzo.ajustar();qtbot.wait(30)
    assert not editor.grab().isNull()


def test_ayuda_cli_gui_en_espanol(monkeypatch,capsys):
    import sys
    from kapsim.cli import principal
    monkeypatch.setattr(sys,'argv',['kapsim','gui','--help'])
    with pytest.raises(SystemExit) as salida:principal()
    assert salida.value.code==0
    texto=capsys.readouterr().out
    assert texto.startswith('uso: kapsim gui ') and 'argumentos posicionales' in texto and 'uso: uso:' not in texto
