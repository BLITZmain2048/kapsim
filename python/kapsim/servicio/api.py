"""Entradas compatibles de la API local, sin cargar la DLL ni Qt."""

# --- mejora/api ---
from ..sesion_api import guardar_token
from .rest_local import SeguridadLocal, crear_app

__all__ = ['SeguridadLocal', 'crear_app', 'guardar_token']
# --- mejora/api ---
