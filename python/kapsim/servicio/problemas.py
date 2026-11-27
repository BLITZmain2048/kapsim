"""Errores HTTP locales en el formato de RFC 9457."""

import re

from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


TITULOS = {
    400: 'Solicitud incorrecta', 401: 'Autenticación requerida',
    403: 'Acceso prohibido', 404: 'Recurso inexistente',
    405: 'Método no permitido', 409: 'Conflicto con el estado del recurso',
    413: 'Contenido demasiado grande', 422: 'Contenido inválido',
    500: 'Error interno',
}

_RUTA_ABSOLUTA = re.compile(r"""(?<![\w.:/])(?:[A-Za-z]:[\\/]|\\\\|/)(?:[^'"\r\n<>]+)""")


def seguro(texto, limite=500):
    return _RUTA_ABSOLUTA.sub('[ruta local]', str(texto))[:limite]


def detalle(codigo, campo, causa):
    causa = seguro(causa)
    return {'type': 'about:blank', 'title': TITULOS.get(codigo, 'Error HTTP'),
            'status': codigo, 'detail': causa, 'campo': seguro(campo), 'causa': causa}


def respuesta(codigo, campo, causa, headers=None, *, candidatas=()):
    problema = detalle(codigo, campo, causa)
    if candidatas:
        problema['candidatas'] = [seguro(ruta, None) for ruta in candidatas]
    return JSONResponse(problema, status_code=codigo,
                        media_type='application/problem+json', headers=headers)


class Problema(HTTPException):
    def __init__(self, codigo, campo, causa, *, candidatas=()):
        self.campo = campo
        self.candidatas = candidatas
        super().__init__(codigo, causa)


def invalido(exc, campo):
    causa = seguro(exc)
    posible, sep, resto = causa.partition(': ')
    if sep and re.fullmatch(r'[\w./\[\]-]+', posible):
        campo = f'{campo}.{posible}'
        causa = resto
    return Problema(422, campo, causa, candidatas=getattr(exc, 'candidatas', ()))


def ejemplo_error(codigo, campo, causa):
    muestra = detalle(codigo, campo, causa)
    return {
        'description': TITULOS[codigo],
        'content': {'application/problem+json': {
            'schema': {'type': 'object', 'required': list(muestra),
                       'properties': {**{k: {'type': 'integer' if k == 'status' else 'string'}
                                         for k in muestra},
                                      'candidatas': {'type': 'array', 'items': {'type': 'string'}}}},
            'example': muestra,
        }},
    }
