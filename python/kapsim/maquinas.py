"""Construcción ctypes de los modelos C EMT; aquí no se integran estados."""
import numbers
import ctypes as ct
import numpy as np

TIPOS={'dc_fija':0,'dc_campo':1,'pmsm':2,'induccion':3,'sincrona':4,'bldc':5}
CANALES='par velocidad angulo_electrico id iq ia ib ic energia perdidas psi_d psi_q'.split()


class ConfigMaquina(ct.Structure):
    _fields_=[('tamano',ct.c_uint32)]+[(n,ct.c_int) for n in
        'tipo pares_polos marco forma neutro cero rotor_bobinado orden'.split()]+[(n,ct.c_double) for n in
        'R Ld Lq L0 psi_m Rr Lr Lm Rf Lf Laf omega_marco theta0'.split()]+[
        ('ic_abc',ct.c_double*3),('ic_rotor',ct.c_double*3),('ic_campo',ct.c_double),
        ('ic_amortiguadores',ct.c_double*3),('inductancias',ct.POINTER(ct.c_double)),
        ('resistencias',ct.POINTER(ct.c_double))]


class Maquina:
    def __init__(self,circuito,nombre,identificador,canales):
        self.circuito,self.nombre,self.id,self.canales=circuito,nombre,identificador,canales

    def senal(self,canal):
        self.circuito.ptr  # Rechaza acceso operativo después del cierre.
        return self.canales[canal]

    def leer(self,resultado,canal):
        return resultado['y:'+self.nombre+'.'+canal]


def agregar(c,lib,tipo,nombre,nodos,**parametros):
    """Unidades SI. Los parámetros de placa se convierten en kapsim.unidades.

    La/Ke son alias explícitos de Ld/psi_m para DC; ke=kt en SI.
    En inducción Ld=Ls total y Lr es el total referido al estator.
    Para síncrona se suministran L y R fundamentales de orden 5/6.
    """
    lib.ks_maquina_defecto.argtypes=[ct.POINTER(ConfigMaquina),ct.c_int]
    lib.ks_maquina_defecto.restype=None
    lib.ks_agregar_maquina.argtypes=[ct.c_void_p,ct.c_char_p,ct.POINTER(ct.c_int),ct.c_int,ct.POINTER(ConfigMaquina)]
    lib.ks_agregar_maquina.restype=ct.c_int
    lib.ks_sensor_maquina.argtypes=[ct.c_void_p,ct.c_char_p,ct.c_int,ct.c_int]
    lib.ks_sensor_maquina.restype=ct.c_int
    if len(nombre.encode('utf-8'))>40:raise ValueError('Nombre de máquina demasiado largo para sus sensores')
    p=ConfigMaquina();lib.ks_maquina_defecto(ct.byref(p),TIPOS[tipo])
    parametros=dict(parametros)
    ideal=parametros.pop('ideal',False)
    if type(ideal) is not bool:raise ValueError('ideal debe ser bool explícito')
    for a,b in [('La','Ld'),('Ke','psi_m')]:
        if a in parametros:
            if b in parametros:raise ValueError(f'No combine {a} y {b}')
            parametros[b]=parametros.pop(a)
    if 'marco' in parametros and isinstance(parametros['marco'],str):
        parametros['marco']={'estacionario':0,'rotor':1,'sincrono':2}[parametros['marco']]
    if 'forma' in parametros and isinstance(parametros['forma'],str):
        parametros['forma']={'trapezoidal':0,'sinusoidal':1}[parametros['forma']]
    matrices=[]
    if 'inductancias' in parametros:
        L=np.ascontiguousarray(parametros.pop('inductancias'),dtype=np.float64)
        if L.ndim!=2 or L.shape[0]!=L.shape[1] or L.shape[0] not in (5,6):
            raise ValueError('La matriz fundamental debe ser 5x5 o 6x6')
        p.orden=L.shape[0];p.inductancias=L.ctypes.data_as(ct.POINTER(ct.c_double));matrices.append(L)
    if 'resistencias' in parametros:
        R=np.ascontiguousarray(parametros.pop('resistencias'),dtype=np.float64)
        if R.shape!=(p.orden,):raise ValueError('R de devanados debe tener una entrada por fila de L')
        p.resistencias=R.ctypes.data_as(ct.POINTER(ct.c_double));matrices.append(R)
    campos={k for k,_ in ConfigMaquina._fields_}-{'tamano','tipo','orden','inductancias','resistencias'}
    for k,v in parametros.items():
        if k not in campos:raise ValueError('Parámetro de máquina desconocido: '+k)
        if k in ('ic_abc','ic_rotor','ic_amortiguadores'):
            a=np.asarray(v,dtype=float)
            if a.shape!=(3,):raise ValueError('IC requiere tres corrientes')
            setattr(p,k,(ct.c_double*3)(*a))
        else:
            if dict(ConfigMaquina._fields_)[k] is ct.c_int:
                bits=8*ct.sizeof(ct.c_int)
                if isinstance(v,(bool,np.bool_)) or not isinstance(v,numbers.Integral) or not -(1<<(bits-1))<=v<(1<<(bits-1)):
                    raise ValueError('Entero de máquina no representable en la ABI: '+k)
                v=int(v)
            setattr(p,k,v)
    ns=(ct.c_int*len(nodos))(*(c._nodo(n) for n in nodos))
    constructor=lib.ks_agregar_maquina
    if ideal:
        constructor=lib.ks_agregar_maquina_ideal
        constructor.argtypes=lib.ks_agregar_maquina.argtypes;constructor.restype=ct.c_int
    identificador=c._comprobar(constructor(c.ptr,nombre.encode('utf-8'),ns,len(nodos),ct.byref(p)))
    canales={}
    for j,canal in enumerate(CANALES+(['hall_a','hall_b','hall_c'] if tipo=='bldc' else [])):
        canales[canal]=c._comprobar(lib.ks_sensor_maquina(c.ptr,(nombre+'.'+canal).encode('utf-8'),identificador,j))
    return Maquina(c,nombre,identificador,canales)
