"""Trabajadores de simulación aislados, cancelables y con plazo de pared."""
from pathlib import Path
from dataclasses import dataclass
import multiprocessing as mp,threading,time,queue,uuid,itertools,os,json,copy,csv
import numpy as np
from ..modelo.documento import Documento,validar
from ..resultado import Resultado
from ..validacion import finito

TERMINALES={'completada','error','cancelada','tiempo_agotado'}

def directorio_predeterminado():
    """Directorio conservable del proyecto; nunca utiliza temporales globales."""
    if os.environ.get('KAPSIM_TRABAJOS'):return Path(os.environ['KAPSIM_TRABAJOS'])
    actual=Path.cwd().resolve()
    for candidato in (actual,*actual.parents):
        if (candidato/'02_trabajo/kapsim').is_dir():return candidato/'02_trabajo/fase4a/simulaciones'
    return actual/'simulaciones_kapsim'

def decimar(resultado,senales=None,max_puntos=2000):
    """Min/max por cubeta y canal, conservando extremos, picos y caras de eventos.

    max_puntos es un presupuesto aproximado por canal; la unión de índices puede
    devolver más puntos. Los pares t−/t+ se conservan aunque excedan el presupuesto.
    """
    if type(max_puntos) is not int or max_puntos<4 or max_puntos>20000:raise ValueError('max_puntos debe estar entre 4 y 20000')
    nombres=['t']+[n for n in (senales or resultado.nombres[1:]) if n!='t']
    if len(nombres)>65:raise ValueError('Máximo 64 señales por consulta')
    cols=[resultado.nombres.index(n) for n in nombres];a=resultado.datos[:,cols];N=len(a)
    if N<=max_puntos:return Resultado(datos=a,nombres=nombres,unidades=resultado.unidades,eventos=resultado.eventos)
    indices={0,N-1};cubetas=max(1,max_puntos//2)
    for grupo in np.array_split(np.arange(N),cubetas):
        if not len(grupo):continue
        for j in range(1,len(cols)):
            indices.add(int(grupo[np.argmin(a[grupo,j])]))
            indices.add(int(grupo[np.argmax(a[grupo,j])]))
    iguales=np.flatnonzero(np.diff(a[:,0])==0)
    indices.update(map(int,iguales));indices.update(map(int,iguales+1))
    return Resultado(datos=a[sorted(indices)],nombres=nombres,unidades=resultado.unidades,eventos=resultado.eventos)

def _preparar_diagnostico(ruta):
    """Configura únicamente el hijo: sin diálogos de fallo nativo y con trazas."""
    import faulthandler
    if os.name=='nt':
        import ctypes as ct
        kernel=ct.WinDLL('kernel32',use_last_error=True)
        kernel.SetErrorMode.argtypes=[ct.c_uint];kernel.SetErrorMode.restype=ct.c_uint
        kernel.SetErrorMode(0x0001|0x0002|0x8000)
    archivo=(Path(ruta)/'fallo_nativo.log').open('a',encoding='utf-8',buffering=1)
    faulthandler.enable(file=archivo,all_threads=True)
    return archivo


def _unidades_documento(res,plano):
    from ..catalogo import obtener
    for comp in plano.componentes:
        d=obtener(comp.tipo)
        if any(q.dominio=='rotacional' for q in d.puertos):
            for prefijo in ('i:','i2:'):
                if prefijo+comp.nombre in res.nombres:res.unidades[prefijo+comp.nombre]='Nm'
        estados={'C':'V','inercia':'rad/s','shockley':'V','eje':'rad'}
        if comp.tipo in estados:res.unidades['x:'+comp.nombre+':0']=estados[comp.tipo]
        for q in d.puertos:
            if q.direccion=='salida':res.unidades['y:'+comp.nombre+('.'+q.nombre if d.constructor=='maquina' else '')]=q.unidad
        # --- mejora/osciloscopio ---
        if comp.tipo=='pll':
            from ..modelo.documento import parametros
            from ..modelo.expresiones import Expresiones
            from ..resultado import unidad_pll
            p=parametros(comp,Expresiones(plano.variables))
            res.unidades['y:'+comp.nombre]=unidad_pll(p['indice'])
        # --- fin mejora/osciloscopio ---
    for label in plano.etiquetas:
        if label.dominio=='rotacional':res.unidades['v:'+label.nombre]='rad/s'
    return res

def _trabajador(documento,ruta,cola,cancelar,fallo_prueba=False):
    # Se configura el diagnóstico antes de cargar la DLL o provocar el fallo.
    diagnostico=None;flujo=None
    try:
        diagnostico=_preparar_diagnostico(ruta)
        if fallo_prueba:os._exit(37)
        from ..modelo import Modelo
        from .._motor import _lib
        import ctypes as ct
        # --- mejora/api ---
        carpeta=Path(ruta)
        if isinstance(documento,Path):
            documento=json.loads(documento.read_text('utf-8'))
        doc=Documento.desde_dict(documento)
        # --- mejora/api ---
        from ..modelo.jerarquia import aplanar
        plano=aplanar(doc);enviados=0;nombres=None
        def escribir_bloque(datos,columnas):
            nonlocal flujo,enviados,nombres
            if flujo is None:
                nombres=list(columnas);vacio=_unidades_documento(Resultado(datos=np.empty((0,len(nombres))),nombres=nombres),plano)
                (carpeta/'flujo.json').write_text(json.dumps({'senales':nombres,'unidades':vacio.unidades},ensure_ascii=False),'utf-8');flujo=(carpeta/'flujo.bin').open('wb')
            if len(datos)>enviados:
                flujo.write(np.ascontiguousarray(datos[enviados:],dtype=np.float64).tobytes());flujo.flush();enviados=len(datos)
        with Modelo(doc).compilar() as c:
            def progreso(t,final):
                mensaje={'tipo':'progreso','t':t,'fraccion':min(1.,t/final) if final else 1.}
                r=_lib.ks_resultados(c.ptr)
                if r and _lib.ks_filas(r):
                    n=_lib.ks_columnas(r);filas=_lib.ks_filas(r)
                    v=np.ctypeslib.as_array(_lib.ks_datos(r),shape=(filas*n,))
                    if nombres is None:columnas=[_lib.ks_nombre_columna(r,j).decode('utf-8') for j in range(n)]
                    else:columnas=nombres
                    escribir_bloque(v.reshape(filas,n),columnas)
                    mensaje.update(muestras=v[-n:][:min(n,33)].tolist(),senales=columnas[:min(n,33)],filas_disponibles=enviados)
                try:cola.put_nowait(mensaje)
                except queue.Full:pass
                return cancelar.is_set()
            c.observar_progreso(progreso,cada=128)
            res=c.simular(**doc.solver);escribir_bloque(res.datos,res.nombres)
            cola.put({'tipo':'progreso','t':float(res.t[-1]),'fraccion':1.,'filas_disponibles':enviados},timeout=5)
            c.eventos(carpeta/'eventos.csv')
            with (carpeta/'eventos.csv').open(encoding='utf-8') as f:res.eventos=list(csv.DictReader(f))
            _unidades_documento(res,plano)
            res.exportar(carpeta/'resultado.npz')
            estadisticas=c.estadisticas
        flujo.close()
        flujo = None
        cola.put({'tipo':'fin','estadisticas':estadisticas,'filas_disponibles':enviados},timeout=5)
    except BaseException as e:
        try:cola.put({'tipo':'error','error':str(e)},timeout=2)
        except Exception:pass
    finally:
        if flujo is not None:flujo.close()
        if diagnostico is not None:
            import faulthandler
            faulthandler.disable();diagnostico.close()

@dataclass(frozen=True)
class _ProcesoRecolectado:
    """Conserva el diagnóstico sin retener el handle del proceso."""
    pid: int | None
    exitcode: int | None

    def is_alive(self):
        return False


class Gestor:
    """Cola acotada de procesos spawn; una DLL fallida no afecta al proceso padre."""
    # --- mejora/api ---
    def __init__(self,directorio=None,simultaneas=2,max_cola=32,max_duracion=300,*,documento_en_disco=False,lanzador=None):
        self._documento_en_disco=documento_en_disco
        self._lanzador=lanzador
        # --- mejora/api ---
        if type(simultaneas) is not int or not 1<=simultaneas<=16:raise ValueError('simultaneas fuera de rango')
        self.directorio=Path(directorio or directorio_predeterminado()).resolve();self.directorio.mkdir(parents=True,exist_ok=True)
        self.simultaneas,self.max_cola,self.max_duracion=simultaneas,max_cola,max_duracion
        self.trabajos={};self._lock=threading.RLock();self._cerrado=False;self.ctx=mp.get_context('spawn')
        self._hilo=threading.Thread(target=self._vigilar,daemon=True);self._hilo.start()
    def crear(self,documento,tiempo_limite=None,*,_fallo_prueba=False):
        validar(documento)
        if tiempo_limite is None:tiempo_limite=min(120,self.max_duracion)
        if not finito(tiempo_limite) or not 0<tiempo_limite<=self.max_duracion:raise ValueError('tiempo_limite: Duración de trabajador fuera de rango')
        with self._lock:
            if self._cerrado:raise RuntimeError('Gestor cerrado')
            if sum(x['estado'] not in TERMINALES for x in self.trabajos.values())>=self.max_cola:raise ValueError('Límite de simulaciones pendientes alcanzado')
            id=uuid.uuid4().hex;ruta=self.directorio/id;ruta.mkdir()
            # --- mejora/api ---
            modelo=ruta/'modelo.kapsim';contenido=documento.a_dict()
            modelo.write_text(json.dumps(contenido,ensure_ascii=False,allow_nan=False),'utf-8')
            # En Windows, un documento grande bloquea el pipe de spawn hasta que arranca el hijo.
            self.trabajos[id]={'id':id,'estado':'pendiente','progreso':0.,'error':None,'ruta':ruta,'documento':modelo if self._documento_en_disco else contenido,'limite':float(tiempo_limite),'fallo':_fallo_prueba,'mensajes':[]}
            # --- mejora/api ---
            return id
    def crear_lote(self,documentos,tiempo_limite=None):
        """Reserva una serie completa de trabajos o rechaza sin enviar ninguno."""
        for documento in documentos:validar(documento)
        with self._lock:
            if len(documentos)+sum(x['estado'] not in TERMINALES for x in self.trabajos.values())>self.max_cola:raise ValueError('El barrido excede los espacios disponibles en la cola')
            return [self.crear(d,tiempo_limite) for d in documentos]
    def estado(self,id):
        with self._lock:
            if id not in self.trabajos:raise KeyError('Simulación inexistente')
            return {k:v for k,v in self.trabajos[id].items() if k in ('id','estado','progreso','error','estadisticas','t','muestras','senales','filas_disponibles')}
    def cancelar(self,id):
        with self._lock:
            x=self.trabajos[id]
            if x['estado'] in TERMINALES:return self.estado(id)
            if 'cancelar' in x:x['cancelar'].set()
            self._drenar(x)
            self._terminar(x)
            self._recolectar(x)
            x['estado']='cancelada'
            return self.estado(id)
    # --- mejora/osciloscopio ---
    def _terminar(self,x):
        proceso = x.get('proceso')
        if proceso is None or isinstance(proceso, _ProcesoRecolectado):
            return
        plazo = 5 if os.name == 'nt' else 1
        if (x.get('estado') in TERMINALES or x.get('mensaje_final')) and proceso.is_alive():
            # El hijo ya publicó su desenlace. Puede seguir cerrando archivos y la cola.
            proceso.join(timeout=plazo)
        if not proceso.is_alive():
            return
        for detener in (proceso.terminate, proceso.kill):
            if not proceso.is_alive():
                return
            try:
                detener()
            except (PermissionError, ProcessLookupError) as error:
                # Win32 devuelve acceso denegado si el proceso salió entre ambas llamadas.
                if isinstance(error, PermissionError) and getattr(error, 'winerror', None) != 5:
                    raise
                proceso.join(timeout=plazo)
                if proceso.is_alive():
                    raise
                return
            proceso.join(timeout=plazo)
        if proceso.is_alive():
            raise RuntimeError('El trabajador sigue ejecutándose después de detenerlo')
    def resultado(self,id):
        with self._lock:
            x=self.trabajos[id]
            if x['estado']!='completada':raise ValueError('Resultado no disponible: '+x['estado'])
            return Resultado.cargar(x['ruta']/'resultado.npz')
    def parcial(self,id,desde=0,max_filas=8192):
        """Lee un bloque original desde disco; no retiene todo el flujo en RAM.

        Devuelve (Resultado o None, siguiente_fila). El cursor no acumula tiempos
        ni elimina caras de eventos. Los archivos pertenecen al trabajo interno.
        """
        if type(desde) is not int or desde<0 or type(max_filas) is not int or not 1<=max_filas<=8192:raise ValueError('Cursor o tamaño de bloque inválidos')
        with self._lock:
            x=self.trabajos[id];nfilas=x.get('filas_disponibles',0);ruta=x['ruta'];hasta=min(nfilas,desde+max_filas)
            if hasta<=desde:return None,desde
            info=json.loads((ruta/'flujo.json').read_text('utf-8'));columnas=len(info['senales'])
            with (ruta/'flujo.bin').open('rb') as f:
                f.seek(desde*columnas*8);a=np.fromfile(f,dtype=np.float64,count=(hasta-desde)*columnas).reshape(-1,columnas)
            return Resultado(datos=a,nombres=info['senales'],unidades=info['unidades']),desde+len(a)
    def esperar(self,id):
        while True:
            s=self.estado(id)
            if s['estado']=='completada':return self.resultado(id)
            if s['estado'] in TERMINALES:raise RuntimeError(s['error'] or s['estado'])
            time.sleep(.025)
    @staticmethod
    def _drenar(x):
        cola = x.get('cola')
        if cola is None:
            return
        for _ in range(32):
            try:
                mensaje = cola.get_nowait()
            except (queue.Empty, EOFError):
                return
            tipo = mensaje['tipo']
            if tipo == 'progreso':
                x['progreso'] = mensaje['fraccion']
                for clave in ('t', 'muestras', 'senales', 'filas_disponibles'):
                    if clave in mensaje:
                        x[clave] = mensaje[clave]
            elif tipo in ('fin', 'error'):
                x['mensaje_final'] = mensaje

    @staticmethod
    def _recolectar(x):
        proceso = x.get('proceso')
        if proceso is None or isinstance(proceso, _ProcesoRecolectado):
            return
        if proceso.is_alive():
            raise RuntimeError('No se puede liberar un trabajador que sigue ejecutándose')
        pid = proceso.pid
        codigo = proceso.exitcode
        if pid is not None:
            proceso.join(timeout=0)
        proceso.close()
        x['proceso'] = _ProcesoRecolectado(pid, codigo)
        cola = x.pop('cola', None)
        if hasattr(cola, 'close'):
            cola.close()
            cola.join_thread()
        x.pop('cancelar', None)

    def _vigilar(self):
        while not self._cerrado:
            with self._lock:
                if self._cerrado:
                    return
                activos = sum(x['estado'] == 'ejecutando' for x in self.trabajos.values())
                for x in self.trabajos.values():
                    if x['estado'] == 'pendiente' and activos < self.simultaneas:
                        try:
                            if self._lanzador is None:
                                x['cola'] = self.ctx.Queue(maxsize=16)
                                x['cancelar'] = self.ctx.Event()
                                x['proceso'] = self.ctx.Process(
                                    target=_trabajador,
                                    args=(x['documento'], str(x['ruta']), x['cola'], x['cancelar'], x['fallo']),
                                )
                            else:
                                x['cola'], x['cancelar'], x['proceso'] = self._lanzador(x['ruta'], x['fallo'])
                            x['inicio'] = time.monotonic()
                            x['proceso'].start()
                        except (OSError, ValueError, TypeError, RuntimeError) as error:
                            self._terminar(x)
                            self._recolectar(x)
                            x.update(estado='error', error=f'No se pudo iniciar el proceso trabajador: {error}')
                            continue
                        x['estado'] = 'ejecutando'
                        activos += 1
                    if x['estado'] != 'ejecutando':
                        continue
                    self._drenar(x)
                    if not x['proceso'].is_alive():
                        self._drenar(x)
                        codigo = x['proceso'].exitcode
                        self._recolectar(x)
                        mensaje = x.pop('mensaje_final', {})
                        if codigo == 0 and mensaje.get('tipo') == 'fin':
                            x.update(estado='completada', progreso=1.,
                                     estadisticas=mensaje['estadisticas'],
                                     filas_disponibles=mensaje.get('filas_disponibles', 0))
                        elif codigo == 0 and mensaje.get('tipo') == 'error':
                            x.update(estado='error', error=mensaje['error'])
                        else:
                            x.update(estado='error',
                                     error=f'El trabajador no pudo completar la simulación. Código nativo {codigo}')
                        activos -= 1
                    elif time.monotonic()-x['inicio'] > x['limite']:
                        self._terminar(x)
                        self._recolectar(x)
                        x.update(estado='tiempo_agotado', error='Tiempo límite de pared excedido')
                        activos -= 1
            time.sleep(.02)

    def cerrar(self):
        # Detener el supervisor antes de liberar recursos. Tras el cerrojo,
        # ningún hilo puede iniciar otro trabajador ni consumir su cola.
        self._cerrado = True
        errores = []
        with self._lock:
            for x in self.trabajos.values():
                try:
                    self._drenar(x)
                    if x['estado'] == 'ejecutando' and not x.get('mensaje_final'):
                        x['cancelar'].set()
                    self._terminar(x)
                    self._recolectar(x)
                    if x['estado'] not in TERMINALES:
                        x['estado'] = 'cancelada'
                except (OSError, RuntimeError) as error:
                    errores.append(error)
        self._hilo.join(timeout=2)
        if errores:
            raise errores[0]

    def __enter__(self):return self
    def __exit__(self,*args):self.cerrar()

def simular(documento,tiempo_limite=120):
    """Ejecuta un documento sin cargar la DLL en el proceso llamador."""
    with Gestor(max_duracion=max(300,tiempo_limite)) as g:return g.esperar(g.crear(documento,tiempo_limite))

def barrido(modelo,parametros,procesos=2,tiempo_limite=120):
    from ..modelo import Modelo
    if not isinstance(parametros,dict) or not parametros:raise ValueError('Se requiere un diccionario de parámetros')
    claves=list(parametros);n=1
    for v in parametros.values():
        n*=len(v)
        if n>64:raise ValueError('El barrido debe tener entre 1 y 64 combinaciones')
    combinaciones=list(itertools.product(*(parametros[k] for k in claves)))
    if not combinaciones or len(combinaciones)>64:raise ValueError('El barrido debe tener entre 1 y 64 combinaciones')
    resultados=[]
    # --- mejora/api ---
    documentos=[]
    for valores in combinaciones:
        m=Modelo(Documento.desde_dict(modelo.documento.a_dict()))
        for k,v in zip(claves,valores):m.parametro(k,v)
        documentos.append(m.documento)
    with Gestor(simultaneas=procesos,max_cola=64,max_duracion=max(300,tiempo_limite)) as g:
        ids=g.crear_lote(documentos,tiempo_limite)
        # --- mejora/api ---
        for id,valores in zip(ids,combinaciones):
            r=g.esperar(id);r.parametros_barrido=dict(zip(claves,valores));resultados.append(r)
    return resultados
