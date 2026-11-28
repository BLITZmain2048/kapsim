"""Contratos HTTP y WebSocket del servidor KAPSIM."""

import asyncio
import csv
from contextlib import asynccontextmanager
import io
import itertools
import json
from math import prod
from pathlib import Path
import re
import secrets

from fastapi import Body, FastAPI, Path as ParamRuta, Query, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
import numpy as np
from starlette.exceptions import HTTPException

from . import Gestor, TERMINALES, decimar
from .modelos_api import ERRORES_DOCUMENTO, aplicar, cargar_peticion, leer_modelo, listar_modelos
from .problemas import Problema, ejemplo_error, invalido, respuesta, seguro
from .swagger_local import montar_documentacion, RUTA_PUBLICA
from ..modelo import Modelo
from ..modelo.documento import Documento, validar
from ..resultado import Resultado
from .. import __version__


class SeguridadLocal:
    """Filtra Host, Origin, credenciales y tamaño antes de acceder a las rutas."""

    def __init__(self, app, *, token_actual, max_bytes):
        self.app = app
        self.token_actual = token_actual
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        tipo = scope['type']
        if tipo not in ('http', 'websocket'):
            return await self.app(scope, receive, send)
        cab = {k.lower(): v for k, v in scope.get('headers', [])}
        host = cab.get(b'host', b'').lower()
        coincidencia = re.fullmatch(rb'(127\.0\.0\.1|localhost)(?::([0-9]{1,5}))?', host)
        if not coincidencia or (coincidencia[2] and not 1 <= int(coincidencia[2]) <= 65535):
            return await self.rechazar(scope, receive, send, 400, 'Host', 'Use un Host de loopback válido')
        origen = cab.get(b'origin')
        if origen and origen not in (b'http://' + host, b'https://' + host):
            return await self.rechazar(scope, receive, send, 403, 'Origin', 'Se requiere el mismo origen local')
        publico = (tipo == 'http' and scope['path'] in RUTA_PUBLICA
                   and scope['method'] in ('GET', 'HEAD'))
        token = self.token_actual()
        if not publico and not secrets.compare_digest(cab.get(b'authorization', b''), f'Bearer {token}'.encode()):
            return await self.rechazar(scope, receive, send, 401, 'Authorization', 'Incluya un token Bearer válido')
        if tipo == 'websocket':
            scope.setdefault('state', {})['credencial'] = token
            return await self.app(scope, receive, send)

        try:
            largo = int(cab.get(b'content-length', b'0'))
        except ValueError:
            largo = self.max_bytes + 1
        if largo > self.max_bytes:
            return await self.rechazar(scope, receive, send, 413, 'cuerpo', 'Se excedió el tamaño máximo de petición')
        cuerpo = bytearray()
        while True:
            mensaje = await receive()
            if mensaje['type'] == 'http.disconnect':
                return
            cuerpo.extend(mensaje.get('body', b''))
            if len(cuerpo) > self.max_bytes:
                return await self.rechazar(scope, receive, send, 413, 'cuerpo', 'Se excedió el tamaño máximo de petición')
            if not mensaje.get('more_body', False):
                break

        entregado = False

        async def recibir():
            nonlocal entregado
            if not entregado:
                entregado = True
                return {'type': 'http.request', 'body': bytes(cuerpo), 'more_body': False}
            return await receive()

        return await self.app(scope, recibir, send)

    @staticmethod
    async def rechazar(scope, receive, send, codigo, campo, causa):
        if scope['type'] == 'websocket':
            return await send({'type': 'websocket.close', 'code': 1008,
                               'reason': 'Acceso local no autorizado'})
        headers = {'WWW-Authenticate': 'Bearer'} if codigo == 401 else None
        return await respuesta(codigo, campo, causa, headers)(scope, receive, send)


