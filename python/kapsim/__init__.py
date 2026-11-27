"""Constructor de circuitos y acceso al núcleo C99 mediante ctypes (ABI 1)."""
from __future__ import annotations
import ctypes as ct
import os
from pathlib import Path
import numpy as np
from .validacion import entero_abi,INT_MAX

TIPOS = 'R C L V I transformador interruptor diodo shockley scr inercia friccion par velocidad eje amperimetro voltimetro sensor_velocidad sensor_angulo constante ganancia suma producto integrador transferencia saturacion comparador pi integrador_discreto transferencia_discreta zoh retardo pwm tiempo_muerto igbt_canal externo clarke park inversa_park modulador_trifasico sensor_maquina hall pll'.split()
ONDAS = ['dc', 'seno_pico', 'seno_rms', 'escalon', 'pwl']
DOMINIOS = {'electrico': 0, 'rotacional': 1, 'termico': 2}

class Config(ct.Structure):
    _fields_ = [('tamano', ct.c_uint32), ('tipo', ct.c_int), ('nodos', ct.c_int * 4), ('entradas', ct.c_int * 8), ('p', ct.c_double * 16), ('a', ct.c_double * 16), ('b', ct.c_double * 16), ('na', ct.c_int), ('nb', ct.c_int), ('onda', ct.c_int), ('periodo', ct.c_double), ('origen', ct.c_double)]

class ModeloDinamico(ct.Structure):
    _fields_=[('tamano',ct.c_uint32),('puertos',ct.c_int),('internas',ct.c_int),('dominios',ct.POINTER(ct.c_int)),('diferenciales',ct.POINTER(ct.c_int)),('iniciales',ct.POINTER(ct.c_double)),('E',ct.POINTER(ct.c_double)),('K',ct.POINTER(ct.c_double)),('b',ct.POINTER(ct.c_double)),('no_lineal',ct.c_void_p),('contexto',ct.c_void_p)]

class Opciones(ct.Structure):
    _fields_ = [('tamano', ct.c_uint32), ('metodo', ct.c_int), ('adaptativo', ct.c_int)] + [(s, ct.c_double) for s in ['rtol', 'atol_potencial', 'atol_flujo', 'atol_estado', 'paso_max', 'paso_min', 'tiempo_final', 'tolerancia_evento']] + [('cache_max', ct.c_int), ('pasos_max', ct.c_int)]

class Estadisticas(ct.Structure):
    _fields_ = [(s, ct.c_uint64) for s in ['pasos_aceptados', 'pasos_rechazados', 'eventos', 'iteraciones_newton', 'factorizaciones', 'aciertos_cache']]

