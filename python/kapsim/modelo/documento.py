"""Documento JSON v2 y conectividad independiente del núcleo y de Qt."""
from dataclasses import dataclass,field,asdict,fields,is_dataclass
from io import BytesIO
from pathlib import Path
import json,math,re,copy,uuid
from tempfile import NamedTemporaryFile
from .expresiones import Expresiones
from ..validacion import finito
from ..opciones_solver import validar_opciones_solver
from ..catalogo import obtener

MAX_BYTES_DOCUMENTO = 4 * 1024 * 1024
MAX_BYTES_NOMBRE_DOCUMENTO = 40
# KS_NOMBRE vale 80. ks_nodo y ks_agregar_dinamico usan límites exclusivos.
MAX_BYTES_NOMBRE_NODO_MOTOR = 80 - 12 - 1
MAX_BYTES_NOMBRE_COMPONENTE_MOTOR = 80 - 16 - 1

@dataclass
class Componente:
    id:str
    tipo:str
    nombre:str
    parametros:dict=field(default_factory=dict)
    posicion:list=field(default_factory=lambda:[0,0])
    rotacion:int=0
    espejo:bool=False
    contenido:dict|None=None
    rotulos:dict=field(default_factory=dict)
    def __post_init__(self):
        if self.tipo=="subsistema" and self.contenido is None:self.contenido={"formato":"kapsim","version":2}
@dataclass
class Cable:
    id:str
    desde:dict
    hasta:dict
    puntos:list=field(default_factory=list)
@dataclass
class Union:
    id:str
    posicion:list=field(default_factory=lambda:[0,0])
@dataclass
class Etiqueta:
    nombre:str
    extremo:dict
    dominio:str='electrico'
    referencia:bool=False
    alcance:str='local'
    id:str=''
@dataclass
class Documento:
    formato:str='kapsim'
    version:int=2
    componentes:list=field(default_factory=list)
    cables:list=field(default_factory=list)
    uniones:list=field(default_factory=list)
    etiquetas:list=field(default_factory=list)
    variables:dict=field(default_factory=dict)
    osciloscopios:list=field(default_factory=list)
    solver:dict=field(default_factory=dict)
    metadatos:dict=field(default_factory=dict)
    def a_dict(self):
        return asdict(self, dict_factory=_campos_publicos)
    @classmethod
    def desde_dict(cls,d):
        if not isinstance(d,dict):raise ValueError('El documento debe ser un objeto JSON')
        d=migrar(copy.deepcopy(d));extras=set(d)-set(cls.__dataclass_fields__)
        if extras:raise ValueError('Campos de documento desconocidos: '+','.join(sorted(extras)))
        for k,t in [('componentes',Componente),('cables',Cable),('uniones',Union),('etiquetas',Etiqueta)]:
            try:
                if not isinstance(d.get(k,[]),list):raise ValueError(k+': requiere lista')
                for j,x in enumerate(d.get(k,[])):
                    if not isinstance(x,dict):raise ValueError(k+'['+str(j)+']: requiere objeto')
                    if k=='componentes' and not isinstance(x.get('tipo'),str):raise ValueError(k+'['+str(j)+'].tipo: requiere cadena')
                d[k]=[t(**x) for x in d.get(k,[])]
            except (TypeError,KeyError) as e:raise ValueError('Estructura inválida en '+k+': '+str(e)) from None
        return cls(**d)
    @classmethod
    def cargar(cls,ruta):
        with Path(ruta).open('rb') as archivo:
            datos = archivo.read(MAX_BYTES_DOCUMENTO + 1)
        if len(datos) > MAX_BYTES_DOCUMENTO:
            raise ValueError('Documento supera 4 MiB')
        return cls.desde_dict(json.loads(datos.decode('utf-8-sig')))
    def guardar(self,ruta):
        validar(self)
        datos = serializar(self)
        destino = Path(ruta)
        archivo = NamedTemporaryFile(dir=destino.parent, prefix='.kapsim-', suffix='.tmp', delete=False)
        temporal = Path(archivo.name)
        try:
            with archivo:
                archivo.write(datos)
            temporal.replace(destino)
        finally:
            temporal.unlink(missing_ok=True)


