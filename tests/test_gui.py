"""Pruebas del editor con eventos Qt reales y documentos persistentes."""
from pathlib import Path
import copy,json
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
