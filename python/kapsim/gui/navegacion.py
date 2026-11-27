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


def hojas(doc, ruta=(), nombres=(), *, materializar=False):
    yield ruta, nombres, doc
    for c in doc.componentes:
        if c.tipo == 'subsistema':
            hijo = c.contenido
            if not isinstance(hijo, Documento):
                hijo = Documento.desde_dict(hijo)
                if materializar:
                    c.contenido = hijo
            yield from hojas(hijo, (*ruta, c.id), (*nombres, c.nombre), materializar=materializar)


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


def etiquetas_globales(doc, ruta=(), nombres=()):
    """Agrupa emisores y conexiones globales por nombre y dominio."""
    grupos = defaultdict(list)
    for ids, niveles, hoja in hojas(doc, ruta, nombres):
        for c in hoja.componentes:
            if c.tipo == 'goto' and c.parametros.get('alcance') == 'global':
                grupos['Goto', 'senal', c.parametros.get('etiqueta', 'senal')].append(
                    Ubicacion(ids, niveles, c.id, c.nombre)
                )
        for e in hoja.etiquetas:
            if e.alcance == 'global' and not e.referencia:
                grupos['Red', e.dominio, e.nombre].append(
                    Ubicacion(ids, niveles, e.extremo.get('componente'), e.nombre)
                )
    return grupos


def diagnostico_globales(doc):
    for (tipo, dominio, nombre), lugares in etiquetas_globales(doc).items():
        if tipo == 'Goto' and len(lugares) > 1:
            texto = f'Goto global «{nombre}» tiene {len(lugares)} emisores'
        elif tipo == 'Red' and len({u.ruta for u in lugares}) > 1:
            texto = f'Red global «{nombre}» ({dominio}) conecta varias hojas'
        else:
            continue
        rutas = ', '.join(dict.fromkeys(' / '.join(u.nombres) or 'Modelo' for u in lugares))
        yield f'{texto} · {rutas}', lugares[0]
