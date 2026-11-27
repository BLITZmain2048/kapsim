"""§II.4.3 / §I.9: conmutaciones grandes, residual verdadero y homotopía retirada."""
import math
import numpy as np
import pytest
from kapsim import Circuito,opciones
VT=1.380649e-23/1.602176634e-19*300.15

def base():
 c=Circuito();c.nodo('g',referencia=True);return c

def diodo(c,n,a,b):return c.agregar('shockley',n,(a,b),[1e-12,1.5,VT,.01])
def puerta(c,n,a,b,edges,tf):
 t=[0.];v=[0.]
 for ini,fin in edges:
  ini=max(ini,1e-8)
  if ini>t[-1]:t.extend([ini,ini+1e-8]);v.extend([0,1])
  if fin<tf:t.extend([fin,fin+1e-8]);v.extend([1,0])
 if t[-1]<tf:t.append(tf);v.append(v[-1])
 u=c.agregar('constante','g'+n,onda='pwl',a=t,b=v)
 c.agregar('interruptor',n,(a,b),[.01,1e-6],entradas=[u])

def comprobar(c,r,tf,medir,caso):
 assert r['t'][-1]==tf and np.isfinite(r.datos).all()
 st=c.estadisticas;assert st['gmin_homotopia']==0 and st['residuo_newton']<1e-11
 medir(caso,'residual verdadero final',st['residuo_newton'],'<1e-11')
 medir(caso,'etapas homotopía',st['etapas_homotopia'],'diagnóstico; gmin final=0')

@pytest.mark.parametrize('volt',[24,400])
@pytest.mark.parametrize('dcm',[False,True])
def test_buck_shockley(volt,dcm,medir):
 tf=.0006
 with base() as c:
  for n in ['dc','sw','out']:c.nodo(n)
  c.agregar('V','V',('dc','g'),[volt]);puerta(c,'S','dc','sw',[(k*5e-5+1e-6,k*5e-5+21e-6) for k in range(12)],tf)
  diodo(c,'D','g','sw');c.agregar('L','L',('sw','out'),[2e-5 if dcm else .001]);c.agregar('C','C',('out','g'),[1e-4]);c.agregar('R','R',('out','g'),[100 if dcm else 10])
  r=c.simular(tiempo_final=tf,paso_max=2e-7,adaptativo=0)
  comprobar(c,r,tf,medir,f'Buck Shockley {volt} V DCM={dcm}')
  assert min(r['i:D'])>-2e-12 and max(r['i:D'])>1e-3
  assert max(r['i:D'][r['t']<1e-6])<1e-3  # sin flancos artificiales antes del primer pulso

@pytest.mark.parametrize('volt',[24,400])
def test_puente_h_shockley(volt,medir):
 tf=.02;T=1e-4;dead=2e-6
 with base() as c:
  for n in ['dc','a','b','x']:c.nodo(n)
  c.agregar('V','V',('dc','g'),[volt])
  for j,n in enumerate(['a','b']):
   hi=[];lo=[]
   for k in range(200):
    d=.5+.4*math.sin(2*math.pi*50*k*T+j*math.pi);on=k*T+(1-d)*T/2;off=on+d*T;hi.append((on+dead,off));lo.extend([(k*T+dead,on),(off+dead,(k+1)*T)])
   for name,a,b,edges in [('Sp'+n,'dc',n,hi),('Sn'+n,n,'g',lo)]:
    puerta(c,name,a,b,[(a,b) for a,b in edges if b>a],tf);diodo(c,'D'+name,b,a)
  c.agregar('L','L',('a','x'),[.005]);c.agregar('R','R',('x','b'),[10]);r=c.simular(tiempo_final=tf,paso_max=1e-6,adaptativo=0)
  comprobar(c,r,tf,medir,f'Puente H Shockley {volt} V')
  assert min(r['i:L'])<0 and max(r['i:L'])>0


def test_rectificador_trifasico_shockley(medir):
 tf=.04
 with base() as c:
  c.nodo('pos');c.nodo('neg')
  for j,n in enumerate('abc'):
   c.nodo(n);c.nodo(n+'s');c.agregar('V','V'+n,(n+'s','g'),[325,50,-j*2*math.pi/3,0],onda='seno_pico');c.agregar('R','Rs'+n,(n+'s',n),[.5]);diodo(c,'Dp'+n,n,'pos');diodo(c,'Dn'+n,'neg',n)
  c.agregar('R','carga',('pos','neg'),[100]);c.agregar('C','C',('pos','neg'),[1e-4])
  # Referencias físicas explícitas, comunes con el caso del validador.
  c.agregar('R','Rrefp',('pos','g'),[1e5]);c.agregar('R','Rrefn',('neg','g'),[1e5])
  r=c.simular(tiempo_final=tf,paso_max=5e-6,adaptativo=0);comprobar(c,r,tf,medir,'Rectificador trifásico Shockley')
  assert (r['v:pos']-r['v:neg'])[-1]>500
  assert all(min(r['i:D'+s+n])>-2e-12 for s in ['p','n'] for n in 'abc')


