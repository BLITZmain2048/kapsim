"""Archivo privado de descubrimiento para el servidor y sus clientes locales."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlsplit


def archivo_sesion(directorio):
    return Path(directorio).resolve() / '.perfil' / 'sesion.json'


def _perfil(directorio):
    archivo = archivo_sesion(directorio)
    for ruta in (archivo.parent, archivo):
        if ruta.is_symlink() or ruta.resolve() != ruta:
            raise ValueError('El perfil de API no puede ser un enlace')
    archivo.parent.mkdir(parents=True, exist_ok=True)
    return archivo


def guardar_token(directorio, token, *, url=None, pid=None):
    """Publica la sesión atómicamente una vez aplicado el ACL del usuario real."""
    archivo = _perfil(directorio)
    datos = {'token': token}
    if url is not None:
        datos.update(url=normalizar_url(url), pid=pid)
    fd, temporal = tempfile.mkstemp(dir=archivo.parent, prefix='.sesion-')
    os.close(fd)
    temporal = Path(temporal)
    try:
        if os.name == 'nt':
            opciones = {'capture_output': True, 'creationflags': subprocess.CREATE_NO_WINDOW}
            identidad = subprocess.run(
                ['whoami', '/user', '/fo', 'csv', '/nh'], check=True, **opciones
            ).stdout
            sid = re.search(rb'S-1-[0-9]+(?:-[0-9]+)+', identidad)
            if not sid:
                raise RuntimeError('No se pudo determinar la identidad del proceso')
            permiso = '*' + sid.group().decode('ascii') + ':(F)'
            for args in (['/reset'], ['/inheritance:r', '/grant:r', permiso]):
                if subprocess.run(['icacls', str(temporal), *args], **opciones).returncode:
                    raise RuntimeError('No se pudo restringir el archivo de sesión')
        temporal.write_text(json.dumps(datos), encoding='utf-8')
        temporal.replace(archivo)
    finally:
        temporal.unlink(missing_ok=True)
    return archivo


@contextmanager
def reservar_perfil(directorio):
    """Impide que dos servidores publiquen en el mismo perfil al mismo tiempo."""
    archivo = _perfil(directorio)
    bloqueo = archivo.with_name('servidor.lock')
    if bloqueo.is_symlink() or bloqueo.resolve() != bloqueo:
        raise ValueError('El bloqueo de API no puede ser un enlace')
    with bloqueo.open('a+b') as f:
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError('Ya hay un servidor usando este directorio de trabajo') from None
        yield archivo


def normalizar_url(url):
    if not isinstance(url, str):
        raise ValueError('La URL de KAPSIM debe ser http://127.0.0.1:puerto')
    partes = urlsplit(url)
    if (partes.scheme != 'http' or partes.hostname != '127.0.0.1'
            or partes.port is None or not 1024 <= partes.port <= 65535
            or partes.username is not None or partes.password is not None
            or partes.path not in ('', '/') or partes.query or partes.fragment):
        raise ValueError('La URL de KAPSIM debe ser http://127.0.0.1:puerto')
    return f'http://127.0.0.1:{partes.port}'


def leer_sesion(archivo):
    datos = json.loads(Path(archivo).read_text(encoding='utf-8'))
    if not isinstance(datos, dict):
        raise ValueError('Formato de sesión inválido')
    token = datos.get('token')
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', token):
        raise ValueError('Token de sesión inválido')
    return normalizar_url(datos.get('url', '')), token


def descubrir_sesion(directorio=None):
    if directorio is not None:
        return archivo_sesion(directorio)
    if especificado := os.environ.get('KAPSIM_SESION'):
        return Path(especificado).expanduser()
    cwd = Path.cwd().resolve()
    for padre in (cwd, *cwd.parents):
        for candidato in (archivo_sesion(padre), archivo_sesion(padre / 'datos_api')):
            if candidato.is_file():
                return candidato
    raise FileNotFoundError('Inicie la API de KAPSIM o indique KAPSIM_SESION')
