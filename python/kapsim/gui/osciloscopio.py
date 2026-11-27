"""Osciloscopios de resultados: malla completa para medidas, min/max para dibujo."""
from pathlib import Path
import copy
import math,numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt,Signal
from PySide6.QtWidgets import QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QFileDialog,QComboBox,QDialog,QPlainTextEdit,QDialogButtonBox
from ..servicio import decimar
from ..resultado import Resultado
from ..modelo.documento import extraer_nodos,parametros,validar
from ..catalogo import obtener
from ..modelo.expresiones import Expresiones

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

class Osciloscopio(QMainWindow):
 configuracionCambiada=Signal(list)
 def __init__(self,resultados,doc,paneles=None,oscuro=True,parent=None):
  super().__init__(parent);self.setAttribute(Qt.WA_DeleteOnClose,False);self.resize(1150,760);self.setWindowTitle('KAPSIM · Osciloscopio');self.resultados=resultados if isinstance(resultados,list) else [('Simulación',resultados)];self.doc=doc;self.oscuro=oscuro;self.paneles=paneles or paneles_documento(doc);self.trazas=[];self.plots=[];self.cursores=[]
  if not self.paneles:
   res=self.resultados[0][1];self.paneles=[{'nombre':'Resultados','senales':[n for n in res.nombres if n not in ('t','lado')][:3]}]
  central=QWidget();v=QVBoxLayout(central);self.setCentralWidget(central);barra=QHBoxLayout();v.addLayout(barra)
  for texto,fn in [('Autoescala',self.autoescala),('Exportar PNG',self.exportar_png),('Exportar CSV',self.exportar_csv),('Configurar paneles…',self.configurar)]:b=QPushButton(texto);b.clicked.connect(fn);barra.addWidget(b)
  self.seleccion=QComboBox();barra.addWidget(self.seleccion,1);self.lectura=QLabel();self.lectura.setWordWrap(True);v.addWidget(self.lectura)
  self.grafica=pg.GraphicsLayoutWidget();v.addWidget(self.grafica,1);self.medidas=QLabel();self.medidas.setWordWrap(True);v.addWidget(self.medidas)
  self.seleccion.currentIndexChanged.connect(self.actualizar_medidas)
  self.pintar_paneles();self.tema(oscuro)
 def pintar_paneles(self):
  self.trazas=[];self.plots=[];self.cursores=[];self.grafica.clear();self.seleccion.clear();self.faltantes=[]
  indice=0
  claves=sorted({(etiqueta,n) for etiqueta,res in self.resultados for p in self.paneles for n in p['senales']});colores={k:COLORES[i%len(COLORES)] for i,k in enumerate(claves)}
  for j,panel in enumerate(self.paneles):
   plot=self.grafica.addPlot(row=j,col=0,title=panel['nombre']);plot.addLegend();plot.setLabel('bottom','Tiempo',units='s');plot.showGrid(x=True,y=True,alpha=.18)
   if self.plots:plot.setXLink(self.plots[0])
   self.plots.append(plot)
   unidades=set()
   for etiqueta,res in self.resultados:
    for n in panel['senales']:
     try:y,u=senal(res,getattr(res,'documento',self.doc),n)
     except (ValueError,KeyError,StopIteration) as e:self.faltantes.append(n+': '+str(e));continue
     unidades.add(u)
     rr=decimar(Resultado(datos=np.column_stack([res.t,y]),nombres=['t',n]),[n],2000);color=colores[etiqueta,n];indice+=1;leyenda=n+(' · '+etiqueta if len(self.resultados)>1 else '')
     plot.plot(rr.t,rr[n],pen=pg.mkPen(color,width=1.5),name=leyenda);self.trazas.append((leyenda,res.t,y,u));self.seleccion.addItem(leyenda)
   plot.setLabel('left',', '.join(sorted(unidades)))
   valores=panel.get('cursores',[self.resultados[0][1].t[-1]*.25,self.resultados[0][1].t[-1]*.65])
   for k,(x,color) in enumerate(zip(valores,['#f59e0b','#ec4899'])):
    c=pg.InfiniteLine(pos=x,angle=90,movable=True,pen=pg.mkPen(color,width=1.5));plot.addItem(c);c.sigPositionChanged.connect(lambda linea,k=k:self.mover_cursor(k,linea.value()));c.sigPositionChangeFinished.connect(self.guardar_config);self.cursores.append(c)
  for p in self.plots:p.sigXRangeChanged.connect(self.actualizar_medidas)
  self.tema(self.oscuro);self.autoescala()
  for plot,panel in zip(self.plots,self.paneles):
   if 'rango_t' in panel:plot.setXRange(*panel['rango_t'],padding=0)
   if 'rango_y' in panel:plot.setYRange(*panel['rango_y'],padding=0)
   plot.getViewBox().sigRangeChangedManually.connect(self.guardar_config)
  self.actualizar_medidas()
 def guardar_config(self,*args):
  ps=copy.deepcopy(self.paneles)
  for j,(p,plot) in enumerate(zip(ps,self.plots)):
   p['cursores']=[float(c.value()) for c in self.cursores[2*j:2*j+2]];p['rango_t']=list(map(float,plot.viewRange()[0]));p['rango_y']=list(map(float,plot.viewRange()[1]))
  self.paneles=ps;self.configuracionCambiada.emit(ps)
 def mover_cursor(self,k,x):
  for i,c in enumerate(self.cursores):
   if i%2==k and c.value()!=x:
    antes=c.blockSignals(True);c.setValue(x);c.blockSignals(antes)
  self.actualizar_medidas()
 def actualizar_medidas(self,*args):
  if not self.trazas or len(self.cursores)<2:
   self.medidas.setText('Señales no disponibles: '+'; '.join(getattr(self,'faltantes',[])));return
  j=max(0,self.seleccion.currentIndex());j=min(j,len(self.trazas)-1);nombre,t,y,u=self.trazas[j];a,b=self.cursores[0].value(),self.cursores[1].value();dt=b-a;ya,yb=np.interp([a,b],t,y);f=1/abs(dt) if dt else float('inf')
  self.lectura.setText(f'Cursores · t₁={a:.7g} s   t₂={b:.7g} s   Δt={dt:.7g} s   Δy={yb-ya:.7g} {u}   1/|Δt|={f:.7g} Hz')
  lim=self.plots[0].getViewBox().viewRange()[0];m=medir(t,y,*lim);self.ultima_medida=m;self.delta_t=dt;self.delta_y=float(yb-ya)
  self.medidas.setText(f'Ventana visible · {nombre} [{u}]   Media {m["media"]:.7g}   RMS {m["rms"]:.7g}   Mín {m["min"]:.7g}   Máx {m["max"]:.7g}   Pico {m["pico"]:.7g}')
 def autoescala(self):
  for p in self.plots:p.enableAutoRange()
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
  import json
  d=QDialog(self);d.setWindowTitle('Paneles del osciloscopio');d.resize(600,420);v=QVBoxLayout(d);v.addWidget(QLabel('Lista de paneles: nombre y senales. Las señales son columnas o sondas v@R1 / i@R1.'));editor=QPlainTextEdit(json.dumps(self.paneles,ensure_ascii=False,indent=2));v.addWidget(editor);error=QLabel();v.addWidget(error);b=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(b);b.rejected.connect(d.reject)
  def aceptar():
   try:
    ps=json.loads(editor.toPlainText())
    from ..modelo.documento import Documento,validar
    candidato=Documento.desde_dict(self.doc.a_dict());candidato.osciloscopios=ps;validar(candidato)
    for p in ps:
     for n in p['senales']:senal(self.resultados[0][1],self.doc,n)
    self.paneles=ps;self.configuracionCambiada.emit(ps);self.pintar_paneles();self.tema(self.oscuro);d.accept()
   except (ValueError,KeyError,StopIteration) as e:error.setText(str(e))
  b.accepted.connect(aceptar);d.exec()

 def guardar_config(self,*args):
  ps=copy.deepcopy(self.paneles)
  for j,(p,plot) in enumerate(zip(ps,self.plots)):
   p['cursores']=[float(c.value()) for c in self.cursores[2*j:2*j+2]];r=plot.viewRange();p['rango_t']=list(map(float,r[0]));p['rango_y']=list(map(float,r[1]))
  if ps!=self.paneles:self.paneles=ps;self.configuracionCambiada.emit(ps)
