"""Cliente síncrono oficial de la API HTTP y WebSocket de KAPSIM."""

from collections.abc import Mapping
import io
import itertools
import json
import os
from pathlib import Path
import socket
import time
from urllib.parse import quote
from zipfile import BadZipFile

import httpx
import numpy as np

from .resultado import Resultado
from .sesion_api import descubrir_sesion, leer_sesion, normalizar_url


class ErrorAPI(Exception):
    """Error de KAPSIM con atributos status, campo y causa."""

    def __init__(self, causa, *, status=None, campo=None, candidatas=()):
        self.status, self.campo, self.causa = status, campo, causa
        self.candidatas = tuple(candidatas)
        super().__init__(f'{campo}: {causa}' if campo else causa)


class ErrorSesion(ErrorAPI):
    """El perfil local falta o contiene una sesión inválida."""


class ErrorConexion(ErrorAPI):
    """No se pudo establecer o mantener la conexión con el servidor."""


class ErrorAutenticacion(ErrorAPI):
    """El servidor rechazó las credenciales o el origen."""


class ErrorPeticion(ErrorAPI):
    """Solicitud inválida o por encima de los límites del servicio."""


class ErrorRecurso(ErrorAPI):
    """El identificador o documento solicitado no existe."""


class ErrorEstado(ErrorAPI):
    """La operación requiere un estado diferente de la simulación."""


class ErrorSimulacion(ErrorAPI):
    """La simulación terminó sin resultados completos."""

    def __init__(self, estado):
        self.id = estado['id']
        self.estado = estado['estado']
        super().__init__(estado.get('error') or self.estado, campo='estado')


class SimulacionCancelada(ErrorSimulacion):
    """La simulación fue cancelada."""


class TiempoAgotado(ErrorSimulacion):
    """El trabajador alcanzó su límite de tiempo."""


class ErrorEspera(ErrorAPI):
    """El cliente agotó el plazo de espera. El trabajo puede continuar."""

    def __init__(self, id):
        self.id = id
        super().__init__('Se agotó el plazo de espera del cliente', campo='estado')


_HTTP_ERRORES = {
    400: ErrorPeticion, 401: ErrorAutenticacion, 403: ErrorAutenticacion,
    404: ErrorRecurso, 409: ErrorEstado, 413: ErrorPeticion, 422: ErrorPeticion,
}
_FALLOS = {'error': ErrorSimulacion, 'cancelada': SimulacionCancelada,
           'tiempo_agotado': TiempoAgotado}


