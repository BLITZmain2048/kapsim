"""Lienzo de esquemas Qt: símbolos declarativos, navegación y cableado ortogonal."""
import math,copy
from PySide6.QtCore import Qt,QRectF,QPointF,Signal,QMimeData,QTimer
from PySide6.QtGui import QColor,QPen,QBrush,QPainter,QPainterPath,QPainterPathStroker,QPolygonF
from PySide6.QtWidgets import QGraphicsView,QGraphicsScene,QGraphicsItem,QGraphicsPathItem,QGraphicsEllipseItem,QApplication
from ..catalogo import obtener
from .simbolos import pintar
from ..modelo.documento import posicion_puerto
from .documento import puertos,extremo_xy,dominio_extremo,ruteo_extremos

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

class ComponenteItem(QGraphicsItem):
    def __init__(self,c,doc):
        super().__init__();self.c=c;self.puertos=puertos(c,doc);self.id=c.id;self.glifo=doc.metadatos.get('glifos',{}).get(c.nombre);self.conectados={e['puerto'] for w in doc.cables for e in (w.desde,w.hasta) if e.get('componente')==c.id}|{l.extremo['puerto'] for l in doc.etiquetas if l.extremo.get('componente')==c.id};self.setData(0,c.id);self.setData(1,'componente')
        self.setCacheMode(QGraphicsItem.DeviceCoordinateCache)
        self.setFlags(QGraphicsItem.ItemIsSelectable|QGraphicsItem.ItemIsMovable|QGraphicsItem.ItemSendsGeometryChanges)
        self.setPos(*c.posicion);self.setZValue(2);self.setToolTip(c.nombre+' · '+obtener(c.tipo).nombre)
    def boundingRect(self):
        pts=[puerto_local(self.c,q) for q in self.puertos];xs=([-115,115] if self.c.tipo=='subsistema' else [-70,100])+[p.x() for p in pts];ys=[-80,65]+[p.y()+20 for p in pts]
        return QRectF(min(xs)-10,min(ys)-10,max(xs)-min(xs)+30,max(ys)-min(ys)+20)
    def shape(self):
        p=QPainterPath();p.addRect(QRectF(-100,-max(110,2*max((abs(q.posicion[1]) for q in self.puertos),default=30))/2,200,max(110,2*max((abs(q.posicion[1]) for q in self.puertos),default=30))) if self.c.tipo=='subsistema' else QRectF(-34,-34,68,68));return p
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
                alto=max(110,2*max((abs(q.posicion[1]) for q in self.puertos),default=30));b=QPointF(max(-100,min(100,xy.x())),max(-alto/2,min(alto/2,xy.y())));p.setPen(QPen(QColor(COLORES[q.dominio]),1.5));p.drawLine(xy,b)
            p.setPen(QPen(QColor(COLORES[q.dominio]),1.5));p.setBrush(QBrush(QColor(escena.fondo)));p.drawEllipse(xy,3.5,3.5)
            if self.isSelected():
                fuente=p.font();fuente.setPointSizeF(9);p.setFont(fuente);ancho=p.fontMetrics().horizontalAdvance(q.nombre)
                p.drawText(QPointF(xy.x()-ancho-7 if xy.x()<0 else xy.x()+7,xy.y()+4),q.nombre)
        p.setPen(texto)
    def itemChange(self,cambio,valor):
        if cambio==QGraphicsItem.ItemPositionChange and self.scene() and not self.scene().reconstruyendo:return QPointF(round(valor.x()/10)*10,round(valor.y()/10)*10)
        if cambio==QGraphicsItem.ItemPositionHasChanged and self.scene() and not self.scene().reconstruyendo:self.scene().actualizar_cables()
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
        if cambio==QGraphicsItem.ItemPositionHasChanged and self.scene() and not self.scene().reconstruyendo:self.scene().actualizar_cables()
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
        super().__init__();self.w=w;self.id=w.id;self.dominio=dominio;self.signo=1;self.setData(0,w.id);self.setData(1,'cable');self.setFlag(QGraphicsItem.ItemIsSelectable);self.setZValue(0)
        self.setPen(QPen(QColor(COLORES.get(dominio,COLORES['electrico'])),2));self.setToolTip('Cable · '+str(dominio))
    def shape(self):
        s=QPainterPathStroker();s.setWidth(12);return s.createStroke(self.path())
    def paint(self,p,opcion,widget=None):
        if self.isSelected():p.setPen(QPen(QColor('#60a5fa'),4));p.drawPath(self.path())
        else:super().paint(p,opcion,widget)
        if self.dominio=='senal' and not self.path().isEmpty():
            signo=self.signo
            a=self.path().pointAtPercent(.48 if signo==1 else .52);b=self.path().pointAtPercent(.52 if signo==1 else .48);v=b-a;l=math.hypot(v.x(),v.y())
            if l:
                u=QPointF(v.x()/l,v.y()/l);n=QPointF(-u.y(),u.x());p.setPen(Qt.NoPen);p.setBrush(QColor(COLORES['senal']));p.drawPolygon(QPolygonF([b,b-u*9+n*4,b-u*9-n*4]))

