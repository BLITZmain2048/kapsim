"""Medidas temporales sobre señales adaptativas y respuesta al escalón."""
import numpy as np

from ._tiempo import producto, recortar, validar


def frecuencia(t, y, *, inicio=None, fin=None, histeresis=None, nivel=0.):
    """Frecuencia por cruces ascendentes, para señales con un cruce por ciclo.

    La histéresis es el semiancho en unidades de la señal (5 % de Vpp por
    defecto). El cruce se interpola en el nivel central después de validar
    ambos umbrales. Devuelve None con menos de dos cruces confirmados.
    Es un estimador temporal, independiente de la DFT de IEC 61000-4-7.
    """
    t, (y,) = validar(t, y)
    if inicio is not None or fin is not None:
        t, (y,) = recortar(t, (y,), inicio, fin)
    z = y - float(nivel)
    h = .05 * np.ptp(z) if histeresis is None else float(histeresis)
    if not np.isfinite(h) or not np.isfinite(nivel) or h < 0:
        raise ValueError('El nivel debe ser finito y la histéresis no negativa.')
    bajo = z < -h
    alto = z > h
    bajos = np.flatnonzero(bajo & np.r_[True, ~bajo[:-1]])
    altos = np.flatnonzero(alto & np.r_[True, ~alto[:-1]])
    if not len(bajos) or not len(altos):
        return None
    # Solo el primer alto después de cada rearmado bajo confirma el cruce.
    armado = np.searchsorted(bajos, altos) - 1
    confirma = (armado >= 0) & np.r_[True, armado[1:] != armado[:-1]]
    altos = altos[confirma]
    if len(altos) < 2:
        return None
    cruces = np.flatnonzero((z[:-1] <= 0) & (z[1:] > 0))
    k = cruces[np.searchsorted(cruces, altos, side='left') - 1]
    instantes = t[k] - z[k] * (t[k+1] - t[k]) / (z[k+1] - z[k])
    duracion = instantes[-1] - instantes[0]
    return float((len(instantes)-1) / duracion) if duracion > 0 else None


def medir(t, y, inicio=None, fin=None, *, con_frecuencia=True, histeresis=None):
    """Media, RMS, extremos, cresta y rizado de un interpolante lineal.

    El RMS incluye DC y se integra exactamente por tramos, como requiere
    la magnitud RMS en contexto de IEEE 1459-2010. Se reporta rizado RMS
    en %: 100·sqrt(RMS²−media²)/|media|, y por separado rizado pico a pico.
    Devuelve None para cocientes sin referencia. Los saltos de duración
    nula no aportan área. Se conservan ambas caras de eventos interiores.
    """
    t, (y,) = validar(t, y)
    t, (y,) = recortar(t, (y,), inicio, fin)
    a, b = y[:-1], y[1:]
    dt, duracion = np.diff(t), t[-1]-t[0]
    suma = a+b
    media = float(np.sum(dt*suma) / (2*duracion))
    cuadrado = float(np.sum(dt*(suma*suma-a*b)) / (3*duracion))
    rms = float(np.sqrt(max(0., cuadrado)))
    minimo, maximo = float(y.min()), float(y.max())
    pico, pp = max(abs(minimo), abs(maximo)), maximo - minimo
    referencia = abs(media) > 32 * np.finfo(float).eps * pico
    rizado, rizado_pp = None, None
    if referencia:
        ac2 = cuadrado-media**2
        if ac2 <= 1e-8*cuadrado:
            centrada = y-media
            ac2 = producto(t, centrada, centrada)
        rizado = 100*float(np.sqrt(max(0., ac2)))/abs(media)
        rizado_pp = 100*pp/abs(media)
    return dict(media=media, rms=rms, min=minimo, max=maximo, pico=pico, pico_a_pico=pp,
                cresta=pico/rms if rms else None,
                rizado_pct=rizado, rizado_pp_pct=rizado_pp,
                frecuencia=frecuencia(t, y, histeresis=histeresis) if con_frecuencia else None)


def escalon(t, y, *, tiempo_escalon, inicial=None, final=None, banda_pct=2.):
    """Respuesta al escalón por criterios 10–90 %, sobrepaso y banda simétrica.

    El sobrepaso se expresa en % del cambio firmado, también para escalones
    descendentes. Los tiempos se refieren al escalón y se interpolan entre
    muestras. El establecimiento significa permanencia observada hasta el
    final del registro. Declare el valor final para una comparación teórica.
    Estos criterios de control no son métricas de IEC 61000-4-7.
    """
    t, (y,) = validar(t, y)
    origen = float(tiempo_escalon)
    if not t[0] <= origen < t[-1] or not 0 < banda_pct < 100:
        raise ValueError('Use un instante dentro del registro y una banda entre 0 y 100 %.')
    k = int(np.searchsorted(t, origen, 'left'))
    y0 = y[k] if inicial is None and t[k] == origen else (np.interp(origen, t, y) if inicial is None else float(inicial))
    y1 = y[-1] if final is None else float(final)
    if not np.isfinite(y0) or not np.isfinite(y1) or y0 == y1:
        raise ValueError('Los niveles inicial y final deben ser finitos y distintos.')
    t, (y,) = recortar(t, (y,), origen, None)
    z = (y-y0) / (y1-y0)

    def cruce(k, nivel):
        peso = (nivel - z[k]) / (z[k+1] - z[k])
        return float(t[k] - origen + peso * (t[k+1]-t[k]))

    def primero(nivel):
        idx = np.flatnonzero(z >= nivel)
        return None if not len(idx) else (cruce(idx[0]-1, nivel) if idx[0] else 0.)

    t10, t90 = primero(.1), primero(.9)
    d = banda_pct/100
    fuera = np.flatnonzero((z < 1-d) | (z > 1+d))
    if not len(fuera):
        establecimiento = 0.
    elif fuera[-1] == len(t)-1:
        establecimiento = None
    else:
        k = fuera[-1]
        establecimiento = cruce(k, 1-d if z[k] < 1 else 1+d)
    return dict(subida_s=t90-t10 if t10 is not None and t90 is not None else None,
                t10_s=t10, t90_s=t90, sobrepaso_pct=float(100*max(0., z.max()-1)),
                establecimiento_s=establecimiento, banda_pct=float(banda_pct),
                inicial=float(y0), final=float(y1))
