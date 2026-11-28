"""Proceso de servicio local. Qt usa el canal de control privado de stdin."""

import asyncio
import os
from queue import Empty, SimpleQueue
import secrets
import socket
import sys
import threading

import uvicorn

from ..sesion_api import guardar_token, reservar_perfil
from .api import crear_app


class ServidorLocal(uvicorn.Server):
    def __init__(self, app, directorio, url, controlado):
        super().__init__(uvicorn.Config(
            app, host='127.0.0.1', port=int(url.rsplit(':', 1)[1]),
            access_log=False, timeout_graceful_shutdown=2, proxy_headers=False,
        ))
        self.app = app
        self.directorio = directorio
        self.url = url
        self.controlado = controlado
        self.ordenes = SimpleQueue()
        self.publicado = False

    def _leer_ordenes(self):
        for linea in sys.stdin:
            self.ordenes.put(linea.strip())
        # La pérdida de stdin también cierra el servidor si desaparece la GUI.
        self.ordenes.put('detener')

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if not self.started:
            return
        try:
            archivo = guardar_token(self.directorio, self.app.state.token,
                                    url=self.url, pid=os.getpid())
        except (OSError, ValueError, RuntimeError):
            self.should_exit = True
            self.salida('ERROR No se pudo publicar la sesión local')
            return
        self.publicado = True
        if self.controlado:
            threading.Thread(target=self._leer_ordenes, daemon=True).start()
            self.salida('LISTO')
        else:
            self.salida(f'KAPSIM: {self.url}')
            self.salida(f'Token de sesión: {self.app.state.token}')
            self.salida(f'Perfil local: {archivo}')

    @staticmethod
    def salida(mensaje):
        print(mensaje, flush=True)

    async def on_tick(self, counter):
        if await super().on_tick(counter):
            return True
        try:
            orden = self.ordenes.get_nowait()
        except Empty:
            return False
        if orden == 'detener':
            return True
        if orden == 'regenerar':
            token = secrets.token_urlsafe(32)
            try:
                await asyncio.to_thread(guardar_token, self.directorio, token,
                                        url=self.url, pid=os.getpid())
            except (OSError, ValueError, RuntimeError):
                self.salida('ERROR No se pudo regenerar el token')
            else:
                self.app.state.token = token
                self.salida('ROTADO')
        return False


def ejecutar(directorio, puerto=8765, simultaneas=2, *, controlado=False):
    """Reserva el puerto antes de anunciar la sesión y cierra sus trabajadores."""
    try:
        with reservar_perfil(directorio) as archivo, socket.socket() as listener:
            # SO_EXCLUSIVEADDRUSE evita compartir el puerto con otro servidor en Windows.
            if os.name == 'nt':
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind(('127.0.0.1', puerto))
            puerto_real = listener.getsockname()[1]
            lanzador = None
            if os.name == 'nt':
                from .trabajador_api import preparar_trabajador

                lanzador = preparar_trabajador
            app = crear_app(directorio, simultaneas=simultaneas, lanzador=lanzador)
            servidor = ServidorLocal(app, directorio, f'http://127.0.0.1:{puerto_real}', controlado)
            try:
                servidor.run(sockets=[listener])
                return 0 if servidor.publicado else 1
            finally:
                if servidor.publicado:
                    archivo.unlink(missing_ok=True)
                if not app.state.gestor._cerrado:
                    app.state.gestor.cerrar()
    except (OSError, ValueError, RuntimeError) as exc:
        mensaje = str(exc) if isinstance(exc, (RuntimeError, ValueError)) else (
            'No se pudo abrir el directorio de trabajo o escuchar en el puerto indicado'
        )
        print('ERROR ' + mensaje, flush=True)
        return 1
