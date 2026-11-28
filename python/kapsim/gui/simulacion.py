"""Coordinación Qt del servicio de procesos, sin cargar la DLL en la ventana."""
from pathlib import Path
import re,time,threading,copy
# --- mejora/osciloscopio ---
from .osciloscopio_flujo import FlujoOsciloscopio,etiquetas_unicas
# --- fin mejora/osciloscopio ---
from PySide6.QtCore import QObject,QTimer,Qt,QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QProgressBar,QLabel,QToolBar,QInputDialog,QListWidgetItem,QMessageBox,QDialog,QVBoxLayout,QFormLayout,QLineEdit,QDialogButtonBox,QDockWidget
from ..servicio import Gestor,TERMINALES
from ..modelo.documento import Documento,validar,extraer_nodos
from ..modelo import Modelo
from ..catalogo import obtener
from .tema import icono
from .osciloscopio import Osciloscopio,paneles_documento

class SimulacionGUI(QObject):
 def __init__(self,ventana):
  super().__init__(ventana);self.w=ventana;self.gestor=None;self.ids=[];self.resultados=[];self.ventanas=[];self.docks=[];self.documento=None;self.t0=0;self.timer=QTimer(self);self.timer.setInterval(50);self.timer.timeout.connect(self.consultar);ventana.sesion.cambiado.connect(self.sincronizar_config)
  barra=QToolBar('Simulación',ventana);barra.setObjectName('Simulación');barra.setToolButtonStyle(Qt.ToolButtonTextBesideIcon);ventana.addToolBar(barra)
  self.ejecutar=barra.addAction(icono('simular'),'Simular');self.ejecutar.setShortcut('F5');self.ejecutar.setToolTip('Simular (F5) · proceso aislado');self.ejecutar.triggered.connect(self.iniciar);barra.widgetForAction(self.ejecutar).setObjectName('SimularDestacado')
  self.detener=barra.addAction(icono('detener'),'Detener');self.detener.setShortcut('Shift+F5');self.detener.setToolTip('Detener (Shift+F5)');self.detener.setEnabled(False);self.detener.triggered.connect(self.cancelar)
  self.barrido=barra.addAction(icono('barrido'),'Barrido…');self.barrido.triggered.connect(self.dialogo_barrido);self.abrir=barra.addAction(icono('osciloscopio'),'Osciloscopio');self.abrir.triggered.connect(self.mostrar)
  for accion in (self.barrido,self.abrir):barra.widgetForAction(accion).setToolButtonStyle(Qt.ToolButtonIconOnly);accion.setToolTip(accion.text())
  self.progreso=QProgressBar();self.progreso.setRange(0,1000);self.progreso.setMaximumWidth(180);self.reloj=QLabel('Listo');ventana.statusBar().addPermanentWidget(self.reloj);ventana.statusBar().addPermanentWidget(self.progreso);self.progreso.hide();self.muestra=QLabel();self.muestra.setToolTip('Última muestra de progreso; las curvas completas se presentan al terminar.');ventana.statusBar().addWidget(self.muestra)
  menu=ventana.menuBar().addMenu('Simulación');menu.addActions([self.ejecutar,self.detener,self.barrido,self.abrir])
  ayuda=ventana.menuBar().addMenu('Documentación');docs=next((p/'docs' for p in Path(__file__).resolve().parents if (p/'docs/GUIA_USUARIO.md').exists()),Path(__file__).resolve().parents[1]/'docs');a=ayuda.addAction('Guía de usuario');a.triggered.connect(lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(docs/'GUIA_USUARIO.md'))))
  a=ayuda.addAction('Acerca de KAPSIM');a.triggered.connect(self.acerca)
 def acerca(self):
  from kapsim import __version__
  QMessageBox.about(self.w,'Acerca de KAPSIM','KAPSIM '+__version__+'\nSimulador de potencia, máquinas y control.\nC99 + Qt · cálculo en procesos aislados.')
 def iniciar(self,marcado=False,documentos=None,etiquetas=None):
  if self.ids:return
  try:
   self.w._error_motor=None;self.w.validar_en_vivo()
   # --- mejora/osciloscopio ---
   self.documento=Documento.desde_dict(self.w.sesion.raiz.a_dict());validar(self.documento)
   self._anterior=getattr(self,'_ultima_completa',[])
   self.preview=None;self._ultimo_dibujo=0.
   # --- fin mejora/osciloscopio ---
   docs=documentos or [self.documento]
   if self.gestor is None:self.gestor=Gestor(self.w.ruta_config/'simulaciones',simultaneas=2,max_duracion=300)
   # --- mejora/osciloscopio ---
   nombres=etiquetas if etiquetas is not None else (['Simulación'] if len(docs)==1 else [f'Corrida {n+1}' for n in range(len(docs))])
   if len(nombres)!=len(docs):raise ValueError('Cada corrida debe tener una etiqueta.')
   self.ids=self.gestor.crear_lote(docs)
   self.etiquetas=etiquetas_unicas(nombres)
   self._flujo=FlujoOsciloscopio(self.gestor,self.ids,self.etiquetas,docs)
   self.t0=time.monotonic();self.resultados=[];self.w.lienzo.escena.errores=set();self.w.lienzo.escena.update();self.timer.start();self.ejecutar.setEnabled(False);self.detener.setEnabled(True);self.progreso.show();self.reloj.setText('Iniciando trabajador…')
   # --- fin mejora/osciloscopio ---
  except (ValueError,RuntimeError,OSError) as e:self.error(str(e))
 def consultar(self):
  if not self.ids:return
  estados=[self.gestor.estado(i) for i in self.ids];self.progreso.setValue(int(1000*sum(s['progreso'] for s in estados)/len(estados)));sim=max(s.get('t',0) for s in estados)
  self.reloj.setText(f't = {sim:.6g} s · pared {time.monotonic()-self.t0:.2f} s')
  for estado in estados:
   pares=list(zip(estado.get('senales',[]),estado.get('muestras',[])))
   visibles=[(n,v) for n,v in pares if n not in ('t','lado') and not n.endswith((':g',':ref'))]
   if visibles:self.muestra.setText(f'{visibles[0][0]} = {visibles[0][1]:.6g}')
  # --- mejora/osciloscopio ---
  terminado=all(s['estado'] in TERMINALES for s in estados)
  exitoso=terminado and all(s['estado']=='completada' for s in estados)
  if not exitoso and (terminado or time.monotonic()-self._ultimo_dibujo>=.25):
   self._actualizar_preview(estados);self._ultimo_dibujo=time.monotonic()
  if not terminado:return
  # --- fin mejora/osciloscopio ---
  ids=self.ids;self.ids=[];self.timer.stop();self.ejecutar.setEnabled(True);self.detener.setEnabled(False)
  if all(s['estado']=='completada' for s in estados):
   self.resultados=[(et,self.gestor.resultado(i)) for et,i in zip(self.etiquetas,ids)]
   for (_,res),id in zip(self.resultados,ids):res.documento=Documento.desde_dict(self.gestor.trabajos[id]['documento'])
   # --- mejora/osciloscopio ---
   self._ultima_completa=self.resultados
   self._flujo=None
   # --- fin mejora/osciloscopio ---
   self.reloj.setText(f'Completada · {time.monotonic()-self.t0:.2f} s')
   if getattr(self,'preview',None):self.preview.actualizar_resultados(self.resultados);self.preview_dock.setWindowTitle('Osciloscopio · resultado completo')
   else:self.mostrar()
  else:
   e=next((s for s in estados if s['estado']!='completada'),estados[0]);self.reloj.setText(e['estado']);
   # --- mejora/osciloscopio ---
   self._flujo=None
   if getattr(self,'preview',None):
    self.preview_dock.setWindowTitle(self.preview_dock.windowTitle().split(' · ')[0]+' · '+e['estado'])
   # --- fin mejora/osciloscopio ---
   if e['estado']!='cancelada':self.error(e.get('error') or e['estado'],del_motor=True)
 # --- mejora/osciloscopio ---
 def _actualizar_preview(self,estados):
  rs=self._flujo.actualizar(estados)
  if rs is None:return
  if self.preview is None:
   v=Osciloscopio(rs,self.documento,oscuro=self.w.oscuro,parent=self.w,anterior=self._anterior)
   v.configuracionCambiada.connect(lambda ps:self.guardar_paneles(ps,v.rutas_paneles));self.ventanas.append(v)
   dock=QDockWidget('Vista parcial · en curso',self.w);dock.setObjectName('Flujo'+self.ids[0])
   v.setWindowFlags(Qt.Widget);dock.setWidget(v);self.w.addDockWidget(Qt.BottomDockWidgetArea,dock)
   dock.setFloating(True);dock.resize(1100,650);self.docks.append(dock)
   self.preview=v;self.preview_dock=dock;dock.show();v.show()
  else:self.preview.actualizar_resultados(rs)
  etiqueta='Vista parcial' if len(self.ids)==1 else f'Vista parcial de barrido · {len(rs)}/{len(self.ids)} series'
  if self._flujo.recortado:etiqueta+=f' · últimas {self._flujo.max_filas:,} filas por serie'.replace(',',' ')
  self.preview_dock.setWindowTitle(etiqueta)
 # --- fin mejora/osciloscopio ---
 def cancelar(self):
  if not self.ids:return
  gestor=self.gestor;ids=list(self.ids);self.detener.setEnabled(False);self.reloj.setText('Deteniendo…')
  def detener():
   for id in ids:gestor.cancelar(id)
  threading.Thread(target=detener,daemon=True).start()
 def error(self,texto,del_motor=False):
  w=self.w;w.problemas.clear();ids=[]
  ids_simulados={c.id for c in self.documento.componentes} if del_motor and self.documento else None
  for c in w.sesion.doc.componentes:
   if ids_simulados is not None and c.id not in ids_simulados:continue
   if re.search(r'(?<![\w.])'+re.escape(c.nombre)+r'(?:\.(?:canal|diodo))?(?![\w.])',texto):ids.append(c.id)
  w._error_motor=(texto,ids)
  item=QListWidgetItem('Motor: '+texto);item.setData(Qt.UserRole,ids[0] if ids else None);w.problemas.addItem(item);w.dock_problemas.show();w.resizeDocks([w.dock_problemas],[120],Qt.Vertical);w.dock_problemas.setWindowTitle('Problemas del motor');w.lienzo.escena.errores=set(ids)
  for id in ids:w.lienzo.escena.componentes[id].update()
  if ids:w.lienzo.seleccionar(ids);w.lienzo.ensureVisible(w.lienzo.escena.componentes[ids[0]])
 def mostrar(self):
  if not self.resultados:self.w.aviso('Ejecute una simulación para abrir resultados.');return
  # --- mejora/osciloscopio ---
  v=Osciloscopio(self.resultados,self.documento,oscuro=self.w.oscuro,parent=self.w,anterior=getattr(self,'_anterior',[]))
  v.configuracionCambiada.connect(lambda ps:self.guardar_paneles(ps,v.rutas_paneles))
  self.ventanas.append(v);dock=QDockWidget('Osciloscopio',self.w);dock.setObjectName('Osciloscopio'+str(len(self.docks)));v.setWindowFlags(Qt.Widget);dock.setWidget(v);self.w.addDockWidget(Qt.BottomDockWidgetArea,dock);dock.setFloating(True);dock.resize(1100,650);self.docks.append(dock);dock.show();v.show()
 def guardar_paneles(self,ps,rutas=((),)):
  from .osciloscopio import paneles_por_nivel
  niveles=paneles_por_nivel(ps,rutas)
  def guardar(d):
   for ruta,paneles in niveles.items():
    try:nivel=self.w.sesion.en_ruta(d,ruta)
    except StopIteration:continue
    nivel.osciloscopios=paneles
  self.w.sesion.editar('Configurar osciloscopios',guardar,raiz=True)
  # --- fin mejora/osciloscopio ---
 def sincronizar_config(self):
  if not self.resultados:return
  # --- mejora/osciloscopio ---
  try:ps=paneles_documento(self.w.sesion.raiz,con_origen=True)
  except (ValueError,KeyError):return
  # --- fin mejora/osciloscopio ---
  from .osciloscopio import senal
  for v in self.ventanas:
   if v.resultados is not self.resultados or ps==v.paneles:continue
   try:
    for p in ps:
     for n in p['senales']:senal(self.resultados[0][1],v.doc,n)
   except (ValueError,KeyError,StopIteration):continue
   if ps:v.paneles=copy.deepcopy(ps);v.pintar_paneles();v.tema(self.w.oscuro)
 def sonda(self,id):
  doc=self.w.sesion.doc;c=next((c for c in doc.componentes if c.id==id),None);opciones=[]
  try:
   _,nets,mapa=validar(doc)
   if c:
    d=obtener(c.tipo)
    if d.constructor=='referencia':opciones=['v:'+mapa[c.id+'.p']['nombre']]
    elif d.constructor=='maquina':opciones=['y:'+c.nombre+'.'+x for x in ('par','velocidad','id','iq')]
    elif any(q.dominio=='rotacional' for q in d.puertos):opciones=['w@'+c.nombre]+(['T@'+c.nombre] if c.tipo in ('friccion','velocidad') else [])
    elif any(q.dominio=='electrico' for q in d.puertos):opciones=['v@'+c.nombre]+(['i@'+c.nombre] if c.tipo in ('R','L','V','interruptor','diodo','shockley','scr','mosfet','igbt','igbt_canal','amperimetro') else [])
    else:opciones=['y:'+c.nombre]
   else:
    cable=next(c for c in doc.cables if c.id==id);e=cable.desde;k=e.get('componente','')+'.'+e.get('puerto','') if 'componente' in e else 'union:'+e['union'];net=mapa[k]
    if net['driver']:
     origen,q=net['driver'];opciones=['y:'+origen.nombre+('.'+q.nombre if obtener(origen.tipo).constructor=='maquina' else '')]
    else:opciones=['v:'+net['nombre']]
   elegido,ok=QInputDialog.getItem(self.w,'Agregar sonda','Señal',opciones,0,False)
   if ok:
    self.w.sesion.editar('Agregar sonda',lambda d:d.osciloscopios.append({'nombre':elegido,'senales':[elegido]}));self.w.aviso('Sonda guardada; se abrirá después de simular.')
  except (ValueError,StopIteration,KeyError) as e:self.error(str(e))
 def dialogo_barrido(self):
  dialogo=QDialog(self.w);dialogo.setWindowTitle('Barrido de parámetros');v=QVBoxLayout(dialogo);form=QFormLayout();v.addLayout(form);param=QLineEdit('');valores=QLineEdit('1, 2, 3');form.addRow('Componente.parámetro',param);form.addRow('Valores SI separados por coma',valores);error=QLabel();v.addWidget(error);botones=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(botones);botones.rejected.connect(dialogo.reject)
  def aceptar():
   try:
    from ..modelo.expresiones import Expresiones
    xs=[Expresiones(self.w.sesion.doc.variables).evaluar(x.strip()) for x in valores.text().split(',')];self.iniciar_barrido(param.text(),xs);dialogo.accept()
   except (ValueError,KeyError) as e:error.setText(str(e))
  botones.accepted.connect(aceptar);dialogo.exec()
 def iniciar_barrido(self,parametro,valores):
  if not 1<=len(valores)<=32:raise ValueError('Use entre 1 y 32 valores')
  docs=[]
  for x in valores:
   m=Modelo(Documento.desde_dict(self.w.sesion.raiz.a_dict()));m.parametro(parametro,x);m.validar();docs.append(m.documento)
  self.iniciar(documentos=docs,etiquetas=[parametro+'='+str(x) for x in valores])
 def tema(self,oscuro):
  for v in self.ventanas:v.tema(oscuro)
 def cerrar(self):
  self.timer.stop()
  if self.gestor:self.gestor.cerrar();self.gestor=None
  for v in self.ventanas:v.close()