def _cargar():
    raiz = Path(__file__).resolve().parents[2]
    rutas = [Path(os.environ['KAPSIM_LIB'])] if 'KAPSIM_LIB' in os.environ else [raiz / carpeta / s for carpeta in ['build','bin'] for s in ['kapsim_core.dll', 'libkapsim_core.dll', 'libkapsim_core.so', 'libkapsim_core.dylib']]
    ruta = next((p for p in rutas if p.is_file()), None)
    if ruta is None:
        raise RuntimeError('No se encontró la biblioteca. Ejecute build.bat o defina KAPSIM_LIB.')
    lib = ct.CDLL(str(ruta))
    P, I, D, S = ct.c_void_p, ct.c_int, ct.c_double, ct.c_char_p
    firmas = {
        'ks_crear': (P, []), 'ks_destruir': (None, [P]), 'ks_ultimo_error': (S, [P]),
        'ks_configurar': (None, [ct.POINTER(Config), I]), 'ks_opciones_defecto': (None, [ct.POINTER(Opciones)]),
        'ks_nodo': (I, [P, S, I, I]), 'ks_buscar_nodo': (I, [P, S]), 'ks_buscar_componente': (I, [P, S]),
        'ks_agregar': (I, [P, S, ct.POINTER(Config)]),
        'ks_agregar_dinamico':(I,[P,S,ct.POINTER(Config),ct.POINTER(D),I,ct.POINTER(D),I]),
        'ks_agregar_modelo_dinamico':(I,[P,S,ct.POINTER(I),ct.POINTER(ModeloDinamico)]),
        'ks_limites_modos':(I,[P,I,I]), 'ks_conectar': (I, [P, I, I, I]), 'ks_acoplar': (I, [P, I, I, D]),
        'ks_compilar': (I, [P]), 'ks_simular': (P, [P, ct.POINTER(Opciones)]), 'ks_iniciar': (I, [P, ct.POINTER(Opciones)]), 'ks_avanzar': (I, [P, D]),
        'ks_resultados': (P, [P]), 'ks_filas': (ct.c_size_t, [P]), 'ks_columnas': (I, [P]), 'ks_nombre_columna': (S, [P, I]), 'ks_datos': (ct.POINTER(D), [P]),
        'ks_estadistica': (None, [P, ct.POINTER(Estadisticas)]), 'ks_escribir_csv': (I, [P, S]), 'ks_escribir_eventos': (I, [P, S]), 'ks_leer': (I, [P, S, ct.POINTER(Opciones)]),
        'ks_guardar': (P, [P]), 'ks_restaurar': (I, [P, P]), 'ks_liberar_estado': (None, [P]), 'ks_salida': (I, [P, S]),
        'ks_clarke': (I, [ct.POINTER(D), ct.POINTER(D)]), 'ks_park': (I, [ct.POINTER(D), D, ct.POINTER(D)]), 'ks_inversa_park': (I, [ct.POINTER(D), D, ct.POINTER(D)]), 'ks_modular_trifasico': (I, [ct.POINTER(D), D, ct.POINTER(D)]),
    }
    firmas['ks_modular_trifasico_saturado']=(I,[ct.POINTER(D),D,ct.POINTER(D),ct.POINTER(I)])
    for nombre, (retorno, argumentos) in firmas.items():
        fn = getattr(lib, nombre)
        fn.restype, fn.argtypes = retorno, argumentos
    return lib

_lib = _cargar()

def opciones(**valores):
    valores=dict(valores)
    limites=tuple(entero_abi(valores.pop(n,d),n,0 if i==3 else 1,1000000) for i,(n,d) in enumerate(zip(['newton_paso','newton_algebraico','newton_consistencia','newton_continuacion'],[100,30,100,150])))
    diagnostico=valores.pop('newton_sin_reuso',False)
    if type(diagnostico) is not bool and (type(diagnostico) is not int or diagnostico not in (0,1)):
        raise ValueError('newton_sin_reuso requiere bool o 0/1')
    op = Opciones()
    op._newton_sin_reuso=bool(diagnostico)
    op._newton_limites=limites
    _lib.ks_opciones_defecto(ct.byref(op))
    for key, valor in valores.items():
        if key == 'metodo' and isinstance(valor, str):
            valor = {'trapezoidal': 0, 'euler': 1}[valor]
        if key not in dict(Opciones._fields_) or key == 'tamano':
            raise ValueError(f'Opción desconocida: {key}')
        if dict(Opciones._fields_)[key] is ct.c_int:
            minimo,maximo={'metodo':(0,1),'adaptativo':(0,1),'cache_max':(0,64),'pasos_max':(1,INT_MAX)}[key]
            valor=entero_abi(valor,key,minimo,maximo)
        setattr(op, key, valor)
    return op

