"""Pintura compartida por lienzo, miniaturas de biblioteca e inicio."""
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QPainter,QPixmap,QIcon,QColor,QFont
from ..catalogo import obtener
from ..catalogo.simbolos import simbolo

def pintar(p,tipo,parametros=None,color='#20a89b',giro=0,espejo=False):
 p.save();pluma=p.pen();pluma.setColor(QColor(color));pluma.setWidthF(1.8);p.setPen(pluma);p.setBrush(Qt.NoBrush)
 for s in simbolo(tipo,obtener(tipo).nombre,parametros):
  t=s['tipo']
  if t=='linea':
   pts=s['puntos']
   for a,b in zip(pts,pts[1:]):p.drawLine(QPointF(*a),QPointF(*b))
  elif t=='arco':p.drawArc(QRectF(*s['rectangulo']),int(s['inicio']*16),int(s['angulo']*16))
  elif t=='rectangulo':p.drawRect(QRectF(*s['rectangulo']))
  elif t=='texto':
   f=p.font();f.setPointSizeF(max(9,s.get('tamano',11)));p.setFont(f);x,y=s['posicion'];rect=QRectF(x-45,y-14,90,28)
   p.save();p.translate(x,y);p.scale(-1 if espejo else 1,1);p.rotate(-giro);p.drawText(QRectF(-75,-45,150,90) if tipo=='subsistema' else QRectF(-45,-14,90,28),Qt.AlignCenter|Qt.TextWordWrap,s['texto']);p.restore()
 p.restore()

def miniatura(tipo):
 pix=QPixmap(96,64);pix.fill(Qt.transparent);p=QPainter(pix);p.setRenderHint(QPainter.Antialiasing);p.translate(48,32);p.scale(.4,.4) if tipo=='subsistema' else p.scale(.7,.7);pintar(p,tipo);p.end();return QIcon(pix)
