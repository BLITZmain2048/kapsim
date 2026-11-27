"""Entrada única de consola: motor de texto y servidor local."""
import argparse,os,secrets,subprocess
from pathlib import Path

def principal():
    """Ejecuta ``kapsim run`` o ``kapsim servidor``; el servidor solo usa loopback."""
    p=argparse.ArgumentParser(prog='kapsim',description='Simulador KAPSIM local')
    sub=p.add_subparsers(dest='comando',required=True)
    r=sub.add_parser('run',help='Simular .ksim o .kapsim');r.add_argument('archivo');r.add_argument('-o','--salida',default='salida.csv');r.add_argument('--tiempo-limite',type=float,default=120)
    s=sub.add_parser('servidor',help='API local autenticada');s.add_argument('--puerto',type=int,default=8765);s.add_argument('--directorio',default=str(Path.cwd()/'datos_api'));s.add_argument('--simultaneas',type=int,default=2)
    g=sub.add_parser('gui',help='Editor nativo de esquemas Qt');g.add_argument('archivo',nargs='?')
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

if __name__=='__main__':principal()
