from .config import *
import copy,ctypes,time
from fastapi.testclient import TestClient
from kapsim.servicio.api import crear_app
from kapsim import abrir
def main():
 base=abrir(B/'kapsim/examples/buck.kapsim').documento.a_dict();out=[]
 app=crear_app(B/'extremos',token='prueba',simultaneas=1,max_cola=4,max_duracion=2)
 with TestClient(app,base_url='http://127.0.0.1',headers={'Authorization':'Bearer prueba','Content-Type':'application/json'},raise_server_exceptions=False) as c:
  for location in ['parametro','solver','posicion']:
   d=copy.deepcopy(base)
   if location=='parametro':d['componentes'][0]['parametros']['valor']=10**400
   elif location=='solver':d['solver']['paso_max']=10**400
   else:d['componentes'][0]['posicion']=[10**400,0]
   for endpoint in ['validar','simulaciones']:
    r=c.post('/v1/'+endpoint,content=json.dumps({'documento':d}));out.append({'caso':location,'endpoint':endpoint,'status':r.status_code,'texto':r.text})
  out.append({'salud':c.get('/v1/info').status_code})
  d=copy.deepcopy(base);d['solver'].update(tiempo_final=1e100,paso_max=1e-15,paso_min=1e-18,pasos_max=2000000000)
  rs=[c.post('/v1/simulaciones',json={'documento':d,'tiempo_limite':1}) for _ in range(12)]
  time.sleep(6);out.append({'agotamiento_http_codigos':[r.status_code for r in rs],'estados':[c.get('/v1/simulaciones/'+r.json()['id']).json()['estado'] for r in rs if r.status_code==202]})
 save('EXTREMOS.json',out)
if __name__=='__main__':main()
