"""Circuitos de referencia compuestos exclusivamente con modelos comunes."""
from kapsim import Circuito

def buck(resistencia=10., carga_escalon=False):
    c=Circuito()
    for n in ['g','vin','sw','out','carga']:
        c.nodo(n,referencia=n=='g')
    c.agregar('V','Vin',('vin','g'),[24])
    duty=c.agregar('constante','d',p=[.4])
    pwm=c.agregar('pwm','PWM',entradas=[duty],periodo=1e-4)
    c.agregar('interruptor','S',('vin','sw'),[0,0,0],entradas=[pwm])
    c.agregar('diodo','D',('g','sw'),[0,0,0])
    c.agregar('L','L',('sw','out'),[1e-3,0])
    c.agregar('C','C',('out','g'),[1e-4,0])
    c.agregar('R','R',('out','g'),[resistencia])
    # Nodo declarado pero no usado: se conecta a la referencia explícitamente.
    c.agregar('R','Rextra',('out','carga'),[resistencia])
    gate=c.agregar('constante','cambio',p=[0,1,.02 if carga_escalon else 1],onda='escalon')
    c.agregar('interruptor','carga_sw',('carga','g'),[0,0,0],entradas=[gate])
    return c

def boost(resistencia=20.):
    c=Circuito()
    for n in ['g','vin','sw','out']:
        c.nodo(n,referencia=n=='g')
    c.agregar('V','Vin',('vin','g'),[12])
    duty=c.agregar('constante','d',p=[.4])
    pwm=c.agregar('pwm','PWM',entradas=[duty],periodo=1e-4)
    c.agregar('L','L',('vin','sw'),[1e-3,0])
    c.agregar('interruptor','S',('sw','g'),[0,0,0],entradas=[pwm])
    c.agregar('diodo','D',('sw','out'),[0,0,0])
    c.agregar('C','C',('out','g'),[1e-4,0])
    c.agregar('R','R',('out','g'),[resistencia])
    return c

def semiconductor(c,nombre,p,n,gate,igbt=False):
    canal=c.agregar('igbt_canal' if igbt else 'interruptor',nombre+'.canal',(p,n),[.02,0,0],entradas=[gate])
    c.agregar('diodo',nombre+'.diodo',(n,p),[.01,0,.7])
    return canal

def puente_h():
    c=Circuito()
    for n in ['g','bus','a','b','rl']:
        c.nodo(n,referencia=n=='g')
    c.agregar('V','Vdc',('bus','g'),[24])
    duty=c.agregar('constante','d',p=[.5])
    uno=c.agregar('constante','uno',p=[1])
    orden=c.agregar('pwm','PWM',entradas=[duty],periodo=.004)
    neg=c.agregar('ganancia','neg',p=[-1],entradas=[orden])
    complemento=c.agregar('suma','complemento',entradas=[uno,neg])
    g1=c.agregar('tiempo_muerto','G1',p=[1e-5],entradas=[orden])
    g2=c.agregar('tiempo_muerto','G2',p=[1e-5],entradas=[complemento])
    semiconductor(c,'Q1','bus','a',g1)
    semiconductor(c,'Q2','a','g',g2)
    semiconductor(c,'Q3','bus','b',g2)
    semiconductor(c,'Q4','b','g',g1)
    c.agregar('L','L',('a','rl'),[.002,2])
    c.agregar('R','R',('rl','b'),[4])
    return c

def rectificador(puente=False):
    c=Circuito()
    for n in ['g','ac','serie','out']+(['neg'] if puente else []):
        c.nodo(n,referencia=n=='g')
    c.agregar('V','Vac',('ac','g'),[170,50,0,0],onda='seno_pico')
    c.agregar('R','Rs',('ac','serie'),[.5])
    if puente:
        c.agregar('diodo','D1',('serie','out'),[0,0,0])
        c.agregar('diodo','D2',('g','out'),[0,0,0])
        c.agregar('diodo','D3',('neg','serie'),[0,0,0])
        c.agregar('diodo','D4',('neg','g'),[0,0,0])
        # Referencias físicas explícitas: fijan el modo común de la carga
        # aislada durante bloqueo. No son regularizaciones del solver.
        c.agregar('R','Referencia_pos',('out','g'),[1e8])
        c.agregar('R','Referencia_neg',('neg','g'),[1e8])
    else:
        c.agregar('diodo','D',('serie','out'),[0,0,0])
    c.agregar('C','C',('out','neg' if puente else 'g'),[1e-4,0])
    c.agregar('R','R',('out','neg' if puente else 'g'),[100])
    return c
