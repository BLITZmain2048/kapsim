"""Lienzo de esquemas Qt: símbolos declarativos, navegación y cableado ortogonal."""
import math,copy
from collections import OrderedDict
from PySide6.QtCore import Qt,QRectF,QPointF,Signal,QMimeData,QTimer
from PySide6.QtGui import QColor,QPen,QBrush,QPainter,QPainterPath,QPainterPathStroker,QPolygonF,QDrag
from PySide6.QtWidgets import QGraphicsView,QGraphicsScene,QGraphicsItem,QGraphicsPathItem,QGraphicsEllipseItem,QGraphicsSimpleTextItem,QApplication
from ..catalogo import obtener
from .simbolos import pintar
from .unidades import ingenieria
from ..modelo.documento import posicion_puerto
from .documento import puertos,extremo_xy,dominio_extremo,ruteo_extremos,mover_segmento,mover_vertice
from .anotaciones import AnotacionItem
from .contextual import detalle_catalogo

COLORES={'electrico':'#22b8a8','rotacional':'#f5a742','senal':'#7e9df5'}
MIME='application/x-kapsim-componente'

def ruta_ortogonal(a,b):return [list(a),[b[0],a[1]],list(b)]
def camino(puntos):
    p=QPainterPath()
    if puntos:
        p.moveTo(*puntos[0])
        for xy in puntos[1:]:p.lineTo(*xy)
    return p

def paso_cuadricula(zoom):
    """Distancia gráfica visible; el ajuste de edición permanece en 10 unidades."""
    return 10*10**max(0,math.ceil(math.log10(8/(10*max(abs(zoom),1e-12)))))

