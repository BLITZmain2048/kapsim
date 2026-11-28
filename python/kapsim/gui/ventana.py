"""Editor de escritorio 4B: biblioteca, inspector, problemas y persistencia local."""
from pathlib import Path
import copy,json,re,uuid,math
from datetime import datetime,timezone
from PySide6.QtCore import Qt,QTimer,QSettings,QMimeData,QSize
from PySide6.QtGui import QAction,QKeySequence,QDrag,QShortcut
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QDockWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLineEdit,QLabel,QTreeWidget,QTreeWidgetItem,QListWidget,QListWidgetItem,QScrollArea,QFileDialog,QMessageBox,QInputDialog,QDialog,QDialogButtonBox,QPlainTextEdit,QComboBox,QCheckBox,QSpinBox,QToolBar,QPushButton,QProgressBar,QStackedWidget,QListView,QToolButton)
from ..catalogo import CATALOGO,obtener
from ..modelo.documento import Documento,Etiqueta,parametros,validar
from ..modelo.expresiones import Expresiones
from ..modelo.netlist import importar
from .documento import Sesion,guardar_borrador,carpeta_local,dominio_extremo,validar_para_editor
from .lienzo import Lienzo,MIME
from .tema import icono,aplicar_tema
from .simbolos import miniatura
from .unidades import ingenieria,leer_ingenieria

