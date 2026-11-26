"""Accionamientos EMT reproducibles; todas las dinámicas se ejecutan en C.

Informe §§III.5–III.12, IV.4, IV.8–IV.10. SI, convención de motor.
Las resistencias de medida de 100 MΩ fijan el modo común con el puente abierto
y figuran explícitamente en los circuitos; el solver no introduce fugas.
"""
import math
import numpy as np
from kapsim import Circuito


def base():
    c=Circuito();c.nodo('g',referencia=True);c.nodo('ref','rotacional',True);c.nodo('w','rotacional')
    for n in 'abc':c.nodo(n)
    return c


def alimentar(c,amplitud=80.,f=50.):
    for j,n in enumerate('abc'):
        c.agregar('V','V'+n,(n,'g'),[amplitud,f,math.pi/2-2*math.pi*j/3,0],onda='seno_pico')


def arranque_induccion(marco='estacionario',J=.005):
    c=base();alimentar(c)
    c.agregar('inercia','J',('w','ref'),[J,0]);c.agregar('friccion','B',('w','ref'),[.01])
    M=c.maquina('induccion','M',['a','b','c','w','ref'],R=.5,Rr=.5,Ld=.11,Lr=.11,Lm=.1,
                marco=marco,omega_marco=2*math.pi*50)
    return c,M


def semiconductor(c,nombre,p,n,gate):
    c.agregar('igbt_canal',nombre+'.canal',(p,n),[.02,0,0],entradas=[gate])
    c.agregar('diodo',nombre+'.diodo',(n,p),[.01,0,.7])


def inversor(c,ordenes,bus=48.,td=2e-6):
    c.nodo('bus');c.agregar('V','Vdc',('bus','g'),[bus])
    uno=c.agregar('constante','uno',p=[1])
    for j,n in enumerate('abc'):
        c.agregar('R','medida_'+n,(n,'g'),[1e8])
        neg=c.agregar('ganancia',f'neg{j}',p=[-1],entradas=[ordenes[j]])
        complemento=c.agregar('suma',f'complemento{j}',entradas=[uno,neg])
        alto=c.agregar('tiempo_muerto',f'alto{j}',p=[td],entradas=[ordenes[j]])
        bajo=c.agregar('tiempo_muerto',f'bajo{j}',p=[td],entradas=[complemento])
        semiconductor(c,f'Qp{j}','bus',n,alto);semiconductor(c,f'Qn{j}',n,'g',bajo)


