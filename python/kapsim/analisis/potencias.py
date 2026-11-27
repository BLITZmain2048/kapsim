"""Potencias eléctricas sobre muestras simultáneas."""
import numpy as np

from ._tiempo import producto, recortar, validar, ventana_coherente


def _fundamental(t, x, f0):
    """Fasor RMS exacto del interpolante lineal en una ventana coherente."""
    dt = np.diff(t)
    a = np.pi*f0*dt
    centro = (t[:-1] - t[0]) + dt/2
    sinc = np.sinc(a/np.pi)
    derivada = np.empty_like(a)
    regular = abs(a) > 1e-3
    z = a[regular]
    derivada[regular] = (z*np.cos(z)-np.sin(z))/z**2
    z = a[~regular]
    derivada[~regular] = -z/3 + z**3/30
    peso = dt * np.exp(-2j*np.pi*f0*centro)
    area = np.dot(peso, sinc*(x[:-1]+x[1:])/2 + 1j*derivada*np.diff(x)/2)
    return complex(np.sqrt(2)*area/(t[-1]-t[0]))


def _euclidea(s, p):
    return float(np.sqrt(max(0., (s-p)*(s+p))))


def _cociente(x, y):
    return float(x/y) if y else None


def potencia(t, *pares, f0, inicio=None, fin=None, ciclos=None, conexion=None,
             rho_neutro=1.):
    """Potencias según IEEE 1459-2010, en SI, con polaridad de carga.

    Un par (v,i) calcula magnitudes monofásicas. Dos pares requieren la
    conexión trifásica de tres hilos por dos vatímetros: (v_ac,i_a),
    (v_bc,i_b), con i_c = −i_a−i_b. Tres pares usan fases a,b,c en orden,
    tensiones al mismo punto e intensidades entrando a la carga. Para
    cuatro hilos indique conexion='4h' y tensiones fase-neutro reales.
    rho_neutro representa R_neutro/R_fase (1 por defecto).

    Se evalúan P y RMS en ciclos enteros. N = sqrt(S²−P²) (S_e en tres
    fases) es potencia no activa. Q1 es la suma algebraica de las
    reactivas fundamentales de fase, positiva para corriente atrasada.
    Q1_positiva identifica por separado la secuencia directa. FP de
    desplazamiento trifásico es P1_positiva/S1_positiva. S1 es S_e1 en
    tres fases. S_no_fundamental incluye distorsión de tensión y corriente
    y su interacción. No se define una Q total a partir de sqrt(S²−P²).
    """
    cantidad = len(pares)
    if cantidad not in (1, 2, 3) or any(len(par) != 2 for par in pares):
        raise ValueError('Proporcione de uno a tres pares (v, i).')
    conexion = conexion or ('1f' if cantidad == 1 else '3h')
    if conexion not in {1: ('1f',), 2: ('3h',), 3: ('3h', '4h')}[cantidad]:
        raise ValueError('Conexiones: 1f con un par, 3h con dos o tres, 4h con tres.')
    if not np.isfinite(rho_neutro) or rho_neutro <= 0:
        raise ValueError('R_neutro/R_fase debe ser positiva.')
    t, xs = validar(t, *(x for par in pares for x in par))
    t, xs = recortar(t, xs, inicio, fin)
    a, n_ciclos = ventana_coherente(t, f0, ciclos)
    if a > t[0]:
        t, xs = recortar(t, xs, a, None)
    v, i = xs[::2], xs[1::2]
    if cantidad == 2:
        v = (*v, np.zeros_like(t))
        i = (*i, -i[0]-i[1])
    if conexion == '3h':
        comun = sum(v)/3
        v = tuple(x-comun for x in v)
        if cantidad == 3:
            escala = max(np.max(abs(x)) for x in i)
            if np.max(abs(sum(i))) > 1e-6*escala:
                raise ValueError('En 3h la suma de corrientes debe ser cero. Para neutro físico use 4h.')
    v1 = np.array([_fundamental(t, x, f0) for x in v])
    i1 = np.array([_fundamental(t, x, f0) for x in i])
    p = float(sum(producto(t, x, y) for x, y in zip(v, i)))
    compleja1 = np.dot(v1, np.conj(i1))

    if conexion == '1f':
        ve = np.sqrt(producto(t, v[0], v[0]))
        ie = np.sqrt(producto(t, i[0], i[0]))
        ve1, ie1 = abs(v1[0]), abs(i1[0])
    else:
        def cuadrado(x):
            return producto(t, x, x)

        def ve_cuadrada(x, q):
            lineas = sum(q(x[k]-x[k-1]) for k in range(3))
            return lineas/9 if conexion == '3h' else (3*sum(map(q, x))+lineas)/18

        def ie_cuadrada(x, q):
            neutro = rho_neutro*q(sum(x)) if conexion == '4h' else 0.
            return (sum(map(q, x))+neutro)/3

        ve, ie = np.sqrt(ve_cuadrada(v, cuadrado)), np.sqrt(ie_cuadrada(i, cuadrado))
        modulo2 = lambda z: abs(z)**2
        ve1, ie1 = np.sqrt(ve_cuadrada(v1, modulo2)), np.sqrt(ie_cuadrada(i1, modulo2))

    fases = 1 if conexion == '1f' else 3
    s, s1 = float(fases*ve*ie), float(fases*ve1*ie1)
    p1, q1 = float(compleja1.real), float(compleja1.imag)
    vh, ih = _euclidea(ve, ve1), _euclidea(ie, ie1)
    resultado = dict(P=p, S=s, FP=_cociente(p,s), P1=p1, Q1=q1, S1=s1,
                     FP_desplazamiento=_cociente(p1,s1), N=_euclidea(s,abs(p)),
                     S_no_fundamental=_euclidea(s,s1),
                     D_I=float(fases*ve1*ih), D_V=float(fases*vh*ie1), S_H=fases*vh*ih,
                     inicio=float(t[0]), fin=float(t[-1]), ciclos=n_ciclos, conexion=conexion)
    if conexion != '1f':
        alfa = np.exp(2j*np.pi/3)
        positiva = np.array([1, alfa, alfa**2])/3
        vp, ip = np.dot(positiva,v1), np.dot(positiva,i1)
        sp = 3*vp*np.conj(ip)
        s_positiva = abs(sp)
        desplazamiento = _cociente(sp.real,s_positiva) if s_positiva>32*np.finfo(float).eps*s1 else None
        resultado.update(S_e=s, S_e1=s1, V_e=float(ve), I_e=float(ie),
                         P1_positiva=float(sp.real), Q1_positiva=float(sp.imag),
                         S1_positiva=float(s_positiva), FP_desplazamiento=desplazamiento)
    return resultado
