"""Presentación SI de ingeniería; los documentos y el motor conservan unidades SI."""
import math,re
from ..validacion import finito
PREFIJOS={-24:'y',-21:'z',-18:'a',-15:'f',-12:'p',-9:'n',-6:'µ',-3:'m',0:'',3:'k',6:'M',9:'G',12:'T',15:'P',18:'E',21:'Z',24:'Y'}
FACTORES={p:10.**e for e,p in PREFIJOS.items()};FACTORES.update(u=1e-6,μ=1e-6)

def ingenieria(valor,unidad='',digitos=6,ideal=False):
    """Convierte sólo el texto visible; no redondea parámetros del documento."""
    if not finito(valor):return ('∞ '+unidad) if type(valor) is float and math.isinf(valor) else str(valor)
    if ideal and valor==0:return 'ideal'
    if unidad in ('','1'):return f'{valor:.{digitos}g}'
    e=0 if valor==0 else max(-24,min(24,3*math.floor(math.log10(abs(valor))/3)))
    u={'ohm':'Ω','Nm':'N·m'}.get(unidad,unidad)
    return f'{valor/10.**e:.{digitos}g} {PREFIJOS[e]}{u}'

def leer_ingenieria(texto,unidad):
    """Lee número con unidad/prefijo o conserva una expresión aritmética segura."""
    texto=texto.strip()
    if texto=='ideal' and unidad=='ohm':return 0.
    bases={unidad,{'ohm':'Ω','Nm':'N·m'}.get(unidad,unidad)}
    if texto=='ideal' and unidad=='ohm':return 0.
    m=re.fullmatch(r'([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([^\s]*)',texto)
    if m and m[2] and unidad!='1':
        sufijo=m[2]
        if sufijo in bases:return float(m[1])
        for pref,factor in FACTORES.items():
            if pref and sufijo.startswith(pref) and sufijo[len(pref):] in bases:return float(m[1])*factor
    return texto