def serializar(doc):
    """Construye el JSON UTF-8 dentro del mismo presupuesto usado en la lectura."""
    encoder = json.JSONEncoder(ensure_ascii=False, indent=2, allow_nan=False, default=_campos_json)
    salida = BytesIO()
    total = 0
    for fragmento in encoder.iterencode(doc):
        datos = fragmento.encode('utf-8')
        total += len(datos)
        if total <= MAX_BYTES_DOCUMENTO:
            salida.write(datos)
    if total > MAX_BYTES_DOCUMENTO:
        canales = sorted(_peso_canales_pwl(doc), key=lambda item: item[0], reverse=True)
        detalle = ''
        if canales:
            mayores = ', '.join(f'{nombre} ({peso} bytes)' for peso, nombre in canales[:3])
            detalle = f'. Mayores canales PWL por tamaño de muestras en JSON compacto: {mayores}'
        raise ValueError(f'Documento supera 4 MiB ({total} bytes){detalle}')
    return salida.getvalue()


def _campos_publicos(campos):
    # Rótulos ausentes y rótulos con desplazamiento vacío tienen una sola representación.
    return {nombre: valor for nombre, valor in campos if nombre != 'rotulos' or valor != {}}


def _campos_json(objeto):
    # Expone los campos sin copiar cada muestra ni los atributos de la sesión.
    if is_dataclass(objeto) and not isinstance(objeto, type):
        return _campos_publicos((campo.name, getattr(objeto, campo.name)) for campo in fields(objeto))
    raise TypeError(f'{type(objeto).__name__} no es serializable como JSON')


