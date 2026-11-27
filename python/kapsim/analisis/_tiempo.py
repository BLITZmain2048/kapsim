"""Operaciones comunes sobre muestras temporales y caras de conmutación."""
import numpy as np


def validar(t, *senales):
    t = np.asarray(t, dtype=float)
    xs = tuple(np.asarray(x, dtype=float) for x in senales)
    if t.ndim != 1 or len(t) < 2 or not np.isfinite(t).all():
        raise ValueError('Se requiere un vector temporal finito con al menos dos muestras.')
    if t[-1] <= t[0] or np.any(t[1:] < t[:-1]):
        raise ValueError('Los tiempos deben estar ordenados y cubrir un intervalo positivo.')
    if any(x.shape != t.shape or not np.isfinite(x).all() for x in xs):
        raise ValueError('Las señales deben ser finitas y compartir el eje temporal.')
    return t, xs


def recortar(t, xs, inicio, fin):
    """Interpola bordes nuevos. En un evento inicial usa t+ y al final usa t−."""
    a = t[0] if inicio is None else float(inicio)
    b = t[-1] if fin is None else float(fin)
    if not np.isfinite(a) or not np.isfinite(b):
        raise ValueError('Los límites de la ventana deben ser finitos.')
    a,b = max(t[0],a),min(t[-1],b)
    if b <= a:
        raise ValueError('La ventana debe tener duración positiva dentro de los datos.')
    i = np.searchsorted(t, a, side='right')
    j = np.searchsorted(t, b, side='left')
    if t[i-1] == a and t[j] == b:
        s = slice(i-1, j+1)
        return t[s], tuple(x[s] for x in xs)

    def valor(x, k, instante):
        if k == 0:
            return x[0]
        if k == len(t) or instante == t[k-1]:
            return x[k-1]
        if instante == t[k]:
            return x[k]
        peso = (instante - t[k-1]) / (t[k] - t[k-1])
        return x[k-1] + peso * (x[k] - x[k-1])

    return np.r_[a, t[i:j], b], tuple(np.r_[valor(x, i, a), x[i:j], valor(x, j, b)] for x in xs)


def producto(t, x, y):
    """Promedio exacto del producto de dos interpolantes lineales por tramos."""
    a, b = x[:-1], x[1:]
    c, d = y[:-1], y[1:]
    return np.sum(np.diff(t) * (2*a*c + a*d + b*c + 2*b*d)) / (6*(t[-1]-t[0]))


def ventana_coherente(t, f0, ciclos):
    """Usa los últimos ciclos completos de frecuencia suministrada."""
    if not np.isfinite(f0) or f0 <= 0:
        raise ValueError('Indique una frecuencia fundamental positiva en Hz.')
    periodo = 1. / f0
    duracion = t[-1] - t[0]
    tolerancia = 16 * np.spacing(max(abs(t[0]), abs(t[-1]), periodo))
    if ciclos is None:
        ciclos = int(np.floor((duracion + tolerancia) / periodo))
    if not isinstance(ciclos, (int, np.integer)) or ciclos < 1:
        raise ValueError('La ventana no contiene el número solicitado de ciclos completos.')
    comienzo = t[-1] - ciclos * periodo
    if comienzo < t[0] - tolerancia:
        raise ValueError('La ventana no contiene el número solicitado de ciclos completos.')
    k = np.searchsorted(t, comienzo)
    cercanos = t[max(0,k-1):min(len(t),k+1)]
    vecino = cercanos[np.argmin(abs(cercanos-comienzo))]
    return (vecino if abs(vecino-comienzo) <= tolerancia else comienzo), ciclos


def uniforme(t, x, muestras):
    """Remuestrea sin interpolar a través de un salto con dos caras registradas."""
    u = t[0] + np.arange(muestras) * ((t[-1] - t[0]) / muestras)
    return np.interp(u, t, x)
