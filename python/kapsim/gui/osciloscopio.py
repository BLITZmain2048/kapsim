"""Osciloscopios de resultados: malla completa para medidas, min/max para dibujo."""
from pathlib import Path
import copy
import math,numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt,Signal,QEvent,QEvent
from PySide6.QtWidgets import QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QFileDialog,QComboBox,QDialog,QPlainTextEdit,QDialogButtonBox
from ..servicio import decimar
from ..resultado import Resultado
from ..modelo.documento import extraer_nodos,parametros,validar
from ..catalogo import obtener
from ..modelo.expresiones import Expresiones
from .unidades import ingenieria

COLORES=['#14b8a6','#f59e0b','#8b5cf6','#ef4444','#3b82f6','#ec4899']

def medir(t,y,inicio=None,fin=None):
 """Media/RMS ponderados en tiempo y extremos de la ventana visible."""
 t=np.asarray(t);y=np.asarray(y);a=max(t[0],inicio if inicio is not None else t[0]);b=min(t[-1],fin if fin is not None else t[-1])
 if b<=a:return dict(media=float(y[-1]),rms=abs(float(y[-1])),min=float(y[-1]),max=float(y[-1]),pico=abs(float(y[-1])))
 m=(t>a)&(t<b);tt=np.r_[a,t[m],b];yy=np.r_[np.interp(a,t,y),y[m],np.interp(b,t,y)];dt=np.diff(tt)
 media=np.sum(dt*(yy[:-1]+yy[1:])/2)/(b-a);cuadrado=np.sum(dt*(yy[:-1]**2+yy[:-1]*yy[1:]+yy[1:]**2)/3)/(b-a)
 return dict(media=float(media),rms=math.sqrt(max(0,float(cuadrado))),min=float(yy.min()),max=float(yy.max()),pico=float(abs(yy).max()))

def senal(res,doc,nombre):
 if nombre in res.nombres:return res[nombre],res.unidades.get(nombre,'SI')
 if nombre.startswith('v:'):
  _,nets,_=validar(doc);net=next((x for x in nets if x['nombre']==nombre[2:]),None)
  if net and net['referencia']:return np.zeros_like(res.t),'rad/s' if net['dominio']=='rotacional' else 'V'
 from ..modelo.jerarquia import aplanar
 doc=aplanar(doc)
 if nombre.startswith(('v@','i@','w@','T@')):
  pref,n=nombre.split('@',1);c=next(c for c in doc.componentes if c.nombre==n);ps,nets,mapa=validar(doc)
  ports=[q for q in obtener(c.tipo).puertos_activos(ps[c.id]) if q.dominio!='senal']
  def potencial(puerto):
   net=mapa[c.id+'.'+puerto.nombre]
   return np.zeros_like(res.t) if net['referencia'] else res['v:'+net['nombre']]
  va,vb=potencial(ports[0]),potencial(ports[1])
  if pref in ('v','w'):return va-vb,'V' if pref=='v' else 'rad/s'
  if 'i:'+n in res.nombres:return res['i:'+n],'A' if pref=='i' else 'Nm'
  if c.tipo in ('mosfet','igbt'):return res['i:'+n+'.canal']-res['i:'+n+'.diodo'],'A'
  if c.tipo in ('R','friccion'):return (va-vb)/ps[c.id]['R'] if c.tipo=='R' else (va-vb)*ps[c.id]['B'],'A' if c.tipo=='R' else 'Nm'
 raise ValueError('Señal no disponible: '+nombre)

def paneles_documento(doc):
 from ..modelo.documento import validar
 from ..catalogo import obtener
 from ..modelo.jerarquia import aplanar
 doc=aplanar(doc)
 _,nets,_=validar(doc);paneles=[dict(p) for p in doc.osciloscopios]
 for c in doc.componentes:
  if c.tipo!='osciloscopio':continue
  ss=[]
  for net in nets:
   if net['driver'] and any(x.id==c.id for x,q in net['puertos']):
    origen,puerto=net['driver'];ss.append('y:'+origen.nombre+('.'+puerto.nombre if obtener(origen.tipo).constructor=='maquina' else ''))
  if ss and not any(p.get('componente_scope')==c.id for p in paneles):paneles.append({'nombre':c.nombre,'senales':ss,'componente_scope':c.id})
 return paneles


