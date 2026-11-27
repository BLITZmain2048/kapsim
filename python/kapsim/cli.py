"""Entrada de consola: motor de texto, editor Qt y servidor local."""
import argparse,os,secrets,subprocess
from pathlib import Path

class FormatoAyuda(argparse.HelpFormatter):
    def add_usage(self,usage,args,groups,prefix=None):super().add_usage(usage,args,groups,'uso: ' if prefix is None else prefix)

class Analizador(argparse.ArgumentParser):
    def __init__(self,*args,**kw):
        kw.setdefault('formatter_class',FormatoAyuda);super().__init__(*args,**kw)
        self._positionals.title='argumentos posicionales';self._optionals.title='opciones'
        for a in self._actions:
            if a.dest=='help':a.help='Mostrar esta ayuda y salir'
    def error(self,mensaje):
        for antes,despues in [('the following arguments are required','faltan argumentos obligatorios'),('unrecognized arguments','argumentos no reconocidos'),('invalid choice','opción no válida'),('choose from','elija entre'),('expected one argument','se esperaba un argumento'),('invalid int value','entero no válido'),('invalid float value','real no válido')]:mensaje=mensaje.replace(antes,despues)
        super().error(mensaje)

def principal():
    """Ejecuta ``kapsim run`` o ``kapsim servidor``; el servidor solo usa loopback."""
    p=Analizador(prog='kapsim',description='Simulador KAPSIM local')
    sub=p.add_subparsers(dest='comando',required=True)
    r=sub.add_parser('run',help='Simular .ksim o .kapsim');r.add_argument('archivo');r.add_argument('-o','--salida',default='salida.csv');r.add_argument('--tiempo-limite',type=float,default=120)
    s=sub.add_parser('servidor',help='API local autenticada');s.add_argument('--puerto',type=int,default=8765);s.add_argument('--directorio',default=str(Path.cwd()/'datos_api'));s.add_argument('--simultaneas',type=int,default=2)
    g=sub.add_parser('gui',help='Editor nativo de esquemas Qt');g.add_argument('archivo',nargs='?',help='Documento .kapsim o netlist .ksim para abrir')
    a=p.parse_args()
    if a.comando=='gui':
        from .gui import principal as abrir_editor
        return abrir_editor(a.archivo)
    if a.comando=='run':
        from . import abrir
        abrir(a.archivo).simular(tiempo_limite=a.tiempo_limite).exportar(a.salida)
    else:
        if not 1024<=a.puerto<=65535:p.error('Puerto fuera de rango: 1024..65535')
        from .servicio.api import crear_app,guardar_token
        import uvicorn
        token=secrets.token_urlsafe(32);archivo=guardar_token(a.directorio,token)
        print('KAPSIM: http://127.0.0.1:'+str(a.puerto),flush=True);print('Token de sesión: '+token,flush=True);print('Perfil local: '+str(archivo),flush=True)
        uvicorn.run(crear_app(a.directorio,token=token,simultaneas=a.simultaneas),host='127.0.0.1',port=a.puerto,access_log=False)

if __name__=='__main__':raise SystemExit(principal())
