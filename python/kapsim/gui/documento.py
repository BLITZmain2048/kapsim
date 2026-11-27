"""Edición transaccional del documento: cada gesto produce un comando deshacible."""
from pathlib import Path
import copy,json,uuid,re,os,math
from PySide6.QtCore import QObject,Signal,QSaveFile,QIODevice
from PySide6.QtGui import QUndoCommand,QUndoGroup,QUndoStack
from ..modelo import Modelo
from ..modelo.documento import Documento,Componente,Cable,Union,Etiqueta,parametros,posicion_puerto,validar,validar_rotulos
from ..modelo.expresiones import Expresiones
from ..catalogo import obtener
from ..validacion import finito
from .anotaciones import validar_anotaciones

PASO=10

def ajustar(x):return round(x/PASO)*PASO

def carpeta_local():
    actual=Path.cwd().resolve()
    for p in (actual,*actual.parents,*Path(__file__).resolve().parents):
        if (p/'02_trabajo/kapsim').is_dir():return p/'02_trabajo/fase4b'
    return actual/'datos_kapsim_gui'

def puertos(c,doc):
    try:p=parametros(c,Expresiones(getattr(doc,'_variables_contexto',doc.variables)))
    except ValueError:p={x.nombre:copy.deepcopy(x.defecto) for x in obtener(c.tipo).parametros};p.update({k:v for k,v in c.parametros.items() if k in ('neutro','rotor_bobinado') and type(v) is int})
    return obtener(c.tipo).puertos_activos(p)

def extremo_xy(doc,e):
    if 'union' in e:return list(next(u.posicion for u in doc.uniones if u.id==e['union']))
    c=next(c for c in doc.componentes if c.id==e['componente']);q=next(q for q in puertos(c,doc) if q.nombre==e['puerto'])
    return posicion_puerto(c,q)

def dominio_extremo(doc,e):
    if 'componente' in e:
        c=next(c for c in doc.componentes if c.id==e['componente'])
        return next(q.dominio for q in puertos(c,doc) if q.nombre==e['puerto'])
    vistos={e['union']};pendientes=[e['union']]
    while pendientes:
        u=pendientes.pop()
        for w in doc.cables:
            for a,b in ((w.desde,w.hasta),(w.hasta,w.desde)):
                if a.get('union')!=u:continue
                if 'componente' in b:return dominio_extremo(doc,b)
                if b['union'] not in vistos:vistos.add(b['union']);pendientes.append(b['union'])
    return None

def ruteo_extremos(puntos,a,b):
    """Mantiene la orientación y los quiebres, incluso tras colapsar un segmento."""
    ps=[]
    for p in puntos:
        p=list(p)
        if not ps or p!=ps[-1]:ps.append(p)
    j=1
    while j<len(ps)-1:
        x,y,z=ps[j-1:j+2]
        if x[0]==y[0]==z[0] or x[1]==y[1]==z[1]:ps.pop(j)
        else:j+=1
    if len(ps)<3:return [list(a),[b[0],a[1]],list(b)]
    if len(ps)==3:
        medio=[a[0],b[1]] if ps[0][0]==ps[1][0] else [b[0],a[1]]
        return [list(a),medio,list(b)]
    if ps[0][0]==ps[1][0]:ps[1][0]=a[0]
    else:ps[1][1]=a[1]
    if ps[-1][0]==ps[-2][0]:ps[-2][0]=b[0]
    else:ps[-2][1]=b[1]
    ps[0],ps[-1]=list(a),list(b);return ps

def mover_segmento(puntos,indice,pos):
    """Desplaza un tramo manteniendo puertos fijos y todos los ángulos rectos."""
    ps=copy.deepcopy(puntos);a,b=ps[indice:indice+2];horizontal=a[1]==b[1]
    aa=[a[0],ajustar(pos[1])] if horizontal else [ajustar(pos[0]),a[1]]
    bb=[b[0],ajustar(pos[1])] if horizontal else [ajustar(pos[0]),b[1]]
    antes=ps[:indice] if indice else [ps[0]];despues=ps[indice+2:] if indice+2<len(ps) else [ps[-1]]
    return antes+[aa,bb]+despues