def nombre_visible(n):
 """Nombre de ingeniería, independiente del identificador persistente de columna."""
 if n.startswith('y:'):
  cuerpo=n[2:];base,_,canal=cuerpo.rpartition('.')
  nombres={'velocidad':'Velocidad','par':'Par','angulo_electrico':'Ángulo eléctrico','id':'Corriente d','iq':'Corriente q','ia':'Corriente a','ib':'Corriente b','ic':'Corriente c','energia':'Energía','perdidas':'Pérdidas','psi_d':'Flujo d','psi_q':'Flujo q','hall_a':'Hall a','hall_b':'Hall b','hall_c':'Hall c'}
  if canal in nombres:return nombres[canal]+' '+base
  return 'Salida '+cuerpo
 for pref,nombre in [('v:','Tensión'),('i:','Corriente'),('i2:','Corriente secundaria'),('v@','Tensión'),('i@','Corriente'),('w@','Velocidad'),('T@','Par'),('x:','Estado')]:
  if n.startswith(pref):return nombre+' '+n[len(pref):]
 return n

class Osciloscopio(QMainWindow):
 configuracionCambiada=Signal(list)
 def __init__(self,resultados,doc,paneles=None,oscuro=True,parent=None):
  super().__init__(parent);self.setAttribute(Qt.WA_DeleteOnClose,False);self.resize(1150,760);self.setWindowTitle('KAPSIM · Osciloscopio');self.resultados=resultados if isinstance(resultados,list) else [('Simulación',resultados)];self.doc=doc;self.oscuro=oscuro;self.paneles=paneles or paneles_documento(doc);self.trazas=[];self.plots=[];self.cursores=[];self._manual=False;self._cursores_manuales=any('cursores' in p for p in self.paneles);self.setAcceptDrops(True)
  if not self.paneles:
   res=self.resultados[0][1];self.paneles=[{'nombre':'Resultados','senales':[n for n in res.nombres if n not in ('t','lado')][:3]}]
  central=QWidget();v=QVBoxLayout(central);self.setCentralWidget(central);barra=QHBoxLayout();v.addLayout(barra)
  for texto,fn in [('Autoescala',self.autoescala),('Exportar PNG',self.exportar_png),('Exportar CSV',self.exportar_csv),('Configurar paneles…',self.configurar)]:b=QPushButton(texto);b.clicked.connect(fn);barra.addWidget(b)
  self.seleccion=QComboBox();barra.addWidget(self.seleccion,1);self.lectura=QLabel();self.lectura.setWordWrap(True);v.addWidget(self.lectura)
  self.grafica=pg.GraphicsLayoutWidget();self.grafica.viewport().setAcceptDrops(True);self.grafica.viewport().installEventFilter(self);v.addWidget(self.grafica,1);self.medidas=QLabel();self.medidas.setWordWrap(True);v.addWidget(self.medidas)
  self.seleccion.currentIndexChanged.connect(self.actualizar_medidas)
  self.pintar_paneles();self.tema(oscuro)
 def pintar_paneles(self):
  self.trazas=[];self.curvas=[];self._panel_de_traza=[];self._auto_y=[];self._escalando=False;self.plots=[];self.cursores=[];self.grafica.clear();self.seleccion.clear();self.faltantes=[]
  indice=0
  claves=sorted({(etiqueta,n) for etiqueta,res in self.resultados for p in self.paneles for n in p['senales']});colores={k:COLORES[i%len(COLORES)] for i,k in enumerate(claves)}
  for j,panel in enumerate(self.paneles):
   plot=self.grafica.addPlot(row=j,col=0,title=panel['nombre']);plot.addLegend();plot.setLabel('bottom','Tiempo',units='s');plot.showGrid(x=True,y=True,alpha=.18)
   if self.plots:plot.setXLink(self.plots[0])
   self.plots.append(plot);self._auto_y.append(bool(panel.get('auto_y','rango_y' not in panel)))
   unidades=set()
   for etiqueta,res in self.resultados:
    for n in panel['senales']:
     try:y,u=senal(res,getattr(res,'documento',self.doc),n)
     except (ValueError,KeyError,StopIteration) as e:self.faltantes.append(n+': '+str(e));continue
     unidades.add(u)
     rr=decimar(Resultado(datos=np.column_stack([res.t,y]),nombres=['t',n]),[n],2000);color=colores[etiqueta,n];indice+=1;leyenda=nombre_visible(n)+' ['+{'Nm':'N·m'}.get(u,u)+']'+(' · '+etiqueta if len(self.resultados)>1 else '')
     curva=plot.plot(np.ascontiguousarray(rr.t),np.ascontiguousarray(rr[n]),pen=pg.mkPen(color,width=1.5),name=leyenda,connect='all',stepMode=None,antialias=True);curva.curve.setSegmentedLineMode('off');self.curvas.append((curva,etiqueta,n));self._panel_de_traza.append(j);self.trazas.append((leyenda,res.t,y,u));self.seleccion.addItem(leyenda)
   if len(unidades)==1:plot.setLabel('left',units={'Nm':'N·m'}.get(next(iter(unidades)),next(iter(unidades))))
   else:plot.setLabel('left',', '.join(sorted(unidades)))
   plot.setAutoVisible(y=True)
   valores=panel.get('cursores',[self.resultados[0][1].t[-1]*.25,self.resultados[0][1].t[-1]*.65])
   for k,(x,color) in enumerate(zip(valores,['#f59e0b','#ec4899'])):
    c=pg.InfiniteLine(pos=x,angle=90,movable=True,pen=pg.mkPen(color,width=1.5));plot.addItem(c,ignoreBounds=True);c.sigPositionChanged.connect(lambda linea,k=k:self.mover_cursor(k,linea.value()));c.sigPositionChangeFinished.connect(self.guardar_config);self.cursores.append(c)
  for p in self.plots:p.sigXRangeChanged.connect(self._escalar_paneles);p.sigXRangeChanged.connect(self.actualizar_medidas)
  self.tema(self.oscuro);self.autoescala()
  for plot,panel in zip(self.plots,self.paneles):
   if 'rango_t' in panel:plot.setXRange(*panel['rango_t'],padding=0)
   if 'rango_y' in panel:plot.setYRange(*panel['rango_y'],padding=0)
   plot.getViewBox().sigRangeChangedManually.connect(lambda e,j=self.plots.index(plot):self._rango_manual(j,e))
  self._escalar_paneles();self.actualizar_medidas()
 def mover_cursor(self,k,x):
  for i,c in enumerate(self.cursores):
   if i%2==k and c.value()!=x:
    antes=c.blockSignals(True);c.setValue(x);c.blockSignals(antes)
  self.actualizar_medidas()
 def actualizar_medidas(self,*args):
  if not self.trazas or len(self.cursores)<2:
   self.medidas.setText('Señales no disponibles: '+'; '.join(getattr(self,'faltantes',[])));return
  j=max(0,self.seleccion.currentIndex());j=min(j,len(self.trazas)-1);nombre,t,y,u=self.trazas[j];a,b=self.cursores[0].value(),self.cursores[1].value();dt=b-a;ya,yb=np.interp([a,b],t,y);f=1/abs(dt) if dt else float('inf')
  escala=1e-3 if 0<max(abs(a),abs(b),abs(dt))<1 else 1.;tu='ms' if escala==1e-3 else 's'
  self.lectura.setText(f'Cursores · t₁={a/escala:.7g} {tu}   t₂={b/escala:.7g} {tu}   Δt={dt/escala:.7g} {tu}   Δy={ingenieria(float(yb-ya),u)}   1/|Δt|={ingenieria(f,"Hz")}')
  lim=self.plots[0].getViewBox().viewRange()[0];m=medir(t,y,*lim);self.ultima_medida=m;self.delta_t=dt;self.delta_y=float(yb-ya)
  self.medidas.setText('Ventana visible · '+nombre+'   '+'   '.join(et+' '+ingenieria(float(m[k]),u) for et,k in [('Media','media'),('RMS','rms'),('Mín','min'),('Máx','max'),('Pico','pico')]))
 def autoescala(self):
  if not self.resultados:return
  t=self.resultados[0][1].t
  if len(t)>1 and t[-1]>t[0]:self.plots[0].setXRange(float(t[0]),float(t[-1]),padding=.01)
  self._auto_y=[True]*len(self.plots);self._manual=False
  for p in self.plots:p.disableAutoRange(axis=pg.ViewBox.YAxis)
  self._escalar_paneles()
 def _rango_manual(self,j,ejes):
  if len(ejes)>1 and ejes[1]:self._auto_y[j]=False
  self.guardar_config()
 def _escalar_paneles(self,*args):
  if self._escalando or not self.plots:return
  self._escalando=True
  try:
   a,b=self.plots[0].viewRange()[0]
   for j,plot in enumerate(self.plots):
    if not self._auto_y[j]:continue
    extremos=[]
    for k,(_,t,y,u) in enumerate(self.trazas):
     if self._panel_de_traza[k]!=j or not len(t):continue
     i0=np.searchsorted(t,a,'left');i1=np.searchsorted(t,b,'right');visible=y[i0:i1]
     if len(visible):extremos.extend([float(np.min(visible)),float(np.max(visible))])
     if b>=t[0] and a<=t[-1]:extremos.extend(np.interp([max(a,t[0]),min(b,t[-1])],t,y).tolist())
    if extremos:
     menor,mayor=min(extremos),max(extremos);margen=max((mayor-menor)*.06,max(abs(menor),abs(mayor))*.02,1e-9);plot.setYRange(menor-margen,mayor+margen,padding=0)
  finally:self._escalando=False
 def tema(self,oscuro):
  self.oscuro=oscuro;self.grafica.setBackground('#111827' if oscuro else '#ffffff')
  for p in self.plots:
   for nombre in ('left','bottom'):p.getAxis(nombre).setTextPen('#e5edf7' if oscuro else '#24334a');p.getAxis(nombre).setPen('#64748b')
 def exportar_png(self,ruta=None):
  if not isinstance(ruta,(str,Path)):ruta=QFileDialog.getSaveFileName(self,'Exportar osciloscopio','osciloscopio.png','PNG (*.png)')[0]
  if ruta:
   from pyqtgraph.exporters import ImageExporter
   exportador=ImageExporter(self.grafica.scene());exportador.parameters()['width']=1600;exportador.export(ruta)
 def exportar_csv(self,ruta=None):
  if not isinstance(ruta,(str,Path)):ruta=QFileDialog.getSaveFileName(self,'Exportar trazas completas','trazas.csv','CSV (*.csv)')[0]
  if ruta:
   import csv
   with Path(ruta).open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f);w.writerow(['señal','t [s]','valor','unidad'])
    for n,t,y,u in self.trazas:w.writerows((n,float(a),float(b),u) for a,b in zip(t,y))
 def configurar(self):
  from .seleccion_senales import SelectorSenales
  d=SelectorSenales(self.resultados[0][1],self.paneles,self)
  if d.exec()==QDialog.Accepted:
   self.paneles=d.paneles;self.configuracionCambiada.emit(self.paneles);self.pintar_paneles();self.tema(self.oscuro)

 def guardar_config(self,*args):
  self._manual=True;self._cursores_manuales=True
  ps=copy.deepcopy(self.paneles)
  for j,(p,plot) in enumerate(zip(ps,self.plots)):
   p['auto_y']=self._auto_y[j];p['cursores']=[float(c.value()) for c in self.cursores[2*j:2*j+2]];r=plot.viewRange();p['rango_t']=list(map(float,r[0]));p['rango_y']=list(map(float,r[1]))
  if ps!=self.paneles:self.paneles=ps;self.configuracionCambiada.emit(ps)

 def actualizar_resultados(self,resultados,seguir=True):
  """Actualiza curvas existentes sin recrear ejes, leyendas ni cursores."""
  self.resultados=resultados;mapa=dict(resultados);trazas=[]
  for curva,etiqueta,n in self.curvas:
   res=mapa[etiqueta];y,u=senal(res,getattr(res,'documento',self.doc),n);rr=decimar(Resultado(datos=np.column_stack([res.t,y]),nombres=['t',n]),[n],2000)
   curva.setData(np.ascontiguousarray(rr.t),np.ascontiguousarray(rr[n]),connect='all');trazas.append((nombre_visible(n)+' ['+{'Nm':'N·m'}.get(u,u)+']'+(' · '+etiqueta if len(resultados)>1 else ''),res.t,y,u))
  self.trazas=trazas
  if seguir and not self._manual:
   t=resultados[0][1].t
   if len(t)>1 and t[-1]>t[0]:self.plots[0].setXRange(float(t[0]),float(t[-1]),padding=.01)
   if not self._cursores_manuales:
    for j,c in enumerate(self.cursores):
     antes=c.blockSignals(True);c.setValue(float(t[-1])*(.25 if j%2==0 else .65));c.blockSignals(antes)
  self._escalar_paneles();self.actualizar_medidas()
 def agregar_traza(self,n):
  senal(self.resultados[0][1],self.doc,n)
  if not self.paneles:self.paneles=[{'nombre':'Señales','senales':[]}]
  if n not in self.paneles[-1]['senales']:
   self.paneles[-1]['senales'].append(n);self.configuracionCambiada.emit(copy.deepcopy(self.paneles));self.pintar_paneles()
 def _soltar_senal(self,e):
  try:self.agregar_traza(bytes(e.mimeData().data('application/x-kapsim-senal')).decode('utf-8'));e.acceptProposedAction()
  except (ValueError,KeyError,UnicodeError) as exc:self.medidas.setText('Señal rechazada: '+str(exc));e.ignore()
 def dragEnterEvent(self,e):
  if e.mimeData().hasFormat('application/x-kapsim-senal'):e.acceptProposedAction()
  else:e.ignore()
 def dropEvent(self,e):self._soltar_senal(e)
 def eventFilter(self,obj,e):
  if e.type() in (QEvent.DragEnter,QEvent.DragMove) and e.mimeData().hasFormat('application/x-kapsim-senal'):e.acceptProposedAction();return True
  if e.type()==QEvent.Drop and e.mimeData().hasFormat('application/x-kapsim-senal'):self._soltar_senal(e);return True
  return super().eventFilter(obj,e)
