"""Regresiones originales del revisor: extremos y fuzz semilla417."""
import json
import os
import subprocess
import time
from types import SimpleNamespace

import pytest

from kapsim.cliente import Cliente, ErrorAPI
from .config import B, save
from . import extremos,ataques

def test_extremos_json_del_revisor():
 extremos.main();a=json.loads((B/'EXTREMOS.json').read_text('utf-8'))
 casos=[x for x in a if 'endpoint' in x];assert len(casos)==6
 assert all(x['status']==422 and x['caso'] in ('parametro','solver','posicion') for x in casos),casos
 problemas=[json.loads(x['texto']) for x in casos]
 assert all(x['status']==422 and x['campo'] and x['causa'] for x in problemas)
 assert a[6]['salud']==200

def test_fuzz_417_del_revisor(monkeypatch):
 # Conserva la salida final sin reescribir toda la evidencia en cada variante.
 evidencia={}
 monkeypatch.setattr(ataques,'save',evidencia.__setitem__)
 ataques.fuzz();a=evidencia['FUZZ.json'];save('FUZZ.json',a);assert len(a)==650
 assert all(x['resultado'] in ('ValueError','aceptado') for x in a),[(x['i'],x['resultado'],x.get('error')) for x in a if x['resultado'] not in ('ValueError','aceptado')]

@pytest.mark.skipif(os.name!='nt',reason='El script del revisor usa netstat e icacls de Windows')
def test_loopback_del_revisor(monkeypatch):
 # El arnés espera al servidor real y traduce la página OEM de los utilitarios.
 def iniciar(*args,**opciones):
  proceso=subprocess.Popen(*args,**opciones)
  fin=time.monotonic()+60
  while time.monotonic()<fin and proceso.poll() is None:
   try:
    with Cliente(directorio=B/'servidor',timeout=5) as cliente:
     cliente.salud()
    return proceso
   except ErrorAPI:
    time.sleep(.1)
  proceso.terminate()
  proceso.wait(timeout=10)
  raise RuntimeError('El servidor del revisor no publicó una sesión operativa')
 def salida(args,**opciones):
  return subprocess.check_output(args,encoding='oem',errors='replace',**opciones)
 monkeypatch.setattr(ataques,'subprocess',SimpleNamespace(Popen=iniciar,check_output=salida))
 ataques.ataques()
 casos=json.loads((B/'ATAQUES.json').read_text('utf-8'))
 codigos={x['caso']:x['status'] for x in casos if 'status' in x}
 assert codigos['sin token']==codigos['token incorrecto']==codigos['query token']==401
 assert all(codigos[k]==400 for k in codigos if k.startswith('host '))
 assert codigos['origen ajeno']==codigos['preflight']==403
 assert all(codigos[k]==400 for k in codigos if k.startswith('ruta ') and k!='ruta ausente.kapsim')
 assert all(codigos[k]==422 for k in codigos if k.startswith(('expresion ', 'numero ')))
 assert codigos['enorme']==413 and codigos['anidado']==400
 assert codigos['ruta ausente.kapsim']==422 and codigos['salud final']==200
 assert all(not x.get('aceptado') for x in casos if 'ws' in x)
 assert all(not x.get('cors') for x in casos)
 assert all(str(B).casefold() not in x.get('texto','').casefold() for x in casos)
 escucha=(B/'netstat.txt').read_text()
 assert '127.0.0.1:18764' in escucha and '0.0.0.0:18764' not in escucha