_MODELO_EJEMPLO = {'formato': 'kapsim', 'version': 2, 'componentes': [], 'solver': {}}
_ARCHIVO_EJEMPLO = {'archivo': 'buck.kapsim'}
_ID_EJEMPLO = '00000000000000000000000000000000'
_ESTADO_EJEMPLO = {'id': _ID_EJEMPLO, 'estado': 'pendiente', 'progreso': 0.0, 'error': None}
_DATOS_EJEMPLO = {'senales': ['t', 'v:out'], 'unidades': {'t': 's', 'v:out': 'V'},
                  'datos': [[0.0, 0.0], [0.04, 12.0]], 'eventos': []}


def contrato(ejemplo, codigo=200, *errores):
    respuesta_ok = {'content': {'application/json': {'example': ejemplo}}}
    posibles = {
        400: ('solicitud', 'Revise la ruta, el Host o el JSON'),
        401: ('Authorization', 'Incluya un token Bearer válido'),
        403: ('Origin', 'Se requiere el mismo origen local'),
        404: ('id', 'El recurso solicitado no existe'),
        409: ('estado', 'Resultado no disponible: ejecutando'),
        413: ('cuerpo', 'Se excedió el tamaño máximo de petición'),
        422: ('documento', 'El campo no admite el valor indicado'),
    }
    return {codigo: respuesta_ok, **{e: ejemplo_error(e, *posibles[e])
                                   for e in (400, 401, 403, *errores)}}