def mover_vertice(puntos,indice,pos):
    """Mueve un quiebre e inserta los codos necesarios sin mover los extremos."""
    ps=copy.deepcopy(puntos);a,v,b=ps[indice-1:indice+2];p=[ajustar(x) for x in pos]
    q=[p[0],a[1]] if a[1]==v[1] else [a[0],p[1]]
    r=[b[0],p[1]] if b[1]==v[1] else [p[0],b[1]]
    return ps[:indice]+[q,p,r]+ps[indice+1:]

def reparar_cables(doc):
    for w in doc.cables:
        try:a,b=extremo_xy(doc,w.desde),extremo_xy(doc,w.hasta)
        except (StopIteration,KeyError):continue
        w.puntos=ruteo_extremos(w.puntos,a,b)

def validar_para_editor(doc):
    """Rechaza geometría insegura; permite borradores con parámetros por corregir."""
    if len(doc.componentes)>512 or len(doc.cables)>8192 or len(doc.uniones)>8192:raise ValueError('Documento demasiado grande para el editor')
    def punto(p):return isinstance(p,(list,tuple)) and len(p)==2 and all(finito(x) and abs(x)<=1e7 for x in p)
    if not isinstance(doc.metadatos,dict):raise ValueError('Metadatos inválidos')
    glifos=doc.metadatos.get('glifos',{})
    refs=doc.metadatos.get('referencias_visuales',{})
    if not isinstance(glifos,dict) or any(not isinstance(k,str) or not isinstance(v,str) or len(v)>40 for k,v in glifos.items()):raise ValueError('Glifos de vista inválidos')
    if not isinstance(refs,dict) or any(not isinstance(k,str) or not punto(v) for k,v in refs.items()):raise ValueError('Referencias visuales inválidas')
    grupos=doc.metadatos.get('grupos',[])
    if not isinstance(grupos,list) or len(grupos)>128 or any(not isinstance(g,dict) or not isinstance(g.get('texto'),str) or len(g['texto'])>256 or not punto(g.get('posicion')) for g in grupos):raise ValueError('Grupos visuales inválidos')
    anotaciones=doc.metadatos.get('anotaciones',[])
    validar_anotaciones(anotaciones,punto)
    ids=[a['id'] for a in anotaciones]
    for c in doc.componentes:
        if c.tipo=='subsistema':validar_para_editor(c.contenido if isinstance(c.contenido,Documento) else Documento.desde_dict(c.contenido))
        obtener(c.tipo);ids.append(c.id)
        if not isinstance(c.nombre,str):raise ValueError('Nombre de componente inválido')
        if type(c.rotacion) is not int or c.rotacion not in (0,90,180,270) or type(c.espejo) is not bool or not punto(c.posicion):raise ValueError(c.nombre+': geometría inválida')
        validar_rotulos(c)
    for u in doc.uniones:
        ids.append(u.id)
        if not punto(u.posicion):raise ValueError('Unión inválida')
    for w in doc.cables:
        ids.append(w.id)
        if not isinstance(w.puntos,list) or any(not punto(p) for p in w.puntos):raise ValueError('Cable inválido')
    if len(ids)!=len(set(ids)) or any(not isinstance(id,str) for id in ids):raise ValueError('Identificadores inválidos o duplicados')
    if any(e.dominio not in ('electrico','rotacional','senal') or not isinstance(e.nombre,str) for e in doc.etiquetas):raise ValueError('Dominio de etiqueta inválido')

