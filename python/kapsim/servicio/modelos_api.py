"""Rutas de modelos y sobrescrituras declarativas para el servicio local."""

import os
from pathlib import Path, PurePosixPath
import re

from ..modelo import Modelo
from ..modelo.documento import Documento
from .problemas import Problema, invalido


ERRORES_DOCUMENTO = (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError)
_RESERVADO = re.compile(r'(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])', re.I)


def ruta_segura(raiz, nombre):
    if not isinstance(nombre, str) or not nombre or len(nombre) > 512:
        raise Problema(400, 'archivo', 'La ruta relativa es inválida')
    partes = nombre.replace('\\', '/').split('/')
    if any(not parte or parte in ('.', '..') or re.search(r'[:*?"<>|\x00-\x1f]', parte)
           or parte.endswith((' ', '.')) for parte in partes):
        raise Problema(400, 'archivo', 'Se requiere una ruta relativa dentro del directorio de trabajo')
    if any(_RESERVADO.fullmatch(parte.split('.')[0]) for parte in partes):
        raise Problema(400, 'archivo', 'Nombre de archivo reservado')
    if partes[0].casefold() in ('.perfil', 'simulaciones'):
        raise Problema(400, 'archivo', 'La ruta corresponde al almacenamiento interno del servicio')
    if PurePosixPath(partes[-1]).suffix.lower() != '.kapsim':
        raise Problema(400, 'archivo', 'Se requiere un documento .kapsim')
    try:
        ruta = raiz.joinpath(*partes).resolve()
    except (OSError, RuntimeError, ValueError):
        raise Problema(400, 'archivo', 'No se pudo resolver la ruta relativa') from None
    if not ruta.is_relative_to(raiz):
        raise Problema(400, 'archivo', 'Ruta fuera del directorio de trabajo')
    internos = ruta.relative_to(raiz).parts
    if internos and internos[0].casefold() in ('.perfil', 'simulaciones'):
        raise Problema(400, 'archivo', 'La ruta corresponde al almacenamiento interno del servicio')
    return ruta


def listar_modelos(raiz, limite, offset):
    """Solo inventaría archivos reales. No recorre enlaces ni junctions."""
    def real(ruta):
        try:
            return ruta.resolve() == ruta
        except (OSError, RuntimeError, ValueError):
            return False

    modelos = []
    for carpeta, directorios, archivos in os.walk(raiz, followlinks=False):
        padre = Path(carpeta)
        directorios[:] = sorted(
            nombre for nombre in directorios
            if not nombre.startswith('.') and (padre != raiz or nombre.casefold() != 'simulaciones')
            and real(padre / nombre)
        )
        for nombre in sorted(archivos):
            if not nombre.startswith('.') and nombre.lower().endswith('.kapsim'):
                relativo = (padre / nombre).relative_to(raiz).as_posix()
                try:
                    if ruta_segura(raiz, relativo) == padre / nombre and (padre / nombre).is_file():
                        modelos.append(relativo)
                except Problema:
                    continue
                if len(modelos) > offset + limite:
                    return {'modelos': modelos[offset:offset + limite], 'siguiente': offset + limite}
    return {'modelos': modelos[offset:offset + limite], 'siguiente': None}


def leer_modelo(raiz, nombre, *, codigo_ausente=404):
    ruta = ruta_segura(raiz, nombre)
    try:
        if not ruta.is_file():
            raise FileNotFoundError
        return Documento.cargar(ruta)
    except OSError as exc:
        registro = raiz / 'errores_archivo.log'
        try:
            if not registro.is_symlink() and registro.resolve() == registro:
                with registro.open('a', encoding='utf-8') as salida:
                    salida.write(f'{ruta}: {exc!r}\n')
        except (OSError, ValueError, RuntimeError):
            pass
        raise Problema(codigo_ausente, 'archivo', 'No se pudo abrir el documento del directorio de trabajo') from None
    except ERRORES_DOCUMENTO as exc:
        raise invalido(exc, 'archivo') from None


def _sobrescribir(modelo, referencia, valor):
    ruta, separador, variable = referencia.rpartition('.mascara.')
    if separador:
        componente = modelo._componente_recursivo(ruta, sufijo='.mascara.' + variable)
        if componente.tipo != 'subsistema':
            raise ValueError('La máscara requiere un subsistema')
        mascara = componente.parametros.get('mascara', {})
        if not isinstance(mascara, dict) or variable not in mascara:
            raise ValueError('Variable de máscara inexistente')
        mascara[variable] = valor
        return
    if referencia.startswith('variables.'):
        variable = referencia.removeprefix('variables.')
        if variable not in modelo.variables:
            raise ValueError('Variable de documento inexistente')
        modelo.variables[variable] = valor
        return
    modelo.parametro(referencia, valor)


def aplicar(modelo, cambios, campo='parametros'):
    if not isinstance(cambios, dict) or len(cambios) > 128:
        raise Problema(422, campo, 'Indique un objeto con hasta 128 sobrescrituras')
    for referencia, valor in cambios.items():
        try:
            _sobrescribir(modelo, referencia, valor)
        except ERRORES_DOCUMENTO as exc:
            raise invalido(exc, f'{campo}.{referencia}') from None


def cargar_peticion(raiz, body, *, directo=False):
    if directo and not ('documento' in body or 'archivo' in body):
        body = {'documento': body}
    if ('documento' in body) == ('archivo' in body):
        raise Problema(422, 'documento', 'Indique documento o archivo, exactamente uno')
    if 'archivo' in body:
        documento = leer_modelo(raiz, body['archivo'], codigo_ausente=422)
    else:
        try:
            documento = Documento.desde_dict(body['documento'])
        except ERRORES_DOCUMENTO as exc:
            raise invalido(exc, 'documento') from None
    modelo = Modelo(documento)
    aplicar(modelo, body.get('parametros', {}))
    return modelo
