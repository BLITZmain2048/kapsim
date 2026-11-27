"""§I.10: primera raíz, alias periódico, Hall y diagnóstico de Newton."""
import math
import numpy as np
import pytest
from kapsim import Circuito
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples/maquinas'))
from accionamientos import pmsm_foc

def base():
 c=Circuito();c.nodo('g',referencia=True);c.nodo('a');c.agregar('R','R',('a','g'),[1]);return c

def eventos(c,tmp_path):
 p=tmp_path/'eventos.csv';c.eventos(p);return np.genfromtxt(p,delimiter=',',names=True,dtype=None,encoding='utf-8',ndmin=1)

@pytest.mark.parametrize('h',[.001,.0009,.0013,.0014,.0017,1e-5])
def test_veinte_cruces_periodicos(h,tmp_path,medir):
 with base() as c:
  u=c.agregar('constante','u',p=[1,1000,math.pi/2,0],onda='seno_pico');cero=c.agregar('constante','cero',p=[0]);c.agregar('comparador','cmp',entradas=[u,cero])
  c.simular(tiempo_final=.01,paso_max=h,adaptativo=0);e=eventos(c,tmp_path);t=e['t'][(e['componente']=='cmp')&(e['tipo']==1)]
  assert len(t)==20
  error=np.max(abs(t-(.00025+np.arange(20)*.0005)));medir('v032 cruce periódico',str(h),error,'<1e-11 s');assert error<1e-11

def test_primera_raiz_minima(tmp_path):
 with base() as c:
  u=c.agregar('constante','u',p=[1,1000,math.pi/2,0],onda='seno_pico');cero=c.agregar('constante','cero',p=[0]);c.agregar('comparador','cmp',entradas=[u,cero])
  c.simular(tiempo_final=.0013,paso_max=.0013,adaptativo=0);e=eventos(c,tmp_path);t=e['t'][(e['componente']=='cmp')&(e['tipo']==1)]
  assert len(t)==3 and abs(t[0]-.00025)<1e-11

def test_cruces_pares_interiores(tmp_path):
 with base() as c:
  r=c.agregar('constante','rampa',onda='pwl',a=[0,1],b=[-1,1]);x=c.agregar('integrador','x',p=[.21],entradas=[r]);z=c.agregar('constante','cero',p=[0]);c.agregar('comparador','cmp',entradas=[x,z])
  c.simular(tiempo_final=1,paso_max=1,adaptativo=0);e=eventos(c,tmp_path);t=e['t'][(e['componente']=='cmp')&(e['tipo']==1)]
  assert np.any(e['tipo']==5)
  assert len(t)>=1 and abs(t[0]-.3)<1e-10

@pytest.mark.parametrize('h',[.001,1e-5])
def test_hall_alta_velocidad(h):
 with Circuito() as c:
  c.nodo('g',referencia=True);c.nodo('ref','rotacional',True);c.nodo('w','rotacional')
  for n in 'abc':c.nodo(n);c.agregar('R','R'+n,(n,'g'),[10])
  c.agregar('velocidad','W',('w','ref'),[2*math.pi*1000]);m=c.maquina('bldc','M',['a','b','c','w','ref'],R=.5,Ld=.002,Ke=.01,pares_polos=1,theta0=.1)
  r=c.simular(tiempo_final=.01,paso_max=h,adaptativo=0)
  assert all(np.count_nonzero(np.diff(m.leer(r,'hall_'+n)))==20 for n in 'abc')

@pytest.mark.parametrize('cache',[0,16])
def test_variable_0_0_sin_reuso(cache,medir):
 salidas=[];stats=[]
 for diagnostico in [False,True]:
  with base() as c:
   def residuo(t,z,n,j,ctx):
    a=10+9*math.sin(701*t);n[0]=0;n[1]=a*z[1]+20*z[1]**3
    if j:j[0]=j[1]=j[2]=0;j[3]=a+60*z[1]**2
   c.modelo('X',['g'],['electrico'],[[0,0],[0,1]],[[0,0],[0,0]],[0,1],diferenciales=[1],ic=[.2],residuo=residuo)
   r=c.simular(tiempo_final=.04,paso_max=.001,adaptativo=0,cache_max=cache,newton_sin_reuso=diagnostico);salidas.append(r['x:X:0']);stats.append(c.estadisticas)
 error=np.max(abs(salidas[0]-salidas[1]));medir('v032 variable_0_0',str(cache),error,'<1e-9');assert error<1e-9
 assert stats[1]['reutilizaciones_newton']==0 and stats[0]['reutilizaciones_newton']>0
 assert stats[1]['refrescos_newton']>stats[0]['refrescos_newton']
 for etiqueta,st in zip(['normal','sin reuso'],stats):
  for k in ['lu_reales','refrescos_newton','aciertos_cache','reutilizaciones_newton']:medir('v032 contador '+etiqueta,str(cache)+' '+k,st[k],'diagnóstico')

