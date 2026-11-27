"""Espectros coherentes, agrupación IEC y comparación configurable IEEE."""
import numpy as np

from ._tiempo import recortar, uniforme, validar, ventana_coherente
from .mediciones import medir


def fft(t, y, *, f0=None, inicio=None, fin=None, sincronizar=True, ciclos=None,
        ventana='rectangular', muestras=None):
    """DFT unilateral. Magnitudes pico/RMS corregidas por ganancia coherente.

    Se usa una malla uniforme semiabierta. Con f0 y sincronizar=True, se
    toman los últimos ciclos enteros. Devuelve frecuencias, duración,
    resolución, pico, RMS, % de la fundamental y advertencias. IEC 61000-4-7
    usa una ventana rectangular sincronizada de 10/12 ciclos a 50/60 Hz.
    Hann y flat-top compensan la amplitud en el centro de un bin, a costa
    de ensanchar los picos. La energía de varios bins ponderados no equivale
    al RMS agregado IEC.
    """
    t, (y,) = validar(t, y)
    t, (y,) = recortar(t, (y,), inicio, fin)
    advertencias = []
    n_ciclos = None
    if f0 is not None and (not np.isfinite(f0) or f0 <= 0):
        raise ValueError('Indique una frecuencia fundamental positiva en Hz.')
    if sincronizar and f0 is not None:
        a, n_ciclos = ventana_coherente(t, f0, ciclos)
        if a > t[0]:
            t, (y,) = recortar(t, (y,), a, None)
    else:
        if ciclos is not None:
            raise ValueError('Solicitar ciclos exige una fundamental y sincronización.')
        advertencias.append('Ventana sin sincronizar: puede haber fuga hacia bins vecinos.')
    duracion = float(t[-1] - t[0])
    dt = np.diff(t)
    n_original = int(np.count_nonzero(dt))
    n = n_original if muestras is None else muestras
    if not isinstance(n, (int, np.integer)) or n < 4:
        raise ValueError('La FFT requiere al menos cuatro intervalos de muestreo.')
    tasa = n / duracion
    if n != n_original:
        advertencias.append('Tamaño de FFT ajustado por remuestreo lineal sin filtro antialias.')
    if not np.allclose(dt[dt > 0], duracion/n_original, rtol=1e-6, atol=0.):
        advertencias.append('Malla adaptativa remuestreada linealmente. Revise el mayor intervalo original.')
    muestras_y = uniforme(t, y, n)
    if ventana == 'rectangular':
        pesos = 1.
        ganancia = 1.
    elif ventana in ('hann', 'flat-top'):
        theta = 2*np.pi*np.arange(n)/n
        if ventana == 'hann':
            pesos = .5 - .5*np.cos(theta)
        else:
            pesos = (.21557895 - .41663158*np.cos(theta) + .277263158*np.cos(2*theta)
                     - .083578947*np.cos(3*theta) + .006947368*np.cos(4*theta))
        ganancia = pesos.mean()
    else:
        raise ValueError('Ventana válida: rectangular, hann o flat-top.')
    magnitud = np.abs(np.fft.rfft(muestras_y * pesos)) / (n * ganancia)
    interiores = slice(1, -1 if n % 2 == 0 else None)
    pico = magnitud.copy()
    rms = magnitud.copy()
    pico[interiores] *= 2
    rms[interiores] *= np.sqrt(2)
    frecuencias = np.fft.rfftfreq(n, 1/tasa)
    k = int(np.floor(f0 * duracion + .5)) if f0 is not None else 0
    referencia = _referencia(rms[k], rms) if 0 < k < len(rms) else None
    hueco = float(dt.max())
    if f0 is not None and hueco * 2 * f0 >= 1:
        advertencias.append('El mayor intervalo original no resuelve la frecuencia fundamental.')
    return dict(hz=frecuencias, pico=pico, rms=rms, pct_fundamental=100*rms/referencia if referencia else None,
                inicio=float(t[0]), fin=float(t[-1]), duracion_s=duracion, f0=f0, ciclos=n_ciclos,
                ventana=ventana, resolucion_hz=1/duracion, muestras=n,
                max_dt_s=hueco, advertencias=advertencias)


def _referencia(valor, bins):
    return float(valor) if valor > 64 * np.finfo(float).eps * np.max(bins) else None


def _orden(orden):
    if not isinstance(orden, (int, np.integer)) or not 2 <= orden <= 50:
        raise ValueError('El orden máximo debe ser un entero entre 2 y 50.')
    return int(orden)


