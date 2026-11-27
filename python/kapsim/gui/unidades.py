"""Presentación SI de ingeniería; los documentos y el motor conservan unidades SI."""
import math,re
from decimal import Decimal, InvalidOperation
from ..validacion import finito
PREFIJOS={-24:'y',-21:'z',-18:'a',-15:'f',-12:'p',-9:'n',-6:'µ',-3:'m',0:'',3:'k',6:'M',9:'G',12:'T',15:'P',18:'E',21:'Z',24:'Y'}
ESCALAS={p:e for e,p in PREFIJOS.items() if p}
ESCALAS.update(u=-6,μ=-6,meg=6)
UNIDADES={'ohm':'Ω','Nm':'N·m'}
NUMERO=r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)'

def ingenieria(valor,unidad='',digitos=6,ideal=False):
    """Convierte sólo el texto visible; no redondea parámetros del documento."""
    if not finito(valor):return ('∞ '+unidad) if type(valor) is float and math.isinf(valor) else str(valor)
    if ideal and valor==0:return 'ideal'
    if unidad in ('','1'):return f'{valor:.{digitos}g}'
    e=0 if valor==0 else max(-24,min(24,3*math.floor(math.log10(abs(valor))/3)))
    u=UNIDADES.get(unidad,unidad)
    return f'{valor/10.**e:.{digitos}g} {PREFIJOS[e]}{u}'

def leer_ingenieria(texto,unidad):
    """Lee un literal SI o devuelve la expresión para el evaluador del modelo."""
    texto=texto.strip()
    if texto=='ideal' and unidad=='ohm':return 0.
    bases={unidad,UNIDADES.get(unidad,unidad)}-{'','1'}
    prefijos='|'.join(sorted(ESCALAS,key=len,reverse=True))
    normal=re.fullmatch(rf'({NUMERO})([eE][+-]?[0-9]+)?(\s*)(.*)',texto)
    if not normal:return texto
    numero,exponente,espacio,resto=normal.groups()
    if not resto and re.fullmatch(r'[+-]?[0-9]+',texto):return int(texto)

    escala=0
    if espacio and resto in bases:
        pass
    elif resto in bases and resto in ESCALAS:
        raise ValueError('Sufijo ambiguo. Separe la unidad del número con un espacio.')
    elif resto and resto not in bases:
        intermedio=re.fullmatch(rf'({prefijos})([0-9]+)\s*(.*)',resto)
        if intermedio and re.fullmatch(r'[+-]?[0-9]+',numero) and not exponente and not espacio:
            prefijo,decimales,base=intermedio.groups()
            if base and base not in bases:
                raise ValueError('Unidad incorrecta para este parámetro.')
            numero+='.'+decimales
            escala=ESCALAS[prefijo]
        else:
            candidatos=[e for p,e in ESCALAS.items()
                        if resto==p or (resto.startswith(p) and resto[len(p):] in bases)]
            if candidatos:
                if exponente:raise ValueError('Use exponente decimal o prefijo SI en el literal.')
                escala=candidatos[0]
            elif re.fullmatch(r'[\wΩ·/\s]+',resto) and not resto.lstrip().startswith('/'):
                raise ValueError('Prefijo o unidad inválidos para este parámetro.')
            else:return texto
    try:
        decimal=Decimal(numero+(exponente or ''))
        signo,digitos,potencia=decimal.as_tuple()
        valor=float(Decimal((signo,digitos,potencia+escala)))
    except (InvalidOperation,OverflowError,ValueError):
        raise ValueError('Número SI fuera del rango representable.') from None
    if not math.isfinite(valor) or (valor==0 and decimal!=0):
        raise ValueError('Número SI fuera del rango representable.')
    return valor
