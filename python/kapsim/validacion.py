"""Validación previa a ctypes: ningún entero se trunca a la ABI de C."""
import ctypes as ct
import numbers

BITS_INT=8*ct.sizeof(ct.c_int)
INT_MIN=-(1<<(BITS_INT-1))
INT_MAX=(1<<(BITS_INT-1))-1


def entero_abi(valor,nombre,minimo=INT_MIN,maximo=INT_MAX):
    if isinstance(valor,bool) or not isinstance(valor,numbers.Integral):
        raise ValueError('Entero no representable o fuera de rango: '+nombre)
    if not max(INT_MIN,minimo)<=valor<=min(INT_MAX,maximo):
        raise ValueError('Entero no representable o fuera de rango: '+nombre)
    return int(valor)


def finito(valor):
    """Comprueba representabilidad double antes de cualquier conversión de entero."""
    import math,sys
    return type(valor) in (int,float) and abs(valor)<=sys.float_info.max and math.isfinite(valor)


def real_abi(valor,nombre):
    """Rechaza magnitudes no representables antes de convertir a c_double."""
    import math,sys
    if isinstance(valor,bool) or not isinstance(valor,numbers.Real) or abs(valor)>sys.float_info.max:raise ValueError(nombre+': real no representable')
    v=float(valor)
    if not math.isfinite(v):raise ValueError(nombre+': real no finito')
    return v


def real_abi(valor,nombre):
    """Valida un escalar representable antes de ctypes, con contexto del campo."""
    import math,sys
    if isinstance(valor,bool) or not isinstance(valor,numbers.Real):raise ValueError(nombre+': requiere número real')
    if abs(valor)>sys.float_info.max:raise ValueError(nombre+': magnitud no representable en double')
    real=float(valor)
    if not math.isfinite(real):raise ValueError(nombre+': valor no finito')
    return real