def pmsm_foc():
    c=base();J=.001;B=.001;Ld=.002;Lq=.003;psi=.05;p=2;bus=48.
    c.agregar('inercia','J',('w','ref'),[J,0]);c.agregar('friccion','B',('w','ref'),[B])
    M=c.maquina('pmsm','M',['a','b','c','w','ref'],R=.5,Ld=Ld,Lq=Lq,psi_m=psi,pares_polos=p)
    cero=c.agregar('constante','cero',p=[0]);Vdc=c.agregar('constante','bus_medido',p=[bus])
    ref=c.agregar('constante','velocidad_objetivo',p=[0,50,.01],onda='escalon')
    # Diseño mecánico de segundo orden: ζ=0.8, ωn=30 rad/s (§IV.4).
    kt=1.5*p*psi;wn=30.;zeta=.8
    kpw=(2*zeta*wn*J-B)/kt;kiw=wn*wn*J/kt
    iqref=c.agregar('pi','velocidad_PI',p=[kpw,kiw,50,-5,5,0],entradas=[ref,M.senal('velocidad')],periodo=.001)
    we=c.agregar('ganancia','omega_e',p=[p],entradas=[M.senal('velocidad')])
    Lqiq=c.agregar('ganancia','Lqiq',p=[-Lq],entradas=[M.senal('iq')])
    ffd=c.agregar('producto','desacoplo_d',entradas=[we,Lqiq])
    Ldid=c.agregar('ganancia','Ldid',p=[Ld],entradas=[M.senal('id')])
    imanes=c.agregar('constante','imanes',p=[psi])
    flujo=c.agregar('suma','flujo_d',entradas=[Ldid,imanes])
    ffq=c.agregar('producto','desacoplo_q',entradas=[we,flujo])
    Ts=.0001;wc=1500;limite=bus/math.sqrt(3)
    vd=c.agregar('pi','corriente_d_PI',p=[Ld*wc,.5*wc,3000,-limite,limite,0],entradas=[cero,M.senal('id'),ffd],periodo=Ts)
    vq=c.agregar('pi','corriente_q_PI',p=[Lq*wc,.5*wc,3000,-limite,limite,0],entradas=[iqref,M.senal('iq'),ffq],periodo=Ts)
    vabc=[c.agregar('inversa_park',f'vref{j}',p=[j],entradas=[vd,vq,cero,M.senal('angulo_electrico')]) for j in range(3)]
    duty=[c.agregar('modulador_trifasico',f'duty{j}',p=[j],entradas=vabc+[Vdc]) for j in range(3)]
    ordenes=[c.agregar('pwm',f'PWM{j}',p=[1],entradas=[duty[j]],periodo=Ts) for j in range(3)]
    # §IV.10: AW recibe el vector realmente disponible tras la saturación radial,
    # incluyendo la anticipación. La recurrencia se evalúa sobre el mismo t−.
    va=[]
    for j in range(3):
        sesgo=c.agregar('constante',f'sesgo{j}',p=[-.5])
        centrado=c.agregar('suma',f'centrado{j}',entradas=[duty[j],sesgo])
        va.append(c.agregar('producto',f'vaplicada{j}',entradas=[centrado,Vdc]))
    ab=[c.agregar('clarke',f'vab{j}',p=[j],entradas=va) for j in range(3)]
    for j,pi in enumerate([vd,vq]):
        aplicado=c.agregar('park',f'vaplicada_dq{j}',p=[j],entradas=ab+[M.senal('angulo_electrico')])
        c.conectar(aplicado,pi,3)
    inversor(c,ordenes,bus)
    return c,M


def bldc_hall():
    c=base();c.agregar('inercia','J',('w','ref'),[.002,0]);c.agregar('friccion','B',('w','ref'),[.001])
    M=c.maquina('bldc','M',['a','b','c','w','ref'],R=.5,Ld=.002,Ke=.1,theta0=math.pi/12,forma='trapezoidal')
    uno=c.agregar('constante','uno_hall',p=[1]);ordenes=[]
    # Conducción de 180° por fase, seis estados por vuelta eléctrica. La tensión
    # tiene el signo de k=-Ke*f(theta), manteniendo el origen angular de §III.9.
    for n in 'abc':
        neg=c.agregar('ganancia','menos_hall_'+n,p=[-1],entradas=[M.senal('hall_'+n)])
        ordenes.append(c.agregar('suma','orden_'+n,entradas=[uno,neg]))
    inversor(c,ordenes,bus=24.)
    return c,M


def parametros_sincrona(orden=5):
    L=np.diag([.02,.015,1.,.003,.003]+([.004] if orden==6 else []))
    for i,j,v in [(0,2,.05),(0,3,.004),(1,4,.002),(2,3,.01)]+([(1,5,.002),(4,5,.0004)] if orden==6 else []):
        L[i,j]=v;L[j,i]=v*(1.5 if i<2<=j else 1)
    if orden==6:L[1,1]=L[0,0]
    return L,np.array([.5,.5,2.,2.,2.]+([1.] if orden==6 else []))


def generador_sincrono(orden=5):
    c=base();c.nodo('f');c.agregar('V','Vf',('f','g'),[4])
    c.agregar('velocidad','accionamiento',('w','ref'),[50*math.pi])
    for n in 'abc':c.agregar('R','carga_'+n,(n,'g'),[10])
    L,R=parametros_sincrona(orden)
    M=c.maquina('sincrona','M',['a','b','c','f','g','w','ref'],R=.5,inductancias=L,resistencias=R,ic_campo=2)
    return c,M