def _peso_canales_pwl(documento, ruta=''):
    if isinstance(documento, Documento):
        documento = _campos_json(documento)
    for componente in documento.get('componentes', []):
        if isinstance(componente, Componente):
            componente = _campos_json(componente)
        nombre = ruta + componente['nombre']
        params = componente.get('parametros', {})
        if params.get('onda') == 'pwl':
            # La representación compacta permite comparar los datos entre niveles.
            muestras = (params.get('a', []), params.get('b', []))
            peso = len(json.dumps(muestras, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
            yield peso, nombre
        if componente.get('contenido'):
            yield from _peso_canales_pwl(componente['contenido'], nombre + '/')

def migrar(d):
    """Migra el formato experimental v0; rechaza versiones futuras desconocidas."""
    if d.get('formato')!='kapsim':raise ValueError('Formato de documento incorrecto')
    v=d.get('version')
    if type(v) is not int:raise ValueError('La versión debe ser un entero')
    if v==0:
        for a,b in [('elementos','componentes'),('conexiones','cables')]:
            if a in d:d[b]=d.pop(a)
        d['version']=1
    elif v not in (1,2):raise ValueError('Versión no admitida: '+str(v))
    d['version']=2
    return d

def parametros(c,e):
    d=obtener(c.tipo);permitidos={p.nombre:p for p in d.parametros}
    if not isinstance(c.parametros,dict):raise ValueError(c.nombre+': parámetros deben ser un objeto')
    if set(c.parametros)-set(permitidos):raise ValueError(c.nombre+': parámetro desconocido '+str(set(c.parametros)-set(permitidos)))
    def resolver(v,t):
        if t in ('texto','enum','interfaz','mascara'):return v
        if t=='booleano':
            if type(v) is not bool:raise ValueError('requiere booleano explícito')
            return v
        if t=='lista_texto':
            if not isinstance(v,list) or not all(isinstance(x,str) for x in v):raise ValueError('requiere lista de texto')
            return v
        if t in ('vector','matriz'):
            if not isinstance(v,list) or len(v)>4096:raise ValueError('requiere lista de longitud <=4096')
            if t=='matriz':return [resolver(x,'vector') for x in v]
            return [e.evaluar(x) for x in v]
        x=e.evaluar(v)
        if t=='entero':
            if x!=int(x) or not -(2**31)<=x<2**31:raise ValueError('entero no representable')
            x=int(x)
        return x
    res={}
    for n,p in permitidos.items():
        try:
            v=resolver(copy.deepcopy(c.parametros.get(n,p.defecto)),p.tipo)
            if p.tipo in ('texto','enum') and (not isinstance(v,str) or len(v)>256):raise ValueError('texto inválido')
            if p.opciones and v not in p.opciones:raise ValueError('opción desconocida')
            if p.tipo in ('real','entero'):
                if p.minimo is not None and (v<=p.minimo if p.estricto else v<p.minimo):raise ValueError('inferior al rango válido')
                if p.maximo is not None and (v>=p.maximo if p.estricto else v>p.maximo):raise ValueError('superior al rango válido')
            res[n]=v
        except ValueError as exc:raise ValueError(c.nombre+'.'+n+': '+str(exc)) from None
    if 'min' in res and res['min']>res['max']:raise ValueError(c.nombre+': límites invertidos')
    if c.tipo=='transformador' and res['n']==0:raise ValueError(c.nombre+': relación n nula')
    if c.tipo=='acopladas' and abs(res['k'])>=1:raise ValueError(c.nombre+': |k| debe ser <1')
    if c.tipo in ('pmsm','induccion','dc_fija','dc_campo','sincrona','bldc') and res['R']==0 and not res['ideal']:raise ValueError(c.nombre+': R=0 requiere ideal=True')
    if c.tipo=='externo':
        if not res['dominios'] or any(x not in ('electrico','rotacional') for x in res['dominios']):raise ValueError(c.nombre+': dominios físicos externos inválidos')
        if any(x not in (0,1) for x in res['diferenciales']):raise ValueError(c.nombre+': indicadores diferenciales deben ser 0/1')
        res['diferenciales']=[int(x) for x in res['diferenciales']]
        n=len(res['dominios'])+len(res['diferenciales'])
        if any(len(res[x])!=n or any(len(f)!=n for f in res[x]) for x in ('E','K')) or len(res['b'])!=n or (res['ic'] and len(res['ic'])!=len(res['diferenciales'])):raise ValueError(c.nombre+': dimensiones de descriptor incompatibles')
    if c.tipo in ('subsistema','puerto_subsistema','goto','from'):
        from .jerarquia import validar_especial
        validar_especial(c,res)
    return res

def extremo_clave(x):
    if not isinstance(x,dict):raise ValueError('Extremo debe ser objeto')
    if set(x)=={'union'} and isinstance(x['union'],str):return 'union:'+x['union']
    if set(x)=={'componente','puerto'} and all(isinstance(x[k],str) for k in x):return x['componente']+'.'+x['puerto']
    raise ValueError('Extremo requiere componente/puerto o union')

def posicion_puerto(c,q):
    x,y=q.posicion
    if c.espejo:x=-x
    for _ in range(c.rotacion//90):x,y=-y,x
    return [c.posicion[0]+x,c.posicion[1]+y]

def validar_nombre(nombre, clase, limite=MAX_BYTES_NOMBRE_DOCUMENTO):
    if not isinstance(nombre, str) or not re.fullmatch(r'[\w.-]+', nombre):
        raise ValueError(f'{clase} inválido: {nombre!r}')
    longitud = len(nombre.encode('utf-8'))
    if longitud > limite:
        raise ValueError(f'{clase} {nombre!r} ocupa {longitud} bytes UTF-8. Límite: {limite} bytes')


def validar_etiqueta(etiqueta):
    validar_nombre(etiqueta.nombre, 'Nombre de etiqueta',
                   min(MAX_BYTES_NOMBRE_DOCUMENTO, MAX_BYTES_NOMBRE_NODO_MOTOR))
    if (etiqueta.alcance not in ('local', 'global')
            or etiqueta.dominio not in ('electrico', 'rotacional', 'senal')
            or type(etiqueta.referencia) is not bool):
        raise ValueError(f'Etiqueta de nodo inválida: {etiqueta.nombre!r}')


def validar_nombres_internos(componentes):
    """Reserva en el plano los nombres que generan los bloques compuestos."""
    propietarios = {c.nombre: c.nombre for c in componentes}
    for componente in componentes:
        definicion = obtener(componente.tipo)
        if definicion.constructor not in ('semiconductor', 'maquina'):
            continue
        # Las sondas nativas anuncian los mismos nombres que sus ramas o sensores.
        for sonda in definicion.medibles:
            _, _, plantilla = sonda.partition(':')
            interno = plantilla.format(nombre=componente.nombre)
            validar_nombre(interno, 'Identificador interno', MAX_BYTES_NOMBRE_COMPONENTE_MOTOR)
            if interno in propietarios:
                otro = propietarios[interno]
                raise ValueError(f'Identificador interno {interno!r} de {componente.nombre!r} '
                                 f'colisiona con el componente {otro!r}')
            propietarios[interno] = componente.nombre

def validar_rotulos(c):
    if not isinstance(c.rotulos,dict) or any(
        k not in ('nombre','valor') or not isinstance(p,list) or len(p)!=2
        or any(not finito(x) or abs(x)>1e7 for x in p)
        for k,p in c.rotulos.items()
    ):
        raise ValueError(c.nombre+'.rotulos: desplazamiento inválido')



def extraer_nodos(doc,ps=None):
    """Une cables, uniones explícitas y etiquetas iguales sin mezclar dominios.

    Cruces geométricos sin unión no conectan. Devuelve grupos y mapa de extremos.
    """
    ps=ps or {c.id:parametros(c,Expresiones(doc.variables)) for c in doc.componentes}
    puertos={c.id+'.'+q.nombre:(c,q) for c in doc.componentes for q in obtener(c.tipo).puertos_activos(ps[c.id])}
    padre={k:k for k in puertos};padre.update({'union:'+u.id:'union:'+u.id for u in doc.uniones})
    usados=set()
    def raiz(a):
        if a not in padre:raise ValueError('Componente o puerto inexistente: '+a)
        while padre[a]!=a:padre[a]=padre[padre[a]];a=padre[a]
        return a
    def unir(a,b):padre[raiz(b)]=raiz(a);usados.update([a,b])
    for w in doc.cables:unir(extremo_clave(w.desde),extremo_clave(w.hasta))
    etiquetas={}
    for l in doc.etiquetas:
        a=extremo_clave(l.extremo);raiz(a);usados.add(a)
        k=(l.dominio,l.nombre)
        if k in etiquetas:unir(a,etiquetas[k])
        else:etiquetas[k]=a
    grupos={}
    for a in padre:grupos.setdefault(raiz(a),[]).append(a)
    nodos=[];mapa={}
    for xs in grupos.values():
        ports=[puertos[x] for x in xs if x in puertos];labels=[l for l in doc.etiquetas if raiz(extremo_clave(l.extremo))==raiz(xs[0])]
        dominios={q.dominio for c,q in ports}|{l.dominio for l in labels}
        if len(dominios)>1:raise ValueError('Dominios incompatibles: '+', '.join(c.nombre+'.'+q.nombre for c,q in ports))
        dominio=next(iter(dominios),'electrico');drivers=[(c,q) for c,q in ports if q.direccion=='salida']
        if dominio=='senal' and len(drivers)>1:raise ValueError('Varias salidas en señal: '+', '.join(c.nombre+'.'+q.nombre for c,q in drivers))
        for c,q in ports:
            if q.obligatorio and c.id+'.'+q.nombre not in usados and obtener(c.tipo).constructor!='referencia':raise ValueError(c.nombre+'.'+q.nombre+': puerto sin conectar')
        ref=any(l.referencia for l in labels) or any(obtener(c.tipo).constructor=='referencia' for c,q in ports)
        orden=min((doc.etiquetas.index(l) for l in labels),default=len(doc.etiquetas)+len(nodos))
        nombre=labels[0].nombre if labels else '_red_'+str(len(nodos)+1)
        item=dict(nombre=nombre,dominio=dominio,referencia=ref,puertos=ports,extremos=xs,driver=drivers[0] if drivers else None,orden=orden)
        nodos.append(item)
        for x in xs:mapa[x]=item
    nodos.sort(key=lambda x:x['orden'])
    return nodos,mapa

def validar(doc):
    """Valida estructura, parámetros, puertos, dominios y lazos de señales."""
    if doc.formato!='kapsim' or doc.version!=2:raise ValueError('Formato o versión no admitidos')
    if len(doc.componentes)>512 or len(doc.cables)>8192 or len(doc.uniones)>8192:raise ValueError('Documento excede límites de tamaño')
    if not isinstance(doc.variables,dict) or not isinstance(doc.solver,dict) or not isinstance(doc.metadatos,dict) or not isinstance(doc.osciloscopios,list):raise ValueError('Variables, solver, metadatos u osciloscopios inválidos')
    if len(doc.variables)>512:raise ValueError('Demasiadas variables')
    ids=set();nombres=set();e=Expresiones(doc.variables)
    for n in doc.variables:
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',n) or n in ('pi','e','sqrt','sin','cos','exp','log'):raise ValueError('Nombre de variable no admitido: '+n)
        e.variable(n)
    ps={}
    def punto(p):return isinstance(p,(list,tuple)) and len(p)==2 and all(finito(x) and abs(x)<=1e7 for x in p)
    for c in doc.componentes:
        if not isinstance(c.id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',c.id) or c.id in ids:raise ValueError('ID duplicado o inválido: '+str(c.id))
        validar_nombre(c.nombre, 'Nombre de componente')
        if c.nombre in nombres:raise ValueError('Nombre duplicado: '+c.nombre)
        ids.add(c.id);nombres.add(c.nombre)
        if type(c.rotacion) is not int or c.rotacion not in (0,90,180,270) or type(c.espejo) is not bool or not punto(c.posicion):raise ValueError(c.nombre+'.posicion/rotacion/espejo: geometría inválida o magnitud fuera de rango')
        validar_rotulos(c)
        ps[c.id]=parametros(c,e)
    for u in doc.uniones:
        if not isinstance(u.id,str) or u.id in ids or not punto(u.posicion):raise ValueError('uniones.id/posicion: estructura inválida')
        ids.add(u.id)
    for w in doc.cables:
        if not isinstance(w.id,str) or w.id in ids:raise ValueError('ID de cable duplicado: '+w.id)
        ids.add(w.id)
        if not isinstance(w.puntos,list) or any(not punto(p) for p in w.puntos):raise ValueError('Cable '+w.id+': puntos inválidos')
        if any(a[0]!=b[0] and a[1]!=b[1] for a,b in zip(w.puntos,w.puntos[1:])):raise ValueError('Cable '+w.id+': polilínea no ortogonal')
    for l in doc.etiquetas:
        validar_etiqueta(l)
    if len(doc.osciloscopios)>32:raise ValueError('Máximo 32 paneles de osciloscopio')
    for panel in doc.osciloscopios:
        if not isinstance(panel,dict) or not isinstance(panel.get('nombre'),str) or len(panel['nombre'])>128 or not isinstance(panel.get('senales'),list) or len(panel['senales'])>64 or any(not isinstance(x,str) or len(x)>128 for x in panel['senales']):raise ValueError('Panel de osciloscopio inválido')
        if 'auto_y' in panel and type(panel['auto_y']) is not bool:raise ValueError('Panel '+panel['nombre']+': auto_y requiere booleano')
        for clave in ('cursores','rango_t','rango_y'):
            if clave in panel:
                xs=panel[clave]
                if not isinstance(xs,list) or len(xs)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) for x in xs) or (clave!='cursores' and xs[0]>=xs[1]):raise ValueError('Panel '+panel['nombre']+': '+clave+' inválido')
    validar_opciones_solver(doc.solver)
    if any(c.tipo in ('subsistema','goto','from') for c in doc.componentes):
        from .jerarquia import aplanar
        validar(aplanar(doc));nodos,mapa=extraer_nodos(doc,ps);return ps,nodos,mapa
    validar_nombres_internos(doc.componentes)
    nodos,mapa=extraer_nodos(doc,ps);grafo={c.id:[] for c in doc.componentes}
    for nodo in nodos:
        if nodo['dominio']=='senal' and nodo['driver']:
            fuente,_=nodo['driver']
            for c,q in nodo['puertos']:
                directo=obtener(c.tipo).paso_directo
                if c.tipo=='transferencia':directo=len(ps[c.id]['a'])==len(ps[c.id]['b']) and bool(ps[c.id]['b'][0])
                if q.direccion=='entrada' and directo:grafo[c.id].append(fuente.id)
    marcas={};pila=[]
    def visita(n):
        if marcas.get(n)==1:raise ValueError('Lazo algebraico de señales: '+' -> '.join(next(c.nombre for c in doc.componentes if c.id==x) for x in pila+[n]))
        if marcas.get(n)==2:return
        marcas[n]=1;pila.append(n)
        for x in grafo[n]:visita(x)
        pila.pop();marcas[n]=2
    for n in grafo:visita(n)
    return ps,nodos,mapa
