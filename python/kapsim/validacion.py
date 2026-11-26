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
