"""Detalle de catálogo y acciones del menú contextual de la hoja."""
from functools import partial
from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTreeWidgetItemIterator

from ..catalogo import obtener


def detalle_catalogo(tipo, puertos, nombre=None):
    d = obtener(tipo)
    titulo = f'{nombre} · {d.nombre}' if nombre else d.nombre
    texto = [f'<b>{escape(titulo)}</b><br>{escape(d.categoria)} · {escape(tipo)}']
    if puertos:
        filas = [f'{q.nombre} · {q.dominio} · {q.direccion}'
                 + (f' [{q.unidad}]' if q.unidad != '1' else '')
                 + (' (opcional)' if not q.obligatorio else '') for q in puertos]
        texto.append('<b>Puertos</b><br>' + '<br>'.join(map(escape, filas)))
    if d.parametros:
        filas = [f'{q.nombre}' + (f' [{q.unidad}]' if q.unidad != '1' else '')
                 + f' · {q.descripcion}' for q in d.parametros]
        texto.append('<b>Parámetros</b><br>' + '<br>'.join(map(escape, filas)))
    return '<p>' + '</p><p>'.join(texto) + '</p>'


def mostrar_biblioteca(w, tipo):
    d = obtener(tipo)
    w.dock_biblioteca.show()
    w.busqueda.setText(d.nombre)
    it = QTreeWidgetItemIterator(w.biblioteca)
    while it.value():
        item = it.value()
        if item.data(0, Qt.UserRole) == tipo:
            item.parent().setExpanded(True)
            w.biblioteca.setCurrentItem(item)
            w.biblioteca.scrollToItem(item)
            w.biblioteca.setFocus()
            return
        it += 1


def extender_menu(w, menu, objeto):
    clase = objeto.data(1)
    id = objeto.data(0)

    def seleccionar_y(llamar, *, solo=False):
        if solo or id not in w.lienzo.seleccion():
            w.lienzo.seleccionar([id])
        llamar()

    def agregar(texto, fn):
        menu.addAction(texto).triggered.connect(fn)

    if clase == 'anotacion':
        agregar('Editar anotación…', lambda: w.lienzo.anotacionSolicitada.emit(objeto.datos))
        agregar('Borrar anotación', lambda: w.sesion.borrar({id}))
        return
    if clase != 'componente':
        return

    def propiedades():
        w.dock_inspector.show()
        campo = w.campos.get('nombre')
        if campo:
            campo.setFocus()
            campo.selectAll()

    if objeto.c.tipo == 'subsistema':
        agregar('Abrir subsistema', lambda: w.entrar_subsistema(id))
    if not menu.isEmpty():
        menu.addSeparator()
    for clave in ('rotar', 'espejo', 'agrupar', 'duplicar', 'borrar', 'zoom_seleccion'):
        accion = w.acciones[clave]
        agregar(accion.text(), partial(seleccionar_y, accion.trigger))
    if objeto.c.tipo == 'subsistema':
        agregar('Desagrupar subsistema', lambda: seleccionar_y(w.desagrupar, solo=True))
    if objeto.c.rotulos:
        def restablecer():
            def cambio(d):
                next(c for c in d.componentes if c.id == id).rotulos.clear()
            w.sesion.editar('Restablecer rótulos', cambio)
        agregar('Restablecer posición de los rótulos', restablecer)
    menu.addSeparator()
    agregar('Propiedades', lambda: seleccionar_y(propiedades, solo=True))
    agregar('Buscar en biblioteca', lambda: mostrar_biblioteca(w, objeto.c.tipo))