class Resultado:
    """Copia NumPy independiente; incluye filas t-/t+ sin remuestreo."""
    def __init__(self, puntero):
        filas, columnas = _lib.ks_filas(puntero), _lib.ks_columnas(puntero)
        self.nombres = tuple(_lib.ks_nombre_columna(puntero, j).decode('utf-8') for j in range(columnas))
        self.datos = np.ctypeslib.as_array(_lib.ks_datos(puntero), shape=(filas * columnas,)).reshape((filas, columnas)).copy()

    def __getitem__(self, nombre):
        return self.datos[:, self.nombres.index(nombre)]

    def graficar(self, senales, ruta, titulo='KAPSIM', ventanas=None, etiquetas=None):
        # La caché de Matplotlib permanece en el proyecto durante este encargo.
        os.environ.setdefault('MPLCONFIGDIR', str(Path(__file__).resolve().parents[2] / '_temporales' / 'matplotlib'))
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, ejes = plt.subplots(len(senales), 1, figsize=(10, 2.8 * len(senales)), squeeze=False)
        for j, (eje, senal) in enumerate(zip(ejes[:, 0], senales)):
            eje.plot(self['t'], self[senal], linewidth=1)
            prefijo, nombre = senal.split(':', 1)
            unidad = {'v': 'V', 'i': 'A', 'w': 'rad/s', 'y': '1'}.get(prefijo, 'SI')
            descripcion = {'v': 'Tensión', 'i': 'Corriente', 'w': 'Velocidad', 'y': 'Señal'}.get(prefijo, 'Estado')
            eje.set_ylabel((etiquetas or {}).get(senal, f'{descripcion} {nombre} [{unidad}]'))
            eje.set_xlabel('Tiempo [s]')
            if ventanas and ventanas[j] is not None:
                eje.set_xlim(*ventanas[j])
            eje.grid(alpha=.25)
        ejes[-1, 0].set_xlabel('Tiempo [s]')
        fig.suptitle(titulo)
        fig.tight_layout()
        fig.savefig(ruta, dpi=150)
        plt.close(fig)

class Estado:
    def __init__(self, circuito):
        self.circuito = circuito
        self.ptr = _lib.ks_guardar(circuito.ptr)
        if not self.ptr:
            raise RuntimeError('No se pudo guardar el estado')
    def cerrar(self):
        if self.ptr:
            _lib.ks_liberar_estado(self.ptr)
            self.ptr = None
    def __del__(self):
        self.cerrar()