class Escena(QGraphicsScene):
    def __init__(self,sesion,parent=None):
        super().__init__(parent);self.sesion=sesion;self.componentes={};self.uniones={};self.cables={};self.oscuro=True;self.fondo='#111827';self.reconstruyendo=False
        self.setSceneRect(-2000,-2000,4000,4000);sesion.cambiado.connect(self.reconstruir);self.reconstruir()
    def reconstruir(self):
        for v in self.views():
            if hasattr(v,'inicio'):v.cancelar_cable()
        seleccion={i.data(0) for i in self.selectedItems()};self.errores=set();self.reconstruyendo=True;self.clear();self.componentes={};self.uniones={};self.cables={}
        try:
            for c in self.sesion.doc.componentes:i=ComponenteItem(c,self.sesion.doc);self.addItem(i);self.componentes[c.id]=i
            for u in self.sesion.doc.uniones:i=UnionItem(u,dominio_extremo(self.sesion.doc,{'union':u.id}));self.addItem(i);self.uniones[u.id]=i
            for w in self.sesion.doc.cables:
                try:dom=dominio_extremo(self.sesion.doc,w.desde) or dominio_extremo(self.sesion.doc,w.hasta)
                except StopIteration:dom='electrico'
                i=CableItem(w,dom);i.signo=direccion_cable(self.sesion.doc,w) if dom=='senal' else 1;self.addItem(i);self.cables[w.id]=i
            self.actualizar_cables()
            from PySide6.QtGui import QFont
            ocupados=[QRectF(c.c.posicion[0]-42,c.c.posicion[1]-42,84,84) for c in self.componentes.values()]
            def rotulo(texto,base,id=None,color=None):
                t=self.addSimpleText(texto,QFont(QApplication.font().family(),10));t.setBrush(QColor(color or ('#e5edf7' if self.oscuro else '#24334a')))
                for dx,dy in [(0,0),(0,-22),(70,0),(-90,0),(0,24),(70,-24),(0,-46),(90,24)]:
                    t.setPos(base[0]+dx,base[1]+dy);rect=t.sceneBoundingRect().adjusted(-3,-2,3,2)
                    if not any(rect.intersects(o) for o in ocupados) and not any(i.path().intersects(rect) for i in self.cables.values()):break
                ocupados.append(rect)
                if id:t.setData(0,id);t.setFlag(QGraphicsItem.ItemIsSelectable)
                t.setData(2,color or 'auto');t.setCacheMode(QGraphicsItem.DeviceCoordinateCache);t.setZValue(5);return t
            for c in self.sesion.doc.componentes:
                x,y=c.posicion;vertical=c.rotacion in (90,270);base=[x+45,y-28] if vertical else [x-35,y-69]
                t=rotulo(c.nombre if c.tipo not in ('subsistema','goto','from') else '',base);t.setParentItem(self.componentes[c.id]);t.setPos(t.pos()-QPointF(x,y))
                d=obtener(c.tipo)
                if d.parametros and c.tipo not in ('constante','subsistema','goto','from','puerto_subsistema'):
                    q=d.parametros[0];v=c.parametros.get(q.nombre,q.defecto)
                    if not isinstance(v,(dict,list)):
                        valor=f'{v:g}' if type(v) in (float,int) else str(v)
                        t=rotulo(valor+(' '+q.unidad if q.unidad!='1' else ''),[x+45,y+3] if vertical else [x-35,y+45]);t.setParentItem(self.componentes[c.id]);t.setPos(t.pos()-QPointF(x,y))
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
            for i in list(self.componentes.values())+list(self.uniones.values())+list(self.cables.values()):i.setSelected(i.id in seleccion)
            self.setSceneRect(self.itemsBoundingRect().adjusted(-1000,-1000,1000,1000).united(QRectF(-2000,-2000,4000,4000)))
        finally:self.reconstruyendo=False
        self.ampliar_lienzo()
    def ampliar_lienzo(self):
        r=QRectF(-2000,-2000,4000,4000)
        for item in self.componentes.values():r=r.united(item.sceneBoundingRect().adjusted(-1000,-1000,1000,1000))
        self.setSceneRect(r)
    def xy(self,e):
        if 'union' in e:p=self.uniones[e['union']].pos()
        else:
            item=self.componentes[e['componente']];q=next(q for q in item.puertos if q.nombre==e['puerto']);p=item.mapToScene(puerto_local(item.c,q))
        return [p.x(),p.y()]
    def actualizar_cables(self):
        for i in self.cables.values():
            w=i.w
            try:a,b=self.xy(w.desde),self.xy(w.hasta)
            except (KeyError,StopIteration):
                i.setPath(camino(w.puntos));i.setPen(QPen(QColor('#ef6464'),2,Qt.DashLine));continue
            ps=ruteo_extremos(w.puntos,a,b)
            i.setPath(camino(ps))
        self.update()
    def confirmar_movimiento(self):
        posiciones={i.id:[i.pos().x(),i.pos().y()] for i in list(self.componentes.values())+list(self.uniones.values()) if [i.pos().x(),i.pos().y()]!=(i.c.posicion if isinstance(i,ComponenteItem) else next(u.posicion for u in self.sesion.doc.uniones if u.id==i.id))}
        if posiciones:self.sesion.mover(posiciones)
    def drawBackground(self,p,rect):
        p.fillRect(rect,QColor(self.fondo));p.setPen(QPen(QColor('#243047' if self.oscuro else '#dce3ed'),0));vista=self.views()[0] if self.views() else None;zoom=vista.transform().m11() if vista else 1;paso=paso_cuadricula(zoom)
        if vista:rect=rect.intersected(vista.mapToScene(vista.viewport().rect()).boundingRect().adjusted(-paso,-paso,paso,paso))
        x=math.floor(rect.left()/paso)*paso;y=math.floor(rect.top()/paso)*paso
        puntos=[QPointF(xx,yy) for xx in range(int(x),int(rect.right())+paso,paso) for yy in range(int(y),int(rect.bottom())+paso,paso)]
        if puntos:p.drawPoints(puntos)