def crear_app(directorio, *, token=None, simultaneas=2, max_cola=32,
              max_duracion=300, max_bytes=1024 * 1024, ejemplos=None, lanzador=None):
    """Construye una aplicación autenticada con límites y rutas de trabajo locales."""
    raiz = Path(directorio).resolve()
    empaquetados = Path(__file__).resolve().parents[1] / 'ejemplos'
    carpeta_ejemplos = Path(ejemplos or (
        empaquetados if empaquetados.is_dir() else Path(__file__).resolve().parents[3] / 'examples'
    ))
    gestor = Gestor(raiz / 'simulaciones', simultaneas, max_cola, max_duracion,
                    documento_en_disco=True, lanzador=lanzador)
    limites = {'simultaneas': simultaneas, 'max_cola': max_cola,
               'segundos': max_duracion, 'bytes': max_bytes}

    @asynccontextmanager
    async def vida(app):
        try:
            yield
        finally:
            gestor.cerrar()

    app = FastAPI(title='KAPSIM local', version='1', docs_url=None,
                  redoc_url=None, lifespan=vida)
    app.state.token = token or secrets.token_urlsafe(32)
    app.state.gestor = gestor
    app.add_middleware(SeguridadLocal, token_actual=lambda: app.state.token, max_bytes=max_bytes)
    original_openapi = app.openapi

    def especificacion():
        d = original_openapi()
        d.setdefault('components', {}).setdefault('securitySchemes', {})['BearerLocal'] = {
            'type': 'http', 'scheme': 'bearer', 'description': 'Token de la sesión local',
        }
        d['security'] = [{'BearerLocal': []}]
        d['x-websocket'] = {
            'ruta': '/v1/simulaciones/{id}/ws',
            'autorizacion': 'Authorization: Bearer TOKEN en el handshake',
            'ejemplos': [{'tipo': 'progreso', **_ESTADO_EJEMPLO},
                         {'tipo': 'muestras', 'desde_fila': 0, 'senales': ['t', 'v:out'],
                          'unidades': _DATOS_EJEMPLO['unidades'], 'datos': [[0.0, 0.0]]}],
        }
        return d

    app.openapi = especificacion

    @app.exception_handler(HTTPException)
    async def error_http(request, exc):
        if exc.status_code == 400 and exc.detail == 'There was an error parsing the body':
            return respuesta(400, 'cuerpo', 'JSON inválido o demasiado anidado')
        return respuesta(exc.status_code, getattr(exc, 'campo', 'ruta'), exc.detail, exc.headers,
                         candidatas=getattr(exc, 'candidatas', ()))

    @app.exception_handler(RequestValidationError)
    async def error_peticion(request, exc):
        error = exc.errors()[0]
        ubicacion = error.get('loc', ())
        if error['type'] in ('json_invalid', 'value_error.jsondecode'):
            return respuesta(400, 'cuerpo', 'JSON inválido')
        campo = '.'.join(str(p) for p in ubicacion if p not in ('body', 'query', 'path'))
        causa = {
            'missing': 'Campo obligatorio', 'value_error.missing': 'Campo obligatorio',
            'dict_type': 'Se esperaba un objeto JSON',
            'int_parsing': 'Se esperaba un entero', 'type_error.integer': 'Se esperaba un entero',
        }.get(error['type'], 'El valor no cumple el tipo o los límites del campo')
        return respuesta(422, campo or 'cuerpo', causa)

    @app.exception_handler(Exception)
    async def error_interno(request, exc):
        return respuesta(500, 'servidor', 'No se pudo completar la operación')

    def estado(id):
        try:
            estado_actual = gestor.estado(id)
        except KeyError:
            raise Problema(404, 'id', 'Simulación inexistente') from None
        if estado_actual.get('error'):
            estado_actual['error'] = seguro(estado_actual['error'])
        return estado_actual

    @app.get('/v1/salud', summary='Comprobar disponibilidad',
             responses=contrato({'estado': 'ok'}))
    def salud():
        return {'estado': 'ok'}

    @app.get('/v1/info', summary='Consultar versión y límites',
             responses=contrato({'producto': 'KAPSIM', 'version': __version__,
                                 'formato_documento': 2, 'limites': limites}))
    def info():
        return {'producto': 'KAPSIM', 'version': __version__, 'formato_documento': 2, 'limites': limites}

    @app.get('/v1/catalogo', summary='Consultar tipos, puertos y parámetros',
             responses=contrato([{'identificador': 'R', 'nombre': 'Resistencia'}]))
    def catalogo():
        from ..catalogo import CATALOGO

        return [d.a_dict() for d in CATALOGO.values()]

    @app.get('/v1/modelos', summary='Listar modelos del directorio de trabajo',
             responses=contrato({'modelos': ['convertidores/buck.kapsim'], 'siguiente': None}, 200, 422))
    def modelos(limite: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)):
        return listar_modelos(raiz, limite, offset)

    @app.get('/v1/modelos/{archivo:path}', summary='Obtener un modelo por ruta relativa',
             responses=contrato(_MODELO_EJEMPLO, 200, 404, 422))
    def modelo(archivo: str = ParamRuta(examples=['convertidores/buck.kapsim'])):
        return leer_modelo(raiz, archivo).a_dict()

    @app.post('/v1/validar', summary='Validar un documento o un archivo',
              responses=contrato({'valido': True, 'componentes': 11, 'nodos': []}, 200, 413, 422))
    def comprobar(body: dict = Body(examples=[_ARCHIVO_EJEMPLO])):
        m = cargar_peticion(raiz, body, directo=True)
        try:
            ps, ns, _ = validar(m.documento)
        except ERRORES_DOCUMENTO as exc:
            raise invalido(exc, 'documento') from None
        return {'valido': True, 'componentes': len(ps),
                'nodos': [{k: n[k] for k in ('nombre', 'dominio', 'referencia')} for n in ns]}

    @app.post('/v1/simulaciones', status_code=202, summary='Encolar una simulación',
              responses=contrato(_ESTADO_EJEMPLO, 202, 413, 422))
    def crear(body: dict = Body(examples=[{**_ARCHIVO_EJEMPLO, 'parametros': {'L.L': 0.001}}])):
        m = cargar_peticion(raiz, body)
        try:
            id = gestor.crear(m.documento, body.get('tiempo_limite', min(120, max_duracion)))
        except ERRORES_DOCUMENTO as exc:
            raise invalido(exc, 'documento') from None
        return estado(id)

    @app.get('/v1/simulaciones/{id}', summary='Consultar el progreso',
             responses=contrato(_ESTADO_EJEMPLO, 200, 404))
    def consultar(id: str = ParamRuta(examples=[_ID_EJEMPLO])):
        return estado(id)

    @app.post('/v1/simulaciones/{id}/cancelar', summary='Cancelar una simulación',
              responses=contrato({**_ESTADO_EJEMPLO, 'estado': 'cancelada'}, 200, 404))
    @app.delete('/v1/simulaciones/{id}', summary='Cancelar por identificador',
                responses=contrato({**_ESTADO_EJEMPLO, 'estado': 'cancelada'}, 200, 404))
    def cancelar(id: str = ParamRuta(examples=[_ID_EJEMPLO])):
        estado(id)
        gestor.cancelar(id)
        return estado(id)

    respuestas_resultados = contrato(_DATOS_EJEMPLO, 200, 404, 409, 422)
    respuestas_resultados[200]['content'].update({
        'text/csv': {'schema': {'type': 'string'}, 'example': 't,v:out\n0,0\n0.04,12\n'},
        'application/octet-stream': {'schema': {'type': 'string', 'format': 'binary'},
                                     'examples': {'npz': {'summary': 'NPZ con datos, nombres, unidades y eventos'}}},
    })

    @app.get('/v1/simulaciones/{id}/resultados', summary='Descargar los resultados',
             responses=respuestas_resultados)
    def resultados(
        id: str = ParamRuta(examples=[_ID_EJEMPLO]),
        formato: str = Query('json', description='json, csv o npz', examples=['json']),
        senales: str = Query('', description='Nombres separados por coma', examples=['v:out']),
        puntos: int = Query(2000, description='Presupuesto por señal. 0 conserva todas las filas.', examples=[2000]),
    ):
        s = estado(id)
        if s['estado'] != 'completada':
            raise Problema(409, 'estado', 'Resultado no disponible: ' + s['estado'])
        if formato not in ('json', 'csv', 'npz'):
            raise Problema(422, 'formato', 'Seleccione json, csv o npz')
        if puntos and not 4 <= puntos <= 20000:
            raise Problema(422, 'puntos', 'Use 0 o un presupuesto entre 4 y 20000')
        r = gestor.resultado(id)
        seleccion = list(dict.fromkeys(s.strip() for s in senales.split(','))) if senales else None
        nombres = ['t', *(s for s in (r.nombres if seleccion is None else seleccion) if s != 't')]
        if (seleccion is not None or puntos) and len(nombres) > 65:
            raise Problema(422, 'senales', 'Seleccione hasta 64 señales además del tiempo')
        if any(s not in r.nombres for s in nombres):
            raise Problema(422, 'senales', 'Una o más señales son inexistentes')
        if puntos:
            r = decimar(r, nombres, puntos)
        elif seleccion:
            r = Resultado(datos=np.column_stack([r[s] for s in nombres]),
                          nombres=nombres, unidades=r.unidades, eventos=r.eventos)
        unidades = {s: r.unidades[s] for s in r.nombres if s in r.unidades}
        if formato == 'json':
            return JSONResponse({'senales': r.nombres, 'unidades': unidades,
                                 'datos': r.datos.tolist(), 'eventos': r.eventos})
        if formato == 'csv':
            f = io.StringIO()
            w = csv.writer(f)
            w.writerow(r.nombres)
            w.writerows(r.datos)
            return Response(f.getvalue(), media_type='text/csv',
                            headers={'Content-Disposition': 'attachment; filename="resultado.csv"'})
        f = io.BytesIO()
        np.savez_compressed(f, datos=r.datos, nombres=np.asarray(r.nombres),
                            unidades=json.dumps(unidades), eventos=json.dumps(r.eventos))
        return Response(f.getvalue(), media_type='application/octet-stream',
                        headers={'Content-Disposition': 'attachment; filename="resultado.npz"'})

    @app.post('/v1/barridos', status_code=202, summary='Encolar un barrido cartesiano',
              responses=contrato({'ids': [_ID_EJEMPLO]}, 202, 413, 422))
    def barridos(body: dict = Body(examples=[{**_ARCHIVO_EJEMPLO, 'barrido': {'L.L': [0.0005, 0.001]}}])):
        m = cargar_peticion(raiz, body)
        p = body.get('barrido', {})
        if (not isinstance(p, dict) or not 1 <= len(p) <= 8
                or any(not isinstance(v, list) or not 1 <= len(v) <= 64 for v in p.values())):
            raise Problema(422, 'barrido', 'Indique entre 1 y 8 rutas con listas no vacías de valores')
        if prod(map(len, p.values())) > min(64, max_cola):
            raise Problema(422, 'barrido', 'El barrido excede la cola permitida')
        docs = []
        for valores in itertools.product(*p.values()):
            mm = Modelo(Documento.desde_dict(m.documento.a_dict()))
            aplicar(mm, dict(zip(p, valores)), 'barrido')
            try:
                mm.validar()
            except ERRORES_DOCUMENTO as exc:
                raise invalido(exc, 'barrido') from None
            docs.append(mm.documento)
        try:
            return {'ids': gestor.crear_lote(docs, body.get('tiempo_limite', min(120, max_duracion)))}
        except ERRORES_DOCUMENTO as exc:
            raise invalido(exc, 'barrido') from None

    @app.get('/v1/ejemplos', summary='Listar ejemplos incluidos',
             responses=contrato(['buck', 'boost']))
    def ejemplos_lista():
        return sorted(p.stem for p in carpeta_ejemplos.glob('*.kapsim'))

    @app.get('/v1/ejemplos/{nombre}', summary='Obtener un ejemplo incluido',
             responses=contrato(_MODELO_EJEMPLO, 200, 404))
    def ejemplo(nombre: str = ParamRuta(examples=['buck'])):
        if nombre not in ejemplos_lista():
            raise Problema(404, 'nombre', 'Ejemplo inexistente')
        return Documento.cargar(carpeta_ejemplos / f'{nombre}.kapsim').a_dict()

    @app.websocket('/v1/simulaciones/{id}/ws')
    async def progreso(ws: WebSocket, id: str):
        try:
            estado(id)
        except Problema:
            await ws.close(code=1008)
            return
        await ws.accept()
        cursor = 0
        try:
            while ws.state.credencial == app.state.token:
                s = estado(id)
                await ws.send_json({'tipo': 'progreso', **{k: v for k, v in s.items()
                                                          if k not in ('muestras', 'senales')}})
                bloque, siguiente = gestor.parcial(id, cursor, max_filas=2048)
                if bloque is not None:
                    # Mantiene acotada la representación JSON de cada bloque ancho.
                    filas_por_envio = max(1, (768 * 1024) // (26 * len(bloque.nombres)))
                    unidades = {n: bloque.unidades[n] for n in bloque.nombres if n in bloque.unidades}
                    for inicio in range(0, len(bloque.datos), filas_por_envio):
                        await ws.send_json({'tipo': 'muestras', 'senales': bloque.nombres,
                                            'unidades': unidades,
                                            'datos': bloque.datos[inicio:inicio + filas_por_envio].tolist(),
                                            'desde_fila': cursor + inicio})
                cursor = siguiente
                if s['estado'] in TERMINALES and cursor >= s.get('filas_disponibles', 0):
                    await ws.close()
                    return
                await asyncio.sleep(.1)
            await ws.close(code=1008, reason='El token de sesión cambió')
        except (WebSocketDisconnect, RuntimeError):
            pass

    montar_documentacion(app)
    return app
