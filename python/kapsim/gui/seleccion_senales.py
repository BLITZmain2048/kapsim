"""Selector visual de canales: identificadores estables y nombres de ingeniería."""
import copy
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QComboBox,QPushButton,QTreeWidget,QTreeWidgetItem,QDialogButtonBox,QInputDialog

class SelectorSenales(QDialog):
    def __init__(self,res,paneles,parent=None):
        super().__init__(parent)
        from .osciloscopio import nombre_visible
        self.setWindowTitle('Señales y paneles');self.resize(700,570);self.paneles=copy.deepcopy(paneles) or [{'nombre':'Panel 1','senales':[]}];self.actual=0;v=QVBoxLayout(self);fila=QHBoxLayout();v.addLayout(fila);fila.addWidget(QLabel('Panel'));self.combo=QComboBox();self.combo.addItems([p['nombre'] for p in self.paneles]);fila.addWidget(self.combo,1);b=QPushButton('Añadir panel');fila.addWidget(b);b.clicked.connect(self.nuevo)
        self.buscar=QLineEdit();self.buscar.setPlaceholderText('Buscar señal o componente…');v.addWidget(self.buscar);self.arbol=QTreeWidget();self.arbol.setHeaderLabels(['Señal','Unidad']);v.addWidget(self.arbol,1);self.items={};grupos={}
        for n in res.nombres:
            if n in ('t','lado'):continue
            grupo='Máquinas y control' if n.startswith('y:') else 'Tensiones' if n.startswith('v:') else 'Corrientes' if n.startswith(('i:','i2:')) else 'Estados'
            if grupo not in grupos:grupos[grupo]=QTreeWidgetItem(self.arbol,[grupo])
            i=QTreeWidgetItem(grupos[grupo],[nombre_visible(n),res.unidades.get(n,'SI')]);i.setData(0,Qt.UserRole,n);i.setToolTip(0,n);i.setFlags(i.flags()|Qt.ItemIsUserCheckable);i.setCheckState(0,Qt.Unchecked);self.items[n]=i
        self.arbol.expandAll();self.arbol.resizeColumnToContents(0);self.combo.currentIndexChanged.connect(self.cambiar);self.buscar.textChanged.connect(self.filtrar);self.error=QLabel();v.addWidget(self.error);botones=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);v.addWidget(botones);botones.accepted.connect(self.aceptar);botones.rejected.connect(self.reject);self.mostrar()
    def guardar_actual(self):self.paneles[self.actual]['senales']=[n for n,i in self.items.items() if i.checkState(0)==Qt.Checked]
    def mostrar(self):
        seleccion=set(self.paneles[self.actual]['senales'])
        for n,i in self.items.items():i.setCheckState(0,Qt.Checked if n in seleccion else Qt.Unchecked)
    def cambiar(self,j):self.guardar_actual();self.actual=j;self.mostrar()
    def nuevo(self):
        n,ok=QInputDialog.getText(self,'Nuevo panel','Nombre del panel')
        if ok and n.strip() and len(self.paneles)<32:self.guardar_actual();self.paneles.append({'nombre':n.strip(),'senales':[]});self.combo.addItem(n.strip());self.combo.setCurrentIndex(len(self.paneles)-1)
    def filtrar(self,t):
        t=t.casefold()
        for n,i in self.items.items():i.setHidden(t not in (n+' '+i.text(0)).casefold())
    def aceptar(self):
        self.guardar_actual()
        if any(len(p['senales'])>64 for p in self.paneles):self.error.setText('Máximo 64 señales por panel');return
        self.paneles=[p for p in self.paneles if p['senales']]
        if not self.paneles:self.error.setText('Seleccione al menos una señal');return
        self.accept()
