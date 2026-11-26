"""Diagnóstico de §III.13: régimen, convenciones y cuadratura del par.

Conserva un caso grueso y confronta frecuencia continua y distorsión bilineal
trapezoidal. No cambia parámetros ni tolerancias del ensayo de aceptación.
"""
from pathlib import Path
import json
import math
import sys
import numpy as np
CODIGO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(CODIGO/'examples/maquinas'))
from accionamientos import arranque_induccion


def ventana(t,x,a,b):
 ts=np.r_[a,t[(t>a)&(t<b)],b]
 return ts,np.interp(ts,t,x)


def media(t,x,a,b):
 ts,y=ventana(t,x,a,b)
 return float(np.trapezoid(y,ts)/(b-a))


def equivalente(w,ws):
 s=(ws-2*w)/ws
 zm=1j*ws*.1;zs=.5+1j*ws*.01
 zth=zs*zm/(zs+zm);vth=(80/math.sqrt(2))*zm/(zs+zm)
 return 3*abs(vth)**2*(.5/s)/((ws/2)*abs(zth+.5/s+1j*ws*.01)**2)


def main():
 c,M=arranque_induccion();h=.0001;ws=2*math.pi*50
 with c:
  r=c.simular(tiempo_final=2.5,paso_max=h,adaptativo=0)
  t=r['t'];w=M.leer(r,'velocidad');te=M.leer(r,'par');ia=M.leer(r,'ia')
  filas=[]
  for a,b in [(1.4,1.5),(1.9,2.),(2.4,2.5)]:
   wm=media(t,w,a,b);T=media(t,te,a,b);eq=equivalente(wm,ws)
   efectivo=(2/h)*math.tan(ws*h/2);eq_bilineal=equivalente(wm,efectivo)
   rms0=math.sqrt(media(t,ia*ia,a,a+.02));rms1=math.sqrt(media(t,ia*ia,b-.02,b))
   filas.append(dict(ventana_s=[a,b],omega_media_rad_s=wm,aceleracion_media_rad_s2=float((np.interp(b,t,w)-np.interp(a,t,w))/(b-a)),
    cambio_RMS_corriente_relativo=rms1/rms0-1,deslizamiento_medido=(ws-2*wm)/ws,
    tension_fase_rms_V=math.sqrt(media(t,r['v:a']**2,a,b)),par_medio_Nm=T,
    par_equivalente_Nm=eq,error_relativo=abs(T/eq-1),residuo_mecanico_Nm=T-.01*wm,
    omega_bilineal_rad_s=efectivo,par_equivalente_bilineal_Nm=eq_bilineal,error_bilineal_relativo=abs(T/eq_bilineal-1)))
 salida=dict(paso_s=h,tiempo_final_s=2.5,marco='estacionario',Rs_ohm=.5,Rr_referida_ohm=.5,Ls_total_H=.11,Lr_total_H=.11,Lm_H=.1,
  pares_polos=2,Vfase_pico_V=80,cuadratura='trapecios ponderados por Δt, fronteras interpoladas, caras de evento conservadas',ventanas=filas)
 destino=CODIGO.parents[1]/'03_entregables/diagnostico_induccion.json'
 destino.write_text(json.dumps(salida,ensure_ascii=False,indent=2),'utf-8')
 print(json.dumps(salida,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
