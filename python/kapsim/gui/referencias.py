"""Conserva el propietario de las señales al cambiar nombres del esquema."""
from collections import defaultdict

from ..catalogo import obtener
from ..modelo.jerarquia import ESTRUCTURALES, jerarquico
from .navegacion import hojas, nombres_motor


class IndiceSenales:
    def __init__(self, componentes):
        self.componentes = defaultdict(set)
        self.columnas = defaultdict(set)
        for nombre, c in componentes:
            if c.tipo in ESTRUCTURALES:
                continue
            self.componentes[nombre].add(c.id)
            for plantilla in obtener(c.tipo).medibles:
                self.columnas[plantilla.format(nombre=nombre)].add((c.id, plantilla))

    def propietarios(self, senal):
        if not isinstance(senal, str):
            return set()
        columnas = self.columnas.get(senal)
        if columnas:
            return columnas
        prefijo = senal[:2]
        nombre = senal[2:]
        sufijo = ''
        if senal.startswith('i2:'):
            prefijo, nombre = 'i2:', senal[3:]
        elif prefijo == 'x:':
            nombre, separador, indice = nombre.rpartition(':')
            if not separador or not indice.isdecimal():
                return set()
            sufijo = ':' + indice
        elif prefijo not in ('i:', 'v@', 'i@', 'w@', 'T@'):
            return set()
        plantilla = prefijo + '{nombre}' + sufijo
        return {(id, plantilla) for id in self.componentes.get(nombre, ())}


def nombres_compilados(raiz):
    if jerarquico(raiz):
        return {u.id: nombre for nombre, u in nombres_motor(raiz).items()}
    return {c.id: c.nombre for c in raiz.componentes}


def renombrar_senales(raiz, componente, nuevo):
    """Resuelve ID y canal en el documento anterior y traduce el nombre final."""
    niveles = [(ruta, d) for ruta, _, d in hojas(raiz, materializar=True)]
    if not any(d.osciloscopios for _, d in niveles):
        componente.nombre = nuevo
        return
    componentes = {c.id: c for _, d in niveles for c in d.componentes}
    nombres = nombres_compilados(raiz)
    plano = IndiceSenales((n, componentes[id]) for id, n in nombres.items())
    enlaces = []
    for ruta, d in niveles:
        if not d.osciloscopios:
            continue
        local = IndiceSenales((c.nombre, c) for c in d.componentes)
        for panel in d.osciloscopios:
            if not isinstance(panel, dict) or not isinstance(panel.get('senales'), list):
                continue
            for i, senal in enumerate(panel['senales']):
                # Un panel interno puede nombrar hojas locales directamente.
                candidatos = local.propietarios(senal) if ruta else plano.propietarios(senal)
                aplanada = not ruta
                if not candidatos:
                    candidatos = plano.propietarios(senal) if ruta else local.propietarios(senal)
                    aplanada = bool(ruta)
                if len(candidatos) == 1:
                    id, plantilla = next(iter(candidatos))
                    enlaces.append((panel, i, id, plantilla, aplanada))

    componente.nombre = nuevo
    finales = nombres_compilados(raiz) if any(e[-1] for e in enlaces) else {}
    for panel, i, id, plantilla, aplanada in enlaces:
        nombre = finales.get(id) if aplanada else componentes[id].nombre
        if nombre is not None:
            panel['senales'][i] = plantilla.format(nombre=nombre)