def puerto_local(c,q):
    x,y=q.posicion
    if c.espejo:x=-x
    for _ in range(c.rotacion//90):x,y=-y,x
    return QPointF(x,y)

class RotuloItem(QGraphicsSimpleTextItem):
    def __init__(self,texto,componente,clave):
        super().__init__(texto)
        self.componente=componente
        self.clave=clave
        self.setCursor(Qt.OpenHandCursor)

class ComponenteItem(QGraphicsItem):
    def __init__(self,c,doc):
        super().__init__();self.c=c;self.puertos=puertos(c,doc);self.id=c.id;self.glifo=doc.metadatos.get('glifos',{}).get(c.nombre);self.conectados={e['puerto'] for w in doc.cables for e in (w.desde,w.hasta) if e.get('componente')==c.id}|{l.extremo['puerto'] for l in doc.etiquetas if l.extremo.get('componente')==c.id};self.setData(0,c.id);self.setData(1,'componente')
        self.setCacheMode(QGraphicsItem.DeviceCoordinateCache)
        self.setFlags(QGraphicsItem.ItemIsSelectable|QGraphicsItem.ItemIsMovable|QGraphicsItem.ItemSendsGeometryChanges)
        self.setPos(*c.posicion);self.setZValue(2);self.setToolTip(detalle_catalogo(c.tipo,self.puertos,c.nombre))
    def boundingRect(self):
        if hasattr(self,'_limites'):return self._limites
        pts=[puerto_local(self.c,q) for q in self.puertos];xs=([-115,115] if self.c.tipo=='subsistema' else [-70,100])+[p.x() for p in pts];ys=([-max(55,max((abs(q.posicion[1]) for q in self.puertos),default=30)),max(55,max((abs(q.posicion[1]) for q in self.puertos),default=30))] if self.c.tipo=='subsistema' else [-80,65])+[p.y()+20 for p in pts]
        self._limites=QRectF(min(xs)-10,min(ys)-10,max(xs)-min(xs)+30,max(ys)-min(ys)+20);return self._limites
    def shape(self):
        p=QPainterPath();p.addRect(QRectF(-80,-max(110,2*max((abs(q.posicion[1]) for q in self.puertos),default=30))/2,160,max(110,2*max((abs(q.posicion[1]) for q in self.puertos),default=30))) if self.c.tipo=='subsistema' else QRectF(-34,-34,68,68));return p
    def paint(self,p,opcion,widget=None):
        escena=self.scene();texto=QColor('#e5edf7' if escena.oscuro else '#24334a');p.setRenderHint(QPainter.Antialiasing)
        if self.isSelected():p.setPen(QPen(QColor('#60a5fa'),1.2,Qt.DashLine));p.setBrush(QColor(96,165,250,20));p.drawRoundedRect(QRectF(-46,-46,92,92),8,8)
        if self.id in getattr(escena,'errores',set()):p.setPen(QPen(QColor('#ef4444'),3));p.setBrush(Qt.NoBrush);p.drawRoundedRect(QRectF(-43,-43,86,86),5,5)
        p.save();p.rotate(self.c.rotacion);p.scale(-1 if self.c.espejo else 1,1);p.setPen(QPen(texto,1.8));p.setBrush(Qt.NoBrush)
        params=dict(self.c.parametros)
        params['_nombre']=self.c.nombre
        if self.c.tipo=='subsistema':params['_alto']=max(110,2*max((abs(q.posicion[1]) for q in self.puertos),default=30))
        params['_controlada']='u0' in self.conectados
        if self.glifo:params['_glifo']=self.glifo
        pintar(p,self.c.tipo,params,texto.name(),self.c.rotacion,self.c.espejo)
        p.restore()
        for q in self.puertos:
            if not q.obligatorio and q.nombre not in self.conectados and not self.isSelected():continue
            xy=puerto_local(self.c,q)
            if self.c.tipo=='subsistema':
                alto=max(110,2*max((abs(q.posicion[1]) for q in self.puertos),default=30));b=QPointF(max(-80,min(80,xy.x())),max(-alto/2,min(alto/2,xy.y())));p.setPen(QPen(QColor(COLORES[q.dominio]),1.5));p.drawLine(xy,b)
            p.setPen(QPen(QColor(COLORES[q.dominio]),1.5));p.setBrush(QBrush(QColor(escena.fondo)));p.drawEllipse(xy,3.5,3.5)
            if self.isSelected() or (self.c.tipo=='subsistema' and q.dominio!='senal'):
                fuente=p.font();fuente.setPointSizeF(9);p.setFont(fuente);ancho=p.fontMetrics().horizontalAdvance(q.nombre)
                p.drawText(QPointF(xy.x()-ancho-7 if xy.x()<0 else xy.x()+7,xy.y()+4),q.nombre)
        p.setPen(texto)
    def itemChange(self,cambio,valor):
        if cambio==QGraphicsItem.ItemPositionChange and self.scene() and not self.scene().reconstruyendo:return QPointF(round(valor.x()/10)*10,round(valor.y()/10)*10)
        if cambio==QGraphicsItem.ItemPositionHasChanged and self.scene() and not self.scene().reconstruyendo:self.scene().actualizar_cables({self.id})
        return super().itemChange(cambio,valor)
    def mouseReleaseEvent(self,e):
        super().mouseReleaseEvent(e)
        if self.scene():QTimer.singleShot(0,self.scene().confirmar_movimiento)

class UnionItem(QGraphicsEllipseItem):
    def __init__(self,u,dominio):
        super().__init__(-4,-4,8,8);self.id=u.id;self.setData(0,u.id);self.setData(1,'union');self.setPos(*u.posicion)
        self.setBrush(QColor(COLORES.get(dominio,COLORES['electrico'])));self.setPen(QPen(Qt.NoPen));self.setZValue(4)
        self.setFlags(QGraphicsItem.ItemIsSelectable|QGraphicsItem.ItemIsMovable|QGraphicsItem.ItemSendsGeometryChanges)
    def itemChange(self,cambio,valor):
        if cambio==QGraphicsItem.ItemPositionChange and self.scene() and not self.scene().reconstruyendo:return QPointF(round(valor.x()/10)*10,round(valor.y()/10)*10)
        if cambio==QGraphicsItem.ItemPositionHasChanged and self.scene() and not self.scene().reconstruyendo:self.scene().actualizar_cables({self.id})
        return super().itemChange(cambio,valor)
    def mouseReleaseEvent(self,e):
        super().mouseReleaseEvent(e)
        if self.scene():QTimer.singleShot(0,self.scene().confirmar_movimiento)

def direccion_cable(doc,w):
    def llega_salida(inicio):
        pendientes=[inicio];visitados=set()
        while pendientes:
            e=pendientes.pop()
            if 'componente' in e:
                c=next((c for c in doc.componentes if c.id==e['componente']),None)
                if c and next((q.direccion for q in puertos(c,doc) if q.nombre==e['puerto']),None)=='salida':return True
            else:
                u=e['union']
                if u in visitados:continue
                visitados.add(u)
                for otro in doc.cables:
                    if otro.id==w.id:continue
                    for a,b in ((otro.desde,otro.hasta),(otro.hasta,otro.desde)):
                        if a.get('union')==u:pendientes.append(b)
        return False
    return 1 if llega_salida(w.desde) else -1 if llega_salida(w.hasta) else 1

class CableItem(QGraphicsPathItem):
    def __init__(self,w,dominio):
        super().__init__();self._forma=QPainterPath();self.w=w;self.id=w.id;self.dominio=dominio;self.signo=1;self.setData(0,w.id);self.setData(1,'cable');self.setFlag(QGraphicsItem.ItemIsSelectable);self.setZValue(0)
        self.setPen(QPen(QColor(COLORES.get(dominio,COLORES['electrico'])),2));self.setToolTip('Cable · '+str(dominio))
    def setPath(self,p):
        super().setPath(p);s=QPainterPathStroker();s.setWidth(12);self._forma=s.createStroke(p)
    def boundingRect(self):return super().boundingRect().adjusted(-6,-6,6,6)
    def shape(self):return self._forma
    def paint(self,p,opcion,widget=None):
        if self.isSelected():p.setPen(QPen(QColor('#60a5fa'),4));p.drawPath(self.path())
        else:super().paint(p,opcion,widget)
        if self.dominio=='senal' and not self.path().isEmpty():
            signo=self.signo
            a=self.path().pointAtPercent(.48 if signo==1 else .52);b=self.path().pointAtPercent(.52 if signo==1 else .48);v=b-a;l=math.hypot(v.x(),v.y())
            if l:
                u=QPointF(v.x()/l,v.y()/l);n=QPointF(-u.y(),u.x());p.setPen(Qt.NoPen);p.setBrush(QColor(COLORES['senal']));p.drawPolygon(QPolygonF([b,b-u*9+n*4,b-u*9-n*4]))

class Escena(QGraphicsScene):
    def __init__(self,sesion,parent=None,*,oscuro=True,exportando=False):
        super().__init__(parent);self.sesion=sesion;self.componentes={};self.uniones={};self.cables={};self.anotaciones={};self.oscuro=oscuro;self.fondo='#111827' if oscuro else '#f3f6fa';self.reconstruyendo=False;self._estructura=None;self._rotulos_cache={};self._rejillas={};self._incidencia={};self.exportando=exportando
        self.setItemIndexMethod(QGraphicsScene.BspTreeIndex)
        self.setSceneRect(-2000,-2000,4000,4000);sesion.cambiado.connect(self.reconstruir);self.reconstruir()
    def _firma(self):
        d=self.sesion.doc
        return copy.deepcopy((self.sesion.estado.id,tuple(self.sesion.ruta),[(c.id,c.tipo,c.nombre,c.parametros,c.rotacion,c.espejo,c.contenido,c.rotulos) for c in d.componentes],[(w.id,w.desde,w.hasta) for w in d.cables],[u.id for u in d.uniones],d.etiquetas,d.variables,d.metadatos))
    def _clave_rotulos(self,c):return (tuple(c.posicion),c.rotacion,c.espejo,c.nombre,str(c.parametros),str(c.rotulos))
    def _cambio_local(self,firma):
        if firma!=self._estructura:return False
        self.reconstruyendo=True;cambiados=set()
        try:
            for c in self.sesion.doc.componentes:
                item=self.componentes[c.id]
                if item.c.posicion!=c.posicion:cambiados.add(c.id)
                item.c=c;item.setPos(*c.posicion)
            for u in self.sesion.doc.uniones:
                item=self.uniones[u.id]
                if [item.x(),item.y()]!=u.posicion:cambiados.add(u.id);item.setPos(*u.posicion)
            modificados=set()
            for w in self.sesion.doc.cables:
                if self.cables[w.id].w.puntos!=w.puntos:modificados.add(w.id)
                self.cables[w.id].w=w
            self.actualizar_cables(cambiados,modificados)
            for id in cambiados:
                if id not in self.componentes:continue
                item=self.componentes[id];c=item.c;textos=[t for t in item.childItems() if hasattr(t,'text')];cache=self._rotulos_cache.setdefault(id,OrderedDict());clave=self._clave_rotulos(c)
                if clave in cache:
                    for t,xy in zip(textos,cache[clave]):t.setPos(*xy)
                    continue
                vertical=c.rotacion in (90,270)
                for j,t in enumerate(textos):
                    if t.clave in c.rotulos:
                        t.setPos(*c.rotulos[t.clave]);continue
                    base=QPointF(45,-28 if j==0 else 3) if vertical else QPointF(-35,-69 if j==0 else 45)
                    for dx,dy in [(0,0),(0,-22),(70,0),(-90,0),(0,24),(70,-24),(0,-46),(90,24)]:
                        t.setPos(base+QPointF(dx,dy))
                        if not self._colision(t.sceneBoundingRect().adjusted(-3,-2,3,2),t):break
                cache[clave]=[[t.x(),t.y()] for t in textos]
                if len(cache)>32:cache.popitem(last=False)
            if cambiados:self.ampliar_lienzo()
        finally:self.reconstruyendo=False
        return True
    def _colision(self,rect,propio):
        for i in self.items(rect,Qt.IntersectsItemBoundingRect):
            if i is propio:continue
            if isinstance(i,ComponenteItem):
                cuerpo=i.mapRectToScene(i.shape().boundingRect() if i.c.tipo=='subsistema' else QRectF(-42,-42,84,84))
                if cuerpo.intersects(rect):return True
            elif isinstance(i,CableItem):
                if i.path().intersects(rect):return True
            elif isinstance(i,AnotacionItem) and i.datos['tipo']=='area':continue
            elif i.sceneBoundingRect().intersects(rect):return True
        return False
    def reconstruir(self):
        firma=self._firma()
        if self._cambio_local(firma):return
        for v in self.views():
            if hasattr(v,'inicio'):v.cancelar_cable()
        seleccion={i.data(0) for i in self.selectedItems()};self.errores=set();self.reconstruyendo=True;self.clear();self.componentes={};self.uniones={};self.cables={};self.anotaciones={};self._incidencia={}
        try:
            for c in self.sesion.doc.componentes:i=ComponenteItem(c,self.sesion.doc);self.addItem(i);self.componentes[c.id]=i
            for u in self.sesion.doc.uniones:i=UnionItem(u,dominio_extremo(self.sesion.doc,{'union':u.id}));self.addItem(i);self.uniones[u.id]=i
            for w in self.sesion.doc.cables:
                try:dom=dominio_extremo(self.sesion.doc,w.desde) or dominio_extremo(self.sesion.doc,w.hasta)
                except StopIteration:dom='electrico'
                i=CableItem(w,dom);i.signo=direccion_cable(self.sesion.doc,w) if dom=='senal' else 1;self.addItem(i);self.cables[w.id]=i
                for e in (w.desde,w.hasta):self._incidencia.setdefault(e.get('componente',e.get('union')),set()).add(w.id)
            self.actualizar_cables()
            from PySide6.QtGui import QFont
            # Qt consulta el índice espacial; no se recorren todos los cables por rótulo.
            def rotulo(texto,base,id=None,color=None,componente=None,clave=None):
                fuente=QFont(QApplication.font().family(),10)
                if componente:
                    t=RotuloItem(texto,componente.id,clave)
                    t.setFont(fuente);self.addItem(t)
                else:t=self.addSimpleText(texto,fuente)
                t.setBrush(QColor(color or ('#e5edf7' if self.oscuro else '#24334a')))
                if componente and clave in componente.rotulos:
                    t.setPos(QPointF(*componente.posicion)+QPointF(*componente.rotulos[clave]))
                else:
                    for dx,dy in [(0,0),(0,-22),(70,0),(-90,0),(0,24),(70,-24),(0,-46),(90,24)]:
                        t.setPos(base[0]+dx,base[1]+dy);rect=t.sceneBoundingRect().adjusted(-3,-2,3,2)
                        if not self._colision(rect,t):break
                if componente:
                    t.setParentItem(self.componentes[componente.id])
                    t.setPos(t.pos()-QPointF(*componente.posicion))
                if id:t.setData(0,id);t.setFlag(QGraphicsItem.ItemIsSelectable)
                t.setData(2,color or 'auto');t.setCacheMode(QGraphicsItem.DeviceCoordinateCache);t.setZValue(5);return t
            for c in self.sesion.doc.componentes:
                x,y=c.posicion;vertical=c.rotacion in (90,270);base=[x+45,y-28] if vertical else [x-35,y-69]
                rotulo(c.nombre if c.tipo not in ('subsistema','goto','from') else '',base,componente=c,clave='nombre')
                d=obtener(c.tipo)
                if d.parametros and c.tipo not in ('constante','subsistema','goto','from','puerto_subsistema'):
                    q=d.parametros[0];v=c.parametros.get(q.nombre,q.defecto)
                    if not isinstance(v,(dict,list)):
                        valor=ingenieria(v,q.unidad,ideal=q.unidad=='ohm') if type(v) in (float,int) else str(v)
                        rotulo(valor,[x+45,y+3] if vertical else [x-35,y+45],componente=c,clave='valor')
            for c in self.sesion.doc.componentes:
                textos=[t for t in self.componentes[c.id].childItems() if hasattr(t,'text')];self._rotulos_cache.setdefault(c.id,OrderedDict())[self._clave_rotulos(c)]=[[t.x(),t.y()] for t in textos]
            self._rotulos_cache={k:v for k,v in self._rotulos_cache.items() if k in self.componentes};self._estructura=firma
            if not self.sesion.doc.metadatos.get('etiquetas_compactas'):
                for j,l in enumerate(self.sesion.doc.etiquetas):
                    try:xy=self.xy(l.extremo)
                    except (KeyError,StopIteration):continue
                    rotulo(l.nombre,[xy[0]+8,xy[1]-28],'etiqueta:'+str(j),COLORES[l.dominio])
            for grupo in self.sesion.doc.metadatos.get('grupos',[]):rotulo(grupo['texto'],grupo['posicion'],color='#089c91')
            for nombre,xy in self.sesion.doc.metadatos.get('referencias_visuales',{}).items():
                for primitiva in obtener('tierra').simbolo:
                    if primitiva['tipo']=='linea':
                        item=self.addPath(camino(primitiva['puntos']),QPen(QColor('#e5edf7' if self.oscuro else '#24334a'),1.8));item.setPos(*xy);item.setData(2,'auto_linea')
            for a in self.sesion.doc.metadatos.get('anotaciones',[]):
                item=AnotacionItem(a);self.addItem(item);self.anotaciones[item.id]=item
            for i in list(self.componentes.values())+list(self.uniones.values())+list(self.cables.values())+list(self.anotaciones.values()):i.setSelected(i.id in seleccion)
            self.setSceneRect(self.itemsBoundingRect().adjusted(-1000,-1000,1000,1000).united(QRectF(-2000,-2000,4000,4000)))
        finally:self.reconstruyendo=False
        self.ampliar_lienzo()
    def ampliar_lienzo(self):
        r=QRectF(-2000,-2000,4000,4000)
        for item in (*self.componentes.values(),*self.anotaciones.values()):r=r.united(item.sceneBoundingRect().adjusted(-1000,-1000,1000,1000))
        self.setSceneRect(r)
    def xy(self,e):
        if 'union' in e:p=self.uniones[e['union']].pos()
        else:
            item=self.componentes[e['componente']];q=next(q for q in item.puertos if q.nombre==e['puerto']);p=item.mapToScene(puerto_local(item.c,q))
        return [p.x(),p.y()]
    def actualizar_cables(self,ids=None,extras=None):
        elegidos=self.cables.values() if ids is None else [self.cables[w] for w in set(extras or ()).union(*(self._incidencia.get(id,set()) for id in ids))]
        for i in elegidos:
            w=i.w
            try:a,b=self.xy(w.desde),self.xy(w.hasta)
            except (KeyError,StopIteration):
                i.setPath(camino(w.puntos));i.setPen(QPen(QColor('#ef6464'),2,Qt.DashLine));continue
            ps=ruteo_extremos(w.puntos,a,b)
            i.setPath(camino(ps))
    def confirmar_movimiento(self):
        posiciones={i.id:[i.pos().x(),i.pos().y()] for i in list(self.componentes.values())+list(self.uniones.values()) if [i.pos().x(),i.pos().y()]!=(i.c.posicion if isinstance(i,ComponenteItem) else next(u.posicion for u in self.sesion.doc.uniones if u.id==i.id))}
        for item in self.anotaciones.values():
            p=[item.x(),item.y()]
            if p!=item.datos['posicion']:posiciones[item.id]=p
        if posiciones:self.sesion.mover(posiciones)
    def drawBackground(self,p,rect):
        if self.exportando:p.fillRect(rect,Qt.white);return
        p.fillRect(rect,QColor(self.fondo));p.setPen(QPen(QColor('#243047' if self.oscuro else '#dce3ed'),0));vista=self.views()[0] if self.views() else None;zoom=vista.transform().m11() if vista else 1;paso=paso_cuadricula(zoom)
        if vista:rect=rect.intersected(vista.mapToScene(vista.viewport().rect()).boundingRect().adjusted(-paso,-paso,paso,paso))
        x=math.floor(rect.left()/paso)*paso;y=math.floor(rect.top()/paso)*paso
        columnas=max(0,math.ceil((rect.right()-x)/paso)+1);filas=max(0,math.ceil((rect.bottom()-y)/paso)+1);clave=(paso,columnas,filas)
        if clave not in self._rejillas:
            self._rejillas[clave]=[QPointF(j*paso,k*paso) for j in range(columnas) for k in range(filas)]
            if len(self._rejillas)>32:self._rejillas.pop(next(iter(self._rejillas)))
        puntos=self._rejillas[clave]
        if puntos:p.save();p.translate(x,y);p.drawPoints(puntos);p.restore()


class Lienzo(QGraphicsView):
    coordenadas=Signal(float,float)
    zoomCambiado=Signal(float)
    etiquetaSolicitada=Signal(object)
    medirSolicitado=Signal(object)
    subsistemaSolicitado=Signal(str)
    anotacionSolicitada=Signal(object)
    menuContextualSolicitado=Signal(object,object)
    def __init__(self,sesion,parent=None):
        self.escena=Escena(sesion);super().__init__(self.escena,parent);self.escena.setParent(self);self.sesion=sesion;self.inicio=None;self.quiebres=[];self.previa=None;self.edicion_cable=None;self.espacio=False;self.paneo=None
        self.arrastre_rotulo=None
        self.arrastre_componente=None
        self.guias=()
        self.setCacheMode(QGraphicsView.CacheBackground);self.setRenderHints(QPainter.Antialiasing|QPainter.TextAntialiasing);self.setViewportUpdateMode(QGraphicsView.BoundingRectViewportUpdate);self.setCacheMode(QGraphicsView.CacheBackground)
        self.setDragMode(QGraphicsView.RubberBandDrag);self.setTransformationAnchor(QGraphicsView.NoAnchor);self.setResizeAnchor(QGraphicsView.AnchorViewCenter);self.setAcceptDrops(True);self.setMouseTracking(True);self.centerOn(0,0);self.escena.selectionChanged.connect(self.viewport().update)
    def centro(self):p=self.mapToScene(self.viewport().rect().center());return [p.x(),p.y()]
    def seleccion(self):return {i.data(0) for i in self.escena.selectedItems() if i.data(0)}
    def seleccionar(self,ids):
        self.escena.clearSelection()
        for id in ids:
            i=self.escena.componentes.get(id) or self.escena.uniones.get(id) or self.escena.cables.get(id) or self.escena.anotaciones.get(id)
            if i:i.setSelected(True)
    def ajustar(self):
        if self.escena.items():
            r=self.escena.itemsBoundingRect()
            self.fitInView(r.adjusted(-45,-45,45,45),Qt.KeepAspectRatio);self.zoomCambiado.emit(self.transform().m11())
    def ajustar_seleccion(self):
        items=self.escena.selectedItems()
        if not items:
            self.sesion.aviso.emit('Seleccione elementos para acercar la vista.')
            return
        rect=QRectF()
        for item in items:
            rect=rect.united(item.sceneBoundingRect())
            for hijo in item.childItems():rect=rect.united(hijo.sceneBoundingRect())
        self.fitInView(rect.adjusted(-45,-45,45,45),Qt.KeepAspectRatio)
        zoom=self.transform().m11()
        if zoom>5:self.scale(5/zoom,5/zoom);self.centerOn(rect.center())
        self.zoomCambiado.emit(self.transform().m11())

    def actualizar_guias(self):
        activo=self.arrastre_componente
        if activo is None:return
        tolerancia=6/max(self.transform().m11(),.12)
        p=activo.pos()
        xs,ys=[],[]
        for i in self.escena.componentes.values():
            if i is activo or i.isSelected():continue
            if abs(i.x()-p.x())<=tolerancia:xs.append(i.pos())
            if abs(i.y()-p.y())<=tolerancia:ys.append(i.pos())
        guias=[]
        if xs:
            x=min(xs,key=lambda q:abs(q.x()-p.x())).x()
            extremos=[q.y() for q in xs if q.x()==x]+[p.y()]
            guias.append((QPointF(x,min(extremos)-50),QPointF(x,max(extremos)+50)))
        if ys:
            y=min(ys,key=lambda q:abs(q.y()-p.y())).y()
            extremos=[q.x() for q in ys if q.y()==y]+[p.x()]
            guias.append((QPointF(min(extremos)-50,y),QPointF(max(extremos)+50,y)))
        if tuple(guias)!=self.guias:
            self.guias=tuple(guias);self.viewport().update()

    def limpiar_guias(self):
        self.arrastre_componente=None
        if self.guias:self.guias=();self.viewport().update()
    def wheelEvent(self,e):
        antes=self.mapToScene(e.position().toPoint());factor=1.15 if e.angleDelta().y()>0 else 1/1.15;z=self.transform().m11()*factor
        if .12<=z<=5:
            self.scale(factor,factor);despues=self.mapToScene(e.position().toPoint());delta=despues-antes;self.translate(delta.x(),delta.y());self.zoomCambiado.emit(z)
        e.accept()
    def puerto_en(self,p):
        tolerancia=9/self.transform().m11();rect=QRectF(p.x()-tolerancia,p.y()-tolerancia,2*tolerancia,2*tolerancia)
        for item in self.escena.items(rect,Qt.IntersectsItemBoundingRect):
            if isinstance(item,ComponenteItem):
                for q in item.puertos:
                    xy=item.mapToScene(puerto_local(item.c,q))
                    if math.hypot(xy.x()-p.x(),xy.y()-p.y())<tolerancia:return {'componente':item.id,'puerto':q.nombre}
            elif isinstance(item,UnionItem) and math.hypot(item.x()-p.x(),item.y()-p.y())<tolerancia:return {'union':item.id}
        return None
    def iniciar_cable(self,e):
        self.cancelar_cable();self.inicio=e;self.quiebres=[self.escena.xy(e)];self.previa=QGraphicsPathItem();self.previa.setZValue(10);self.previa.setPen(QPen(QColor(COLORES.get(dominio_extremo(self.sesion.doc,e),COLORES['electrico'])),2,Qt.DashLine));self.escena.addItem(self.previa);self.setCursor(Qt.CrossCursor)
    def cancelar_cable(self):
        self.limpiar_guias()
        if self.arrastre_rotulo:
            rotulo,_,origen=self.arrastre_rotulo
            rotulo.setPos(origen)
            self.arrastre_rotulo=None
        ed=getattr(self,'edicion_cable',None)
        if ed and ed['id'] in self.escena.cables:self.escena.cables[ed['id']].setPath(camino(ed['puntos']))
        self.edicion_cable=None
        if self.previa and self.previa.scene():self.escena.removeItem(self.previa)
        self.previa=None;self.inicio=None;self.quiebres=[];self.unsetCursor()
    def drawForeground(self,p,rect):
        super().drawForeground(p,rect);tam=4/max(self.transform().m11(),.12);p.setPen(QPen(QColor('#2563eb'),0));p.setBrush(QColor('#bfdbfe'))
        for i in self.escena.selectedItems():
            if not isinstance(i,CableItem):continue
            for j in range(1,i.path().elementCount()-1):
                q=i.path().elementAt(j);p.drawRect(QRectF(q.x-tam,q.y-tam,2*tam,2*tam))
        if self.guias:
            p.setPen(QPen(QColor('#a78bfa' if self.escena.oscuro else '#6d28d9'),0,Qt.DashLine))
            for a,b in self.guias:p.drawLine(a,b)
    def comenzar_edicion_cable(self,p):
        tol=9/self.transform().m11()
        for i in self.escena.items(QRectF(p.x()-tol,p.y()-tol,2*tol,2*tol),Qt.IntersectsItemBoundingRect):
            if not isinstance(i,CableItem) or not i.isSelected():continue
            ps=[[i.path().elementAt(j).x,i.path().elementAt(j).y] for j in range(i.path().elementCount())]
            if len(ps)<2:continue
            indice=next((j for j,q in enumerate(ps[1:-1],1) if math.hypot(p.x()-q[0],p.y()-q[1])<=tol),None)
            if indice is not None:tipo='vertice'
            else:
                candidatos=[(j,a,b) for j,(a,b) in enumerate(zip(ps,ps[1:])) if (a[0]==b[0] and abs(p.x()-a[0])<=tol and min(a[1],b[1])-tol<=p.y()<=max(a[1],b[1])+tol) or (a[1]==b[1] and abs(p.y()-a[1])<=tol and min(a[0],b[0])-tol<=p.x()<=max(a[0],b[0])+tol)]
                if not candidatos:continue
                indice=candidatos[0][0];tipo='segmento'
            self.edicion_cable={'id':i.id,'tipo':tipo,'indice':indice,'puntos':ps,'nuevos':ps};return True
        return False
    def mouseDoubleClickEvent(self,e):
        item=next((i for i in self.items(e.position().toPoint()) if isinstance(i,ComponenteItem) and i.c.tipo=='subsistema'),None)
        if item:self.subsistemaSolicitado.emit(item.id);e.accept();return
        anotacion=self.itemAt(e.position().toPoint())
        if isinstance(anotacion,AnotacionItem):
            self.anotacionSolicitada.emit(anotacion.datos);e.accept();return
        super().mouseDoubleClickEvent(e)
    def senal_de_extremo(self,extremo):
        from ..modelo.jerarquia import aplanar
        from ..modelo.documento import validar
        import uuid
        plano=aplanar(self.sesion.raiz);_,_,mapa=validar(plano);c=next(c for c in self.sesion.doc.componentes if c.id==extremo['componente']);clave=c.id+'.'+extremo['puerto']
        if c.tipo=='subsistema':clave='union:if_'+c.id+'_'+extremo['puerto']
        elif c.tipo in ('goto','from'):
            pref='';actual=self.sesion.raiz;partes=[]
            for id in self.sesion.ruta:
                x=next(x for x in actual.componentes if x.id==id);partes.append(x.nombre);actual=self.sesion.en_ruta(self.sesion.raiz,self.sesion.ruta[:len(partes)])
            pref='.'.join(partes) if c.parametros.get('alcance','local')=='local' else '';clave='union:tag_'+uuid.uuid5(uuid.NAMESPACE_URL,repr((pref,c.parametros.get('etiqueta','senal')))).hex
        net=mapa[clave];origen,q=net['driver'];return 'y:'+origen.nombre+('.'+q.nombre if obtener(origen.tipo).constructor=='maquina' else '')
    def menu_contextual(self,punto,extremo):
        from PySide6.QtWidgets import QMenu
        menu=QMenu(self)
        if extremo:
            menu.addAction('Etiqueta de nodo…').triggered.connect(lambda:self.etiquetaSolicitada.emit(extremo))
        objeto=None
        for item in self.items(punto):
            if isinstance(item,RotuloItem):item=self.escena.componentes[item.componente]
            if isinstance(item,(ComponenteItem,CableItem,AnotacionItem)):
                objeto=item;break
        if isinstance(objeto,(ComponenteItem,CableItem)):
            id=objeto.id
            menu.addAction('Medir tensión / corriente / par / velocidad…').triggered.connect(lambda:self.medirSolicitado.emit(id))
        if objeto:self.menuContextualSolicitado.emit(menu,objeto)
        return menu

    def mousePressEvent(self,e):
        pos=self.mapToScene(e.position().toPoint());extremo=self.puerto_en(pos)
        if e.button()==Qt.LeftButton and e.modifiers()&Qt.ShiftModifier and extremo and 'componente' in extremo:
            try:
                n=self.senal_de_extremo(extremo);mime=QMimeData();mime.setData('application/x-kapsim-senal',n.encode('utf-8'));drag=QDrag(self);drag.setMimeData(mime);drag.exec(Qt.CopyAction);drag.deleteLater()
            except (ValueError,KeyError,TypeError):self.sesion.aviso.emit('Arrastre una salida de señal conectada.')
            e.accept();return
        if e.button()==Qt.MiddleButton or (e.button()==Qt.LeftButton and self.espacio):self.paneo=e.position().toPoint();self.setCursor(Qt.ClosedHandCursor);e.accept();return
        if e.button()==Qt.RightButton:
            menu=self.menu_contextual(e.position().toPoint(),extremo)
            if not menu.isEmpty():menu.exec(e.globalPosition().toPoint())
            menu.deleteLater()
            e.accept();return
        if e.button()==Qt.LeftButton and not self.inicio and not extremo:
            rotulo=next((i for i in self.items(e.position().toPoint()) if isinstance(i,RotuloItem)),None)
            if rotulo:
                self.arrastre_rotulo=rotulo,pos,rotulo.pos()
                self.setCursor(Qt.ClosedHandCursor)
                e.accept();return
            if self.comenzar_edicion_cable(pos):e.accept();return
        if e.button()==Qt.LeftButton and (extremo or self.inicio):
            if self.inicio:
                puntos=self.quiebres+ruta_ortogonal(self.quiebres[-1],[round(pos.x()/10)*10,round(pos.y()/10)*10])[1:]
                try:
                    if extremo:
                        a=self.inicio;self.cancelar_cable();self.sesion.conectar(a,extremo,puntos)
                    else:
                        cable=next((i for i in self.items(e.position().toPoint()) if isinstance(i,CableItem)),None)
                        if cable:a=self.inicio;self.cancelar_cable();self.sesion.derivar(a,cable.id,[pos.x(),pos.y()],puntos)
                        else:self.quiebres=puntos
                except ValueError as error:self.cancelar_cable();self.sesion.aviso.emit(str(error))
            else:self.iniciar_cable(extremo)
            e.accept();return
        if e.button()==Qt.LeftButton:
            self.arrastre_componente=next((i for i in self.items(e.position().toPoint()) if isinstance(i,ComponenteItem)),None)
        super().mousePressEvent(e)
    def mouseMoveEvent(self,e):
        p=self.mapToScene(e.position().toPoint());self.coordenadas.emit(p.x(),p.y())
        if self.arrastre_rotulo:
            rotulo,inicio,origen=self.arrastre_rotulo
            rotulo.setPos(origen+p-inicio)
            e.accept();return
        if self.edicion_cable:
            ed=self.edicion_cable;fn=mover_vertice if ed['tipo']=='vertice' else mover_segmento;ed['nuevos']=fn(ed['puntos'],ed['indice'],[p.x(),p.y()]);self.escena.cables[ed['id']].setPath(camino(ed['nuevos']));self.viewport().update();e.accept();return
        cercano=self.puerto_en(p)
        if cercano and 'componente' in cercano:
            item=self.escena.componentes[cercano['componente']];q=next(q for q in item.puertos if q.nombre==cercano['puerto'])
            self.viewport().setToolTip(item.c.nombre+'.'+q.nombre+' · '+q.dominio+' · '+q.direccion)
        else:self.viewport().setToolTip('')
        if self.paneo is not None:
            delta=e.position().toPoint()-self.paneo;self.paneo=e.position().toPoint();self.horizontalScrollBar().setValue(self.horizontalScrollBar().value()-delta.x());self.verticalScrollBar().setValue(self.verticalScrollBar().value()-delta.y());e.accept();return
        if self.inicio and self.previa:self.previa.setPath(camino(self.quiebres+ruta_ortogonal(self.quiebres[-1],[round(p.x()/10)*10,round(p.y()/10)*10])[1:]))
        super().mouseMoveEvent(e)
        if e.buttons()&Qt.LeftButton:self.actualizar_guias()
    def mouseReleaseEvent(self,e):
        self.limpiar_guias()
        if self.arrastre_rotulo and e.button()==Qt.LeftButton:
            rotulo,inicio,origen=self.arrastre_rotulo
            self.arrastre_rotulo=None;self.unsetCursor()
            posicion=origen+self.mapToScene(e.position().toPoint())-inicio
            if posicion!=origen:
                self.sesion.mover_rotulo(rotulo.componente,rotulo.clave,[posicion.x(),posicion.y()])
            e.accept();return
        if self.edicion_cable:
            ed=self.edicion_cable;self.edicion_cable=None;self.sesion.editar_cable(ed['id'],ed['nuevos']);e.accept();return
        if self.paneo is not None:self.paneo=None;self.unsetCursor();e.accept();return
        super().mouseReleaseEvent(e)
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:self.cancelar_cable();e.accept();return
        if e.key()==Qt.Key_Space:self.espacio=True;self.setCursor(Qt.OpenHandCursor);e.accept();return
        super().keyPressEvent(e)
    def keyReleaseEvent(self,e):
        if e.key()==Qt.Key_Space:self.espacio=False;self.unsetCursor();e.accept();return
        super().keyReleaseEvent(e)
    def dragEnterEvent(self,e):
        if e.mimeData().hasFormat(MIME):e.acceptProposedAction()
        else:super().dragEnterEvent(e)
    def dragMoveEvent(self,e):
        if e.mimeData().hasFormat(MIME):e.acceptProposedAction()
    def dropEvent(self,e):
        if e.mimeData().hasFormat(MIME):
            tipo=bytes(e.mimeData().data(MIME)).decode('utf-8');p=self.mapToScene(e.position().toPoint())
            try:id=self.sesion.insertar(tipo,(p.x(),p.y()));self.seleccionar([id]);e.acceptProposedAction()
            except ValueError as error:self.sesion.aviso.emit(str(error))
