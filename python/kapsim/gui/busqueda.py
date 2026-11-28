"""Paleta de comandos y búsqueda navegable dentro del modelo."""
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import partial
import unicodedata

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from ..catalogo import CATALOGO, obtener
from .inicio import carpeta_ejemplos, nombre_ejemplo
from .navegacion import inventario


def normalizar(texto):
    return ''.join(c for c in unicodedata.normalize('NFKD', texto.casefold())
                   if not unicodedata.combining(c))


@dataclass
class Entrada:
    titulo: str
    detalle: str
    claves: tuple
    ejecutar: object


def puntuacion(token, campos, difusa):
    mejor = 0
    for campo in campos:
        if token == campo:
            return 100
        if campo.startswith(token):
            mejor = max(mejor, 85)
        elif token in campo:
            mejor = max(mejor, 75)
        elif difusa and len(token) >= 3:
            for palabra in campo.split():
                resto = iter(palabra)
                if all(c in resto for c in token):
                    mejor = max(mejor, 52)
                elif len(token) >= 4 and abs(len(token) - len(palabra)) <= 2:
                    similitud = SequenceMatcher(None, token, palabra).ratio()
                    if similitud >= .75:
                        mejor = max(mejor, int(50 * similitud))
    return mejor


class Buscador(QDialog):
    def __init__(self, ventana, titulo, pista, entradas, *, difusa=False):
        super().__init__(ventana)
        self.setWindowTitle(titulo)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(560, 430)
        self.entradas = [(e, tuple(normalizar(c) for c in e.claves)) for e in entradas]
        self.difusa = difusa
        self.elegida = None
        layout = QVBoxLayout(self)
        self.consulta = QLineEdit(placeholderText=pista)
        self.consulta.setAccessibleName(titulo)
        self.resultados = QListWidget()
        self.estado = QLabel()
        layout.addWidget(self.consulta)
        layout.addWidget(self.resultados)
        layout.addWidget(self.estado)
        self.consulta.textChanged.connect(self.filtrar)
        self.consulta.returnPressed.connect(self.elegir)
        self.resultados.itemActivated.connect(lambda _: self.elegir())
        self.consulta.installEventFilter(self)
        self.finished.connect(self.terminar)
        self.filtrar('')

    def filtrar(self, consulta):
        tokens = normalizar(consulta).split()
        resultados = []
        for indice, (_, campos) in enumerate(self.entradas):
            notas = [puntuacion(t, campos, self.difusa) for t in tokens]
            if all(notas):
                resultados.append((-sum(notas), indice))
        self.resultados.clear()
        for _, indice in sorted(resultados)[:200]:
            e, _ = self.entradas[indice]
            item = QListWidgetItem(e.titulo + '  ·  ' + e.detalle)
            item.setData(Qt.UserRole, indice)
            self.resultados.addItem(item)
        self.resultados.setCurrentRow(0)
        n = len(resultados)
        self.estado.setText('Sin coincidencias' if not n else f'{min(n, 200)} de {n} coincidencias' if n > 200 else f'{n} coincidencias')

    def eventFilter(self, objeto, evento):
        if objeto is self.consulta and evento.type() == QEvent.KeyPress:
            tecla = evento.key()
            if tecla in (Qt.Key_Down, Qt.Key_Up):
                fila = self.resultados.currentRow() + (1 if tecla == Qt.Key_Down else -1)
                self.resultados.setCurrentRow(max(0, min(fila, self.resultados.count() - 1)))
                return True
        return super().eventFilter(objeto, evento)

    def elegir(self):
        item = self.resultados.currentItem()
        if item:
            self.elegida = self.entradas[item.data(Qt.UserRole)][0]
            self.accept()

    def terminar(self,_):
        self.parentWidget().activateWindow()
        if self.elegida:
            self.elegida.ejecutar()


def abrir_paleta(w):
    entradas = []
    for d in CATALOGO.values():
        entradas.append(Entrada('Insertar ' + d.nombre, d.categoria,
                                (d.nombre, d.identificador, d.categoria, 'insertar'),
                                partial(w.insertar, d.identificador)))
    for clave, accion in w.acciones.items():
        if clave != 'paleta' and accion.isEnabled():
            nombre = accion.text().replace('&', '')
            entradas.append(Entrada(nombre, 'Acción', (nombre, clave), accion.trigger))
    ejemplos = carpeta_ejemplos()
    for ruta in sorted((*ejemplos.glob('*.kapsim'), *(ejemplos / 'editor').glob('*.kapsim'))):
        nombre = nombre_ejemplo(ruta)
        entradas.append(Entrada('Abrir ' + nombre, 'Ejemplo', (nombre, ruta.stem.replace('_', ' '), 'abrir ejemplo'),
                                partial(w.abrir_archivo, ruta)))
    dialogo = Buscador(w, 'Paleta de comandos', 'Componente, acción o ejemplo…', entradas, difusa=True)
    dialogo.setObjectName('paleta_comandos')
    dialogo.open()


def buscar_modelo(w):
    entradas = []
    for u, c in inventario(w.sesion.raiz):
        d = obtener(c.tipo)
        detalles = tuple(f'{p.nombre}={c.parametros.get(p.nombre, p.defecto)}'
                         for p in d.parametros)
        entradas.append(Entrada(u.texto, d.nombre, (u.texto, d.nombre, c.tipo, *detalles),
                                partial(w.ir_a_componente, u.ruta, c.id)))
    dialogo = Buscador(w, 'Buscar en el modelo', 'Nombre, tipo o parámetro…', entradas)
    dialogo.setObjectName('buscar_modelo')
    dialogo.open()
