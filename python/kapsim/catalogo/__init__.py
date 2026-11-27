"""Fuente declarativa de componentes para editor, validador, API y documentación."""
from dataclasses import dataclass,field,asdict,replace
import copy,math,json

@dataclass(frozen=True)
class Puerto:
    nombre:str
    dominio:str='electrico'
    direccion:str='bidireccional'
    posicion:tuple=(0,0)
    obligatorio:bool=True
    unidad:str='1'
    condicion:str=''
@dataclass(frozen=True)
class Parametro:
    nombre:str
    tipo:str='real'
    unidad:str='1'
    defecto:object=0.
    minimo:float|None=None
    maximo:float|None=None
    descripcion:str='Valor en unidades SI'
    expresion:bool=True
    slot:int|None=None
    opciones:tuple=()
    estricto:bool=False
@dataclass(frozen=True)
class Definicion:
    identificador:str
    nombre:str
    categoria:str
    puertos:tuple
    parametros:tuple
    medibles:tuple
    simbolo:tuple
    constructor:str='basico'
    paso_directo:bool=True
    inspector:tuple=()
    def a_dict(self):return asdict(self)
    def compilar(self,*args,**kw):
        """Compila esta definición mediante su adaptador C, sin importar Qt."""
        from .compilacion import compilar_tipo
        return compilar_tipo(self,*args,**kw)
    def puertos_activos(self,p):
        if self.constructor=='subsistema':
            return tuple(Puerto(x['nombre'],x['dominio'],x['direccion'],tuple(x['posicion']),False) for x in p['interfaz'])
        if self.constructor=='interfaz':return (Puerto('p',p['dominio'],p['direccion'],(40,0),False),)
        if self.constructor=='externo':
            return tuple(Puerto('p'+str(i),dom,posicion=(-40,20*i)) for i,dom in enumerate(p['dominios']))
        return tuple(q for q in self.puertos if not q.condicion or bool(p.get(q.condicion)))

def par(n,d=0.,u='1',slot=None,mi=None,ma=None,t='real',op=(),estricto=False,desc=None):
    return Parametro(n,t,u,d,mi,ma,desc or ('Parámetro '+n+' en '+u),t not in ('texto','enum','booleano','lista_texto'),slot,op,estricto)
