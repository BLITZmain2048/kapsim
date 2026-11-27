"""Resolución de componentes sin descartar coincidencias en otros niveles."""

from .documento import Documento


class ReferenciaAmbigua(ValueError):
    def __init__(self, referencia, candidatas):
        self.candidatas = tuple(candidatas)
        super().__init__(f'Referencia ambigua {referencia}. Rutas candidatas: ' +
                         ', '.join(self.candidatas))


def _rutas(documento, nombre, prefijo=''):
    for componente in documento.componentes:
        ruta = prefijo + componente.nombre
        if componente.nombre == nombre:
            yield ruta
        if componente.tipo == 'subsistema':
            hijo = componente.contenido
            if not isinstance(hijo, Documento):
                hijo = Documento.desde_dict(hijo)
            yield from _rutas(hijo, nombre, ruta + '/')


def resolver_componente(modelo, nombre, sufijo=''):
    """Resuelve un nombre único o una ruta exacta relativa al modelo."""
    if not isinstance(nombre, str) or not nombre:
        raise ValueError('Referencia de componente: requiere un nombre')
    if '/' in nombre:
        ruta = nombre.removeprefix('./')
    else:
        coincidencias = sorted(_rutas(modelo.documento, nombre))
        if not coincidencias:
            raise ValueError('Componente inexistente: ' + nombre)
        if len(coincidencias) > 1:
            candidatas = [(p if '/' in p else './' + p) + sufijo for p in coincidencias]
            raise ReferenciaAmbigua(nombre + sufijo, candidatas)
        ruta = coincidencias[0]
    partes = ruta.split('/')
    if not all(partes):
        raise ValueError('Ruta de componente inválida')
    documento = modelo.documento
    enlaces = []
    for indice, tramo in enumerate(partes):
        candidatos = [c for c in documento.componentes if c.nombre == tramo]
        if len(candidatos) > 1:
            raise ValueError('La ruta contiene un nombre duplicado en el mismo nivel: ' + tramo)
        if not candidatos:
            raise ValueError('Componente inexistente en la ruta: ' + nombre)
        componente = candidatos[0]
        if indice < len(partes) - 1:
            if componente.tipo != 'subsistema':
                raise ValueError('El tramo de la ruta no es un subsistema: ' + tramo)
            documento = componente.contenido
            if not isinstance(documento, Documento):
                documento = Documento.desde_dict(documento)
                enlaces.append((componente, documento))
    for padre, contenido in enlaces:
        padre.contenido = contenido
    return componente
