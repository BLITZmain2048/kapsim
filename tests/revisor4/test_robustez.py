"""Regresiones originales del revisor: extremos y fuzz semilla417."""
import json
from .config import B
from . import extremos,ataques

def test_extremos_json_del_revisor():
 extremos.main();a=json.loads((B/'EXTREMOS.json').read_text('utf-8'))
 casos=[x for x in a if 'endpoint' in x];assert len(casos)==6
 assert all(x['status']==422 and x['caso'] in ('parametro','solver','posicion') for x in casos),casos
 assert a[6]['salud']==200

def test_fuzz_417_del_revisor():
 ataques.fuzz();a=json.loads((B/'FUZZ.json').read_text('utf-8'));assert len(a)==650
 assert all(x['resultado'] in ('ValueError','aceptado') for x in a),[(x['i'],x['resultado'],x.get('error')) for x in a if x['resultado'] not in ('ValueError','aceptado')]
