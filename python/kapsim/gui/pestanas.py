"""Coordina documentos, navegación y recuperación en una ventana."""
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QSignalBlocker
from PySide6.QtGui import QTransform
from PySide6.QtWidgets import QTabBar, QVBoxLayout, QWidget

from .documento import EstadoDocumento


@dataclass
class Pestana:
    estado: EstadoDocumento
    inicio: bool = False
    centro: tuple = (0, 0)
    transformacion: QTransform = field(default_factory=QTransform)
    seleccion: set = field(default_factory=set)
    simulacion: tuple = ()
    docks: list = field(default_factory=list)
    error: tuple | None = None

    @property
    def nombre(self):
        return self.estado.archivo.name if self.estado.archivo else 'Sin título'


class Pestanas:
    def __init__(self, ventana):
        self.w = ventana
        self.barra = QTabBar()
        self.barra.setObjectName('documentos')
        self.barra.setExpanding(False)
        self.barra.setDocumentMode(True)
        self.barra.setTabsClosable(True)
        self.paginas = [Pestana(ventana.sesion.estado, inicio=True)]
        self.indice = 0
        self.barra.addTab(self.actual.nombre)
        self.actual.estado.pila.cleanChanged.connect(ventana.titulo)
        self.barra.currentChanged.connect(self.cambiar)
        self.barra.tabCloseRequested.connect(self.cerrar)
        self.contenedor = QWidget()
        layout = QVBoxLayout(self.contenedor)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.barra)
        layout.addWidget(ventana.central, 1)

    @property
    def actual(self):
        return self.paginas[self.indice]

    def ruta_recuperacion(self, pagina):
        return self.w.recuperacion / ('sesion_' + pagina.estado.id + '.kapsim')

    def actualizar(self):
        for i, p in enumerate(self.paginas):
            estado = p.estado
            self.barra.setTabText(i, p.nombre + ('' if estado.pila.isClean() else ' *'))
            self.barra.setTabToolTip(i, str(estado.archivo or p.nombre))

    def disponible(self):
        if getattr(self.w.simulacion, 'ids', []):
            self.w.aviso('Espere a que finalice la simulación o pulse Detener antes de cambiar de documento.')
            return False
        return True

    def preparar_apertura(self, ruta=None):
        """Reutiliza únicamente la portada vacía o activa una ruta ya abierta."""
        if not self.disponible():
            return False
        if ruta is not None:
            for i, p in enumerate(self.paginas):
                abierta = p.estado.archivo
                if abierta and Path(abierta).resolve() == ruta:
                    self.barra.setCurrentIndex(i)
                    return False
        if not self.actual.inicio:
            p = Pestana(EstadoDocumento(self.w.sesion.grupo))
            p.estado.pila.cleanChanged.connect(self.w.titulo)
            self.paginas.append(p)
            i = self.barra.addTab(p.nombre)
            self.barra.setCurrentIndex(i)
        self.actual.inicio = False
        return True

    def cambiar(self, indice):
        if indice < 0 or indice == self.indice:
            return
        if not self.disponible():
            with QSignalBlocker(self.barra):
                self.barra.setCurrentIndex(self.indice)
            return
        w, anterior = self.w, self.actual
        w.lienzo.setFocus()
        w.lienzo.cancelar_cable()
        anterior.centro = tuple(w.lienzo.centro())
        anterior.transformacion = w.lienzo.transform()
        anterior.seleccion = w.lienzo.seleccion()
        anterior.error = w._error_motor
        self.guardar_resultados(anterior)
        self.indice = indice
        p = self.actual
        self.restaurar_resultados(p)
        w._error_motor = p.error
        w._raiz_error = p.estado.raiz if p.error else None
        w.sesion.activar(p.estado)
        w.central.setCurrentIndex(1 if p.inicio else 0)
        w.lienzo.setTransform(p.transformacion)
        w.lienzo.centerOn(*p.centro)
        w.lienzo.zoomCambiado.emit(p.transformacion.m11())
        w.lienzo.seleccionar(p.seleccion)
        w.validar_en_vivo()

    def guardar_resultados(self, pagina):
        sim = self.w.simulacion
        pagina.simulacion = (
            sim.documento, sim.resultados, sim.reloj.text(), sim.muestra.text(),
            sim.progreso.value(), not sim.progreso.isHidden(),
        )
        pagina.docks += [(d, not d.isHidden()) for d in sim.docks
                         if all(d is not anterior for p in self.paginas for anterior, _ in p.docks)]
        pagina.docks = [(d, not d.isHidden()) for d, _ in pagina.docks]
        for d, _ in pagina.docks:
            d.hide()

    def restaurar_resultados(self, pagina):
        sim = self.w.simulacion
        sim.documento, sim.resultados, reloj, muestra, progreso, visible = (
            pagina.simulacion or (None, [], 'Listo', '', 0, False)
        )
        sim.reloj.setText(reloj)
        sim.muestra.setText(muestra)
        sim.progreso.setValue(progreso)
        sim.progreso.setVisible(visible)
        for d, visible in pagina.docks:
            d.setVisible(visible)

    def cerrar(self, indice):
        if not self.disponible():
            return
        p = self.paginas[indice]
        if not self.w.confirmar_cambios(p):
            return
        if len(self.paginas) == 1:
            nueva = Pestana(EstadoDocumento(self.w.sesion.grupo), inicio=True)
            nueva.estado.pila.cleanChanged.connect(self.w.titulo)
            self.paginas.append(nueva)
            self.barra.addTab(nueva.nombre)
        if indice == self.indice:
            self.barra.setCurrentIndex(indice - 1 if indice else 1)
        for d, _ in p.docks:
            sim = self.w.simulacion
            sim.docks.remove(d)
            sim.ventanas.remove(d.widget())
            d.deleteLater()
        self.ruta_recuperacion(p).unlink(missing_ok=True)
        self.w.sesion.grupo.removeStack(p.estado.pila)
        p.estado.pila.clear()
        p.estado.pila.deleteLater()
        with QSignalBlocker(self.barra):
            self.paginas.pop(indice)
            self.barra.removeTab(indice)
            if indice < self.indice:
                self.indice -= 1
            self.barra.setCurrentIndex(self.indice)
        self.actualizar()
