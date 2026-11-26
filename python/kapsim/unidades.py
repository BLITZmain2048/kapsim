"""Conversiones explícitas de placa a SI, informe §III.1–III.2."""
import math
import numbers

RPM_A_RAD_S=2*math.pi/60
RAD_S_A_RPM=1/RPM_A_RAD_S
RAIZ_DOS=math.sqrt(2)
RAIZ_TRES=math.sqrt(3)


def _finito(valor):
    valor=float(valor)
    if not math.isfinite(valor):raise ValueError('Dato de placa no finito')
    return valor


def rpm_a_rad_s(rpm):return _finito(_finito(rpm)*RPM_A_RAD_S)
def rad_s_a_rpm(omega):return _finito(_finito(omega)*RAD_S_A_RPM)


def fase_pico(valor,referencia='fase',medida='rms',magnitud='tension',conexion='estrella'):
    """Terna sinusoidal equilibrada. V línea=√3 V fase; I estrella línea=fase.

    En triángulo la corriente de línea es √3 veces la del devanado. Se rechazan
    combinaciones ambiguas; no se infiere una conversión para fcem trapezoidal.
    """
    return _finito(_finito(valor)*_factor_fase(referencia,medida,magnitud,conexion))


def _factor_fase(referencia,medida,magnitud='tension',conexion='estrella'):
    if referencia not in ('fase','linea') or medida not in ('rms','pico') or magnitud not in ('tension','corriente') or conexion not in ('estrella','triangulo'):
        raise ValueError('Convención de placa desconocida')
    factor=RAIZ_DOS if medida=='rms' else 1.
    if referencia=='linea' and ((magnitud=='tension' and conexion=='estrella') or (magnitud=='corriente' and conexion=='triangulo')):factor/=RAIZ_TRES
    return factor


def ke_desde_v_krpm(valor,referencia='fase',medida='pico',forma='sinusoidal'):
    """V/krpm -> V/(rad/s) de fase pico. BLDC trapezoidal exige fase pico."""
    if forma not in ('sinusoidal','trapezoidal'):raise ValueError('Forma de fcem desconocida')
    if forma=='trapezoidal' and (referencia!='fase' or medida!='pico'):
        raise ValueError('FCEM trapezoidal requiere dato de fase pico; la relación RMS depende de la forma')
    factor=_factor_fase(referencia,medida)/(1000*RPM_A_RAD_S)
    return _finito(_finito(valor)*factor)


def flujo_pmsm_desde_placa(valor,pares_polos,referencia='linea',medida='rms'):
    if isinstance(pares_polos,bool) or not isinstance(pares_polos,numbers.Integral) or pares_polos<1:raise ValueError('Pares de polos entero positivo requerido')
    factor=_factor_fase(referencia,medida)/(1000*RPM_A_RAD_S)/pares_polos
    return _finito(_finito(valor)*factor)