class Circuito:
    @property
    def ptr(self):
        if not getattr(self,'_ptr',None):raise RuntimeError('Circuito cerrado')
        return self._ptr
    @ptr.setter
    def ptr(self,valor):self._ptr=valor
    def __init__(self):
        self.ptr = _lib.ks_crear()
        self.op = opciones()
        self.componentes = {}
        self._callbacks=[]
        if not self._ptr:
            raise MemoryError('Sin memoria para circuito')
    def _comprobar(self, codigo):
        if codigo < 0:
            raise ValueError(_lib.ks_ultimo_error(self.ptr).decode('utf-8'))
        return codigo
    def cerrar(self):
        p=getattr(self,'_ptr',None)
        if p:_lib.ks_destruir(p)
        self._ptr=None
    def __enter__(self):
        _=self.ptr
        return self
    def __exit__(self, *_):
        self.cerrar()
    def __del__(self):
        self.cerrar()
    def nodo(self, nombre, dominio='electrico', referencia=False):
        referencia=int(referencia) if isinstance(referencia,(bool,np.bool_)) else entero_abi(referencia,'referencia',0,1)
        return self._comprobar(_lib.ks_nodo(self.ptr, nombre.encode(), DOMINIOS[dominio], referencia))
    def _nodo(self, n):
        return self._comprobar(_lib.ks_buscar_nodo(self.ptr,n.encode())) if isinstance(n,str) else entero_abi(n,'nodo',0)
    def _id(self, n):
        if not isinstance(n,str):
            return entero_abi(n,'componente',0)
        return self._comprobar(_lib.ks_buscar_componente(self.ptr, self.componentes.get(n, n).encode()))
    def agregar(self, tipo, nombre, nodos=(), p=(), entradas=(), onda='dc', periodo=0., origen=0., a=(), b=()):
        q = Config()
        _lib.ks_configurar(ct.byref(q), TIPOS.index(tipo))
        for j, n in enumerate(nodos):
            q.nodos[j] = self._nodo(n)
        for j, v in enumerate(p):
            q.p[j] = v
        for j, n in enumerate(entradas):
            if n is not None:
                q.entradas[j] = self._id(n)
        listas=[]
        for valores in (a,b):
            v=np.asarray(valores,dtype=float)
            if v.ndim!=1 or not np.all(np.isfinite(v)):raise ValueError('Coeficientes no finitos o no vectoriales')
            listas.append((ct.c_double*len(v))(*v))
        q.onda,q.periodo,q.origen=ONDAS.index(onda),periodo,origen
        return self._comprobar(_lib.ks_agregar_dinamico(self.ptr,nombre.encode(),ct.byref(q),listas[0],len(a),listas[1],len(b)))
    def limites_modos(self,iteraciones=256,busqueda=4096):
        self._comprobar(_lib.ks_limites_modos(self.ptr,entero_abi(iteraciones,'iteraciones',1),entero_abi(busqueda,'busqueda',0)))
    def modelo(self,nombre,nodos,dominios,E,K,b,diferenciales=(),ic=None,residuo=None):
        _=self.ptr
        npuertos=len(nodos);internas=len(diferenciales);n=npuertos+internas
        e=np.asarray(E,dtype=float);k=np.asarray(K,dtype=float);v=np.asarray(b,dtype=float)
        iniciales=np.zeros(internas) if ic is None else np.asarray(ic,dtype=float)
        if e.shape!=(n,n) or k.shape!=(n,n) or v.shape!=(n,) or iniciales.shape!=(internas,) or len(dominios)!=npuertos:raise ValueError('Dimensiones de descriptor incompatibles')
        if not all(np.all(np.isfinite(x)) for x in (e,k,v,iniciales)):raise ValueError('Descriptor no finito')
        ids=(ct.c_int*npuertos)(*[self._nodo(x) for x in nodos]);ds=(ct.c_int*npuertos)(*[DOMINIOS[x] for x in dominios]);di=(ct.c_int*internas)(*(entero_abi(x,'diferencial',0,1) for x in diferenciales))
        estados=(ct.c_double*internas)(*iniciales);ee=(ct.c_double*(n*n))(*e.ravel());kk=(ct.c_double*(n*n))(*k.ravel());bb=(ct.c_double*n)(*v)
        m=ModeloDinamico();m.tamano=ct.sizeof(m);m.puertos=npuertos;m.internas=internas;m.dominios=ds;m.diferenciales=di;m.iniciales=estados;m.E=ee;m.K=kk;m.b=bb
        if residuo is not None:
            tipo=ct.CFUNCTYPE(None,ct.c_double,ct.POINTER(ct.c_double),ct.POINTER(ct.c_double),ct.POINTER(ct.c_double),ct.c_void_p)
            callback=tipo(residuo);self._callbacks.append(callback);m.no_lineal=ct.cast(callback,ct.c_void_p)
        return self._comprobar(_lib.ks_agregar_modelo_dinamico(self.ptr,nombre.encode(),ids,ct.byref(m)))
    def conectar(self, origen, destino, puerto=0):
        self._comprobar(_lib.ks_conectar(self.ptr, self._id(destino), entero_abi(puerto,'puerto',0,7), self._id(origen)))
    def maquina(self,tipo,nombre,nodos,**parametros):
        from .maquinas import agregar
        return agregar(self,_lib,tipo,nombre,nodos,**parametros)
    def carga_rotacional(self,nombre,eje,referencia,tipo='ventilador',k=0.,epsilon=.01):
        fn=_lib.ks_carga_rotacional
        fn.argtypes=[ct.c_void_p,ct.c_char_p,ct.c_int,ct.c_int,ct.c_int,ct.c_double,ct.c_double]
        fn.restype=ct.c_int
        return self._comprobar(fn(self.ptr,nombre.encode(),self._nodo(eje),self._nodo(referencia),{'ventilador':0,'coulomb':1}[tipo],k,epsilon))
    def reductor(self,nombre,nodos,relacion):
        if len(nodos)!=4:raise ValueError('Reductor requiere cuatro nodos rotacionales')
        fn=_lib.ks_reductor
        fn.argtypes=[ct.c_void_p,ct.c_char_p,ct.POINTER(ct.c_int),ct.c_double];fn.restype=ct.c_int
        ns=(ct.c_int*4)(*(self._nodo(n) for n in nodos))
        return self._comprobar(fn(self.ptr,nombre.encode(),ns,relacion))
    def pr(self,nombre,entrada,kp,kr,omega0,ancho):
        # §IV.12: realización canónica global de la transferencia PR finita.
        if not np.all(np.isfinite([kp,kr,omega0,ancho])) or omega0<0 or ancho<=0:
            raise ValueError('Parámetros PR inválidos')
        return self.agregar('transferencia',nombre,entradas=[entrada],a=[1,2*ancho,omega0**2],b=[kp,2*ancho*(kp+kr),kp*omega0**2])
    def pll(self,nombre,entradas,periodo,omega_nominal,kp,ki,vmin,omega_min,omega_max,theta0=0.):
        # §IV.11: ambas salidas comparten recurrencia y reloj; no integran en Python.
        p=[omega_nominal,kp,ki,vmin,omega_min,omega_max,theta0]
        return {salida:self.agregar('pll',nombre+'.'+salida,p=p+[indice],entradas=entradas,periodo=periodo)
                for indice,salida in enumerate(['angulo','frecuencia'])}
    def acoplar(self, l1, l2, k):
        self._comprobar(_lib.ks_acoplar(self.ptr, self._id(l1), self._id(l2), k))
    def semiconductor(self, tipo, nombre, p, n, compuerta, ron=0., goff=0., vf=0.):
        """§II.5.2: canal y diodo antiparalelo, corrientes observables separadas."""
        if tipo not in ('mosfet', 'igbt'):
            raise ValueError('Use mosfet o igbt')
        canal = nombre + '.canal'
        self.agregar('interruptor' if tipo == 'mosfet' else 'igbt_canal', canal, (p, n), (ron, goff, vf), (compuerta,))
        self.agregar('diodo', nombre + '.diodo', (n, p), (ron, goff, vf))
        self.componentes[nombre] = canal
        return self._id(canal)
    def compilar(self):
        self._comprobar(_lib.ks_compilar(self.ptr))
    @classmethod
    def leer(cls, ruta):
        c = cls()
        c._comprobar(_lib.ks_leer(c.ptr, str(ruta).encode('utf-8'), ct.byref(c.op)))
        return c
    def _configurar_newton(self):
        limites=getattr(self.op,'_newton_limites',(100,30,100,150))
        if hasattr(_lib,'ks_limites_newton'):
            fn=_lib.ks_limites_newton;fn.argtypes=[ct.c_void_p]+[ct.c_int]*4;fn.restype=ct.c_int
            self._comprobar(fn(self.ptr,*limites))
        elif limites!=(100,30,100,150):raise ValueError('La biblioteca no admite límites Newton')
        activo=getattr(self.op,'_newton_sin_reuso',False)
        if hasattr(_lib,'ks_newton_sin_reuso'):
            fn=_lib.ks_newton_sin_reuso;fn.argtypes=[ct.c_void_p,ct.c_int];fn.restype=ct.c_int
            self._comprobar(fn(self.ptr,int(activo)))
        elif activo:raise ValueError('La biblioteca no admite newton_sin_reuso')
    def simular(self, **valores):
        if valores:
            self.op = opciones(**valores)
        self._configurar_newton()
        r = _lib.ks_simular(self.ptr, ct.byref(self.op))
        if not r:
            raise RuntimeError(_lib.ks_ultimo_error(self.ptr).decode('utf-8'))
        return Resultado(r)
    def iniciar(self, **valores):
        self.op = opciones(**valores)
        self._configurar_newton()
        self._comprobar(_lib.ks_iniciar(self.ptr, ct.byref(self.op)))
    def avanzar(self, hasta):
        self._comprobar(_lib.ks_avanzar(self.ptr, hasta))
        return Resultado(_lib.ks_resultados(self.ptr))
    def guardar(self):
        return Estado(self)
    def restaurar(self, estado):
        self._comprobar(_lib.ks_restaurar(self.ptr, estado.ptr))
    @property
    def estadisticas(self):
        s = Estadisticas()
        _lib.ks_estadistica(self.ptr, ct.byref(s))
        datos={n: getattr(s, n) for n, _ in s._fields_}
        if hasattr(_lib,'ks_contadores_rendimiento'):
            valores=(ct.c_uint64*6)();fn=_lib.ks_contadores_rendimiento
            fn.argtypes=[ct.c_void_p,ct.POINTER(ct.c_uint64),ct.c_size_t];fn.restype=ct.c_int
            self._comprobar(fn(self.ptr,valores,6))
            datos.update(zip(['llamadas_paso','lu_reales','rango','pruebas_masa','consistencias','refrescos_newton'],map(int,valores)))
        if hasattr(_lib,'ks_reutilizaciones_newton'):
            v=ct.c_uint64();fn=_lib.ks_reutilizaciones_newton;fn.argtypes=[ct.c_void_p,ct.POINTER(ct.c_uint64)];fn.restype=ct.c_int
            self._comprobar(fn(self.ptr,ct.byref(v)));datos['reutilizaciones_newton']=int(v.value)
        if hasattr(_lib,'ks_diagnostico_newton'):
            e=ct.c_uint64();g=ct.c_double();r=ct.c_double();fn=_lib.ks_diagnostico_newton
            fn.argtypes=[ct.c_void_p,ct.POINTER(ct.c_uint64),ct.POINTER(ct.c_double),ct.POINTER(ct.c_double)];fn.restype=ct.c_int
            self._comprobar(fn(self.ptr,ct.byref(e),ct.byref(g),ct.byref(r)))
            datos.update(etapas_homotopia=e.value,gmin_homotopia=g.value,residuo_newton=r.value)
        return datos
    def csv(self, ruta):
        self._comprobar(_lib.ks_escribir_csv(_lib.ks_resultados(self.ptr), str(ruta).encode('utf-8')))
    def eventos(self, ruta):
        self._comprobar(_lib.ks_escribir_eventos(self.ptr, str(ruta).encode('utf-8')))

