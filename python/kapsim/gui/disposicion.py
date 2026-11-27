"""Operaciones geométricas que conservan las conexiones del modelo."""
from functools import partial

def bordes(item, eje):
    rect = item.mapRectToScene(item.shape().boundingRect())
    return (rect.left(), rect.right()) if eje == 0 else (rect.top(), rect.bottom())


def ordenar(vista, eje, modo, texto):
    items = [i for i in vista.escena.componentes.values() if i.isSelected()]
    minimo = 3 if modo == 'distribuir' else 2
    if len(items) < minimo:
        vista.sesion.aviso.emit(f'Seleccione al menos {minimo} componentes.')
        return
    limites = {i.id: bordes(i, eje) for i in items}
    items.sort(key=lambda i: (sum(limites[i.id]), i.id))
    menor = min(a for a, _ in limites.values())
    mayor = max(b for _, b in limites.values())
    if modo == 'distribuir':
        menor = limites[items[0].id][0]
        mayor = limites[items[-1].id][1]
        hueco = (mayor - menor - sum(b - a for a, b in limites.values())) / (len(items) - 1)
    cambios = {}
    siguiente = menor
    for item in items:
        a, b = limites[item.id]
        if modo == 'distribuir':
            delta = siguiente - a
            siguiente += b - a + hueco
        elif modo == 'inicio':
            delta = menor - a
        elif modo == 'fin':
            delta = mayor - b
        else:
            delta = (menor + mayor - a - b) / 2
        pos = [item.x(), item.y()]
        pos[eje] += delta
        cambios[item.id] = pos
    vista.sesion.mover(cambios, texto=texto, rejilla=False)


def instalar_disposicion(w, editar, ver):
    menu = editar.addMenu('Alinear y distribuir')
    for clave, texto, eje, modo in (
        ('izquierda', 'Alinear a la izquierda', 0, 'inicio'),
        ('centro_x', 'Alinear centros horizontales', 0, 'centro'),
        ('derecha', 'Alinear a la derecha', 0, 'fin'),
        ('arriba', 'Alinear arriba', 1, 'inicio'),
        ('centro_y', 'Alinear centros verticales', 1, 'centro'),
        ('abajo', 'Alinear abajo', 1, 'fin'),
        ('distribuir_x', 'Distribuir horizontalmente', 0, 'distribuir'),
        ('distribuir_y', 'Distribuir verticalmente', 1, 'distribuir'),
    ):
        menu.addAction(w.accion(clave, texto, None, partial(ordenar, w.lienzo, eje, modo, texto), 'ajustar'))
    ver.addAction(w.accion('zoom_seleccion', 'Zoom a la selección', 'Shift+F', w.lienzo.ajustar_seleccion, 'ajustar'))
