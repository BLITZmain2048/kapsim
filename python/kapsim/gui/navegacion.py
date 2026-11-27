"""Ubicaciones de componentes y diagnósticos en las hojas del modelo."""
import re
from collections import defaultdict
from dataclasses import dataclass

from ..modelo.documento import Documento
from ..modelo.jerarquia import aplanar


@dataclass(frozen=True)
class Ubicacion:
    ruta: tuple
    nombres: tuple
    id: str
    nombre: str

    @property
    def texto(self):
        return ' / '.join((*self.nombres, self.nombre))


def hojas(doc, ruta=(), nombres=()):
    yield ruta, nombres, doc
    for c in doc.componentes:
        if c.tipo == 'subsistema':
            hijo = c.contenido
            if not isinstance(hijo, Documento):
                hijo = Documento.desde_dict(hijo)
            yield from hojas(hijo, (*ruta, c.id), (*nombres, c.nombre))


def inventario(doc):
    for ruta, nombres, hoja in hojas(doc):
        for c in hoja.componentes:
            yield Ubicacion(ruta, nombres, c.id, c.nombre), c


def nombres_motor(doc):
    """Usa los nombres efectivos de compilación, incluidas las hojas homónimas."""
    ubicaciones = list(inventario(doc))
    por_id = {u.id: u for u, _ in ubicaciones}
    try:
        plano = aplanar(doc)
    except (ValueError, TypeError, KeyError):
        por_nombre = defaultdict(list)
        for u, _ in ubicaciones:
            por_nombre[u.nombre].append(u)
        return {n: us[0] for n, us in por_nombre.items() if len(us) == 1}
    return {c.nombre: por_id[c.id] for c in plano.componentes}


def localizar_error(texto, documento):
    coincidencias = []
    for nombre, u in nombres_motor(documento).items():
        patron = r'(?<![\w.])' + re.escape(nombre) + r'(?:\.(?:canal|diodo))?(?![\w.])'
        token = re.search(patron, texto)
        if token:
            coincidencias.append((token.start(), u))
    return [u for _, u in sorted(coincidencias, key=lambda par: par[0])]
