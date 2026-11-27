"""KAPSIM: documentos, servicio aislado y API ctypes compatible, de carga diferida."""
__version__='0.4.0a1'
from .resultado import Resultado

def __getattr__(nombre):
    if nombre in ('Modelo','abrir','barrido'):
        from .modelo import Modelo,abrir,barrido
        return {'Modelo':Modelo,'abrir':abrir,'barrido':barrido}[nombre]
    if nombre not in {'Circuito','Estado','Config','Opciones','ModeloDinamico','Estadisticas','TIPOS','ONDAS','DOMINIOS','opciones','_lib','transformar','inversa','modular_trifasico','leer_csv'}:raise AttributeError(nombre)
    from importlib import import_module
    _motor=import_module("kapsim._motor")
    try:return getattr(_motor,nombre)
    except AttributeError:raise AttributeError(nombre) from None
