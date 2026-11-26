"""Ejecuta las netlists, conserva CSV/bitácoras y genera las figuras PNG."""
from pathlib import Path
import os
import shutil
import sys

raiz=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(raiz/'python'))
os.environ.setdefault('MPLCONFIGDIR',str(raiz/'_temporales'/'matplotlib'))
from kapsim import Circuito

destino=raiz.parents[1]/'03_entregables'/'ejemplos_fase1'
destino.mkdir(exist_ok=True,parents=True)
casos={
    'buck':['v:out','i:L','y:PWM'],
    'boost':['v:out','i:L','i:D'],
    'rectificador':['v:a','v:out','i:D'],
    'rectificador_puente':['v:out','v:neg','i:D1'],
    'puente_h':['i:L','i:Q2.diodo','y:G1'],
}
for nombre,senales in casos.items():
    with Circuito.leer(raiz/'examples'/f'{nombre}.ksim') as c:
        r=c.simular()
        ventanas=[None,None,(.0198,.0202)] if nombre=='buck' else [None,None,(.00397,.00403)] if nombre=='puente_h' else None
        r.graficar(senales,raiz/'examples'/f'{nombre}.png','Puente H' if nombre=='puente_h' else nombre.replace('_',' ').capitalize(),ventanas=ventanas)
        shutil.copy2(raiz/'examples'/f'{nombre}.png',destino/f'{nombre}.png')
        c.csv(destino/f'{nombre}.csv')
        c.eventos(destino/f'{nombre}.eventos.csv')
        print(nombre,c.estadisticas)
