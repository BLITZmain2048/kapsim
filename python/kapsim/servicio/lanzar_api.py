"""Entrada del proceso administrado por la GUI, ligera durante spawn."""

import argparse
from pathlib import Path


def principal():
    p = argparse.ArgumentParser()
    p.add_argument('--directorio', type=Path, required=True)
    p.add_argument('--puerto', type=int, default=0)
    a = p.parse_args()
    if a.puerto != 0 and not 1024 <= a.puerto <= 65535:
        p.error('Puerto fuera de rango: use 0 (automático) o 1024..65535')
    from .servidor import ejecutar

    return ejecutar(a.directorio, a.puerto, controlado=True)


if __name__ == '__main__':
    raise SystemExit(principal())