def _vector_finito(x):
    v=np.asarray(x,dtype=float)
    if v.shape!=(3,) or not np.all(np.isfinite(v)):raise ValueError('Se requiere una terna finita')
    return v

def transformar(abc, theta):
    abc=_vector_finito(abc)
    if not np.isfinite(theta):raise ValueError('Ángulo no finito')
    entrada = (ct.c_double * 3)(*abc)
    ab, dq = (ct.c_double * 3)(), (ct.c_double * 3)()
    if _lib.ks_clarke(entrada, ab) or _lib.ks_park(ab, theta, dq):
        raise ValueError('Desbordamiento en transformación')
    return np.array(dq)

def inversa(dq0, theta):
    dq0=_vector_finito(dq0)
    if not np.isfinite(theta):raise ValueError('Ángulo no finito')
    entrada, salida = (ct.c_double * 3)(*dq0), (ct.c_double * 3)()
    if _lib.ks_inversa_park(entrada, theta, salida):
        raise ValueError('Desbordamiento en transformación inversa')
    return np.array(salida)

def modular_trifasico(v, vdc, saturar=False):
    v=_vector_finito(v)
    if not np.isfinite(vdc):raise ValueError('Vdc no finito')
    entrada, salida = (ct.c_double * 3)(*v), (ct.c_double * 3)()
    if saturar:
        limitado=ct.c_int()
        if _lib.ks_modular_trifasico_saturado(entrada,vdc,salida,ct.byref(limitado)):
            raise ValueError('Referencia o Vdc inválidos')
        return np.array(salida),bool(limitado.value)
    if _lib.ks_modular_trifasico(entrada, vdc, salida):
        raise ValueError('Referencia fuera de la región lineal o Vdc inválido')
    return np.array(salida)

def leer_csv(ruta):
    """Lee nombres sin normalizarlos y conserva tiempos duplicados de eventos."""
    with open(ruta, encoding='utf-8') as archivo:
        nombres = archivo.readline().strip().split(',')
    datos = np.loadtxt(ruta, delimiter=',', skiprows=1, ndmin=2)
    return dict(zip(nombres, datos.T))
