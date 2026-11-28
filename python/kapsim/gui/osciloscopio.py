"""Osciloscopio de resultados, con trazas originales y dibujo reducido."""
import copy
from pathlib import Path
from types import SimpleNamespace
from xml.sax.saxutils import escape

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout,
    QLabel, QMainWindow, QMenu, QPushButton, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from ..analisis import medir as _medir
from ..modelo.documento import validar
from ..catalogo import obtener
from .osciloscopio_analisis import PanelEspectro, PanelMediciones, PanelXY, actualizar_selector
from .osciloscopio_util import (
    csv_filas, eventos_conmutacion, fijar_datos, fondo, indices_minmax, interpolar, intervalo,
    pluma, tema_plot, unidad,
)
from .unidades import ingenieria


def medir(t, y, inicio=None, fin=None):
    """Media/RMS ponderados en tiempo y extremos de la ventana visible."""
    t, y = np.asarray(t), np.asarray(y)
    a = max(t[0], inicio) if inicio is not None else t[0]
    b = min(t[-1], fin) if fin is not None else t[-1]
    if b <= a:
        v = float(y[-1])
        return dict(media=v, rms=abs(v), min=v, max=v, pico=abs(v))
    s = intervalo(t, a, b)
    return _medir(t[s], y[s], a, b, con_frecuencia=False)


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

def paneles_documento(doc, *, con_origen=False):
 from ..modelo.documento import validar
 from ..catalogo import obtener
 from ..modelo.jerarquia import aplanar
 origenes=[]
 doc=aplanar(doc,origen_paneles=origenes if con_origen else None)
 _,nets,_=validar(doc);paneles=[dict(p) for p in doc.osciloscopios]
 for panel,origen in zip(paneles,origenes):
  if origen is not None:panel['_origen_panel']=origen
 for c in doc.componentes:
  if c.tipo!='osciloscopio':continue
  ss=[]
  for net in nets:
   if net['driver'] and any(x.id==c.id for x,q in net['puertos']):
    origen,puerto=net['driver'];ss.append('y:'+origen.nombre+('.'+puerto.nombre if obtener(origen.tipo).constructor=='maquina' else ''))
  if ss and not any(p.get('componente_scope')==c.id for p in paneles):paneles.append({'nombre':c.nombre,'senales':ss,'componente_scope':c.id})
 return paneles