def guardar_borrador(doc,ruta):
    """Guardado atómico, también de esquemas incompletos; nunca ejecuta el modelo."""
    data=json.dumps(doc.a_dict(),ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')
    f=QSaveFile(str(ruta))
    if not f.open(QIODevice.WriteOnly):raise OSError(f.errorString())
    if f.write(data)!=len(data) or not f.commit():raise OSError(f.errorString())

class Cambio(QUndoCommand):
    def __init__(self,sesion,texto,antes,despues):
        super().__init__(texto);self.sesion=sesion;self.estado=sesion.estado;self.antes=antes;self.despues=despues
    def aplicar(self,d):
        self.estado.raiz=Documento.desde_dict(copy.deepcopy(d))
        if self.sesion.estado is self.estado:
            self.sesion.asegurar_ruta();self.sesion.cambiado.emit()
    def redo(self):self.aplicar(self.despues)
    def undo(self):self.aplicar(self.antes)

class EstadoDocumento:
    def __init__(self, grupo):
        self.raiz=Documento()
        self.ruta=[]
        self.pila=QUndoStack(grupo)
        self.archivo=None
        self.id=uuid.uuid4().hex
        grupo.addStack(self.pila)

class Sesion(QObject):
    cambiado=Signal()
    aviso=Signal(str)
    def __init__(self,parent=None):
        super().__init__(parent)
        self.grupo=QUndoGroup(self)
        self.estado=EstadoDocumento(self.grupo)
        self.grupo.setActiveStack(self.estado.pila)
    @property
    def raiz(self):return self.estado.raiz
    @raiz.setter
    def raiz(self,valor):self.estado.raiz=valor
    @property
    def ruta(self):return self.estado.ruta
    @ruta.setter
    def ruta(self,valor):self.estado.ruta=valor
    @property
    def archivo(self):return self.estado.archivo
    @archivo.setter
    def archivo(self,valor):self.estado.archivo=valor
    @property
    def pila(self):return self.estado.pila
    def activar(self,estado):
        self.estado=estado
        self.asegurar_ruta()
        self.grupo.setActiveStack(estado.pila)
        self.cambiado.emit()
    @property
    def doc(self):
        d=self.en_ruta(self.raiz,self.ruta);d._variables_contexto=self.contexto();return d
    @doc.setter
    def doc(self,valor):
        if not self.ruta:self.raiz=valor
        else:
            padre=self.en_ruta(self.raiz,self.ruta[:-1]);next(c for c in padre.componentes if c.id==self.ruta[-1]).contenido=valor
    def en_ruta(self,raiz,ruta):
        actual=raiz
        for id in ruta:
            c=next(c for c in actual.componentes if c.id==id and c.tipo=='subsistema')
            if not isinstance(c.contenido,Documento):c.contenido=Documento.desde_dict(c.contenido)
            actual=c.contenido
        return actual
    def contexto(self,raiz=None):
        actual=raiz or self.raiz;env=dict(actual.variables)
        for j,id in enumerate(self.ruta):
            ev=Expresiones(env);env={k:ev.variable(k) for k in env};c=next(c for c in actual.componentes if c.id==id);actual=self.en_ruta(raiz or self.raiz,self.ruta[:j+1]);mascara=c.parametros.get('mascara',{});ev=Expresiones({**env,**actual.variables,**mascara});env={**env,**actual.variables,**{k:ev.variable(k) for k in mascara}}
        return env
    def asegurar_ruta(self):
        while self.ruta:
            try:self.en_ruta(self.raiz,self.ruta);break
            except (StopIteration,ValueError):self.ruta.pop()
    def navegar(self,ruta):
        self.en_ruta(self.raiz,ruta);self.ruta=list(ruta);self.cambiado.emit()
    def agrupar(self,ids,nombre='Subsistema'):
        from ..modelo.jerarquia import agrupar
        nuevos=[]
        self.editar('Agrupar en subsistema',lambda d:nuevos.append(agrupar(d,ids,nombre)))
        return nuevos[0]
    def desagrupar(self,id):
        from ..modelo.jerarquia import desagrupar
        self.editar('Desagrupar subsistema',lambda d:desagrupar(d,id))
    def editar(self,texto,funcion,*,raiz=False):
        antes=self.raiz.a_dict();candidato=Documento.desde_dict(copy.deepcopy(antes));activo=candidato if raiz else self.en_ruta(candidato,self.ruta);activo._variables_contexto=dict(candidato.variables) if raiz else self.contexto(candidato);funcion(activo)
        from ..modelo.jerarquia import sincronizar_interfaces
        sincronizar_interfaces(candidato);validar_para_editor(candidato);despues=candidato.a_dict()
        if antes!=despues:self.pila.push(Cambio(self,texto,antes,despues))
    def establecer(self,doc,archivo=None):
        validar_para_editor(doc)
        self.raiz=doc;self.ruta=[];self.archivo=Path(archivo) if archivo else None;self.pila.clear();self.pila.setClean();self.cambiado.emit()
    def nombre_unico(self,tipo,existentes=None):
        nombres=set(existentes or [c.nombre for c in self.doc.componentes]);prefijo=re.sub(r'[^A-Za-z0-9_]','',tipo) or 'C'
        prefijo={'tierra':'G','referencia_rotacional':'Ref','interruptor':'S','constante':'K'}.get(tipo,prefijo)
        j=1
        while prefijo+str(j) in nombres:j+=1
        return prefijo+str(j)
    def insertar(self,tipo,pos):
        id=uuid.uuid4().hex;nombre=self.nombre_unico(tipo);obtener(tipo)
        self.editar('Insertar '+nombre,lambda d:d.componentes.append(Componente(id,tipo,nombre,posicion=[ajustar(pos[0]),ajustar(pos[1])])))
        return id
    def mover(self,posiciones,*,texto='Mover selección',rejilla=True):
        def posicion(id):
            return [ajustar(x) for x in posiciones[id]] if rejilla else list(posiciones[id])
        def cambio(d):
            for c in d.componentes:
                if c.id in posiciones:c.posicion=posicion(c.id)
            for u in d.uniones:
                if u.id in posiciones:u.posicion=posicion(u.id)
            for a in d.metadatos.get('anotaciones',[]):
                if a['id'] in posiciones:a['posicion']=posicion(a['id'])
            reparar_cables(d)
        self.editar(texto,cambio)
    def mover_rotulo(self,id,clave,posicion):
        def cambio(d):
            c=next(c for c in d.componentes if c.id==id)
            if posicion is None:c.rotulos.pop(clave,None)
            else:c.rotulos[clave]=list(posicion)
        self.editar('Restablecer rótulo' if posicion is None else 'Mover rótulo',cambio)
    def anotar(self,nota):
        anotaciones=self.doc.metadatos.get('anotaciones',[])
        existe=any(a['id']==nota['id'] for a in anotaciones)
        def cambio(d):
            items=d.metadatos.setdefault('anotaciones',[])
            if existe:
                indice=next(i for i,a in enumerate(items) if a['id']==nota['id'])
                items[indice]=copy.deepcopy(nota)
            else:items.append(copy.deepcopy(nota))
        self.editar('Editar anotación' if existe else 'Insertar anotación',cambio)
    def transformar(self,ids,operacion):
        def cambio(d):
            for c in d.componentes:
                if c.id in ids:
                    if operacion=='rotar':c.rotacion=(c.rotacion+90)%360
                    else:c.espejo=not c.espejo
            reparar_cables(d)
        self.editar('Rotar selección' if operacion=='rotar' else 'Espejar selección',cambio)
    def borrar(self,ids):
        def cambio(d):
            d.componentes=[c for c in d.componentes if c.id not in ids];d.uniones=[u for u in d.uniones if u.id not in ids]
            d.cables=[w for w in d.cables if w.id not in ids and w.desde.get('componente') not in ids and w.hasta.get('componente') not in ids and w.desde.get('union') not in ids and w.hasta.get('union') not in ids]
            d.etiquetas=[e for i,e in enumerate(d.etiquetas) if 'etiqueta:'+str(i) not in ids and e.extremo.get('componente') not in ids and e.extremo.get('union') not in ids]
            if 'anotaciones' in d.metadatos:
                d.metadatos['anotaciones']=[a for a in d.metadatos['anotaciones'] if a['id'] not in ids]
        self.editar('Borrar selección',cambio)
    def propiedad(self,id,nombre,valor):
        if nombre=='nombre':
            self.renombrar(id,valor)
            return
        def cambio(d):
            c=next(c for c in d.componentes if c.id==id)
            c.parametros[nombre]=valor
            parametros(c,Expresiones(getattr(d,'_variables_contexto',d.variables)))
            reparar_cables(d)
        self.editar('Cambiar '+nombre,cambio)
    def renombrar(self,id,nuevo):
        from .referencias import renombrar_senales
        def cambio(raiz):
            d=self.en_ruta(raiz,self.ruta)
            c=next(c for c in d.componentes if c.id==id)
            if not re.fullmatch(r'[\w.-]+',nuevo) or len(nuevo.encode('utf-8'))>40 or any(x.nombre==nuevo and x.id!=id for x in d.componentes):
                raise ValueError('Nombre inválido o duplicado')
            if c.nombre==nuevo:
                return
            anterior=c.nombre
            renombrar_senales(raiz,c,nuevo)
            for otro in d.componentes:
                for k in ('L1','L2','maquina'):
                    if otro.parametros.get(k)==anterior:otro.parametros[k]=nuevo
            d._variables_contexto=self.contexto(raiz)
            reparar_cables(d)
        self.editar('Cambiar nombre',cambio,raiz=True)
    def conectar(self,a,b,puntos):
        def cambio(d):
            da,db=dominio_extremo(d,a),dominio_extremo(d,b)
            if da and db and da!=db:raise ValueError('No se puede conectar '+da+' con '+db)
            if a==b:raise ValueError('El cable debe conectar extremos distintos')
            d.cables.append(Cable(uuid.uuid4().hex,copy.deepcopy(a),copy.deepcopy(b),copy.deepcopy(puntos)));reparar_cables(d)
        self.editar('Conectar puertos',cambio)
    def editar_cable(self,id,puntos):
        def cambio(d):
            w=next(w for w in d.cables if w.id==id);w.puntos=copy.deepcopy(puntos)
            w.puntos=ruteo_extremos(w.puntos,extremo_xy(d,w.desde),extremo_xy(d,w.hasta))
        self.editar('Editar quiebres de cable',cambio)
    def derivar(self,a,id_cable,punto,puntos):
        """Divide un segmento y conecta la derivación dentro del mismo comando."""
        def cambio(d):
            w=next(w for w in d.cables if w.id==id_cable);dom=dominio_extremo(d,w.desde);da=dominio_extremo(d,a)
            if da and dom and da!=dom:raise ValueError('No se puede conectar '+da+' con '+dom)
            ps=w.puntos or [extremo_xy(d,w.desde),extremo_xy(d,w.hasta)]
            mejor=None
            for i,(x,y) in enumerate(zip(ps,ps[1:])):
                q=[x[0],min(max(punto[1],min(x[1],y[1])),max(x[1],y[1]))] if x[0]==y[0] else [min(max(punto[0],min(x[0],y[0])),max(x[0],y[0])),x[1]]
                distancia=(q[0]-punto[0])**2+(q[1]-punto[1])**2
                if mejor is None or distancia<mejor[0]:mejor=(distancia,i,q)
            _,i,q=mejor
            if q==ps[0]:b=w.desde
            elif q==ps[-1]:b=w.hasta
            else:
                u=Union(uuid.uuid4().hex,q);d.uniones.append(u);b={'union':u.id};final=w.hasta;w.hasta=b
                d.cables.append(Cable(uuid.uuid4().hex,copy.deepcopy(b),final,[q]+ps[i+1:]));w.puntos=ps[:i+1]+[q]
            d.cables.append(Cable(uuid.uuid4().hex,copy.deepcopy(a),copy.deepcopy(b),copy.deepcopy(puntos)));reparar_cables(d)
        self.editar('Crear unión y derivación',cambio)
    def etiquetar(self,e,nombre,dominio,referencia=False):
        if not re.fullmatch(r'[\w.-]{1,40}',nombre):raise ValueError('Etiqueta inválida')
        self.editar('Etiquetar nodo',lambda d:d.etiquetas.append(Etiqueta(nombre,copy.deepcopy(e),dominio,referencia)))
    def copiar(self,ids):
        d=self.doc.a_dict();cs=[c for c in d['componentes'] if c['id'] in ids];permitidos={c['id'] for c in cs};us={u['id'] for u in d['uniones'] if u['id'] in ids}
        # Incluir uniones interiores únicamente si ninguna rama sale de la selección.
        for u in d['uniones']:
            vecinos=[b for w in d['cables'] for a,b in ((w['desde'],w['hasta']),(w['hasta'],w['desde'])) if a.get('union')==u['id']]
            if vecinos and all(v.get('componente') in permitidos or v.get('union') in us for v in vecinos):us.add(u['id'])
        def dentro(e):return e.get('componente') in permitidos or e.get('union') in us
        datos={'componentes':cs,'uniones':[u for u in d['uniones'] if u['id'] in us],'cables':[w for w in d['cables'] if dentro(w['desde']) and dentro(w['hasta'])],'etiquetas':[e for e in d['etiquetas'] if dentro(e['extremo'])]}
        anotaciones=[a for a in d['metadatos'].get('anotaciones',[]) if a['id'] in ids]
        if anotaciones:datos['metadatos']={'anotaciones':anotaciones}
        return datos
    def pegar(self,datos,desplazamiento=(30,30)):
        if not isinstance(datos,dict) or len(datos.get('componentes',[]))>512:raise ValueError('Portapapeles de esquema inválido')
        validar_para_editor(Documento.desde_dict({'formato':'kapsim','version':1,**copy.deepcopy(datos)}))
        from .navegacion import etiquetas_globales
        globales_antes=etiquetas_globales(self.raiz)
        nuevos=[]
        def cambio(d):
            nombres={c.nombre for c in d.componentes};remap={};renombres={}
            for x in datos.get('componentes',[]):
                c=Componente(**copy.deepcopy(x));viejo=c.id;c.id=uuid.uuid4().hex;remap[viejo]=c.id;nuevo=self.nombre_unico(re.sub(r'\d+$','',c.nombre),nombres);nombres.add(nuevo);renombres[c.nombre]=nuevo;c.nombre=nuevo
                c.posicion=[ajustar(v+a) for v,a in zip(c.posicion,desplazamiento)]
                if c.tipo=='subsistema':
                    from ..modelo.jerarquia import renovar_ids_subsistema
                    renovar_ids_subsistema(c)
                d.componentes.append(c);nuevos.append(c.id)
            for c in d.componentes:
                if c.id in nuevos:
                    for k in ('L1','L2','maquina'):
                        if c.parametros.get(k) in renombres:c.parametros[k]=renombres[c.parametros[k]]
            for x in datos.get('uniones',[]):
                u=Union(**copy.deepcopy(x));viejo=u.id;u.id=uuid.uuid4().hex;remap[viejo]=u.id;u.posicion=[v+a for v,a in zip(u.posicion,desplazamiento)];d.uniones.append(u)
            def extremo(e):
                e=copy.deepcopy(e);k='componente' if 'componente' in e else 'union';e[k]=remap[e[k]];return e
            for x in datos.get('cables',[]):
                w=Cable(**copy.deepcopy(x));w.id=uuid.uuid4().hex;w.desde=extremo(w.desde);w.hasta=extremo(w.hasta);w.puntos=[[v+a for v,a in zip(p,desplazamiento)] for p in w.puntos];d.cables.append(w)
            for a in datos.get('metadatos',{}).get('anotaciones',[]):
                copia={**a,'id':uuid.uuid4().hex,'posicion':[x+y for x,y in zip(a['posicion'],desplazamiento)]}
                d.metadatos.setdefault('anotaciones',[]).append(copia)
                nuevos.append(copia['id'])
            etiquetas={e.nombre for e in d.etiquetas};mapa_labels={}
            for x in datos.get('etiquetas',[]):
                e=Etiqueta(**copy.deepcopy(x));e.extremo=extremo(e.extremo)
                if e.id:e.id=uuid.uuid4().hex
                if not e.referencia and e.alcance!='global':
                    anterior=e.nombre
                    if anterior not in mapa_labels:
                        j=2;n=anterior
                        while n in etiquetas:n=anterior+'_'+str(j);j+=1
                        mapa_labels[anterior]=n;etiquetas.add(n)
                    e.nombre=mapa_labels[anterior]
                d.etiquetas.append(e)
            reparar_cables(d)
        self.editar('Pegar selección',cambio)
        coincidencias=[f'{tipo} «{nombre}» ({dominio})'
                       for (tipo,dominio,nombre),lugares in etiquetas_globales(self.raiz).items()
                       if len(lugares)>max(1,len(globales_antes.get((tipo,dominio,nombre),())))]
        if coincidencias:
            self.aviso.emit('Revise las etiquetas globales de la copia · '+', '.join(coincidencias))
        return nuevos
    def problemas(self):
        errores=[]
        for c in self.doc.componentes:
            try:parametros(c,Expresiones(self.contexto()))
            except (ValueError,TypeError) as e:errores.append((str(e),c.id))
        usados=[]
        for w in self.doc.cables:usados.extend([w.desde,w.hasta])
        usados.extend(e.extremo for e in self.doc.etiquetas)
        for c in self.doc.componentes:
            if obtener(c.tipo).constructor=='referencia':continue
            for q in puertos(c,self.doc):
                if q.obligatorio and {'componente':c.id,'puerto':q.nombre} not in usados:
                    errores.append((c.nombre+'.'+q.nombre+': puerto sin conectar',c.id))
        try:validar(self.raiz)
        except (ValueError,TypeError,KeyError) as e:
            texto=str(e);c=next((c for c in self.doc.componentes if c.nombre+'.' in texto or c.nombre+':' in texto or c.id+'.' in texto),None)
            if c:texto=texto.replace(c.id+'.',c.nombre+'.')
            if texto not in [x[0] for x in errores]:errores.append((texto,c.id if c else None))
        return errores
