from .config import *
import subprocess,time,copy,random,collections
import httpx
from kapsim.modelo.documento import Documento,validar
from kapsim import Modelo
def fuzz():
 rng=random.Random(417);base=json.loads((B/'kapsim/examples/buck.kapsim').read_text('utf8'));out=[]
 vals=[None,True,False,0,-1,1e308,float('nan'),float('inf'),'x',[],{},[{}],{'x':[]},'9**9**9']
 for i in range(650):
  d=copy.deepcopy(base);k=rng.choice(list(d));v=copy.deepcopy(rng.choice(vals))
  if i%3==0:d[k]=v
  elif i%3==1:
   c=rng.choice(d['componentes']);c[rng.choice(list(c))]=v
  else:d['solver'][rng.choice(['tiempo_final','paso_max','pasos_max','adaptativo'])]=v
  row={'i':i,'documento':d};t=time.perf_counter()
  try:
   f=B/'fuzz_actual.kapsim';f.write_text(json.dumps(d));doc=Documento.cargar(f);validar(doc)
   with Modelo(doc).compilar():pass
   row['resultado']='aceptado'
  except BaseException as e:row.update(resultado=type(e).__name__,error=str(e))
  row['segundos']=time.perf_counter()-t;out.append(row)
  save('FUZZ.json',out)
 print(collections.Counter(x['resultado'] for x in out))
def ataques():
 root=B/'servidor';root.mkdir(exist_ok=True);log=(B/'servidor_privado.log').open('w')
 p=subprocess.Popen([sys.executable,'-B','-m','kapsim.cli','servidor','--puerto','18764','--directorio',str(root)],stdout=log,stderr=log)
 out=[]
 try:
  for _ in range(200):
   try:
    token=json.loads((root/'.perfil/sesion.json').read_text())['token'];httpx.get('http://127.0.0.1:18764/v1/info');break
   except Exception:time.sleep(.1)
  (B/'netstat.txt').write_text(subprocess.check_output(['netstat','-ano'],text=True))
  (B/'acl.txt').write_text(subprocess.check_output(['icacls',str(root/'.perfil/sesion.json')],text=True))
  auth={'Authorization':'Bearer '+token};url='http://127.0.0.1:18764'
  def req(n,path='/v1/info',method='GET',headers=None,**kw):
   try:
    r=httpx.request(method,url+path,headers=headers,timeout=8,**kw);row=dict(caso=n,status=r.status_code,texto=r.text[:600],cors=r.headers.get('access-control-allow-origin'))
   except Exception as e:row=dict(caso=n,error=repr(e))
   out.append(row);save('ATAQUES.json',out)
  req('sin token');req('token incorrecto',headers={'Authorization':'Bearer malo'});req('query token','/v1/info?token='+token)
  for host in ['evil.invalid','127.0.0.1.evil.invalid','2130706433','[::1]','localhost:99999']:
   req('host '+host,headers={**auth,'Host':host})
  req('origen ajeno',headers={**auth,'Origin':'https://evil.invalid'})
  req('preflight',method='OPTIONS',headers={'Origin':'https://evil.invalid','Access-Control-Request-Method':'POST'})
  for name in ['../fuentes.tar','C:/Windows/win.ini','\\\\servidor\\recurso\\x.kapsim','CON.kapsim','NUL.kapsim','ausente.kapsim','sub/../../x.kapsim']:
   req('ruta '+name,'/v1/simulaciones','POST',auth,json={'archivo':name})
  try:
   (root/'escape.kapsim').symlink_to(B/'kapsim/examples/buck.kapsim');req('enlace fuera raiz','/v1/simulaciones','POST',auth,json={'archivo':'escape.kapsim'})
  except OSError as e:out.append({'caso':'enlace','no_ejecutado':str(e)});save('ATAQUES.json',out)
  req('enorme','/v1/validar','POST',auth,content=b' '*1100000)
  req('anidado','/v1/validar','POST',{**auth,'Content-Type':'application/json'},content='{"a":'+'['*2000+'0'+']'*2000+'}')
  base=json.loads((B/'kapsim/examples/buck.kapsim').read_text('utf8'))
  for expression in ['__import__("os")','x.real','lambda:1','9**9**9','1e309','NaN','Inf','('*100+'1'+')'*100]:
   d=copy.deepcopy(base);d['componentes'][0]['parametros']['valor']=expression
   req('expresion '+expression[:30],'/v1/validar','POST',auth,json={'documento':d})
  for value in ['NaN','Infinity','1e999','9'*4000]:
   req('numero '+value[:12],'/v1/validar','POST',{**auth,'Content-Type':'application/json'},content=json.dumps(base).replace('"version": 1','"version": '+value))
  d=copy.deepcopy(base);d['variables']={'a':'b','b':'a'};d['componentes'][0]['parametros']['valor']='a';req('variables ciclicas','/v1/validar','POST',auth,json=d)
  from websockets.sync.client import connect
  for label,headers in [('sin token',{}),('origin ajeno',{**auth,'Origin':'http://evil.invalid'}),('query',{})]:
   try:
    with connect('ws://127.0.0.1:18764/v1/simulaciones/inexistente/ws'+('?token='+token if label=='query' else ''),additional_headers=headers,open_timeout=3):out.append({'ws':label,'aceptado':True})
   except Exception as e:out.append({'ws':label,'rechazo':str(e)})
  req('salud final',headers=auth);save('ATAQUES.json',out)
 finally:p.terminate();p.wait(timeout=10);log.close()
if __name__=='__main__':globals()[sys.argv[1]]()