class Cliente:
    """Conexión de loopback. Úsese como gestor de contexto para liberar recursos.

    Si se omiten las credenciales, busca el archivo de sesión junto al directorio
    de trabajo. Se puede indicar sesion, directorio o la variable KAPSIM_SESION.
    """

    def __init__(self, url=None, token=None, *, sesion=None, directorio=None, timeout=10):
        self.sesion = None
        if sesion is not None and directorio is not None:
            raise ErrorSesion('Indique sesion o directorio', campo='sesion')
        try:
            if url is None or token is None:
                self.sesion = Path(sesion) if sesion is not None else descubrir_sesion(directorio)
                url_sesion, token_sesion = leer_sesion(self.sesion)
                url = url or url_sesion
                if token is None and normalizar_url(url) != url_sesion:
                    raise ValueError('La URL no coincide con el archivo de sesión')
                self._token = token or token_sesion
            else:
                self._token = token
            self.url = normalizar_url(url)
            if not isinstance(self._token, str) or not self._token or not self._token.isascii():
                raise ValueError('Token de sesión inválido')
            if token is not None:
                self.sesion = None
        except (OSError, ValueError) as exc:
            causa = ('Inicie la API de KAPSIM o indique un archivo de sesión legible'
                     if isinstance(exc, OSError) else str(exc))
            raise ErrorSesion(causa, campo='sesion') from None
        self._http = httpx.Client(base_url=self.url, timeout=timeout, trust_env=False)
        self._timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cerrar()

    def cerrar(self):
        self._http.close()

    def _cabeceras(self):
        return {'Authorization': 'Bearer ' + self._token}

    def _request(self, metodo, ruta, **opciones):
        try:
            res = self._http.request(metodo, ruta, headers=self._cabeceras(), **opciones)
            if res.status_code == 401 and self.sesion is not None:
                try:
                    url, token = leer_sesion(self.sesion)
                except (OSError, ValueError):
                    pass
                else:
                    if url == self.url and token != self._token:
                        self._token = token
                        res = self._http.request(metodo, ruta, headers=self._cabeceras(), **opciones)
        except httpx.RequestError as exc:
            raise ErrorConexion('Fallo de transporte local (' + type(exc).__name__ + ')') from None
        except (TypeError, ValueError, OverflowError):
            raise ErrorPeticion('Los datos deben poder representarse como JSON') from None
        if res.is_error:
            try:
                problema = res.json()
            except ValueError:
                problema = {}
            if not isinstance(problema, dict):
                problema = {}
            causa = problema.get('causa') or problema.get('detail') or res.reason_phrase
            clase = _HTTP_ERRORES.get(res.status_code, ErrorAPI)
            raise clase(causa, status=res.status_code, campo=problema.get('campo'),
                        candidatas=problema.get('candidatas', ()))
        return res

    @staticmethod
    def _cuerpo(doc, archivo, parametros):
        if (doc is None) == (archivo is None):
            raise ErrorPeticion('Indique doc o archivo, exactamente uno', campo='documento')
        if archivo is not None:
            body = {'archivo': os.fspath(archivo)}
        elif isinstance(doc, str):
            body = {'archivo': doc}
        elif isinstance(doc, os.PathLike):
            try:
                with Path(doc).open(encoding='utf-8-sig') as f:
                    body = {'documento': json.load(f)}
            except (OSError, ValueError, RecursionError):
                raise ErrorPeticion('No se pudo leer el documento JSON local', campo='archivo') from None
        else:
            documento = getattr(doc, 'documento', doc)
            contenido = documento.a_dict() if hasattr(documento, 'a_dict') else documento
            if not isinstance(contenido, Mapping):
                raise ErrorPeticion('Se esperaba un documento, Modelo, ruta o diccionario', campo='documento')
            body = {'documento': dict(contenido)}
        if parametros is not None:
            body['parametros'] = parametros
        return body

    def salud(self):
        return self._request('GET', '/v1/salud').json()

    def info(self):
        return self._request('GET', '/v1/info').json()

    def catalogo(self):
        return self._request('GET', '/v1/catalogo').json()

    def ejemplos(self):
        return self._request('GET', '/v1/ejemplos').json()

    def ejemplo(self, nombre):
        return self._request('GET', '/v1/ejemplos/' + quote(nombre, safe='')).json()

    def modelos(self, *, limite=100, offset=0):
        return self._request('GET', '/v1/modelos', params={'limite': limite, 'offset': offset}).json()

    def modelo(self, archivo):
        return self._request('GET', '/v1/modelos/' + quote(os.fspath(archivo), safe='')).json()

    def validar(self, doc=None, *, archivo=None, parametros=None):
        return self._request('POST', '/v1/validar', json=self._cuerpo(doc, archivo, parametros)).json()

    @staticmethod
    def _ruta_trabajo(id, sufijo=''):
        return '/v1/simulaciones/' + quote(id, safe='') + sufijo

    def progreso(self, id):
        return self._request('GET', self._ruta_trabajo(id)).json()

    def cancelar(self, id):
        return self._request('POST', self._ruta_trabajo(id, '/cancelar')).json()

    def resultados(self, id, *, senales=None, puntos=0):
        """Recupera datos NumPy, nombres, unidades y eventos por NPZ."""
        consulta = {'formato': 'npz', 'puntos': puntos}
        if senales:
            consulta['senales'] = senales if isinstance(senales, str) else ','.join(senales)
        res = self._request('GET', self._ruta_trabajo(id, '/resultados'), params=consulta)
        try:
            return Resultado.cargar(io.BytesIO(res.content))
        except (ValueError, OSError, KeyError, BadZipFile):
            raise ErrorAPI('El servidor devolvió un resultado NPZ inválido', campo='resultado') from None

    def esperar(self, id, *, tiempo_espera=None, senales=None, puntos=0):
        """Espera el final por HTTP con un plazo opcional del cliente."""
        fin = None if tiempo_espera is None else time.monotonic() + tiempo_espera
        while True:
            s = self.progreso(id)
            if s['estado'] == 'completada':
                return self.resultados(id, senales=senales, puntos=puntos)
            if s['estado'] in _FALLOS:
                raise _FALLOS[s['estado']](s)
            restante = 0.1 if fin is None else fin - time.monotonic()
            if restante <= 0:
                raise ErrorEspera(id)
            time.sleep(min(restante, 0.1))

    def simular(self, doc=None, *, archivo=None, parametros=None, esperar=True,
                tiempo_limite=None, tiempo_espera=None, senales=None, puntos=0, callback=None):
        """Devuelve Resultado o, con esperar=False, el identificador del trabajo."""
        if callback is not None and not esperar:
            raise ErrorPeticion('Use transmitir(id, callback) para un trabajo encolado', campo='callback')
        body = self._cuerpo(doc, archivo, parametros)
        if tiempo_limite is not None:
            body['tiempo_limite'] = tiempo_limite
        id = self._request('POST', '/v1/simulaciones', json=body).json()['id']
        if not esperar:
            return id
        if callback is not None:
            self.transmitir(id, callback, tiempo_espera=tiempo_espera)
            return self.resultados(id, senales=senales, puntos=puntos)
        return self.esperar(id, tiempo_espera=tiempo_espera, senales=senales, puntos=puntos)

    def barrido(self, doc=None, barrido=None, *, archivo=None, parametros=None, esperar=True,
                tiempo_limite=None, tiempo_espera=None, senales=None, puntos=0):
        """Devuelve resultados en orden cartesiano o sus ids si esperar=False."""
        body = self._cuerpo(doc, archivo, parametros)
        if not isinstance(barrido, Mapping):
            raise ErrorPeticion('Indique un objeto de listas de valores', campo='barrido')
        body['barrido'] = dict(barrido)
        if tiempo_limite is not None:
            body['tiempo_limite'] = tiempo_limite
        ids = self._request('POST', '/v1/barridos', json=body).json()['ids']
        if not esperar:
            return ids
        resultados = []
        fin = None if tiempo_espera is None else time.monotonic() + tiempo_espera
        for id, valores in zip(ids, itertools.product(*barrido.values())):
            restante = None if fin is None else max(0, fin - time.monotonic())
            r = self.esperar(id, tiempo_espera=restante, senales=senales, puntos=puntos)
            r.parametros_barrido = dict(zip(barrido, valores))
            resultados.append(r)
        return resultados

    def transmitir(self, id, callback, *, tiempo_espera=None):
        """Llama a callback(mensaje) por progreso y muestras NumPy de un trabajo."""
        from websockets.exceptions import ConnectionClosedError, ConnectionClosedOK, InvalidHandshake
        from websockets.sync.client import connect

        self.progreso(id)  # Comprueba el id y actualiza un token rotado antes del handshake.
        fin = None if tiempo_espera is None else time.monotonic() + tiempo_espera
        ruta = self.url.replace('http:', 'ws:', 1) + self._ruta_trabajo(id, '/ws')
        ultimo = None
        # Pasar el socket explícitamente impide usar proxies de entorno.
        try:
            sock = socket.create_connection(('127.0.0.1', int(self.url.rsplit(':', 1)[1])),
                                            timeout=self._timeout)
        except OSError:
            raise ErrorConexion('No se pudo conectar al WebSocket local') from None
        try:
            ws = connect(ruta, sock=sock, additional_headers=self._cabeceras(),
                         open_timeout=self._timeout, close_timeout=1, max_size=4 * 1024 * 1024)
        except (OSError, InvalidHandshake):
            sock.close()
            raise ErrorConexion('No se pudo conectar al WebSocket local') from None
        with sock, ws:
            while True:
                restante = None if fin is None else max(0, fin - time.monotonic())
                try:
                    mensaje = json.loads(ws.recv(timeout=restante))
                except ConnectionClosedOK:
                    break
                except ConnectionClosedError as exc:
                    if exc.rcvd is not None and exc.rcvd.code == 1008:
                        raise ErrorAutenticacion('El servidor revocó la conexión WebSocket') from None
                    raise ErrorConexion('La conexión WebSocket se interrumpió') from None
                except TimeoutError:
                    raise ErrorEspera(id) from None
                if mensaje['tipo'] == 'progreso':
                    ultimo = mensaje
                elif mensaje['tipo'] == 'muestras':
                    mensaje['datos'] = np.asarray(mensaje['datos'], dtype=float)
                callback(mensaje)
        if ultimo and ultimo['estado'] in _FALLOS:
            raise _FALLOS[ultimo['estado']](ultimo)
        if not ultimo or ultimo['estado'] != 'completada':
            raise ErrorConexion('El flujo se cerró antes del estado terminal')
        return ultimo