class Lienzo(QGraphicsView):
    coordenadas=Signal(float,float)
    zoomCambiado=Signal(float)
    etiquetaSolicitada=Signal(object)
    medirSolicitado=Signal(object)
    subsistemaSolicitado=Signal(str)
    def __init__(self,sesion,parent=None):
        self.escena=Escena(sesion);super().__init__(self.escena,parent);self.escena.setParent(self);self.sesion=sesion;self.inicio=None;self.quiebres=[];self.previa=None;self.espacio=False;self.paneo=None
        self.setRenderHints(QPainter.Antialiasing|QPainter.TextAntialiasing);self.setViewportUpdateMode(QGraphicsView.BoundingRectViewportUpdate)
        self.setDragMode(QGraphicsView.RubberBandDrag);self.setTransformationAnchor(QGraphicsView.NoAnchor);self.setResizeAnchor(QGraphicsView.AnchorViewCenter);self.setAcceptDrops(True);self.setMouseTracking(True);self.centerOn(0,0)
    def centro(self):p=self.mapToScene(self.viewport().rect().center());return [p.x(),p.y()]
    def seleccion(self):return {i.data(0) for i in self.escena.selectedItems() if i.data(0)}
    def seleccionar(self,ids):
        self.escena.clearSelection()
        for id in ids:
            i=self.escena.componentes.get(id) or self.escena.uniones.get(id) or self.escena.cables.get(id)
            if i:i.setSelected(True)
    def ajustar(self):
        if self.escena.items():
            r=self.escena.itemsBoundingRect()
            self.fitInView(r.adjusted(-45,-45,45,45),Qt.KeepAspectRatio);self.zoomCambiado.emit(self.transform().m11())
    def wheelEvent(self,e):
        antes=self.mapToScene(e.position().toPoint());factor=1.15 if e.angleDelta().y()>0 else 1/1.15;z=self.transform().m11()*factor
        if .12<=z<=5:
            self.scale(factor,factor);despues=self.mapToScene(e.position().toPoint());delta=despues-antes;self.translate(delta.x(),delta.y());self.zoomCambiado.emit(z)
        e.accept()
    def puerto_en(self,p):
        tolerancia=9/self.transform().m11()
        for item in self.escena.componentes.values():
            for q in item.puertos:
                xy=item.mapToScene(puerto_local(item.c,q))
                if math.hypot(xy.x()-p.x(),xy.y()-p.y())<tolerancia:return {'componente':item.id,'puerto':q.nombre}
        for id,i in self.escena.uniones.items():
            if math.hypot(i.pos().x()-p.x(),i.pos().y()-p.y())<tolerancia:return {'union':id}
        return None
    def iniciar_cable(self,e):
        self.cancelar_cable();self.inicio=e;self.quiebres=[self.escena.xy(e)];self.previa=QGraphicsPathItem();self.previa.setZValue(10);self.previa.setPen(QPen(QColor(COLORES.get(dominio_extremo(self.sesion.doc,e),COLORES['electrico'])),2,Qt.DashLine));self.escena.addItem(self.previa);self.setCursor(Qt.CrossCursor)
    def cancelar_cable(self):
        if self.previa and self.previa.scene():self.escena.removeItem(self.previa)
        self.previa=None;self.inicio=None;self.quiebres=[];self.unsetCursor()
    def mouseDoubleClickEvent(self,e):
        item=next((i for i in self.items(e.position().toPoint()) if isinstance(i,ComponenteItem) and i.c.tipo=='subsistema'),None)
        if item:self.subsistemaSolicitado.emit(item.id);e.accept();return
        super().mouseDoubleClickEvent(e)
    def mousePressEvent(self,e):
        pos=self.mapToScene(e.position().toPoint());extremo=self.puerto_en(pos)
        if e.button()==Qt.MiddleButton or (e.button()==Qt.LeftButton and self.espacio):self.paneo=e.position().toPoint();self.setCursor(Qt.ClosedHandCursor);e.accept();return
        if e.button()==Qt.RightButton:
            from PySide6.QtWidgets import QMenu
            menu=QMenu(self);etiqueta=menu.addAction('Etiqueta de nodo…') if extremo else None
            objeto=next((i for i in self.items(e.position().toPoint()) if isinstance(i,(ComponenteItem,CableItem))),None)
            medir=menu.addAction('Medir tensión / corriente / par / velocidad…') if objeto else None
            elegido=menu.exec(e.globalPosition().toPoint())
            if elegido and elegido==etiqueta:self.etiquetaSolicitada.emit(extremo)
            elif elegido and elegido==medir:self.medirSolicitado.emit(objeto.data(0))
            e.accept();return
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
        super().mousePressEvent(e)
    def mouseMoveEvent(self,e):
        p=self.mapToScene(e.position().toPoint());self.coordenadas.emit(p.x(),p.y())
        cercano=self.puerto_en(p)
        if cercano and 'componente' in cercano:
            item=self.escena.componentes[cercano['componente']];q=next(q for q in item.puertos if q.nombre==cercano['puerto'])
            self.viewport().setToolTip(item.c.nombre+'.'+q.nombre+' · '+q.dominio+' · '+q.direccion)
        else:self.viewport().setToolTip('')
        if self.paneo is not None:
            delta=e.position().toPoint()-self.paneo;self.paneo=e.position().toPoint();self.horizontalScrollBar().setValue(self.horizontalScrollBar().value()-delta.x());self.verticalScrollBar().setValue(self.verticalScrollBar().value()-delta.y());e.accept();return
        if self.inicio and self.previa:self.previa.setPath(camino(self.quiebres+ruta_ortogonal(self.quiebres[-1],[round(p.x()/10)*10,round(p.y()/10)*10])[1:]))
        super().mouseMoveEvent(e)
    def mouseReleaseEvent(self,e):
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
