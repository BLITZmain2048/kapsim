"""Plantillas de comparación armónica con trazabilidad y valores no confirmados."""
from importlib.resources import files
import json
import math

import numpy as np

from ..modelo.expresiones import Expresiones


PLANTILLAS = {
    'IEEE519-2022': 'IEEE 519-2022',
    'NTSyCS-CL-2020': 'NTSyCS Chile (2020)',
}
_ORDENES = tuple(range(2, 51))
_BANDAS_NTS = ((2, 11), (11, 17), (17, 23), (23, 35), (35, 50))


def fuentes_armonicas():
    """Lee el recurso original y devuelve una copia de las fuentes y avisos."""
    return json.loads(files(__package__).joinpath('limites_armonicos.json').read_text('utf-8-sig'))


def avisos_armonicos(norma):
    """Reúne los avisos de verificación de la edición seleccionada."""
    actual = next((n for n in fuentes_armonicas()['normas'] if n['id'] == norma), None)
    if actual is None:
        raise ValueError('Seleccione una plantilla conocida.')
    estadistica = actual['evaluacion_estadistica']
    if isinstance(estadistica, dict):
        tablas = actual['corriente']['tablas']
        return [f"{t['tabla']}: {t['verificar']}" for t in tablas if 'verificar' in t] + [estadistica['verificar']]
    return [actual['verificar']]


def _positivo(valor, campo):
    if isinstance(valor, (bool, np.bool_)):
        raise ValueError(f'{campo} debe ser positivo.')
    try:
        numero = float(valor)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f'{campo} debe ser positivo.') from None
    if not math.isfinite(numero) or numero <= 0:
        raise ValueError(f'{campo} debe ser positivo.')
    return numero


def _banda_tension(filas, kv):
    return next((f for f in filas if (f['v_max_kV'] is None or kv <= f['v_max_kV'])), None)


def _fila_corriente(filas, razon):
    return next((f for f in filas if f['isc_il_min'] <= razon
                 and (f['isc_il_max'] is None or razon < f['isc_il_max'])), None)


def _tension_chile(datos, nivel, h):
    if h % 2 == 0:
        grupo = datos['pares']
        clave = str(h) if h <= 12 else '>12'
    elif h % 3 == 0:
        grupo = datos['impares_multiplos_3']
        clave = str(h) if h <= 21 else '>21'
    else:
        grupo = datos['impares_no_multiplos_3']
        clave = str(h) if h <= 25 else '>25'
    valor = grupo[clave][nivel]
    if isinstance(valor, str):
        return Expresiones({'h': h}).evaluar(valor)
    return valor