@pytest.mark.parametrize('cache',[0,16])
def test_foc_corto_sin_reuso(cache,medir):
 resultados=[];stats=[]
 for diagnostico in [False,True]:
  c,_=pmsm_foc()
  with c:
   r=c.simular(tiempo_final=.012,paso_max=1e-5,adaptativo=0,cache_max=cache,newton_sin_reuso=diagnostico)
   resultados.append(r);stats.append(c.estadisticas)
 for n in ['ia','ib','ic','id','iq','par','velocidad','energia']:
  a,b=resultados;ref=np.interp(a['t'],b['t'],b['y:M.'+n]);error=max(abs(a['y:M.'+n]-ref));medir('v032 FOC sin reuso',str(cache)+' '+n,error,'<1e-7 SI');assert error<1e-7
 assert stats[1]['reutilizaciones_newton']==0 and stats[0]['reutilizaciones_newton']>0
 assert stats[1]['refrescos_newton']>stats[0]['refrescos_newton']
 for etiqueta,st in zip(['normal','sin reuso'],stats):
  for k in ['lu_reales','refrescos_newton','aciertos_cache','reutilizaciones_newton']:medir('v032 contador '+etiqueta,str(cache)+' '+k,st[k],'diagnóstico')


def test_intervalo_general_advertido(tmp_path):
 # Dos raíces físicas con extremos válidos: la ruta económica debe advertir.
 with base() as c:
  c.nodo('b');c.nodo('k')
  r=c.agregar('constante','rampa',onda='pwl',a=[0,1],b=[-1,1]);x=c.agregar('integrador','x',p=[.21],entradas=[r]);v=c.agregar('ganancia','negativo',p=[-1],entradas=[x])
  c.agregar('V','V',('b','g'),entradas=[v]);c.agregar('diodo','D',('b','k'));c.agregar('R','carga',('k','g'),[1])
  c.simular(tiempo_final=1,paso_max=1,adaptativo=0);e=eventos(c,tmp_path)
  assert np.any(e['tipo']==8)


def test_api_diagnostico_nulos():
 import ctypes as ct
 from kapsim import _lib
 f=_lib.ks_newton_sin_reuso;f.argtypes=[ct.c_void_p,ct.c_int];f.restype=ct.c_int
 g=_lib.ks_reutilizaciones_newton;g.argtypes=[ct.c_void_p,ct.POINTER(ct.c_uint64)];g.restype=ct.c_int
 assert f(None,1)==-1
 assert g(None,None)==-1
 with base() as c:
  assert f(c.ptr,2)==-1
  assert g(c.ptr,None)==-1


def test_api_diagnostico_estado_no_lineal():
 with base() as c:
  c.nodo('b');c.agregar('V','V',('a','g'),[.9]);c.agregar('R','serie',('a','b'),[100]);c.agregar('C','C',('b','g'),[1e-4]);c.agregar('shockley','D',('b','g'),[1e-12,.026,2])
  c.iniciar(tiempo_final=.01,paso_max=.001,newton_sin_reuso=True,cache_max=0)
  c.avanzar(.004);s=c.guardar();r1=c.avanzar(.01);st=c.estadisticas
  c.iniciar(tiempo_final=.01,paso_max=.002,newton_sin_reuso=False);c.avanzar(.002)
  c.restaurar(s);r2=c.avanzar(.01);s.cerrar()
  assert r1.datos.tobytes()==r2.datos.tobytes() and st==c.estadisticas
  assert st['reutilizaciones_newton']==0 and st['refrescos_newton']>0


def test_primera_superficie_oculta_antes_de_diodo(tmp_path):
 with base() as c:
  r=c.agregar('constante','rampa',onda='pwl',a=[0,1],b=[-1,1]);x=c.agregar('integrador','x',p=[.21],entradas=[r]);z=c.agregar('constante','cero',p=[0]);c.agregar('comparador','cmp',entradas=[x,z])
  c.nodo('d');c.agregar('I','I',('g','d'),onda='pwl',a=[0,1],b=[1,-.25]);c.agregar('R','rd',('d','g'),[1]);c.agregar('diodo','D',('d','g'))
  c.simular(tiempo_final=1,paso_max=1,adaptativo=0);e=eventos(c,tmp_path)
  tc=e['t'][(e['componente']=='cmp')&(e['tipo']==1)]
  td=e['t'][(e['componente']=='D')&(e['tipo']==1)]
  assert len(tc)>=1 and abs(tc[0]-.3)<1e-10
  assert len(td)>=1 and abs(td[-1]-.8)<1e-10 and tc[0]<td[-1]