def paneles_por_nivel(paneles, rutas):
    """Restituye la referencia local antes de guardar una edición del Scope."""
    from ..modelo.jerarquia import resolver_sonda

    niveles = {ruta:[] for ruta in rutas}
    for entrada in paneles:
        panel = dict(entrada)
        origen = panel.pop('_origen_panel',None)
        ruta = ()
        if origen is not None:
            ruta = origen['ruta']
            locales = origen['senales']
            panel['senales'] = [locales[s] if s in locales else resolver_sonda(s,origen['nombres'],origen['nodos'])
                                for s in panel['senales']]
        niveles.setdefault(ruta,[]).append(panel)
    return niveles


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
    configuracionCambiada = Signal(list)

    def __init__(self, resultados, doc, paneles=None, oscuro=True, parent=None, *, anterior=()):
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.resize(1150, 760)
        self.setWindowTitle('KAPSIM · Osciloscopio')
        self.resultados = resultados if isinstance(resultados, list) else [('Simulación', resultados)]
        self.anterior = dict(anterior)
        self.doc, self.oscuro = doc, oscuro
        self.paneles = paneles or paneles_documento(doc,con_origen=True)
        self._manual = False
        self._cursores_manuales = any('cursores' in p for p in self.paneles)
        self.setAcceptDrops(True)
        if not self.paneles:
            res = self.resultados[0][1]
            self.paneles = [{'nombre':'Resultados','senales':[n for n in res.nombres if n not in ('t','lado')][:3]}]

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        barra = QHBoxLayout()
        layout.addLayout(barra)
        for texto, accion in [('Autoescala', self.autoescala), ('Configurar paneles…',self.configurar)]:
            boton = QPushButton(texto)
            boton.clicked.connect(accion)
            barra.addWidget(boton)
        self.comparar = QCheckBox('Corrida anterior')
        self.comparar.setToolTip('Superpone la última corrida completada con trazo discontinuo.')
        self.comparar.setEnabled(bool(self.anterior))
        self.comparar.toggled.connect(self._comparar)
        self.eventos = QCheckBox('Eventos')
        self.eventos.setToolTip('Cambios de modo y de control confirmados en la bitácora; se agrupan por tiempo.')
        self.eventos.toggled.connect(self._dibujar_eventos)
        barra.addWidget(self.comparar)
        barra.addWidget(self.eventos)
        barra.addStretch()
        exportar = QToolButton()
        exportar.setText('Exportar')
        exportar.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(exportar)
        exportar.setMenu(menu)
        for texto, accion in [('Gráfico PNG',self.exportar_png), ('Gráfico SVG',self.exportar_svg),
                              ('Copiar gráfico',self.copiar_imagen), ('Trazas CSV',self.exportar_csv),
                              ('Mediciones CSV',self.exportar_mediciones)]:
            menu.addAction(texto, accion)
        barra.addWidget(exportar)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        tiempo = QWidget()
        v = QVBoxLayout(tiempo)
        v.setContentsMargins(5, 8, 5, 5)
        fila = QHBoxLayout()
        v.addLayout(fila)
        self.seleccion = QComboBox()
        fila.addWidget(QLabel('Traza de cursores'))
        fila.addWidget(self.seleccion, 1)
        self.lectura = QLabel()
        self.lectura.setWordWrap(True)
        v.addWidget(self.lectura)
        self.grafica = pg.GraphicsLayoutWidget()
        self.grafica.viewport().setAcceptDrops(True)
        self.grafica.viewport().installEventFilter(self)
        v.addWidget(self.grafica, 1)
        self.medidas = QLabel()
        self.medidas.setWordWrap(True)
        v.addWidget(self.medidas)
        self.tabs.addTab(tiempo,'Tiempo')
        self.panel_mediciones = PanelMediciones(self)
        self.tabs.addTab(self.panel_mediciones,'Mediciones')
        self.panel_espectro = PanelEspectro(self)
        self.tabs.addTab(self.panel_espectro,'Espectro')
        self.panel_xy = PanelXY(self)
        self.tabs.addTab(self.panel_xy,'XY')

        self._reconstruyendo = False
        self._eventos_originales = None
        self._medida_visible = None
        self._timer_vista = QTimer(self)
        self._timer_vista.setSingleShot(True)
        self._timer_vista.setInterval(30)
        self._timer_vista.timeout.connect(self._actualizar_vista)
        self.tabs.currentChanged.connect(self._actualizar_pestana)
        self.seleccion.currentIndexChanged.connect(self.actualizar_medidas)
        self.pintar_paneles()

    def entradas(self):
        """Claves estables al cambiar el intervalo o agregar series de un barrido."""
        return list(dict(zip(self._claves, self.trazas)).items())

    def limites(self, modo='visible'):
        if modo == 'cursores' and len(self.cursores) >= 2:
            return sorted(c.value() for c in self.cursores[:2])
        if self.plots:
            return self.plots[0].viewRange()[0]
        return (0., 0.)

    def _titulo(self, panel):
        titulo = panel['nombre']
        nombres = panel['senales']
        if nombres and (titulo == 'Resultados' or titulo in nombres or titulo.rpartition(' · ')[2].isdigit()):
            senales = ' · '.join(nombre_visible(n) for n in nombres[:2])
            return f'{senales} · +{len(nombres)-2}' if len(nombres)>2 else senales
        return titulo

    def pintar_paneles(self, conservar=False, seguir=True):
        self.rutas_paneles = {(), *(p['_origen_panel']['ruta'] for p in self.paneles if '_origen_panel' in p)}
        vista = self.limites() if conservar else None
        cursores = [c.value() for c in self.cursores[:2]] if conservar and self._cursores_manuales else []
        rangos_y = [plot.viewRange()[1] for plot in getattr(self,'plots',[])] if conservar else []
        auto_y = getattr(self,'_auto_y',[]) if conservar else []
        self._reconstruyendo = True
        self._timer_vista.stop()
        try:
            self.trazas, self.curvas, self.plots, self.cursores = [], [], [], []
            self._claves, self._panel_de_traza, self._auto_y, self._leyendas = [], [], [], []
            self._fantasmas, self._lineas_eventos, self.faltantes = [], [], []
            self._eventos_originales = None
            self._escalando = False
            self.grafica.clear()
            nombres = dict.fromkeys(n for panel in self.paneles for n in panel['senales'])
            base = {n:i for i,n in enumerate(nombres)}
            # Un estilo por par corrida y señal, igual en todos los paneles.
            self._estilos = {(et,n): j*len(base)+i for j,(et,_) in enumerate(self.resultados)
                             for n,i in base.items()}
            a = min(res.t[0] for _,res in self.resultados)
            b = max(res.t[-1] for _,res in self.resultados)
            predeterminados = [a+(b-a)*p for p in (.25,.65)]
            for j,panel in enumerate(self.paneles):
                plot = self.grafica.addPlot(row=j,col=0)
                plot.setLabel('bottom','Tiempo',units='s')
                plot.showGrid(x=True,y=True,alpha=.15)
                if self.plots:
                    plot.setXLink(self.plots[0])
                self.plots.append(plot)
                self._auto_y.append(auto_y[j] if j<len(auto_y) else panel.get('auto_y','rango_y' not in panel))
                leyenda = pg.LabelItem(justify='left')
                self.grafica.ci.addItem(leyenda,row=j,col=1)
                self.grafica.ci.layout.setAlignment(leyenda, Qt.AlignLeft | Qt.AlignTop)
                self._leyendas.append(leyenda)
                self._crear_trazas(plot,panel,j)
                valores = cursores or panel.get('cursores',predeterminados)
                for k,x in enumerate(valores):
                    c = pg.InfiniteLine(pos=x, angle=90, movable=True, pen=pg.mkPen('#8C6DC8' if k else '#B78219',width=1.2,
                                                                                 style=Qt.DashLine if k else Qt.SolidLine))
                    c.setZValue(12)
                    plot.addItem(c,ignoreBounds=True)
                    c.sigPositionChanged.connect(lambda linea,k=k:self.mover_cursor(k,linea.value()))
                    c.sigPositionChangeFinished.connect(self.guardar_config)
                    self.cursores.append(c)
                plot.getViewBox().sigRangeChangedManually.connect(lambda e,j=j:self._rango_manual(j,e))
                plot.sigXRangeChanged.connect(self._programar_vista)
            entradas = self.entradas()
            actualizar_selector(self.seleccion,entradas)
            for panel in (self.panel_mediciones,self.panel_espectro,self.panel_xy):
                panel.fuentes(entradas)
            self._crear_fantasmas()
            self.tema(self.oscuro)
            self._ajustar_tiempo()
            if vista and (self._manual or not seguir):
                self.plots[0].setXRange(*vista,padding=0)
            for j,(plot,panel) in enumerate(zip(self.plots,self.paneles)):
                if not conservar and 'rango_t' in panel:
                    plot.setXRange(*panel['rango_t'],padding=0)
                if j < len(rangos_y) and not self._auto_y[j]:
                    plot.setYRange(*rangos_y[j],padding=0)
                elif 'rango_y' in panel:
                    plot.setYRange(*panel['rango_y'],padding=0)
        finally:
            self._reconstruyendo = False
        self._actualizar_vista()

    def _crear_trazas(self, plot, panel, j):
        unidades = set()
        for etiqueta,res in self.resultados:
            for n in panel['senales']:
                try:
                    y,u = senal(res,getattr(res,'documento',self.doc),n)
                except (ValueError,KeyError,StopIteration) as exc:
                    self.faltantes.append(n+': '+str(exc))
                    continue
                clave = etiqueta,n
                unidades.add(u)
                leyenda = f'{nombre_visible(n)} [{unidad(u)}]'
                if len(self.resultados)>1:
                    leyenda += ' · '+etiqueta
                curva = plot.plot([],[],connect='all',antialias=True)
                curva.curve.setSegmentedLineMode('off')
                self.curvas.append((curva,etiqueta,n))
                self._panel_de_traza.append(j)
                self.trazas.append((leyenda,res.t,y,u))
                self._claves.append(clave)
        if len(unidades)==1:
            plot.setLabel('left',units=unidad(next(iter(unidades))))
        else:
            plot.setLabel('left',', '.join(unidad(u) for u in sorted(unidades)))
        plot.disableAutoRange()

    def _crear_fantasmas(self):
        if not self.comparar.isChecked():
            return
        for (et,n),j,(_,_,_,unidad_actual) in zip(self._claves,self._panel_de_traza,self.trazas):
            res = self.anterior.get(et)
            if res is None and len(self.resultados) == len(self.anterior) == 1:
                res = next(iter(self.anterior.values()))
            if res is None:
                continue
            try:
                y,u = senal(res,getattr(res,'documento',self.doc),n)
            except (ValueError,KeyError,StopIteration):
                continue
            if u != unidad_actual:
                continue
            curva = self.plots[j].plot([],[],pen=pluma(self._estilos[et,n],self.oscuro,True),
                                       connect='all', antialias=True)
            curva.setZValue(-1)
            curva.curve.setSegmentedLineMode('off')
            self._fantasmas.append((curva,(et,n),j,res.t,y))

    def _comparar(self):
        for curva,_,j,_,_ in self._fantasmas:
            self.plots[j].removeItem(curva)
        self._fantasmas.clear()
        self._crear_fantasmas()
        for j in range(len(self.plots)):
            self._leyenda(j)
        if not self._manual:
            self._ajustar_tiempo()
        self._actualizar_vista()

    def _leyenda(self, j):
        texto = '#E5EDF7' if self.oscuro else '#24334A'
        trazas = [(clave, fila[0]) for clave,fila,panel in zip(self._claves,self.trazas,self._panel_de_traza) if panel==j]
        lineas = []
        for clave, leyenda in trazas[:6]:
            idx = self._estilos[clave]
            color = pluma(idx,self.oscuro).color().name()
            simbolo = ('&mdash;&mdash;','- - -','&middot; &middot; &middot;','-&middot;-')[(idx//6)%4]
            corta = leyenda if len(leyenda)<=36 else leyenda[:35]+'…'
            lineas.append(f'<span style="color:{color}">{simbolo}</span>&nbsp;{escape(corta)}')
        if len(trazas)>6:
            lineas.append(f'+{len(trazas)-6} en el selector de trazas')
        if any(p==j for _,_,p,_,_ in self._fantasmas):
            lineas.append('- - -&nbsp; Corrida anterior')
        completa = '\n'.join(et for _,et in trazas)
        self._leyendas[j].setToolTip(escape(completa))
        self._leyendas[j].setText('<br>'.join(lineas),color=texto,size='9pt')

    def mover_cursor(self, k, x):
        for i,c in enumerate(self.cursores):
            if i%2==k and c.value()!=x:
                previo = c.blockSignals(True)
                c.setValue(x)
                c.blockSignals(previo)
        self.actualizar_medidas(recalcular=False)
        if self.tabs.currentIndex() in (1,3):
            self._programar_vista()

    def actualizar_medidas(self,*_,recalcular=True):
        if self._reconstruyendo:
            return
        entrada = dict(self.entradas()).get(self.seleccion.currentData())
        if entrada is None or len(self.cursores)<2:
            self.lectura.clear()
            self.medidas.setText('Señales no disponibles: '+'; '.join(self.faltantes))
            return
        nombre,t,y,u = entrada
        a,b = (c.value() for c in self.cursores[:2])
        dt = b-a
        ya,yb = interpolar(t,y,np.array([a,b]))
        f = 1/abs(dt) if dt else float('inf')
        escala = 1e-3 if 0<max(abs(a),abs(b),abs(dt))<1 else 1.
        tu = 'ms' if escala==1e-3 else 's'
        self.lectura.setText(f'Cursores · t₁={a/escala:.7g} {tu}   t₂={b/escala:.7g} {tu}   Δt={dt/escala:.7g} {tu}   '
                            f'Δy={ingenieria(float(yb-ya),u)}   1/|Δt|={ingenieria(f,"Hz")}')
        limites = tuple(self.limites())
        previa = self._medida_visible
        if recalcular or previa is None or previa[0] is not t or previa[1] is not y or previa[2]!=limites:
            self._medida_visible = (t,y,limites,medir(t,y,*limites))
        m = self._medida_visible[3]
        self.ultima_medida,self.delta_t,self.delta_y = m,dt,float(yb-ya)
        resumen = '   '.join(et+' '+ingenieria(m[k],u) for et,k in
                            [('Media','media'),('RMS','rms'),('Mín','min'),('Máx','max'),('Pico','pico')])
        self.medidas.setText(f'Ventana visible · {nombre}   {resumen}')

    def _ajustar_tiempo(self):
        if not self.resultados or not self.plots:
            return
        tramos = [res.t for _,res in self.resultados] + [t for _,_,_,t,_ in self._fantasmas]
        a = min(t[0] for t in tramos)
        b = max(t[-1] for t in tramos)
        if b>a:
            self.plots[0].setXRange(float(a),float(b),padding=.01)

    def autoescala(self):
        if self.tabs.currentWidget() is self.panel_xy:
            self.panel_xy.plot.autoRange()
            return
        if self.tabs.currentWidget() is self.panel_espectro:
            self.panel_espectro._presentar()
            return
        self._auto_y = [True]*len(self.plots)
        self._manual = False
        self._ajustar_tiempo()
        self._actualizar_vista()

    def _rango_manual(self,j,ejes):
        if len(ejes)>1 and ejes[1]:
            self._auto_y[j] = False
        self.guardar_config()

    def _programar_vista(self,*_):
        if not self._reconstruyendo and not self._timer_vista.isActive():
            self._timer_vista.start()

    def _escalar_paneles(self, a, b):
        series = [(j,t,y) for j,(_,t,y,_) in zip(self._panel_de_traza,self.trazas)]
        series.extend((j,t,y) for _,_,j,t,y in self._fantasmas)
        extremos = [[] for _ in self.plots]
        for j,t,y in series:
            if not self._auto_y[j] or b<t[0] or a>t[-1]:
                continue
            visible = y[np.searchsorted(t,a,'left'):np.searchsorted(t,b,'right')]
            if len(visible):
                extremos[j].extend([float(np.min(visible)),float(np.max(visible))])
            extremos[j].extend(interpolar(t,y,np.array([max(a,t[0]),min(b,t[-1])])))
        for j, valores in enumerate(extremos):
            if valores:
                menor,mayor = min(valores),max(valores)
                margen = max((mayor-menor)*.06,max(abs(menor),abs(mayor))*.02,1e-9)
                self.plots[j].setYRange(menor-margen,mayor+margen,padding=0)

    def _actualizar_vista(self):
        if self._reconstruyendo or self._escalando:
            return
        self._escalando = True
        try:
            a,b = self.limites()
            series = [(curva,t,y) for (curva,_,_),(_,t,y,_) in zip(self.curvas,self.trazas)]
            series.extend((curva,t,y) for curva,_,_,t,y in self._fantasmas)
            for curva,t,y in series:
                s = intervalo(t,a,b)
                idx = indices_minmax(t[s],y[s])
                fijar_datos(curva,t[s][idx],y[s][idx])
            self._escalar_paneles(a,b)
            self._dibujar_eventos()
            self.actualizar_medidas()
            self._actualizar_pestana()
        finally:
            self._escalando = False

    def _actualizar_pestana(self,*_):
        if self.tabs.currentIndex()==1:
            self.panel_mediciones.refrescar()
        elif self.tabs.currentIndex()==3:
            self.panel_xy.refrescar()

    def _dibujar_eventos(self):
        for plot,linea in self._lineas_eventos:
            plot.removeItem(linea)
        self._lineas_eventos.clear()
        if not self.eventos.isChecked():
            self.eventos.setText('Eventos')
            return
        if self._eventos_originales is None:
            grupos = {}
            for etiqueta,res in self.resultados:
                for t,textos in eventos_conmutacion(res.eventos).items():
                    prefijo = etiqueta+' · ' if len(self.resultados)>1 else ''
                    grupos.setdefault(t,[]).extend(prefijo+x for x in textos)
            self._eventos_originales = np.array(sorted(grupos)),grupos
        t, grupos = self._eventos_originales
        a,b = self.limites()
        t = t[np.searchsorted(t,a):np.searchsorted(t,b,'right')]
        # El presupuesto es visual. Al hacer zoom reaparecen los eventos individuales.
        total = len(t)
        if total>80:
            t = t[np.round(np.linspace(0,total-1,80)).astype(int)]
        self.eventos.setText(f'Eventos ({len(t)}/{total})' if total>80 else f'Eventos ({total})')
        for x in t:
            textos = grupos[x]
            etiqueta = f'{x:.9g} s\n' + '\n'.join(textos[:12])
            if len(textos)>12:
                etiqueta += f'\n+{len(textos)-12} cambios simultáneos'
            for plot in self.plots:
                linea = pg.InfiniteLine(pos=x,angle=90,pen=pg.mkPen('#7689A3',width=1,style=Qt.DotLine))
                linea.setToolTip(etiqueta)
                linea.setZValue(-2)
                plot.addItem(linea,ignoreBounds=True)
                self._lineas_eventos.append((plot,linea))

    def tema(self,oscuro):
        self.oscuro = oscuro
        borde, campo = ('#7689A3','#172335') if oscuro else ('#657891','#FFFFFF')
        self.centralWidget().setStyleSheet(f'QCheckBox::indicator:unchecked {{ border: 1px solid {borde}; background: {campo}; }}')
        self.grafica.setBackground(fondo(oscuro))
        for curva,et,n in self.curvas:
            curva.setPen(pluma(self._estilos[et,n],oscuro))
        for curva,clave,_,_,_ in self._fantasmas:
            curva.setPen(pluma(self._estilos[clave],oscuro,True))
        for j,(plot,panel) in enumerate(zip(self.plots,self.paneles)):
            tema_plot(plot,oscuro,self._titulo(panel))
            self._leyenda(j)
        self.panel_espectro.tema(oscuro)
        self.panel_mediciones.tema(oscuro)
        self.panel_xy.tema(oscuro)

    def _grafica_activa(self):
        activa = self.tabs.currentWidget()
        return activa.grafica if activa in (self.panel_xy,self.panel_espectro,self.panel_mediciones) else self.grafica

    def _imagen(self, ruta=None, vector=False):
        vista = self._grafica_activa()
        escena = vista.scene()
        origen = vista.sceneRect()
        ancho = 3200
        alto = max(1,round(ancho * origen.height()/max(origen.width(),1)))
        destino = QRectF(0,0,ancho,alto)
        if vector:
            imagen = QSvgGenerator()
            imagen.setFileName(str(ruta))
            imagen.setSize(QSize(ancho,alto))
            imagen.setViewBox(destino)
            imagen.setTitle('KAPSIM · Osciloscopio')
        else:
            imagen = QImage(ancho,alto,QImage.Format_RGB32)
            imagen.setDotsPerMeterX(11811)
            imagen.setDotsPerMeterY(11811)
        pintor = QPainter(imagen)
        try:
            pintor.fillRect(destino,pg.mkColor(fondo(self.oscuro)))
            pintor.setRenderHint(QPainter.Antialiasing)
            escena.render(pintor,destino,origen)
        finally:
            pintor.end()
        if not vector:
            return imagen

    def exportar_png(self,ruta=None):
        if not isinstance(ruta,(str,Path)):
            ruta = QFileDialog.getSaveFileName(self,'Exportar gráfico','osciloscopio.png','PNG (*.png)')[0]
        if ruta:
            if not self._imagen().save(str(ruta),'PNG'):
                self.statusBar().showMessage('No se pudo escribir el PNG.',5000)

    def exportar_svg(self,ruta=None):
        if not isinstance(ruta,(str,Path)):
            ruta = QFileDialog.getSaveFileName(self,'Exportar gráfico','osciloscopio.svg','SVG (*.svg)')[0]
        if ruta:
            self._imagen(ruta,vector=True)

    def copiar_imagen(self):
        QApplication.clipboard().setImage(self._imagen())
        self.statusBar().showMessage('Gráfico copiado al portapapeles.',3500)

    def exportar_mediciones(self,ruta=None):
        self.panel_mediciones.exportar(ruta)

    def exportar_csv(self,ruta=None):
        if not isinstance(ruta,(str,Path)):
            ruta = QFileDialog.getSaveFileName(self,'Exportar trazas completas','trazas.csv','CSV (*.csv)')[0]
        if ruta:
            csv_filas(ruta,['señal','t [s]','valor','unidad'],
                      ((n,float(a),float(b),u) for n,t,y,u in self.trazas for a,b in zip(t,y)))

    def configurar(self):
        from .seleccion_senales import SelectorSenales
        res = self.resultados[0][1]
        unidades = dict(res.unidades)
        nombres = dict.fromkeys(res.nombres)
        for (_, n), (_, _, _, u) in self.entradas():
            nombres[n] = None
            unidades[n] = u
        d = SelectorSenales(SimpleNamespace(nombres=nombres,unidades=unidades),self.paneles,self)
        if d.exec()==QDialog.Accepted:
            self.paneles = d.paneles
            self.configuracionCambiada.emit(self.paneles)
            self.pintar_paneles()

    def guardar_config(self,*_):
        if self._reconstruyendo:
            return
        self._manual = self._cursores_manuales = True
        ps = copy.deepcopy(self.paneles)
        for j,(p,plot) in enumerate(zip(ps,self.plots)):
            p['auto_y'] = self._auto_y[j]
            p['cursores'] = [float(c.value()) for c in self.cursores[2*j:2*j+2]]
            p['rango_t'],p['rango_y'] = [list(map(float,r)) for r in plot.viewRange()]
        if ps!=self.paneles:
            self.paneles = ps
            self.configuracionCambiada.emit(ps)

    def actualizar_resultados(self,resultados,seguir=True):
        """Actualiza muestras o incorpora curvas cuando un barrido empieza a emitir."""
        anteriores = dict(self.resultados)
        self.resultados = resultados
        mapa = dict(resultados)
        if tuple(mapa)!=tuple(anteriores) or any(mapa[k].nombres!=anteriores[k].nombres for k in mapa):
            self.pintar_paneles(conservar=True,seguir=seguir)
            return
        for j,(_,etiqueta,n) in enumerate(self.curvas):
            res = mapa[etiqueta]
            nombre,t,y,u = self.trazas[j]
            if res is not anteriores[etiqueta]:
                y,u = senal(res,getattr(res,'documento',self.doc),n)
                self.trazas[j] = (nombre,res.t,y,u)
        if self.eventos.isChecked() and any(mapa[k].eventos is not anteriores[k].eventos for k in mapa):
            self._eventos_originales = None
        if seguir and not self._manual:
            self._ajustar_tiempo()
            if not self._cursores_manuales:
                a = min(res.t[0] for _,res in resultados)
                b = max(res.t[-1] for _,res in resultados)
                for j,c in enumerate(self.cursores):
                    previo = c.blockSignals(True)
                    c.setValue(float(a+(b-a)*(.65 if j%2 else .25)))
                    c.blockSignals(previo)
        self._actualizar_vista()

    def agregar_traza(self,n):
        res = self.resultados[0][1]
        senal(res,getattr(res,'documento',self.doc),n)
        if not self.paneles:
            self.paneles = [{'nombre':'Señales','senales':[]}]
        if n not in self.paneles[-1]['senales']:
            self.paneles[-1]['senales'].append(n)
            self.configuracionCambiada.emit(copy.deepcopy(self.paneles))
            self.pintar_paneles()

    def _soltar_senal(self,e):
        try:
            self.agregar_traza(bytes(e.mimeData().data('application/x-kapsim-senal')).decode('utf-8'))
            e.acceptProposedAction()
        except (ValueError,KeyError,UnicodeError,StopIteration) as exc:
            self.medidas.setText('Señal rechazada: '+str(exc))
            e.ignore()

    def dragEnterEvent(self,e):
        if e.mimeData().hasFormat('application/x-kapsim-senal'):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self,e):
        self._soltar_senal(e)

    def eventFilter(self,obj,e):
        if e.type() in (QEvent.DragEnter,QEvent.DragMove) and e.mimeData().hasFormat('application/x-kapsim-senal'):
            e.acceptProposedAction()
            return True
        if e.type()==QEvent.Drop and e.mimeData().hasFormat('application/x-kapsim-senal'):
            self._soltar_senal(e)
            return True
        return super().eventFilter(obj,e)