def agrupar_iec(espectro, orden=40):
    """IEC 61000-4-7: grupos y subgrupos RMS sobre bins de 5 Hz nominales.

    Grupo armónico: ±5/6 bins respecto del centro, con media potencia en
    ambos bordes. Subgrupo armónico: centro y ±1 bin. Grupo interarmónico:
    bins estrictamente entre centros contiguos. Subgrupo interarmónico:
    también excluye el bin adyacente a cada centro. Se incluye el intervalo
    interarmónico entre DC y la fundamental. IEC prescribe sincronización,
    rectangular y 10/12 ciclos para sistemas de 50/60 Hz respectivamente.
    El cálculo digital por sí solo no certifica un instrumento IEC.
    """
    orden = _orden(orden)
    f0, m = espectro['f0'], espectro['ciclos']
    if m not in (10, 12) or espectro['ventana'] != 'rectangular' or not (
        (m == 10 and 45 <= f0 <= 55) or (m == 12 and 55 <= f0 <= 65)
    ):
        raise ValueError('IEC requiere rectangular y 10 ciclos (red de 50 Hz) o 12 (red de 60 Hz).')
    # Exigir todo el grupo superior y excluir el bin singular de Nyquist.
    if 2*(orden*m + m//2) >= espectro['muestras']:
        raise ValueError(f'La malla FFT no cubre todo el grupo armónico de orden {orden}.')
    bins = espectro['rms']**2
    centros = np.arange(1, orden+1)*m
    mitades = m//2
    grupos = np.array([np.sqrt(bins[k-mitades+1:k+mitades].sum()
                               + .5*(bins[k-mitades]+bins[k+mitades])) for k in centros])
    subgrupos = np.array([np.sqrt(bins[k-1:k+2].sum()) for k in centros])
    inter = np.array([np.sqrt(bins[k+1:k+m].sum()) for k in centros-m])
    subinter = np.array([np.sqrt(bins[k+2:k+m-1].sum()) for k in centros-m])
    return dict(grupo_rms=grupos, subgrupo_rms=subgrupos,
                intergrupo_rms=inter, intersubgrupo_rms=subinter)


def thd(t, y, *, f0, orden=50, il=None, agrupacion='bin', **opciones_fft):
    """THD_F = 100·RMS(h=2…orden)/RMS(h=1), IEEE 519-2022 / IEC 61000-2-2.

    THD_R usa el RMS temporal total en la misma ventana, incluidos DC,
    interarmónicos y contenido por encima del orden máximo. TDD, según
    IEEE 519-2022, refiere los armónicos de corriente a I_L, la corriente
    máxima de demanda en el PCC ingresada en amperios RMS. Agrupación
    'bin', 'grupo' o 'subgrupo' (IEC 61000-4-7). En modo grupo se usan los
    subgrupos para TDD y los límites IEEE, evitando atribuir el grupo
    interarmónico completo a un orden. Un denominador nulo da None.
    """
    orden = _orden(orden)
    if il is not None and (not np.isfinite(il) or il <= 0):
        raise ValueError('I_L debe ser positiva, en amperios RMS.')
    if f0 is None:
        raise ValueError('Indique la frecuencia fundamental en Hz.')
    if agrupacion not in ('bin', 'grupo', 'subgrupo'):
        raise ValueError('Agrupación válida: bin, grupo o subgrupo IEC.')
    if agrupacion != 'bin' and opciones_fft.get('ciclos') is None:
        opciones_fft['ciclos'] = 10 if f0 < 55 else 12
    esp = fft(t, y, f0=f0, **opciones_fft)
    h = np.arange(1, orden+1)
    k = np.floor(h*f0*esp['duracion_s'] + .5).astype(int)
    if k[0] == 0 or len(np.unique(k)) != orden:
        raise ValueError('La duración no permite distinguir los órdenes armónicos.')
    if 2*k[-1] >= esp['muestras']:
        raise ValueError(f'La malla FFT no cubre el armónico de orden {orden} por debajo de Nyquist.')
    iec = agrupar_iec(esp, orden) if agrupacion != 'bin' else None
    rms = esp['rms'][k] if iec is None else iec[agrupacion+'_rms']
    rms_ieee = iec['subgrupo_rms'] if iec is not None else rms
    fundamental = _referencia(rms[0], esp['rms'])
    total = medir(t, y, esp['inicio'], esp['fin'], con_frecuencia=False)['rms']
    distorsion = float(np.linalg.norm(rms[1:]))
    f_max = orden*f0 + (esp['resolucion_hz'] * esp['ciclos']/2 if iec else 0)
    if esp['max_dt_s'] * 2 * f_max >= 1:
        esp['advertencias'].append('El mayor intervalo original puede subresolver los armónicos superiores.')
    if esp['ciclos'] is None or esp['ventana'] != 'rectangular' or agrupacion == 'grupo':
        esp['advertencias'].append('La atribución al orden puede incluir fuga o interarmónicos cercanos.')
    if not fundamental:
        esp['advertencias'].append('Fundamental nula o numéricamente despreciable.')
    pico = esp['pico'][k] if iec is None else None
    return dict(orden=h, hz=h*f0, rms=rms, pico=pico, rms_total=total,
                pct_fundamental=100*rms/fundamental if fundamental else None,
                thd_f=100*distorsion/fundamental if fundamental else None,
                thd_r=100*distorsion/total if total else None,
                tdd=100*float(np.linalg.norm(rms_ieee[1:]))/il if il is not None else None,
                il=il, agrupacion=agrupacion, espectro=esp, iec=iec, rms_ieee=rms_ieee,
                agrupacion_ieee='subgrupo' if iec is not None else 'bin')


def _banda(fila, inferior, superior):
    a,b = fila.get(inferior),fila.get(superior)
    if any(x is not None and (not isinstance(x,(int,float)) or not np.isfinite(x) or x<0) for x in (a,b)):
        raise ValueError(f'Revise los extremos de la banda ({inferior}, {superior}).')
    if a is not None and b is not None and a>=b:
        raise ValueError(f'Los extremos de la banda deben ser crecientes ({inferior}, {superior}).')
    return a,b


def comparar_ieee519(armonicos, limites, *, nivel_kv, relacion_isc_il=None, v_ref=None):
    """Compara órdenes individuales con filas editables de IEEE 519-2022.

    Para tensión, omita 'relacion_isc_il' e indique 'v_ref' en V RMS de la
    misma conexión que la traza. Use la referencia indicada en la tabla, por
    ejemplo la tensión nominal fase-neutro en una traza fase-neutro.
    Para corriente, se indica I_SC/I_L y se usa 100·I_h/I_L. Cada fila declara
    magnitud ('tension' o 'corriente'), bandas de kV y, en corriente, de
    I_SC/I_L, orden inicial/final, paridad opcional y límite %. Devuelve
    estado por orden («cumple», «no cumple» o «sin evaluación»).
    La evaluación por fila y ventana no sustituye la evaluación estadística
    en el PCC ni los límites totales de IEEE 519-2022.
    """
    if not np.isfinite(nivel_kv) or nivel_kv <= 0:
        raise ValueError('Indique el nivel de tensión del PCC en kV.')
    corriente = relacion_isc_il is not None
    if corriente and (not np.isfinite(relacion_isc_il) or relacion_isc_il <= 0 or not armonicos['il']):
        raise ValueError('Para corriente indique I_SC/I_L e I_L positivos.')
    if not corriente and (v_ref is None or not np.isfinite(v_ref) or v_ref<=0):
        raise ValueError('Para tensión indique V_ref positiva, en V RMS referidos a la traza.')
    magnitud = 'corriente' if corriente else 'tension'
    rms = armonicos['rms_ieee']
    denominador = armonicos['il'] if corriente else v_ref
    porcentajes = 100*rms/denominador
    candidatas = []
    for fila in limites:
        if fila['magnitud'] != magnitud:
            continue
        limite = float(fila['limite_pct'])
        inferior, superior = fila['orden_min'], fila['orden_max']
        paridad = fila.get('paridad', 'todas')
        if not np.isfinite(limite) or limite < 0 or not 2 <= inferior <= superior <= 50 or paridad not in ('todas', 'par', 'impar'):
            raise ValueError('Revise el límite %, los órdenes y la paridad de la tabla.')
        kv_min, kv_max = _banda(fila,'kv_min','kv_max')
        if (kv_min is not None and nivel_kv <= kv_min) or (kv_max is not None and nivel_kv > kv_max):
            continue
        if corriente:
            ri, rs = _banda(fila,'isc_il_min','isc_il_max')
            if (ri is not None and relacion_isc_il < ri) or (rs is not None and relacion_isc_il >= rs):
                continue
        candidatas.append((inferior, superior, paridad, limite))
    resultado = []
    for i, h in enumerate(armonicos['orden']):
        if h == 1:
            continue
        coincidencias = [lim for a,b,p,lim in candidatas if a <= h <= b and
                         (p == 'todas' or (h % 2 == 0) == (p == 'par'))]
        if len(coincidencias) > 1:
            raise ValueError(f'La tabla de límites tiene filas superpuestas en h={h}.')
        limite = coincidencias[0] if coincidencias else None
        valor = float(porcentajes[i])
        estado = ('cumple' if valor <= limite else 'no cumple') if limite is not None else 'sin evaluación'
        resultado.append(dict(orden=int(h), valor_pct=valor, limite_pct=limite, estado=estado))
    return resultado