def plantilla_armonica(norma, *, nivel_kv, relacion_isc_il=None, pulsos=6,
                      generacion=False, fraccion_ibr=None):
    """Genera los límites efectivos de los órdenes 2–50, el total y sus avisos.

    nivel_kv es la tensión nominal del PCC. relacion_isc_il selecciona
    corriente y expresa I_SC/I_L. Los demás casos son de tensión.
    La fracción IBR/DER se expresa entre 0 y 1 respecto de la demanda media.
    Cada orden conserva un motivo cuando el límite está ausente o sin confirmar.
    """
    if norma not in PLANTILLAS:
        raise ValueError('Seleccione IEEE519-2022 o NTSyCS-CL-2020.')
    kv = _positivo(nivel_kv, 'El nivel del PCC en kV')
    if isinstance(pulsos, bool) or not isinstance(pulsos, (int, np.integer)) or pulsos < 1:
        raise ValueError('q debe ser un número entero positivo de pulsos.')
    if fraccion_ibr is not None and not 0 <= fraccion_ibr <= 1:
        raise ValueError('La fracción IBR/DER debe estar entre 0 y 1.')
    actual = next(n for n in fuentes_armonicas()['normas'] if n['id'] == norma)
    ieee = norma == 'IEEE519-2022'
    corriente = relacion_isc_il is not None
    avisos = avisos_armonicos(norma)
    motivo = ''
    celdas = {}

    if corriente:
        razon = _positivo(relacion_isc_il, 'I_SC/I_L')
        datos = actual['corriente']
        if generacion:
            razon = 0
        factor = 1.
        if ieee:
            tabla = _banda_tension(datos['tablas'], kv)
            bandas = datos['rangos_orden']
            if kv < datos['tablas'][0]['v_min_kV']:
                motivo = 'Tensión inferior al alcance de la Tabla 2.'
            elif fraccion_ibr is not None and fraccion_ibr >= .1:
                motivo = actual['alcance_corriente']
            elif not tabla['filas']:
                motivo = f"{tabla['tabla']} sin límites confirmados."
        else:
            tabla = datos
            bandas = _BANDAS_NTS
            factor = (.5 if kv >= 100 else 1.) * math.sqrt(max(6, pulsos)/6)
        fila = _fila_corriente(tabla['filas'], razon) if not motivo else None
        total = fila['tdd']*factor if fila else None
        if fila is None:
            motivo = motivo or 'I_SC/I_L fuera de las filas disponibles.'
        dudosa = fila.get('celda_dudosa', {}).get('indice') if fila else None
        for h in _ORDENES:
            i = next(j for j, (a, b) in enumerate(bandas) if a <= h < b or h == b == 50)
            valor = fila['h'][i] if fila and i != dudosa else None
            factor_par = ((.5 if h <= 6 else 1.) if ieee else .25) if h % 2 == 0 else 1.
            celdas[h] = {
                'limite_pct': valor*factor*factor_par if valor is not None else None,
                'motivo': motivo or ('Celda dudosa de la Tabla 3. Verificar el texto oficial.'
                                      if valor is None else ''),
            }
    else:
        datos = actual['tension']
        if ieee:
            fila = _banda_tension(datos['niveles'], kv)
            total = fila['thd']
            for h in _ORDENES:
                celdas[h] = {'limite_pct': fila['individual'], 'motivo': ''}
            if fila.get('nota'):
                avisos.append(fila['nota'])
        else:
            nivel = int(kv > 110)
            total = datos['thd'][datos['niveles'][nivel]]
            for h in _ORDENES:
                celdas[h] = {'limite_pct': _tension_chile(datos, nivel, h), 'motivo': ''}

    estadistica = actual['evaluacion_estadistica']
    return {'norma': norma, 'nombre': PLANTILLAS[norma], 'corriente': corriente,
            'ordenes': celdas, 'total_pct': total, 'indicador': 'TDD' if corriente else 'THD',
            'motivo_total': motivo, 'verificar': avisos, 'fuentes': actual['fuentes'],
            'estadistica': estadistica}


def _calificar(valor, limite, motivo=''):
    if limite is None or valor is None or not math.isfinite(valor):
        valor = valor if valor is not None and math.isfinite(valor) else None
        return {'valor_pct': valor, 'limite_pct': limite, 'estado': 'no evaluable',
                'motivo': motivo or 'Falta el valor o el límite confirmado.'}
    return {'valor_pct': valor, 'limite_pct': limite,
            'estado': 'cumple' if valor <= limite else 'no cumple', 'motivo': ''}