def test_salida_inversa_menos600(medir):
 tf=3e-5
 with base() as c:
  for n in ['dc','sw','out']:c.nodo(n)
  c.agregar('V','V',('dc','g'),[600]);u=c.agregar('constante','gate',p=[1,0,5e-6],onda='escalon');c.agregar('interruptor','S',('dc','sw'),[.01,1e-6],entradas=[u]);diodo(c,'D','g','sw')
  c.agregar('L','L',('sw','out'),[.001,.5]);c.agregar('C','C',('out','g'),[1e-4,5]);c.agregar('R','R',('out','g'),[10])
  r=c.simular(tiempo_final=tf,paso_max=1e-7,adaptativo=0);comprobar(c,r,tf,medir,'Shockley inversa -600 V')
  assert min(r['x:D:0'])< -599 and max(r['x:D:0'])>.6


def estatico(escalon=False):
 c=base();c.nodo('a');c.nodo('b');c.agregar('V','V',('a','g'),[1,2,.006] if escalon else [1],onda='escalon' if escalon else 'dc');c.agregar('R','R',('a','b'),[1000]);diodo(c,'D','b','g');return c

def test_homotopia_retira_gmin(medir):
 resultados=[]
 for forzar in [False,True]:
  with estatico() as c:
   kw=dict(newton_consistencia=1,newton_algebraico=1) if forzar else {}
   r=c.simular(tiempo_final=0,**kw);resultados.append(r['i:D'][-1]);s=c.estadisticas
   assert s['gmin_homotopia']==0 and s['residuo_newton']<1e-11
   if forzar:assert s['etapas_homotopia']>=14
   corriente=1e-12*np.expm1(r['x:D:0'][-1]/(1.5*VT))
   assert abs(corriente-r['i:D'][-1])<1e-13
 medir('Homotopía retirada','diferencia corriente',abs(resultados[0]-resultados[1]),'<1e-13 A')
 assert abs(resultados[0]-resultados[1])<1e-13
 with estatico() as c:
  with pytest.raises(RuntimeError):c.simular(tiempo_final=0,newton_consistencia=1,newton_algebraico=1,newton_continuacion=0)

@pytest.mark.parametrize('valor',[True,1.5,-1,1000001,float('nan')])
def test_limites_newton_invalidos(valor):
 with pytest.raises(ValueError):opciones(newton_paso=valor)


def test_api_limites_newton_nulos():
 import ctypes as ct
 from kapsim import _lib
 f=_lib.ks_limites_newton;f.argtypes=[ct.c_void_p]+[ct.c_int]*4;f.restype=ct.c_int
 g=_lib.ks_diagnostico_newton;g.argtypes=[ct.c_void_p,ct.POINTER(ct.c_uint64),ct.POINTER(ct.c_double),ct.POINTER(ct.c_double)];g.restype=ct.c_int
 assert f(None,100,30,100,150)==-1 and g(None,None,None,None)==-1
 with estatico() as c:
  assert f(c.ptr,0,30,100,150)==-1 and f(c.ptr,100,30,100,-1)==-1
  assert g(c.ptr,None,None,None)==-1


def test_respaldo_limites_y_homotopia():
 with estatico(escalon=True) as c:
  c.iniciar(tiempo_final=.01,paso_max=.001,adaptativo=0,newton_consistencia=1,newton_algebraico=1)
  c.avanzar(.004);s=c.guardar();r1=c.avanzar(.01);stats=c.estadisticas
  assert stats['etapas_homotopia']>=28 and stats['gmin_homotopia']==0
  with pytest.raises(ValueError):c.iniciar(tiempo_final=.01,paso_max=.001,newton_consistencia=1,newton_algebraico=1,newton_continuacion=0)
  c.restaurar(s);r2=c.avanzar(.01);s.cerrar()
  assert r1.datos.tobytes()==r2.datos.tobytes() and stats==c.estadisticas
