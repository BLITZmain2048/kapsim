"""Inicio con vistas de ejemplos y recientes; sin cargar la DLL."""
from pathlib import Path
from PySide6.QtCore import Qt,QSize,QRectF
from PySide6.QtGui import QPixmap,QPainter,QIcon
from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel,QListWidget,QListWidgetItem,QListView,QPushButton
from .documento import Sesion
from .lienzo import Escena
from ..modelo.documento import Documento

def carpeta_ejemplos():
 for p in Path(__file__).resolve().parents:
  if (p/'examples').is_dir():return p/'examples'
 return Path(__file__).resolve().parents[1]/'ejemplos'

_MINIATURAS={}
def vista_previa(ruta):
 from PySide6.QtCore import QRectF,QBuffer,QIODevice
 from PySide6.QtGui import QPixmap,QPainter,QIcon
 from .documento import Sesion
 from .lienzo import Escena
 from ..modelo.documento import Documento
 k=(str(ruta),ruta.stat().st_mtime_ns)
 if k not in _MINIATURAS:
  sesion=Sesion();sesion.doc=Documento.cargar(ruta);escena=Escena(sesion);escena.oscuro=False;escena.fondo='#f3f6fa';escena.reconstruir();pix=QPixmap(260,145);pix.fill(Qt.transparent);p=QPainter(pix);p.setRenderHint(QPainter.Antialiasing);escena.render(p,QRectF(0,0,260,145),escena.itemsBoundingRect().adjusted(-20,-20,20,20));p.end();buf=QBuffer();buf.open(QIODevice.WriteOnly);pix.save(buf,'PNG');_MINIATURAS[k]=bytes(buf.data());buf.close()
 pix=QPixmap();pix.loadFromData(_MINIATURAS[k],'PNG');return QIcon(pix)

def crear_inicio(w):
 # --- mejora/identidad ---
 from .identidad import cabecera_inicio
 panel=QWidget();v=QVBoxLayout(panel);v.setContentsMargins(30,24,30,24)
 v.addWidget(cabecera_inicio())
 v.addWidget(QLabel('<h3>Ejemplos y plantillas</h3>'))
 # --- mejora/identidad ---
 lista=QListWidget();lista.setViewMode(QListView.IconMode);lista.setResizeMode(QListView.Adjust);lista.setIconSize(QSize(260,145));lista.setGridSize(QSize(285,185));lista.setWordWrap(True)
 for f in sorted(carpeta_ejemplos().glob('*.kapsim'))+[carpeta_ejemplos()/'editor/accionamiento18.kapsim']:
  i=QListWidgetItem(vista_previa(f),f.stem.replace('_',' ').capitalize());i.setData(Qt.UserRole,str(f));lista.addItem(i)
 lista.itemDoubleClicked.connect(lambda i:w.abrir_archivo(i.data(Qt.UserRole)));v.addWidget(lista,1);v.addWidget(QLabel('<h3>Archivos recientes</h3>'))
 for archivo in w.preferencias.value('recientes',[],type=list)[:4]:
  b=QPushButton(str(archivo));b.clicked.connect(lambda marcado=False,f=archivo:w.abrir_archivo(f));v.addWidget(b)
 b=QPushButton('Crear esquema vacío  ·  Ctrl+N');b.clicked.connect(w.nuevo);v.addWidget(b);return panel
