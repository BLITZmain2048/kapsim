"""Conversiones explícitas de placa a SI, informe §III.1–III.2."""
import math


def _finito(valor):
    valor=float(valor)
    if not math.isfinite(valor):raise ValueError('Dato de placa no finito')
    return valor


def rpm_a_rad_s(rpm):return _finito(rpm)*2*math.pi/60
def rad_s_a_rpm(omega):return _finito(omega)*60/(2*math.pi)


def fase_pico(valor,referencia='fase',medida='rms',magnitud='tension',conexion='estrella'):
    """Terna sinusoidal equilibrada. V línea=√3 V fase; I estrella línea=fase.

    En triángulo la corriente de línea es √3 veces la del devanado. Se rechazan
    combinaciones ambiguas; no se infiere una conversión para fcem trapezoidal.
    """
    v=_finito(valor)
    if referencia not in ('fase','linea') or medida not in ('rms','pico') or magnitud not in ('tension','corriente') or conexion not in ('estrella','triangulo'):
        raise ValueError('Convención de placa desconocida')
    if medida=='rms':v*=math.sqrt(2)
    if referencia=='linea':
        if magnitud=='tension' and conexion=='estrella':v/=math.sqrt(3)
        if magnitud=='corriente' and conexion=='triangulo':v/=math.sqrt(3)
    return v


def ke_desde_v_krpm(valor,referencia='fase',medida='pico',forma='sinusoidal'):
    """V/krpm -> V/(rad/s) de fase pico. BLDC trapezoidal exige fase pico."""
    if forma not in ('sinusoidal','trapezoidal'):raise ValueError('Forma de fcem desconocida')
    if forma=='trapezoidal' and (referencia!='fase' or medida!='pico'):
        raise ValueError('FCEM trapezoidal requiere dato de fase pico; la relación RMS depende de la forma')
    return fase_pico(valor,referencia,medida)/rpm_a_rad_s(1000)


def flujo_pmsm_desde_placa(valor,pares_polos,referencia='linea',medida='rms'):
    if not isinstance(pares_polos,int) or pares_polos<1:raise ValueError('Pares de polos entero positivo requerido')
    return ke_desde_v_krpm(valor,referencia,medida)/pares_polos
