"""Simula y conserva datos sin remuestreo de los cuatro ejemplos de §III.13.

Ejecutar desde 02_trabajo/kapsim: python -B examples/maquinas/graficar.py
No suaviza ni diezma las curvas. Las ampliaciones temporales se rotulan.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import time
import numpy as np

CODIGO=Path(__file__).resolve().parents[2]
PROYECTO=CODIGO.parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(CODIGO/'_temporales/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from accionamientos import arranque_induccion,pmsm_foc,generador_sincrono,bldc_hall
from kapsim import _lib

CASOS={
 'induccion':(arranque_induccion,2.5,5e-5,.005,.01),
 'pmsm_foc':(pmsm_foc,.2,1e-5,.001,.001),
 'sincrona':(generador_sincrono,.15,2e-5,0.,0.),
 'bldc_hall':(bldc_hall,.1,1e-5,.002,.001),
}
COLORES=['#0072B2','#D55E00','#009E73']
ESTILOS=['-','--',':']


def huella(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def energia(datos,nombre,J,B):
 t=datos['t'];w=datos['y:M.velocidad'];te=datos['y:M.par']
 pe=sum(datos['v:'+n]*datos['y:M.i'+n] for n in 'abc')
 pm=np.zeros_like(t)
 if nombre=='sincrona':
  pe=pe+datos['v:f']*datos['x:M:7'];pm=-te*w
 W=datos['y:M.energia']+.5*J*w*w
 neto=pe+pm-datos['y:M.perdidas']-B*w*w
 integral=np.r_[0,np.cumsum(.5*(neto[:-1]+neto[1:])*np.diff(t))]
 escala=max(float(np.trapezoid(abs(pe)+abs(pm),t)),float(np.max(abs(W-W[0]))),1e-9)
 return (integral-W+W[0])/escala


def simular(nombre,destino):
 constructor,tf,h,J,B=CASOS[nombre]
 c,M=constructor();inicio=time.perf_counter()
 with c:
  r=c.simular(tiempo_final=tf,paso_max=h,adaptativo=0)
  assert np.all(np.isfinite(r.datos))
  np.savez_compressed(destino/(nombre+'.npz'),datos=r.datos,nombres=np.asarray(r.nombres))
  c.eventos(destino/(nombre+'_eventos.csv'))
  datos=dict(zip(r.nombres,r.datos.T))
  e=energia(datos,nombre,J,B)
  columnas=['t','lado','v:a','v:b','v:c']+['y:M.'+n for n in
   ['ia','ib','ic','par','velocidad','angulo_electrico','id','iq','energia','perdidas']]
  if nombre=='pmsm_foc':columnas+=['y:velocidad_objetivo','y:velocidad_PI']+['y:duty'+str(j) for j in range(3)]
  if nombre=='bldc_hall':columnas+=['y:M.hall_'+n for n in 'abc']
  matriz=np.column_stack([datos[n] for n in columnas]+[e])
  np.savetxt(destino/(nombre+'.csv'),matriz,delimiter=',',fmt='%.17g',header=','.join(columnas+['epsilon_E']),comments='')
  metadatos=dict(caso=nombre,tiempo_final_s=tf,paso_max_s=h,metodo='trapezoidal',adaptativo=False,
   filas=len(r.datos),columnas=len(r.nombres),epsilon_E_max=float(np.max(abs(e))),
   segundos=time.perf_counter()-inicio,estadisticas=c.estadisticas,
   biblioteca_sha256=huella(Path(_lib._name)),constructor_sha256=huella(Path(__file__).with_name('accionamientos.py')),
   transformaciones='Sin suavizado, exclusión ni remuestreo. CSV selecciona columnas; NPZ conserva todas las incógnitas y ambas caras de eventos.')
 (destino/(nombre+'_metadatos.json')).write_text(json.dumps(metadatos,ensure_ascii=False,indent=2),'utf-8')
 print(json.dumps(metadatos,ensure_ascii=False),flush=True)


def dibujar(nombre,destino,copiar_al_codigo=True):
 with np.load(destino/(nombre+'.npz')) as z:
  d=dict(zip(z['nombres'].tolist(),z['datos'].T))
 t=d['t'];M=lambda n:d['y:M.'+n]
 with plt.rc_context({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'}):
  fig,ax=plt.subplots(4,1,figsize=(10,10),layout='constrained')
  titulos={'induccion':'Arranque directo de inducción: 50 Hz, 80 V de fase pico',
   'pmsm_foc':'PMSM saliente: inversor de 48 V, PWM de 10 kHz y FOC',
   'sincrona':'Generador síncrono: campo de 4 V, carga de 10 Ω por fase',
   'bldc_hall':'BLDC trapezoidal: puente de 24 V, conmutación Hall de 180°'}
  fig.suptitle(titulos[nombre])
  ax[0].plot(t,M('velocidad'),color=COLORES[0],label='Velocidad mecánica')
  if nombre=='pmsm_foc':ax[0].plot(t,d['y:velocidad_objetivo'],'--',color='black',label='Referencia')
  if nombre=='induccion':ax[0].axhline(50*np.pi,ls='--',color='black',label='Velocidad síncrona')
  ax[0].set_ylabel('Velocidad [rad/s]');ax[0].legend(loc='best')
  ax[1].plot(t,M('par'),color=COLORES[1],label='Par electromagnético (motor +)')
  ax[1].set_ylabel('Par [N m]');ax[1].legend(loc='best')
  for j,n in enumerate('abc'):
   ax[2].plot(t,M('i'+n),ESTILOS[j],color=COLORES[j],lw=.8,label='i'+n)
  ax[2].set_ylabel('Corriente [A]');ax[2].legend(ncol=3,loc='best')
  if nombre=='pmsm_foc':
   ax[3].plot(t,M('id'),color=COLORES[0],label='id');ax[3].plot(t,M('iq'),'--',color=COLORES[1],label='iq')
   ax[3].plot(t,d['y:velocidad_PI'],':',color='black',label='iq de referencia')
   ax[3].set_ylabel('Corriente dq [A]')
  elif nombre=='bldc_hall':
   for j,n in enumerate('abc'):ax[3].step(t,M('hall_'+n)+1.3*j,where='post',color=COLORES[j],ls=ESTILOS[j],label='Hall '+n+' (desplazado)')
   ax[3].set_ylabel('Hall + 1,3·fase [1]')
  else:
   # Ampliación declarada de los últimos dos períodos eléctricos.
   desde=CASOS[nombre][1]-.04
   for j,n in enumerate('abc'):ax[3].plot(t,d['v:'+n],ESTILOS[j],color=COLORES[j],lw=.9,label='v'+n)
   ax[3].set_xlim(desde,CASOS[nombre][1]);ax[3].set_ylabel('Tensión de fase [V]')
   ax[3].set_title('Ampliación temporal: últimos 40 ms',fontsize=10)
  ax[3].legend(loc='best',ncol=3)
  for eje in ax:eje.set_xlabel('Tiempo [s]');eje.grid(alpha=.25)
  png=destino/(nombre+'.png');fig.savefig(png,dpi=160);plt.close(fig)
  if copiar_al_codigo:shutil.copy2(png,Path(__file__).parent/png.name)


def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--caso',choices=['todos']+list(CASOS),default='todos')
 parser.add_argument('--solo-graficos',action='store_true',help='Usa las trayectorias ya conservadas; no vuelve a simular')
 parser.add_argument('--destino',type=Path,help='Carpeta nueva dentro del proyecto para conservar otra versión')
 args=parser.parse_args();destino=(args.destino or PROYECTO/'03_entregables/ejemplos_fase2').resolve()
 if not destino.is_relative_to(PROYECTO.resolve()):parser.error('El destino debe permanecer dentro del proyecto')
 if args.destino and not args.solo_graficos and destino.exists() and any(destino.iterdir()):parser.error('El destino contiene evidencia; elija otra carpeta')
 destino.mkdir(parents=True,exist_ok=True)
 for nombre in CASOS if args.caso=='todos' else [args.caso]:
  if not args.solo_graficos:simular(nombre,destino)
  dibujar(nombre,destino,copiar_al_codigo=args.destino is None)
 archivos={p.name:huella(p) for p in destino.iterdir() if p.is_file() and p.name!='SHA256.json'}
 (destino/'SHA256.json').write_text(json.dumps(archivos,indent=2),'utf-8')


if __name__=='__main__':main()
