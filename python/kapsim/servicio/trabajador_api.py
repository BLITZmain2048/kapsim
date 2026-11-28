"""Puente de procesos del servidor Windows. Reutiliza el trabajador del motor."""

import json
import os
from pathlib import Path
from queue import Empty, Full, Queue
import subprocess
import sys
from threading import Event, Thread

from . import _trabajador


class _Salida:
    @staticmethod
    def put(mensaje, timeout=None):
        print(json.dumps(mensaje, ensure_ascii=True, allow_nan=False), flush=True)

    put_nowait = put


class _Proceso:
    def __init__(self, carpeta, cola, fallo):
        self.carpeta, self.cola, self.fallo = carpeta, cola, fallo
        self.proceso = self.lector = None

    def start(self):
        # El intérprete base evita que el launcher del venv quede entre
        # el servidor y el proceso que se debe poder cancelar.
        python = getattr(sys, '_base_executable', sys.executable)
        entorno = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
        orden = [python, '-B', '-X', 'utf8', '-m', 'kapsim.servicio.trabajador_api', str(self.carpeta)]
        if self.fallo:
            orden.append('--fallo')
        with (self.carpeta / 'proceso.log').open('wb') as stderr:
            self.proceso = subprocess.Popen(
                orden, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=stderr,
                env=entorno, creationflags=subprocess.CREATE_NO_WINDOW,
            )
        self.lector = Thread(target=self._leer, daemon=True)
        self.lector.start()

    def _leer(self):
        with self.proceso.stdout as canal:
            for linea in canal:
                try:
                    mensaje = json.loads(linea)
                except (ValueError, UnicodeError):
                    continue
                if not isinstance(mensaje, dict) or 'tipo' not in mensaje:
                    continue
                try:
                    self.cola.put_nowait(mensaje)
                except Full:
                    if mensaje['tipo'] != 'progreso':
                        # Hay un único productor. Libera una entrada de
                        # progreso para publicar el desenlace del trabajo.
                        try:
                            self.cola.get_nowait()
                        except Empty:
                            pass
                        self.cola.put_nowait(mensaje)

    @property
    def pid(self):
        return self.proceso.pid if self.proceso is not None else None

    @property
    def exitcode(self):
        return self.proceso.poll() if self.proceso is not None else None

    def is_alive(self):
        return self.proceso is not None and (
            self.exitcode is None or (self.lector is not None and self.lector.is_alive())
        )

    def join(self, timeout=None):
        try:
            self.proceso.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return
        if self.lector is not None:
            self.lector.join(timeout=timeout)

    def terminate(self):
        if self.exitcode is None:
            self.proceso.terminate()

    def kill(self):
        if self.exitcode is None:
            self.proceso.kill()

    def close(self):
        if self.is_alive():
            raise RuntimeError('El trabajador o su lector siguen activos')
        if self.proceso is not None:
            self.proceso.stdout.close()
        self.lector = self.proceso = None


def preparar_trabajador(carpeta, fallo):
    cola = Queue(maxsize=16)
    return cola, Event(), _Proceso(carpeta, cola, fallo)


if __name__ == '__main__':
    ruta = Path(sys.argv[1])
    _trabajador(ruta / 'modelo.kapsim', ruta, _Salida(), Event(), '--fallo' in sys.argv[2:])