def fisicos(d='electrico',nombres=('p','n')):
    posiciones=((-40,-20),(-40,20),(40,-20),(40,20)) if len(nombres)==4 else tuple(((-40 if i%2==0 else 40),20*(i//2)) for i in range(len(nombres)))
    return tuple(Puerto(n,d,posicion=posiciones[i]) for i,n in enumerate(nombres))
def entradas(n):return tuple(Puerto('u'+str(i),'senal','entrada',(-40,20*i),False) for i in range(n))
def salida(unidad='1'):return (Puerto('y','senal','salida',(40,0),False,unidad),)
from .simbolos import simbolo,NOMBRES
# Campos pertinentes de cada máquina; el diálogo avanzado conserva el descriptor completo.
INSPECTOR_MAQUINAS={
 'dc_fija':('R','Ld','psi_m','theta0','ic_abc','ideal'),
 'dc_campo':('R','Ld','Rf','Lf','Laf','ic_abc','ic_campo','ideal'),
 'pmsm':('R','pares_polos','Ld','Lq','L0','psi_m','theta0','neutro','cero','ic_abc','ideal'),
 'induccion':('R','Rr','Ld','Lr','Lm','pares_polos','marco','omega_marco','rotor_bobinado','theta0','ic_abc','ic_rotor','ideal'),
 'sincrona':('R','pares_polos','inductancias','resistencias','theta0','ic_abc','ic_campo','ic_amortiguadores','ideal'),
 'bldc':('R','Ld','psi_m','pares_polos','forma','theta0','neutro','ic_abc','ideal')}
CATALOGO={}
def agregar(id,nombre,cat,puertos,params,medibles=(),constructor='basico',directo=True):
    puertos=tuple(puertos)
    if constructor!='maquina' and any(q.dominio!='senal' for q in puertos):
        puertos=tuple(replace(q,posicion=(0,-40 if q.direccion=='entrada' else 40)) if q.dominio=='senal' else q for q in puertos)
    CATALOGO[id]=Definicion(id,NOMBRES.get(id,nombre),cat,puertos,tuple(params),tuple(medibles),simbolo(id,nombre),constructor,directo,INSPECTOR_MAQUINAS.get(id,()))
# Los slots son exclusivamente la representación de la ABI existente.
for id,u,d,cat in [('R','ohm',1.,'Pasivos'),('C','F',1e-6,'Pasivos'),('L','H',1e-3,'Pasivos'),('inercia','kgm2',.01,'Mecánica'),('friccion','Nms/rad',.001,'Mecánica')]:
    pars=[par({'inercia':'J','friccion':'B'}.get(id,id),d,u,0,0,estricto=id!='friccion')]
    if id in ('C','L','inercia'):pars.append(par('ic',0,'V' if id=='C' else 'A' if id=='L' else 'rad/s',1))
    agregar(id,id,cat,fisicos('rotacional' if cat=='Mecánica' else 'electrico'),pars,('i:{nombre}',) if id not in ('R','friccion') else ())
for id,dom,u in [('V','electrico','V'),('I','electrico','A'),('par','rotacional','Nm'),('velocidad','rotacional','rad/s'),('constante','senal','1')]:
    params=[par('valor',0,u,0),par('onda','dc',t='enum',op=('dc','seno_pico','seno_rms','escalon','pwl')),par('frecuencia',50,'Hz',1,0),par('fase',0,'rad',2),par('offset',0,u,3),par('despues',1,u),par('t0',0,'s',mi=0),par('a',[],t='vector',u='s'),par('b',[],t='vector',u=u)]
    agregar(id,id,'Fuentes',salida() if dom=='senal' else fisicos(dom)+entradas(1),params,('y:{nombre}',) if dom=='senal' else ('i:{nombre}',) if id in ('V','velocidad') else ())
for id in ['interruptor','diodo','scr','igbt_canal','mosfet','igbt']:
    agregar(id,id,'Semiconductores',fisicos()+(() if id=='diodo' else entradas(1)),[par('Ron',0,'ohm',0,0),par('Goff',0,'S',1,0),par('Vf',0,'V',2,0)],('i:{nombre}.canal','i:{nombre}.diodo') if id in ('mosfet','igbt') else ('i:{nombre}',),constructor='semiconductor' if id in ('mosfet','igbt') else 'basico')
agregar('shockley','Diodo Shockley','Semiconductores',fisicos(),[par('Is',1e-12,'A',0,0,estricto=True),par('N',1.,'1',1,0,estricto=True),par('VT',.02585,'V',2,0,estricto=True),par('Rs',0,'ohm',3,0)],('i:{nombre}',))
agregar('transformador','Transformador ideal','Pasivos',fisicos(nombres=('p1','n1','p2','n2')),[par('n',1,slot=0)],('i:{nombre}','i2:{nombre}'))
agregar('acopladas','Acoplamiento inductivo','Pasivos',(),[par('L1','',t='texto'),par('L2','',t='texto'),par('k',.9,mi=-1,ma=1,estricto=True)],constructor='acoplar')
agregar('eje','Eje elástico','Mecánica',fisicos('rotacional'),[par('k',1,'Nm/rad',0,0),par('c',0,'Nms/rad',1,0),par('theta0',0,'rad',2)],('i:{nombre}',))
for id,dom,u in [('amperimetro','electrico','A'),('voltimetro','electrico','V'),('sensor_velocidad','rotacional','rad/s'),('sensor_angulo','rotacional','rad')]:
    agregar(id,id,'Medidores',fisicos(dom)+salida(u),[par('ic',0,'rad',0)] if id=='sensor_angulo' else [],('y:{nombre}',))
for id,params,n,directo in [
 ('ganancia',[par('K',1,slot=0)],1,True),('suma',[par('pesos',[1]*8,t='vector')],8,True),('producto',[],2,True),
 ('integrador',[par('ic',0,slot=0)],1,False),('transferencia',[par('a',[1,1],t='vector'),par('b',[1],t='vector')],1,False),
 ('saturacion',[par('min',-1,slot=0),par('max',1,slot=1)],1,True),('comparador',[],2,True),
 ('pi',[par('Kp',0,slot=0),par('Ki',0,slot=1),par('Kaw',0,slot=2,mi=0),par('min',-1,slot=3),par('max',1,slot=4),par('ic',0,slot=5)],4,False),
 ('integrador_discreto',[par('ic',0,slot=0),par('metodo',0,slot=1,t='entero',mi=0,ma=2)],1,False),
 ('transferencia_discreta',[par('a',[1],t='vector'),par('b',[1],t='vector')],1,False),('zoh',[par('ic',0,slot=0)],1,False),('retardo',[par('muestras',1,slot=0,t='entero',mi=1),par('ic',0,slot=1)],1,False),
 ('pwm',[par('centrado',0,slot=0,t='entero',mi=0,ma=1)],1,False),('tiempo_muerto',[par('tiempo',0,'s',0,0)],1,False),
 ('clarke',[par('indice',0,slot=0,t='entero',mi=0,ma=2)],3,True),('park',[par('indice',0,slot=0,t='entero',mi=0,ma=2),par('angulo',0,'rad',1)],4,True),('inversa_park',[par('indice',0,slot=0,t='entero',mi=0,ma=2),par('angulo',0,'rad',1)],4,True),
 ('modulador_trifasico',[par('indice',0,slot=0,t='entero',mi=0,ma=2),par('Vdc',1,'V',1,0,estricto=True)],4,True),
 ('pll',[par('omega_nominal',314.159,'rad/s',0),par('Kp',1,slot=1),par('Ki',1,slot=2),par('vmin',.001,'V',3,0),par('omega_min',0,'rad/s',4),par('omega_max',1000,'rad/s',5),par('theta0',0,'rad',6),par('indice',0,slot=7,t='entero',mi=0,ma=1)],3,False)]:
    if id in ('pi','integrador_discreto','transferencia_discreta','zoh','retardo','pwm','pll'):params +=[par('Ts',1e-4,'s',mi=0,estricto=True),par('origen',0,'s',mi=0)]
    agregar(id,id,'Control',entradas(n)+salida(),params,('y:{nombre}',),directo=directo)
agregar('pr','Regulador PR','Control',entradas(1)+salida(),[par('Kp',1),par('Kr',1),par('omega0',314.159,'rad/s',mi=0),par('ancho',1,'rad/s',mi=0,estricto=True)],('y:{nombre}',),constructor='pr')
for id in ['ventilador','coulomb']:
    agregar(id,id,'Mecánica',fisicos('rotacional'),[par('k',0,'Nms2/rad2' if id=='ventilador' else 'Nm',mi=0),par('epsilon',.01,'rad/s',mi=0,estricto=True)],constructor='carga')
agregar('reductor','Reductor ideal','Mecánica',fisicos('rotacional',('p1','n1','p2','n2')),[par('relacion',1)],constructor='reductor')
CANALES='par velocidad angulo_electrico id iq ia ib ic energia perdidas psi_d psi_q'.split()
M_UNIDADES=dict(par='Nm',velocidad='rad/s',angulo_electrico='rad',id='A',iq='A',ia='A',ib='A',ic='A',energia='J',perdidas='W',psi_d='Wb',psi_q='Wb')
for id in ['dc_fija','dc_campo','pmsm','induccion','sincrona','bldc']:
    phys=[]
    if id.startswith('dc'):phys +=list(fisicos(nombres=('p','n')))
    else:phys +=[Puerto(n,posicion=(20*j-20,-40)) for j,n in enumerate('abc')]
    if id in ('dc_campo','sincrona'):phys +=[Puerto('fp',posicion=(-20,-40)),Puerto('fn',posicion=(20,-40))] if id=='dc_campo' else list(fisicos(nombres=('fp','fn')))
    if id in ('pmsm','bldc'):phys.append(Puerto('n',posicion=(40,-40),condicion='neutro'))
    if id=='induccion':phys +=[Puerto('r'+n,posicion=(20*j-20,-60),condicion='rotor_bobinado') for j,n in enumerate('abc')]
    phys +=[Puerto('w','rotacional',posicion=(-40,30)),Puerto('ref','rotacional',posicion=(-40,50))]
    channels=CANALES+(['hall_a','hall_b','hall_c'] if id=='bldc' else [])
    phys +=[Puerto(n,'senal','salida',(60,10*j),False,M_UNIDADES.get(n,'1')) for j,n in enumerate(channels)]
    params=[par('R',1,'ohm',mi=0),par('pares_polos',2,t='entero',mi=1),par('Ld',.01,'H',mi=0,estricto=True),par('Lq',.01,'H',mi=0,estricto=True),par('L0',.01,'H',mi=0,estricto=True),par('psi_m',.1,'Wb'),par('Rr',1,'ohm',mi=0),par('Lr',.11,'H',mi=0,estricto=True),par('Lm',.1,'H',mi=0,estricto=True),par('Rf',1,'ohm',mi=0),par('Lf',1,'H',mi=0,estricto=True),par('Laf',.1,'H'),par('omega_marco',0,'rad/s'),par('theta0',0,'rad'),par('marco','estacionario',t='enum',op=('estacionario','rotor','sincrono')),par('forma','trapezoidal',t='enum',op=('trapezoidal','sinusoidal')),par('neutro',0,t='entero',mi=0,ma=1),par('cero',0,t='entero',mi=0,ma=1),par('rotor_bobinado',0,t='entero',mi=0,ma=1),par('ideal',False,t='booleano'),par('ic_abc',[0,0,0],t='vector'),par('ic_rotor',[0,0,0],t='vector'),par('ic_campo',0,'A'),par('ic_amortiguadores',[0,0,0],t='vector')]
    if id=='sincrona':params +=[par('inductancias',[[.02,0,.05,.004,0],[0,.015,0,0,.002],[.075,0,1,0,0],[.006,0,0,.003,0],[0,.003,0,0,.003]],t='matriz'),par('resistencias',[.5,.5,2,2,2],t='vector')]
    if id=='induccion':params=[Parametro(**{**asdict(x),'defecto':.11}) if x.nombre=='Ld' else x for x in params]
    agregar(id,id,'Máquinas',phys,params,tuple('y:{nombre}.'+n for n in channels),constructor='maquina',directo=False)
for id in ['sensor_maquina','hall']:
    agregar(id,id,'Medidores',salida(),[par('maquina','',t='texto'),par('canal','velocidad' if id=='sensor_maquina' else 'hall_a',t='texto')],('y:{nombre}',),constructor='sensor')
agregar('externo','Descriptor lineal externo','Extensiones',fisicos(nombres=('p0','p1')),[par('dominios',['electrico','electrico'],t='lista_texto'),par('E',[[0,0],[0,0]],t='matriz'),par('K',[[1,-1],[-1,1]],t='matriz'),par('b',[0,0],t='vector'),par('diferenciales',[],t='vector'),par('ic',[],t='vector')],constructor='externo')
for id,dom in [('tierra','electrico'),('referencia_rotacional','rotacional')]:agregar(id,id,'Referencias',(Puerto('p',dom,posicion=(0,0)),),[],constructor='referencia')

agregar('osciloscopio','Osciloscopio','Medidores',entradas(4),[],constructor='scope',directo=False)

def obtener(tipo):
    """Devuelve una definición; rechaza tipos ajenos al catálogo."""
    if not isinstance(tipo,str):raise ValueError('tipo: se requiere cadena de catálogo')
    try:return CATALOGO[tipo]
    except KeyError:raise ValueError('Tipo de componente desconocido: '+str(tipo)) from None

def generar_documentacion(ruta):
    """Genera Markdown desde las mismas definiciones usadas por el compilador."""
    from pathlib import Path
    lines=['# Catálogo de componentes','', 'Generado por kapsim.catalogo. Cuadrícula de símbolos: 10 unidades. Parámetros y estados usan SI.','']
    for d in CATALOGO.values():
        lines +=['## '+d.identificador+' — '+d.nombre,'','Categoría: '+d.categoria+'. Constructor: '+d.constructor+'.','', '| Puerto | Dominio | Dirección | Posición |','|---|---|---|---|']
        lines +=[f'| {q.nombre} | {q.dominio} | {q.direccion} | {q.posicion} |' for q in d.puertos]
        lines +=['','| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |','|---|---|---|---|---|---|']
        lines +=[f'| {p.nombre} | {p.tipo} | {p.unidad} | {p.defecto} | {p.minimo} .. {p.maximo} | {p.expresion} |' for p in d.parametros]
        lines +=['','Medibles: '+(', '.join(d.medibles) or 'Sin columna propia; utilice potenciales de red o medidores'), '']
    Path(ruta).write_text('\n'.join(lines),'utf-8')


def actualizar_esquema(ruta):
    """Actualiza el enum de tipos desde la única fuente de verdad del catálogo."""
    from pathlib import Path
    p=Path(ruta);d=json.loads(p.read_text('utf-8'));d['properties']['componentes']['items']['properties']['tipo']['enum']=list(CATALOGO)
    panel=d['properties']['osciloscopios']['items']['properties']
    for clave in ('cursores','rango_t','rango_y'):panel[clave]={'type':'array','minItems':2,'maxItems':2,'items':{'type':'number'}}
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf-8')

# Bloques estructurales: se eliminan al aplanar, nunca se estampan en C.
agregar('subsistema','Subsistema','Jerarquía',(),[par('interfaz',[],t='interfaz'),par('mascara',{},t='mascara')],constructor='subsistema',directo=False)
agregar('puerto_subsistema','Puerto de subsistema','Jerarquía',(),[par('dominio','senal',t='enum',op=('electrico','rotacional','senal')),par('direccion','salida',t='enum',op=('entrada','salida','bidireccional')),par('nombre_externo','',t='texto')],constructor='interfaz',directo=False)
agregar('goto','Goto · enviar señal','Jerarquía',entradas(1),[par('etiqueta','senal',t='texto'),par('alcance','local',t='enum',op=('local','global'))],constructor='etiqueta',directo=False)
agregar('from','From · recibir señal','Jerarquía',salida(),[par('etiqueta','senal',t='texto'),par('alcance','local',t='enum',op=('local','global'))],constructor='etiqueta',directo=False)