def comparar_norma(armonicos, norma, *, nivel_kv, relacion_isc_il=None, v_ref=None,
                   pulsos=6, generacion=False, fraccion_ibr=None):
    """Compara un resultado de thd() en una ventana con una plantilla.

    La referencia es I_L para corriente, V1 para tensión IEEE o la
    tensión nominal de la misma conexión para tensión NTSyCS por orden.
    THD para ambas normas se refiere a la fundamental. Los estados de esta
    función describen la ventana. El dict incluye el aviso estadístico.
    """
    p = plantilla_armonica(norma, nivel_kv=nivel_kv, relacion_isc_il=relacion_isc_il,
                           pulsos=pulsos, generacion=generacion, fraccion_ibr=fraccion_ibr)
    rms = np.asarray(armonicos['rms_ieee'], dtype=float)
    ordenes = list(armonicos['orden'])
    if rms.ndim != 1 or len(rms) != len(ordenes) or not ordenes or ordenes[0] != 1:
        raise ValueError('Se requiere la fundamental y una magnitud RMS por orden.')
    if not np.all(np.isfinite(rms)) or np.any(rms < 0):
        raise ValueError('Las magnitudes RMS deben ser finitas y no negativas.')
    if p['corriente']:
        ref = _positivo(armonicos.get('il'), 'I_L [A RMS]')
    elif norma == 'NTSyCS-CL-2020':
        ref = _positivo(v_ref, 'V_ref nominal [V RMS]')
    else:
        ref = float(rms[0]) or None
    comparacion = []
    for h, y in zip(ordenes[1:], rms[1:]):
        celda = p['ordenes'].get(h, {'limite_pct': None, 'motivo': 'Orden fuera del alcance.'})
        comparacion.append(dict(orden=int(h), **_calificar(
            float(100*(y/ref)) if ref else None, celda['limite_pct'], celda['motivo'])))
    base_total = ref if p['corriente'] else float(rms[0])
    completo = ordenes == [1, *_ORDENES]
    sin_celda = any(x['limite_pct'] is None for x in p['ordenes'].values())
    motivo = p['motivo_total']
    if sin_celda:
        motivo = motivo or 'Hay límites de orden sin confirmar en la fila elegida.'
    elif not completo:
        motivo = 'El total de la plantilla requiere los órdenes 2 a 50.'
    total = None if motivo or not base_total else 100*float(np.linalg.norm(rms[1:]/base_total))
    return {**p, 'evaluacion': comparacion,
            'total': _calificar(total, p['total_pct'], motivo),
            'evaluacion_estadistica': {'estado': 'no evaluable',
                 'motivo': 'Una ventana de simulación no aporta la serie estadística requerida.'}}


def evaluar_semana_nts(tiempos_s, porcentajes, *, nivel_kv, relacion_isc_il=None,
                       pulsos=6, generacion=False):
    """Evalúa 1008 valores consecutivos de 10 min de una semana NTSyCS 2020.

    porcentajes contiene los órdenes 2–50 y la clave 'THD' o 'TDD'.
    Las series ya deben usar el denominador exigido por la norma. Un dato
    ausente, inválido o sin límite confirmado produce «no evaluable».
    """
    p = plantilla_armonica('NTSyCS-CL-2020', nivel_kv=nivel_kv,
                           relacion_isc_il=relacion_isc_il, pulsos=pulsos,
                           generacion=generacion)
    t = np.asarray(tiempos_s, dtype=float)
    if t.shape != (1008,) or not np.all(np.isfinite(t)) or not np.all(np.diff(t) == 600):
        return {**p, 'estado': 'no evaluable',
                'motivo': 'Se necesitan 1008 valores consecutivos separados por 600 s.'}
    limites = {h: c['limite_pct'] for h, c in p['ordenes'].items()}
    limites[p['indicador']] = p['total_pct']
    evaluacion = {}
    for clave, limite in limites.items():
        valores = np.asarray(porcentajes.get(clave), dtype=float)
        if limite is None or valores.shape != t.shape or not np.all(np.isfinite(valores)) or np.any(valores < 0):
            evaluacion[clave] = {'estado': 'no evaluable', 'motivo': 'Serie o límite ausente o inválido.'}
        else:
            proporcion = float(np.count_nonzero(valores <= limite)/len(t))
            evaluacion[clave] = {'estado': 'cumple' if proporcion >= .95 else 'no cumple',
                                 'proporcion': proporcion, 'limite_pct': limite}
    estados = {r['estado'] for r in evaluacion.values()}
    estado = next((e for e in ('no evaluable', 'no cumple', 'cumple') if e in estados))
    return {**p, 'estado': estado, 'evaluacion': evaluacion,
            'motivo': 'Una o más series no son evaluables.' if estado == 'no evaluable' else ''}