class Biblioteca(QTreeWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.setHeaderHidden(True);self.setDragEnabled(True);self.setAlternatingRowColors(False);categorias={}
        for d in CATALOGO.values():
            if d.categoria not in categorias:categorias[d.categoria]=QTreeWidgetItem(self,[d.categoria])
            i=QTreeWidgetItem(categorias[d.categoria],[d.nombre]);i.setData(0,Qt.UserRole,d.identificador);i.setIcon(0,miniatura(d.identificador));i.setToolTip(0,', '.join(p.nombre+' ['+p.unidad+']' for p in d.parametros))
        self.setIconSize(QSize(64,44));self.expandAll()
    def filtrar(self,texto):
        texto=texto.casefold()
        for j in range(self.topLevelItemCount()):
            c=self.topLevelItem(j);visible=False
            for k in range(c.childCount()):
                i=c.child(k);ver=texto in (i.text(0)+' '+c.text(0)).casefold();i.setHidden(not ver);visible|=ver
            c.setHidden(not visible)
    def startDrag(self,acciones):
        i=self.currentItem();tipo=i.data(0,Qt.UserRole) if i else None
        if not tipo:return
        mime=QMimeData();mime.setData(MIME,tipo.encode());drag=QDrag(self);drag.setMimeData(mime);drag.exec(Qt.CopyAction);drag.deleteLater()

class Ventana(QMainWindow):
    def __init__(self,archivo=None,*,directorio=None,recuperar=True):
        super().__init__();self.setAttribute(Qt.WA_DeleteOnClose,True);self.setObjectName('KAPSIMEditor');self.resize(1400,900);self.sesion=Sesion(self);self.ruta_config=Path(directorio or carpeta_local());self.ruta_config.mkdir(parents=True,exist_ok=True)
        self.preferencias=QSettings(str(self.ruta_config/'preferencias.ini'),QSettings.IniFormat);self.oscuro=getattr(QApplication.instance(),'_kapsim_tema',self.preferencias.value('oscuro',True,type=bool));self._cerrar_sin_preguntar=False;self._actualizando=False
        # --- mejora/editor ---
        self.recuperacion=self.ruta_config/'recuperacion';self.recuperacion.mkdir(exist_ok=True)
        # --- fin mejora/editor ---
        self.lienzo=Lienzo(self.sesion,self);self.setCentralWidget(self.lienzo);self.acciones={};self.crear_biblioteca();self.crear_inspector();self.crear_problemas();self.crear_acciones();self.crear_menus()
        self.estado_xy=QLabel('x: 0 · y: 0');self.estado_zoom=QLabel('100 %');self.estado_numero=QLabel('0 componentes');self.statusBar().addWidget(self.estado_xy,1);self.statusBar().addPermanentWidget(self.estado_numero);self.statusBar().addPermanentWidget(self.estado_zoom)
        self.lienzo.coordenadas.connect(lambda x,y:self.estado_xy.setText(f'x: {x:.0f} · y: {y:.0f}'))
        self.lienzo.zoomCambiado.connect(lambda z:self.estado_zoom.setText(f'{z*100:.0f} %'));self.lienzo.etiquetaSolicitada.connect(self.etiqueta)
        # --- mejora/editor ---
        self.lienzo.escena.selectionChanged.connect(self.inspeccionar);self.sesion.cambiado.connect(self.actualizar);self.sesion.aviso.connect(self.aviso)
        # --- fin mejora/editor ---
        self.timer_problemas=QTimer(self);self.timer_problemas.setSingleShot(True);self.timer_problemas.setInterval(120);self.timer_problemas.timeout.connect(self.validar_en_vivo)
        self.timer_guardado=QTimer(self);self.timer_guardado.setInterval(30000);self.timer_guardado.timeout.connect(self.autoguardar);self.timer_guardado.start()
        self.tema(self.oscuro);self.actualizar();self.cargar_recientes()
        from .inicio import crear_inicio
        # --- mejora/editor ---
        from .pestanas import Pestanas
        self.central=QStackedWidget();self.takeCentralWidget();self.central.addWidget(self.lienzo);self.central.addWidget(crear_inicio(self));self.central.setCurrentIndex(1)
        self.pestanas=Pestanas(self);self.setCentralWidget(self.pestanas.contenedor)
        # --- fin mejora/editor ---
        from .simulacion import SimulacionGUI
        self.simulacion=SimulacionGUI(self)
        self.lienzo.medirSolicitado.connect(self.simulacion.sonda)
        # --- mejora/identidad ---
        from .identidad import icono_app
        self.setWindowIcon(icono_app())
        # --- mejora/identidad ---
        geometria=self.preferencias.value('geometria')
        if geometria:self.restoreGeometry(geometria)
        estado=self.preferencias.value('estado_docks')
        if estado:self.restoreState(estado)
        self.dock_problemas.hide()
        self.migas=QToolBar('Ruta de subsistemas',self);self.migas.setObjectName('Jerarquía');self.addToolBar(Qt.BottomToolBarArea,self.migas);self.lienzo.subsistemaSolicitado.connect(lambda id:self.entrar_subsistema(id));self.actualizar_migas()
        if archivo:self.abrir_archivo(archivo,confirmar=False)
        elif recuperar:QTimer.singleShot(0,self.ofrecer_recuperacion)
    def actualizar_migas(self):
        if not hasattr(self,'migas'):return
        self.migas.clear();a=self.migas.addAction('⌂ Modelo');a.triggered.connect(lambda:self.volver_nivel(0));actual=self.sesion.raiz
        for j,id in enumerate(self.sesion.ruta):
            c=next(c for c in actual.componentes if c.id==id);a=self.migas.addAction('› '+c.nombre);a.triggered.connect(lambda marcado=False,n=j+1:self.volver_nivel(n));actual=self.sesion.en_ruta(self.sesion.raiz,self.sesion.ruta[:j+1])
    def entrar_subsistema(self,id):
        self.sesion.navegar(self.sesion.ruta+[id]);self.lienzo.ajustar()
    def volver_nivel(self,n):
        self.sesion.navegar(self.sesion.ruta[:n]);self.lienzo.ajustar()
    def agrupar(self):
        nombre,ok=QInputDialog.getText(self,'Agrupar selección','Nombre del subsistema',text=self.sesion.nombre_unico('Subsistema'))
        if ok:
            try:id=self.sesion.agrupar(self.lienzo.seleccion(),nombre);self.lienzo.seleccionar([id]);self.lienzo.ajustar()
            except ValueError as e:self.aviso(str(e))
    def desagrupar(self):
        ids=self.lienzo.seleccion()
        if len(ids)==1:
            try:self.sesion.desagrupar(next(iter(ids)))
            except ValueError as e:self.aviso(str(e))
    def dock(self,titulo,widget,area):
        d=QDockWidget(titulo,self);d.setObjectName(titulo);d.setWidget(widget);d.setMinimumWidth(245);self.addDockWidget(area,d);return d
    def crear_biblioteca(self):
        panel=QWidget();v=QVBoxLayout(panel);v.setContentsMargins(10,10,10,10);self.busqueda=QLineEdit();self.busqueda.setPlaceholderText('Buscar componente…');v.addWidget(self.busqueda);self.biblioteca=Biblioteca();v.addWidget(self.biblioteca);self.busqueda.textChanged.connect(self.biblioteca.filtrar)
        self.biblioteca.itemDoubleClicked.connect(lambda i,col:self.insertar(i.data(0,Qt.UserRole)) if i.data(0,Qt.UserRole) else None)
        self.dock_biblioteca=self.dock('Biblioteca',panel,Qt.LeftDockWidgetArea)
    def crear_inspector(self):
        self.panel_inspector=QWidget();self.formulario=QFormLayout(self.panel_inspector);self.formulario.setContentsMargins(12,12,12,12);self.formulario.setSpacing(9);self.formulario.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.scroll_inspector=QScrollArea();self.scroll_inspector.setWidgetResizable(True);self.scroll_inspector.setWidget(self.panel_inspector);self.campos={};self.dock_inspector=self.dock('Propiedades',self.scroll_inspector,Qt.RightDockWidgetArea)
    def crear_problemas(self):
        self.problemas=QListWidget();self.problemas.itemClicked.connect(self.seleccionar_problema);self.dock_problemas=self.dock('Problemas',self.problemas,Qt.BottomDockWidgetArea);self.dock_problemas.setMinimumHeight(90);self.dock_problemas.resize(500,100);self.dock_problemas.hide()
    def accion(self,clave,texto,atajo,funcion,imagen=None):
        a=QAction(icono(imagen or clave),texto,self)
        if atajo:
            if atajo in ('R','M','W','F','L','Delete','Escape'):
                directo=QShortcut(QKeySequence(atajo),self.lienzo);directo.setContext(Qt.WidgetWithChildrenShortcut);directo.activated.connect(funcion);a.setToolTip(texto+' ('+atajo+')')
            else:a.setShortcut(QKeySequence(atajo));a.setShortcutContext(Qt.WindowShortcut)
        a.setToolTip(texto+(' ('+atajo+')' if atajo else ''));a.triggered.connect(funcion);self.acciones[clave]=a;return a
    def crear_acciones(self):
        self.accion('nuevo','Nuevo','Ctrl+N',self.nuevo);self.accion('abrir','Abrir…','Ctrl+O',self.abrir_dialogo);self.accion('guardar','Guardar','Ctrl+S',self.guardar)
        self.accion('guardar_como','Guardar como…','Ctrl+Shift+S',lambda:self.guardar(como=True),'guardar')
        self.accion('importar','Importar .ksim…',None,self.importar_dialogo,'abrir')
        # --- mejora/editor ---
        self.acciones['deshacer']=self.sesion.grupo.createUndoAction(self,'Deshacer');self.acciones['deshacer'].setShortcut(QKeySequence.Undo);self.acciones['deshacer'].setIcon(icono('deshacer'));self.acciones['deshacer'].setToolTip('Deshacer (Ctrl+Z)')
        self.acciones['rehacer']=self.sesion.grupo.createRedoAction(self,'Rehacer');self.acciones['rehacer'].setShortcuts([QKeySequence('Ctrl+Y'),QKeySequence('Ctrl+Shift+Z')]);self.acciones['rehacer'].setIcon(icono('rehacer'));self.acciones['rehacer'].setToolTip('Rehacer (Ctrl+Y)')
        # --- fin mejora/editor ---
        self.accion('copiar','Copiar','Ctrl+C',self.copiar);self.accion('pegar','Pegar','Ctrl+V',self.pegar);self.accion('duplicar','Duplicar','Ctrl+D',self.duplicar)
        self.accion('rotar','Rotar 90°','R',lambda:self.sesion.transformar(self.lienzo.seleccion(),'rotar'));self.accion('espejo','Espejar','M',lambda:self.sesion.transformar(self.lienzo.seleccion(),'espejo'))
        self.accion('borrar','Borrar','Delete',lambda:self.sesion.borrar(self.lienzo.seleccion()))
        self.accion('cable','Cable — clic en un puerto','W',self.modo_cable);self.accion('ajustar','Ajustar a la vista','F',self.lienzo.ajustar)
        self.accion('variables','Variables del modelo…',None,self.variables);self.accion('opciones','Opciones del solver…',None,self.opciones)
        self.accion('tema','Cambiar tema',None,lambda:self.tema(not self.oscuro));self.accion('etiqueta','Etiqueta de nodo…','L',self.etiqueta_seleccion)
        self.accion('cancelar','Cancelar cable/selección','Escape',self.cancelar,'cable')
        self.accion('agrupar','Agrupar en subsistema','Ctrl+G',self.agrupar,'duplicar');self.accion('desagrupar','Desagrupar subsistema','Ctrl+Shift+G',self.desagrupar,'duplicar')
    def crear_menus(self):
        archivo=self.menuBar().addMenu('Archivo')
        for n in ('nuevo','abrir','guardar','guardar_como','importar'):archivo.addAction(self.acciones[n])
        self.menu_recientes=archivo.addMenu('Recientes');archivo.addSeparator();salir=archivo.addAction('Salir');salir.setShortcut('Ctrl+Q');salir.triggered.connect(self.close)
        editar=self.menuBar().addMenu('Editar')
        for n in ('deshacer','rehacer','copiar','pegar','duplicar','borrar','rotar','espejo','agrupar','desagrupar'):editar.addAction(self.acciones[n])
        modelo=self.menuBar().addMenu('Modelo')
        for n in ('variables','opciones','cable','etiqueta'):modelo.addAction(self.acciones[n])
        ver=self.menuBar().addMenu('Vista');ver.addAction(self.acciones['ajustar']);ver.addAction(self.acciones['tema']);ver.addSeparator()
        for d in (self.dock_biblioteca,self.dock_inspector,self.dock_problemas):ver.addAction(d.toggleViewAction())
        barra=QToolBar('Herramientas',self);barra.setObjectName('Herramientas');barra.setIconSize(QSize(22,22));barra.setToolButtonStyle(Qt.ToolButtonIconOnly);self.addToolBar(barra)
        for n in ('nuevo','abrir','guardar','deshacer','rehacer','rotar','espejo','borrar','cable','etiqueta','ajustar','variables','opciones','tema'):barra.addAction(self.acciones[n])
        # --- mejora/api ---
        herramientas=self.menuBar().addMenu('Herramientas')
        # --- mejora/api ---
        self.menu_ayuda = self.menuBar().addMenu('Ayuda')
        atajos = self.menu_ayuda.addAction('Atajos y uso')
        atajos.triggered.connect(lambda: QMessageBox.information(
            self, 'KAPSIM · Editor',
            'Ctrl+K abre la paleta. Ctrl+F busca en el esquema.\n'
            'Ctrl+Z/Y deshace y rehace. R gira. M espeja.\n'
            'Clic en puerto para cablear. Clic en cable crea una unión. Esc cancela.\n'
            'F5 inicia la simulación. Shift+F5 la detiene.'))
        from .panel_api import ApiGUI
        self.api = ApiGUI(self, herramientas, self.menu_ayuda)
        # --- mejora/editor ---
        from .busqueda import abrir_paleta,buscar_modelo
        editar.addAction(self.accion('paleta','Paleta de comandos…','Ctrl+K',lambda:abrir_paleta(self),'ajustar'))
        editar.addAction(self.accion('buscar_modelo','Buscar en el modelo…','Ctrl+F',lambda:buscar_modelo(self),'ajustar'))
        archivo.addAction(self.accion('cerrar_documento','Cerrar documento','Ctrl+W',lambda:self.pestanas.cerrar(self.pestanas.indice),'borrar'))
        from .disposicion import instalar_disposicion
        from .anotaciones import editar_anotacion,instalar_anotaciones
        from .contextual import extender_menu
        from .exportar_esquema import instalar_exportacion
        instalar_disposicion(self,editar,ver)
        instalar_anotaciones(self,editar)
        instalar_exportacion(self,archivo)
        self.lienzo.anotacionSolicitada.connect(lambda a:editar_anotacion(self,a['tipo'],existente=a))
        self.lienzo.menuContextualSolicitado.connect(lambda m,i:extender_menu(self,m,i))
        # --- fin mejora/editor ---
    def aviso(self,texto):self.statusBar().showMessage(texto,9000)
    def titulo(self):
        nombre=self.sesion.archivo.name if self.sesion.archivo else 'Sin título';self.setWindowTitle(nombre+(' *' if not self.sesion.pila.isClean() else '')+' — KAPSIM · Editor')
        # --- mejora/editor ---
        if hasattr(self,'pestanas'):self.pestanas.actualizar()
        # --- fin mejora/editor ---
    def actualizar(self):
        # --- mejora/editor ---
        if getattr(self,'_raiz_error',None) is not self.sesion.raiz:
            self._error_motor=None
            self._raiz_error=None
        self.resaltar_errores()
        # --- fin mejora/editor ---
        self.actualizar_migas()
        # --- mejora/editor ---
        if hasattr(self,'pestanas') and (self.sesion.doc.componentes or self.sesion.archivo):
            self.pestanas.actual.inicio=False
            self.central.setCurrentIndex(0)
        # --- fin mejora/editor ---
        self.titulo();self.estado_numero.setText(f'{len(self.sesion.doc.componentes)} componentes');self.inspeccionar();self.timer_problemas.start()
    def insertar(self,tipo):
        if not tipo:return
        id=self.sesion.insertar(tipo,self.lienzo.centro());self.lienzo.seleccionar([id]);self.lienzo.setFocus()
    def modo_cable(self):self.lienzo.setFocus();self.lienzo.setCursor(Qt.CrossCursor);self.aviso('Cable: pulse un puerto para iniciar; Esc cancela.')
    def cancelar(self):self.lienzo.cancelar_cable();self.lienzo.escena.clearSelection()
    def copiar(self):
        datos=self.sesion.copiar(self.lienzo.seleccion())
        # Qt crea y conserva el contenedor nativo. Un QMimeData Python dejado
        # en el portapapeles produce doble liberación al salir en Qt 6.12/offscreen.
        QApplication.clipboard().setText('KAPSIM/1\n'+json.dumps(datos,ensure_ascii=False))
    def pegar(self):
        texto=QApplication.clipboard().text()
        if texto.startswith('KAPSIM/1\n'):
            try:
                if len(texto)>4*1024*1024:raise ValueError('La selección supera 4 MiB')
                self.lienzo.cancelar_cable();ids=self.sesion.pegar(json.loads(texto.split('\n',1)[1]));self.lienzo.seleccionar(ids)
            except (ValueError,TypeError,KeyError) as e:self.aviso(str(e))
        else:self.aviso('El portapapeles no contiene una selección KAPSIM')
    def duplicar(self):
        datos=self.sesion.copiar(self.lienzo.seleccion())
        # --- mejora/editor ---
        if datos['componentes'] or datos.get('metadatos'):
            self.lienzo.cancelar_cable()
            try:self.lienzo.seleccionar(self.sesion.pegar(datos))
            except ValueError as error:self.aviso(str(error))
        # --- fin mejora/editor ---
    def limpiar_formulario(self):
        while self.formulario.count():
            x=self.formulario.takeAt(0)
            if x.widget():x.widget().hide();x.widget().deleteLater()
        self.campos={}
    def inspeccionar(self):
        if self._actualizando:return
        self._actualizando=True
        try:
            self.limpiar_formulario();cs=[c for c in self.sesion.doc.componentes if c.id in self.lienzo.seleccion()]
            if len(cs)!=1:self.formulario.addRow(QLabel('Seleccione un componente' if not cs else f'{len(cs)} componentes seleccionados'));return
            c=cs[0];d=obtener(c.tipo);self.formulario.addRow('Tipo',QLabel(d.nombre));nombre=QLineEdit(c.nombre);nombre.setObjectName('nombre');self.campos['nombre']=nombre;self.formulario.addRow('Nombre',nombre);nombre.editingFinished.connect(lambda:self.cambiar_nombre(c.id,nombre))
            for q in d.parametros:
                if d.inspector and q.nombre not in d.inspector:continue
                valor=c.parametros.get(q.nombre,q.defecto)
                if q.tipo in ('enum','booleano'):
                    campo=QComboBox();valores=list(q.opciones) if q.tipo=='enum' else [False,True]
                    campo.addItems([str(v) for v in valores]);campo.setCurrentIndex(valores.index(valor) if valor in valores else 0)
                    campo.activated.connect(lambda ix,id=c.id,n=q.nombre,vs=valores:self.sesion.propiedad(id,n,vs[ix]))
                else:
                    campo=QLineEdit(json.dumps(valor,ensure_ascii=False) if isinstance(valor,(list,dict)) else ingenieria(valor,q.unidad,ideal=q.unidad=='ohm') if type(valor) in (float,int) and q.tipo=='real' else str(valor));campo.setProperty('texto_inicial',campo.text());campo.editingFinished.connect(lambda id=c.id,param=q,linea=campo:self.cambiar_parametro(id,param,linea))
                campo.setObjectName(q.nombre);campo.setToolTip(q.descripcion+(' · admite expresiones' if q.expresion else ''));self.campos[q.nombre]=campo
                self.formulario.addRow(q.nombre+(' ['+q.unidad+']' if q.unidad!='1' else ''),campo)
            conjunto=QPushButton('Editar parámetros en conjunto…');conjunto.clicked.connect(lambda marcado=False,id=c.id:self.parametros_conjuntos(id));self.formulario.addRow(conjunto)
            self.error_inspector=QLabel();self.error_inspector.setWordWrap(True);self.error_inspector.setStyleSheet('color:#ef6464');self.formulario.addRow(self.error_inspector)
            try:parametros(c,Expresiones(self.sesion.contexto()))
            except ValueError as e:
                texto=str(e)
                for n,w in self.campos.items():
                    if texto.startswith(c.nombre+'.'+n+':'):self.error_campo(w,texto);break

        finally:self._actualizando=False
    def error_campo(self,campo,mensaje):
        campo.setProperty('invalido',bool(mensaje));campo.style().unpolish(campo);campo.style().polish(campo);campo.setToolTip(mensaje or campo.toolTip());self.error_inspector.setText(mensaje)
    def cambiar_nombre(self,id,campo):
        if self._actualizando or not any(c.id==id for c in self.sesion.doc.componentes):return
        nombre=campo.text().strip()
        if not re.fullmatch(r'[\w.-]+',nombre) or len(nombre.encode())>40 or any(c.nombre==nombre and c.id!=id for c in self.sesion.doc.componentes):self.error_campo(campo,'Nombre vacío, duplicado o inválido');return
        try:self.sesion.propiedad(id,'nombre',nombre)
        except ValueError as e:self.error_campo(campo,str(e))
    def cambiar_parametro(self,id,q,campo):
        if self._actualizando or not any(c.id==id for c in self.sesion.doc.componentes):return
        texto=campo.text().strip()
        if texto==campo.property('texto_inicial'):return
        try:
            if q.tipo in ('texto','enum'):valor=texto
            elif q.tipo in ('vector','matriz','lista_texto'):valor=json.loads(texto)
            else:
                # --- mejora/editor ---
                texto=leer_ingenieria(texto,q.unidad) if q.tipo in ('real','entero') else texto
                # --- fin mejora/editor ---
                try:valor=json.loads(texto) if isinstance(texto,str) else texto
                except ValueError:valor=texto
            self.sesion.propiedad(id,q.nombre,valor)
        except (ValueError,TypeError) as e:self.error_campo(campo,str(e))
    def parametros_conjuntos(self,id):
        """Permite cambios acoplados de dimensiones/límites en una transacción."""
        c=next(c for c in self.sesion.doc.componentes if c.id==id);d=obtener(c.tipo)
        dialogo=QDialog(self);dialogo.setWindowTitle('Parámetros · '+c.nombre);dialogo.resize(620,520);v=QVBoxLayout(dialogo)
        v.addWidget(QLabel('Objeto JSON de parámetros; los textos numéricos pueden ser expresiones.'))
        valores={p.nombre:copy.deepcopy(c.parametros.get(p.nombre,p.defecto)) for p in d.parametros};editor=QPlainTextEdit(json.dumps(valores,ensure_ascii=False,indent=2));v.addWidget(editor)
        error=QLabel();error.setWordWrap(True);error.setStyleSheet('color:#ef6464');v.addWidget(error);botones=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(botones)
        def leer():
            if len(editor.toPlainText())>4*1024*1024:raise ValueError('Parámetros demasiado grandes')
            datos=json.loads(editor.toPlainText());candidato=copy.deepcopy(c);candidato.parametros=datos;parametros(candidato,Expresiones(self.sesion.contexto()));return datos
        def comprobar():
            try:leer();error.setText('');botones.button(QDialogButtonBox.Ok).setEnabled(True)
            except (ValueError,TypeError) as e:error.setText(str(e));botones.button(QDialogButtonBox.Ok).setEnabled(False)
        editor.textChanged.connect(comprobar);botones.accepted.connect(dialogo.accept);botones.rejected.connect(dialogo.reject);comprobar()
        if dialogo.exec()==QDialog.Accepted:
            datos=leer()
            def cambiar(doc):
                from .documento import reparar_cables
                next(x for x in doc.componentes if x.id==id).parametros=datos;reparar_cables(doc)
            self.sesion.editar('Cambiar parámetros en conjunto',cambiar)

    def validar_en_vivo(self):
        self.problemas.clear();errores=self.sesion.problemas()
        for texto,id in errores:i=QListWidgetItem('⚠ '+texto);i.setData(Qt.UserRole,id);self.problemas.addItem(i)
        # --- mejora/editor ---
        from .navegacion import diagnostico_globales
        globales=list(diagnostico_globales(self.sesion.raiz))
        for texto,u in globales:
            item=QListWidgetItem('⚠ '+texto)
            item.setData(Qt.UserRole,u.id)
            item.setData(Qt.UserRole+1,list(u.ruta))
            self.problemas.addItem(item)
        total=len(errores)+len(globales)+(self.agregar_error_motor() if self._error_motor else 0)
        if not total:self.problemas.addItem('Sin problemas de documento. La topología se comprueba al compilar en el motor.')
        self.dock_problemas.setWindowTitle(f'Problemas ({total})')
        if total:
        # --- fin mejora/editor ---
            estaba_visible=self.dock_problemas.isVisible();self.dock_problemas.show()
            if not estaba_visible:self.resizeDocks([self.dock_problemas],[120],Qt.Vertical)
        else:self.dock_problemas.hide()
    # --- mejora/editor ---
    def agregar_error_motor(self):
        texto,ubicaciones=self._error_motor
        for indice,u in enumerate(ubicaciones or [None]):
            etiqueta='Motor: '+texto+(' · '+u.texto if u and u.ruta else '') if indice==0 else '↳ '+u.texto
            item=QListWidgetItem(etiqueta)
            item.setToolTip(texto)
            if u:
                item.setData(Qt.UserRole,u.id)
                item.setData(Qt.UserRole+1,list(u.ruta))
            self.problemas.addItem(item)
        return 1

    def mostrar_error_motor(self,texto,documento=None):
        from .navegacion import inventario,localizar_error
        modelo=self.sesion.raiz
        actuales={(u.id,u.nombre):u for u,_ in inventario(modelo)}
        ubicaciones=[actuales[u.id,u.nombre] for u in localizar_error(texto,documento or modelo)
                     if (u.id,u.nombre) in actuales]
        self._raiz_error=modelo
        self._error_motor=(texto,ubicaciones)
        self.problemas.clear()
        self.agregar_error_motor()
        self.dock_problemas.show()
        self.resizeDocks([self.dock_problemas],[120],Qt.Vertical)
        self.dock_problemas.setWindowTitle('Problemas del motor')
        if ubicaciones:self.ir_a_componente(ubicaciones[0].ruta,ubicaciones[0].id)
        self.resaltar_errores()

    def resaltar_errores(self):
        escena=self.lienzo.escena
        anteriores=getattr(escena,'errores',set())
        motor=getattr(self,'_error_motor',None)
        escena.errores={u.id for u in motor[1] if u.ruta==tuple(self.sesion.ruta)} if motor else set()
        for id in anteriores | escena.errores:
            if id in escena.componentes:escena.componentes[id].update()

    def ir_a_componente(self,ruta,id):
        if list(ruta)!=self.sesion.ruta:
            try:self.sesion.navegar(ruta)
            except StopIteration:return
            self.lienzo.ajustar()
        item=self.lienzo.escena.componentes.get(id)
        if item:
            self.lienzo.seleccionar([id])
            self.lienzo.ensureVisible(item,80,80)

    def seleccionar_problema(self,item):
        id=item.data(Qt.UserRole)
        if id:
            ruta=item.data(Qt.UserRole+1)
            self.ir_a_componente(self.sesion.ruta if ruta is None else ruta,id)
    # --- fin mejora/editor ---
    def etiqueta(self,extremo):
        dom=dominio_extremo(self.sesion.doc,extremo) or 'electrico';nombre,ok=QInputDialog.getText(self,'Etiqueta de nodo','Nombre de red ('+dom+', local; global:nombre para alcance global)')
        if ok and nombre:
            try:
                alcance='global' if nombre.startswith('global:') else 'local';nombre=nombre.removeprefix('global:')
                self.sesion.editar('Etiqueta de nodo',lambda d:d.etiquetas.append(Etiqueta(nombre,copy.deepcopy(extremo),dom,nombre in ('g','GND','ref'),alcance)))
            except ValueError as e:self.aviso(str(e))
    def etiqueta_seleccion(self):
        cs=[c for c in self.sesion.doc.componentes if c.id in self.lienzo.seleccion()]
        if len(cs)==1:
            from .documento import puertos
            qs=puertos(cs[0],self.sesion.doc)
            if qs:self.etiqueta({'componente':cs[0].id,'puerto':qs[0].nombre})
        else:self.aviso('Seleccione un componente o pulse con botón derecho sobre un puerto.')
    # --- mejora/editor ---
    def confirmar_cambios(self,pagina=None):
        pagina=pagina or self.pestanas.actual
        if pagina.estado.pila.isClean():return True
        r=QMessageBox.question(self,'Cambios sin guardar',f'¿Guardar los cambios de «{pagina.nombre}»?',QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel,QMessageBox.Save)
        if r==QMessageBox.Cancel:return False
        if r==QMessageBox.Save:return self.guardar(pagina=pagina)
        return True
    def nuevo(self):
        if self.pestanas.preparar_apertura():
            self.lienzo.cancelar_cable();self.sesion.establecer(Documento());self.lienzo.centerOn(0,0);self.central.setCurrentIndex(0)
    # --- fin mejora/editor ---
    def abrir_dialogo(self):
        ruta,_=QFileDialog.getOpenFileName(self,'Abrir esquema',str(self.sesion.archivo.parent if self.sesion.archivo else Path.cwd()),'KAPSIM (*.kapsim);;Netlist (*.ksim)',options=QFileDialog.DontUseNativeDialog)
        if ruta:self.abrir_archivo(ruta)
    def importar_dialogo(self):
        ruta,_=QFileDialog.getOpenFileName(self,'Importar netlist',str(Path.cwd()),'Netlist (*.ksim)',options=QFileDialog.DontUseNativeDialog)
        if ruta:self.abrir_archivo(ruta)
    def abrir_archivo(self,ruta,confirmar=True):
        try:
            # --- mejora/editor ---
            p=Path(ruta).resolve();m=importar(p) if p.suffix.lower()=='.ksim' else None;doc=m.documento if m else Documento.cargar(p)
            self.validar_geometria(doc)
            if confirmar and not self.pestanas.preparar_apertura(p if not m else None):
                return self.sesion.archivo==p
            self.pestanas.actual.inicio=False
            self.lienzo.cancelar_cable();self.sesion.establecer(doc,None if m else p);self.agregar_reciente(p);self.lienzo.ajustar()
            self.central.setCurrentIndex(0)
            # --- fin mejora/editor ---
            if m:self.sesion.pila.resetClean()
            return True
        except (ValueError,KeyError,TypeError,OSError) as e:QMessageBox.critical(self,'No se pudo abrir',str(e));return False
    def validar_geometria(self,doc):validar_para_editor(doc)
    # --- mejora/editor ---
    def guardar(self,como=False,*,pagina=None):
        pagina=pagina or self.pestanas.actual
        p=pagina.estado.archivo
        if como or p is None:
            ruta,_=QFileDialog.getSaveFileName(self,'Guardar esquema',str(p or Path.cwd()/'esquema.kapsim'),'KAPSIM (*.kapsim)',options=QFileDialog.DontUseNativeDialog)
            if not ruta:return False
            p=Path(ruta)
            if p.suffix.lower()!='.kapsim':p=p.with_suffix('.kapsim')
        return self.guardar_en(p,pagina=pagina)
    def guardar_en(self,ruta,*,pagina=None):
        pagina=pagina or self.pestanas.actual
        ruta=Path(ruta).resolve()
        if any(p is not pagina and p.estado.archivo and p.estado.archivo.resolve()==ruta for p in self.pestanas.paginas):
            self.aviso('Este archivo ya está abierto en otra pestaña.')
            return False
        estado=pagina.estado
        try:guardar_borrador(estado.raiz,ruta);estado.archivo=ruta;estado.pila.setClean();self.agregar_reciente(ruta);self.titulo();self.aviso('Esquema guardado');return True
        except (OSError,ValueError) as e:QMessageBox.critical(self,'No se pudo guardar',str(e));return False
    # --- fin mejora/editor ---
    def agregar_reciente(self,p):
        recientes=self.preferencias.value('recientes',[],type=list);s=str(Path(p).resolve());recientes=[s]+[x for x in recientes if x!=s];self.preferencias.setValue('recientes',recientes[:8]);self.cargar_recientes()
    def cargar_recientes(self):
        self.menu_recientes.clear()
        for p in self.preferencias.value('recientes',[],type=list):a=self.menu_recientes.addAction(str(p));a.triggered.connect(lambda marcado=False,ruta=p:self.abrir_archivo(ruta))
    # --- mejora/editor ---
    @property
    def archivo_recuperacion(self):
        return self.pestanas.ruta_recuperacion(self.pestanas.actual)
    def autoguardar(self):
        for p in self.pestanas.paginas:
            estado=p.estado
            if estado.pila.isClean():continue
            try:
                d=Documento.desde_dict(estado.raiz.a_dict());d.metadatos['_recuperacion']={'archivo':str(estado.archivo or ''),'fecha':datetime.now(timezone.utc).isoformat()};guardar_borrador(d,self.pestanas.ruta_recuperacion(p));self.aviso('Copia de recuperación actualizada')
            except (OSError,ValueError) as e:self.aviso('No se pudo autoguardar: '+str(e))
    # --- fin mejora/editor ---
    def ofrecer_recuperacion(self):
        archivos=sorted((p for p in self.recuperacion.glob('*.kapsim') if p!=self.archivo_recuperacion),key=lambda p:p.stat().st_mtime,reverse=True)
        if archivos and QMessageBox.question(self,'Recuperar esquema','Hay una copia de recuperación. ¿Abrir la más reciente?',QMessageBox.Yes|QMessageBox.No)==QMessageBox.Yes:
            try:d=Documento.cargar(archivos[0]);self.validar_geometria(d);meta=d.metadatos.pop('_recuperacion',{});self.sesion.establecer(d,meta.get('archivo') or None);self.sesion.pila.resetClean();self.lienzo.ajustar()
            except (OSError,ValueError) as e:self.aviso(str(e))
    def variables(self):
        dialogo=QDialog(self);dialogo.setWindowTitle('Variables del modelo');dialogo.resize(570,420);v=QVBoxLayout(dialogo);v.addWidget(QLabel('Una variable por línea: k = 2 · Se admiten referencias y funciones seguras.'))
        editor=QPlainTextEdit('\n'.join(k+' = '+str(x) for k,x in self.sesion.doc.variables.items()));v.addWidget(editor);error=QLabel();error.setWordWrap(True);error.setStyleSheet('color:#ef6464');v.addWidget(error);botones=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(botones)
        def leer():
            datos={}
            for ln,linea in enumerate(editor.toPlainText().splitlines(),1):
                linea=linea.split('#',1)[0].strip()
                if not linea:continue
                if '=' not in linea:raise ValueError(f'Línea {ln}: falta =')
                k,x=(s.strip() for s in linea.split('=',1))
                if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',k) or k in ('pi','e','sqrt','sin','cos','exp','log') or k in datos:raise ValueError(f'Línea {ln}: nombre inválido o duplicado')
                datos[k]=x
            e=Expresiones(datos)
            for k in datos:e.variable(k)
            return datos
        def comprobar():
            try:leer();error.setText('');botones.button(QDialogButtonBox.Ok).setEnabled(True);editor.setProperty('invalido',False)
            except ValueError as e:error.setText(str(e));botones.button(QDialogButtonBox.Ok).setEnabled(False);editor.setProperty('invalido',True)
            editor.style().unpolish(editor);editor.style().polish(editor)
        editor.textChanged.connect(comprobar);botones.accepted.connect(dialogo.accept);botones.rejected.connect(dialogo.reject);comprobar()
        if dialogo.exec()==QDialog.Accepted:self.sesion.editar('Editar variables',lambda d:setattr(d,'variables',leer()))
    def opciones(self):
        dialogo=QDialog(self);dialogo.setWindowTitle('Opciones del solver');v=QVBoxLayout(dialogo);form=QFormLayout();v.addLayout(form);op=self.sesion.doc.solver;campos={}
        metodo=QComboBox();metodo.addItems(['trapezoidal','euler']);metodo.setCurrentText(op.get('metodo','trapezoidal'));form.addRow('Método',metodo);adapt=QCheckBox('Control adaptativo del paso');adapt.setChecked(bool(op.get('adaptativo',1)));form.addRow(adapt)
        for n,defecto,unidad in [('tiempo_final',.01,'s'),('paso_max',1e-4,'s'),('paso_min',1e-13,'s'),('rtol',1e-5,'1'),('atol_potencial',1e-7,'V / rad/s'),('atol_flujo',1e-9,'A / Nm'),('atol_estado',1e-8,'SI'),('tolerancia_evento',1e-11,'s')]:
            campo=QLineEdit(str(op.get(n,defecto)));campos[n]=campo;form.addRow(n+' ['+unidad+']',campo)
        error=QLabel();error.setWordWrap(True);error.setStyleSheet('color:#ef6464');v.addWidget(error);b=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(b)
        def leer():
            d=dict(op);d.update(metodo=metodo.currentText(),adaptativo=int(adapt.isChecked()));e=Expresiones(self.sesion.contexto())
            for k,w in campos.items():
                d[k]=e.evaluar(w.text())
                if d[k]<=0:raise ValueError(k+': debe ser positivo')
            if d['paso_min']>d['paso_max']:raise ValueError('paso_min supera paso_max')
            validar(Documento(solver=d));return d
        def aceptar():
            try:leer();dialogo.accept()
            except ValueError as e:error.setText(str(e))
        b.accepted.connect(aceptar);b.rejected.connect(dialogo.reject)
        if dialogo.exec()==QDialog.Accepted:self.sesion.editar('Cambiar solver',lambda d:setattr(d,'solver',leer()))
    def tema(self,oscuro):
        cambio=aplicar_tema(QApplication.instance(),oscuro)
        if cambio:
            for ventana in QApplication.topLevelWidgets():
                if isinstance(ventana,Ventana) and hasattr(ventana,'lienzo'):ventana._tema_local(oscuro)
        else:self._tema_local(oscuro)
    def _tema_local(self,oscuro):
        self.oscuro=oscuro;self.lienzo.escena.oscuro=oscuro;self.lienzo.escena.fondo='#111827' if oscuro else '#f3f6fa';self.lienzo.resetCachedContent();self.lienzo.escena.update();self.preferencias.setValue('oscuro',oscuro)
        from PySide6.QtGui import QColor,QBrush,QPen
        for item in self.lienzo.escena.items():
            item.update()
            if item.data(2)=='auto':item.setBrush(QBrush(QColor('#e5edf7' if oscuro else '#24334a')))
            elif item.data(2)=='auto_linea':item.setPen(QPen(QColor('#e5edf7' if oscuro else '#24334a'),1.8))
        if hasattr(self, 'lista_ejemplos'):
            from .inicio import actualizar_miniaturas
            actualizar_miniaturas(self.lista_ejemplos, oscuro)
        if hasattr(self,'simulacion'):self.simulacion.tema(oscuro)
    def close(self):
        # close es idempotente incluso después de la destrucción diferida de Qt.
        import shiboken6
        return super().close() if shiboken6.isValid(self) else True
    def deleteLater(self):
        import shiboken6
        if shiboken6.isValid(self):super().deleteLater()
    def closeEvent(self,e):
        if not self.api.cierre_pendiente and not self._cerrar_sin_preguntar:
            if not all(self.confirmar_cambios(p) for p in self.pestanas.paginas):
                e.ignore()
                return
        if self.api.preparar_cierre():
            e.ignore()
            return
        self.timer_guardado.stop();self.timer_problemas.stop();self.lienzo.cancelar_cable()
        if hasattr(self,'simulacion'):self.simulacion.cerrar()
        self.preferencias.setValue('geometria',self.saveGeometry());self.preferencias.setValue('estado_docks',self.saveState());self.preferencias.sync()
        # --- mejora/editor ---
        for p in self.pestanas.paginas:self.pestanas.ruta_recuperacion(p).unlink(missing_ok=True)
        # --- fin mejora/editor ---
        e.accept()
