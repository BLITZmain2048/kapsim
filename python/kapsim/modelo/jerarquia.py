"""Jerarquía v2: interfaces explícitas, alcance de etiquetas y aplanado determinista."""
import copy,re,uuid,math,math
from collections import Counter
from .documento import Documento,Componente,Cable,Union,Etiqueta,parametros,extraer_nodos,extremo_clave,posicion_puerto
from .documento import validar_etiqueta, validar_nombre
from .expresiones import Expresiones
from ..validacion import finito
from ..catalogo import obtener

ESTRUCTURALES={'subsistema','puerto_subsistema','goto','from'}

def validar_especial(c,p):
    if c.tipo=='subsistema':
        if not isinstance(c.contenido,(dict,Documento)):raise ValueError(c.nombre+': falta contenido de subsistema')
        if not isinstance(p['interfaz'],list) or len(p['interfaz'])>128:raise ValueError(c.nombre+': interfaz inválida')
        if not isinstance(p['mascara'],dict) or len(p['mascara'])>128:raise ValueError(c.nombre+': máscara inválida')
        if any(not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',str(k)) for k in p['mascara']):raise ValueError(c.nombre+': nombre de parámetro de máscara inválido')
        nombres=set()
        for q in p['interfaz']:
            if not isinstance(q,dict) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',str(q.get('nombre',''))) or q['nombre'] in nombres:raise ValueError(c.nombre+': nombre de puerto inválido o duplicado')
            nombres.add(q['nombre'])
            if q.get('dominio') not in ('electrico','rotacional','senal') or q.get('direccion') not in ('entrada','salida','bidireccional'):raise ValueError(c.nombre+'.'+q['nombre']+': dominio/dirección inválidos')
            xy=q.get('posicion')
            if not isinstance(xy,list) or len(xy)!=2 or any(not finito(x) or abs(x)>1e5 for x in xy):raise ValueError(c.nombre+': posición de puerto inválida')
            if not isinstance(q.get('interno'),str):raise ValueError(c.nombre+': frontera sin identificador interno')
            if q['dominio']!='senal' and q['direccion']!='bidireccional':raise ValueError(c.nombre+': puerto físico requiere dirección bidireccional')
            if not isinstance(q.get('posicion'),list) or len(q['posicion'])!=2 or any(not finito(x) for x in q['posicion']):raise ValueError(c.nombre+': posición de puerto inválida')
            if not isinstance(q.get('interno'),str):raise ValueError(c.nombre+': falta puerto interno')
        if not isinstance(p['mascara'],dict):raise ValueError(c.nombre+': máscara debe ser objeto de variables')
    if c.tipo in ('goto','from') and not re.fullmatch(r'[\w.-]{1,40}',p['etiqueta']):raise ValueError(c.nombre+': etiqueta inválida')

def jerarquico(doc):return any(c.tipo in ESTRUCTURALES for c in doc.componentes)

# --- mejora/osciloscopio ---
def resolver_sonda(senal, nombres, nodos):
    """Traduce el nombre base y conserva el sufijo de canal o de estado."""
    if senal.startswith('v:'):
        return 'v:' + nodos.get(senal[2:],senal[2:])
    m = re.fullmatch(r'(y:|i2?:|[xzw]:|[viwT]@)(.+)',senal)
    if m:
        prefijo, nombre = m.groups()
        cortes = [len(nombre),*(i for i in range(len(nombre)-1,0,-1) if nombre[i] in '.:')]
        for i in cortes:
            destino = nombres.get(nombre[:i])
            if destino is not None:
                return prefijo + destino + nombre[i:]
    return senal


def aplanar(doc, *, origen_paneles=None):
# --- fin mejora/osciloscopio ---
    """Elimina bloques estructurales sin introducir estados ni cambiar orden original.

    Las etiquetas locales se prefijan con la ruta. Las globales conectan niveles.
    Una máscara aporta variables seguras al contenido, nunca código Python.
    """
    if not jerarquico(doc):return copy.deepcopy(doc)
    salida=Documento(solver=copy.deepcopy(doc.solver),metadatos=copy.deepcopy(doc.metadatos))
    paneles, alias_nodos = [], {}
    hojas=[];todos_ids=set();gotos={};froms=[];rangos=doc.metadatos.get('_orden_compilacion',[]);orden_et=doc.metadatos.get('_orden_etiquetas',[]);etiquetas_ordenadas=[];total=[0]
    uniones_enlace = {}
    def recorrer(actual,ruta,heredadas,interfaces=None,ruta_ids=()):
        if len(ruta_ids)>16:raise ValueError('Jerarquía supera 16 niveles')
        total[0]+=len(actual.componentes)
        if total[0]>4096:raise ValueError('Jerarquía supera 4096 componentes')
        variables=dict(heredadas);variables.update(actual.variables);ev=Expresiones(variables)
        valores={k:ev.variable(k) for k in variables}
        pref='.'.join(ruta);ps={c.id:parametros(c,ev) for c in actual.componentes}
        reemplazos={}
        for c in actual.componentes:
            validar_nombre(c.nombre, 'Nombre de componente')
            if c.id in todos_ids:raise ValueError('ID repetido entre niveles: '+c.id)
            todos_ids.add(c.id)
            if c.tipo=='subsistema':
                for q in ps[c.id]['interfaz']:
                    clave=c.id+'.'+q['nombre'];u='if_'+c.id+'_'+q['nombre'];reemplazos[clave]={'union':u};salida.uniones.append(Union(u))
            elif c.tipo=='puerto_subsistema':
                if interfaces is None or c.id not in interfaces:raise ValueError(c.nombre+': puerto de frontera huérfano')
                q,ext=interfaces[c.id]
                if ps[c.id]['dominio']!=q['dominio'] or ps[c.id]['direccion']!=({'entrada':'salida','salida':'entrada'}.get(q['direccion'],'bidireccional')):raise ValueError(c.nombre+': interfaz incompatible')
                reemplazos[c.id+'.p']=ext
            elif c.tipo in ('goto','from'):
                p = ps[c.id]
                alcance, etiqueta = p['alcance'], p['etiqueta']
                tag = (alcance, ruta_ids if alcance == 'local' else None, etiqueta)
                if tag not in uniones_enlace:
                    union = 'tag_' + uuid.uuid5(uuid.NAMESPACE_URL, repr(tag)).hex
                    uniones_enlace[tag] = union
                    salida.uniones.append(Union(union))
                reemplazos[c.id + ('.u0' if c.tipo == 'goto' else '.y')] = {'union': uniones_enlace[tag]}
                nombre = '/'.join([*ruta, c.nombre])
                if c.tipo == 'goto':
                    if tag in gotos:
                        raise ValueError(f'{nombre}: Goto duplicado {alcance} {etiqueta} (emisor {gotos[tag]})')
                    gotos[tag] = nombre
                else:
                    froms.append((tag, nombre))
            else:
                cc=copy.deepcopy(c);cc.parametros=ps[c.id];hojas.append((cc,pref,ruta_ids))
        def extremo(e):return copy.deepcopy(reemplazos.get(extremo_clave(e),e))
        salida.uniones.extend(copy.deepcopy(actual.uniones))
        for w in actual.cables:
            ww=copy.deepcopy(w);ww.desde=extremo(w.desde);ww.hasta=extremo(w.hasta);salida.cables.append(ww)
        for i,l in enumerate(actual.etiquetas):
            validar_etiqueta(l)
            ll=copy.deepcopy(l);ll.extremo=extremo(l.extremo)
            if ll.alcance=='local' and pref:
                ll.nombre=pref+'.'+ll.nombre
                validar_etiqueta(ll)
            etiquetas_ordenadas.append((getattr(l,'id','') or (pref+':'+str(i)),ll))
            # --- mejora/osciloscopio ---
            if ruta_ids and l.dominio!='senal':
                alias_nodos.setdefault(ruta_ids,{})[l.nombre]=ll.extremo
        paneles.extend((ruta_ids,p) for p in actual.osciloscopios)
        # --- fin mejora/osciloscopio ---
        for c in actual.componentes:
            if c.tipo!='subsistema':continue
            p=ps[c.id];hijo=Documento.desde_dict(c.contenido.a_dict() if isinstance(c.contenido,Documento) else c.contenido);inter={}
            for q in p['interfaz']:
                proxy=next((x for x in hijo.componentes if x.id==q['interno'] and x.tipo=='puerto_subsistema'),None)
                if proxy is None:raise ValueError(c.nombre+'.'+q['nombre']+': no existe puerto interno')
                inter[q['interno']]=(q,reemplazos[c.id+'.'+q['nombre']])
            env=dict(valores);mascara=Expresiones({**env,**hijo.variables,**p['mascara']})
            hijo.variables.update({k:mascara.variable(k) for k in p['mascara']})
            recorrer(hijo,ruta+[c.nombre],env,inter,ruta_ids+(c.id,))
    recorrer(doc,[],{})
    for tag,n in froms:
        if tag not in gotos:
            alcance, _, etiqueta = tag
            raise ValueError(f'{n}: From sin Goto {alcance} para la etiqueta {etiqueta!r}')
    receptores={tag for tag,_ in froms}
    for tag,n in gotos.items():
        if tag not in receptores:
            alcance, _, etiqueta = tag
            raise ValueError(f'{n}: Goto sin From {alcance} para la etiqueta {etiqueta!r}')
    cuentas=Counter(c.nombre for c,_,_ in hojas);renombres={}
    for c,pref,ruta_ids in hojas:
        anterior=c.nombre
        if cuentas[anterior]>1:
            c.nombre=(pref+'.'+anterior).strip('.')
            validar_nombre(c.nombre, 'Nombre de componente expandido')
        renombres[ruta_ids,anterior]=c.nombre;salida.componentes.append(c)
    for c,pref,ruta_ids in hojas:
        for clave in ('L1','L2','maquina'):
            if clave in c.parametros:
                alcance=ruta_ids
                while (alcance,c.parametros[clave]) not in renombres and alcance:alcance=alcance[:-1]
                c.parametros[clave]=renombres.get((alcance,c.parametros[clave]),c.parametros[clave])
    prioridad={id:j for j,id in enumerate(rangos)}
    salida.componentes.sort(key=lambda c:prioridad.get(c.id,len(prioridad)))
    pe={id:j for j,id in enumerate(orden_et)}
    etiquetas_ordenadas.sort(key=lambda x:pe.get(x[0],len(pe)))
    salida.etiquetas=[l for _,l in etiquetas_ordenadas]
    usados={e['union'] for w in salida.cables for e in (w.desde,w.hasta) if 'union' in e}|{l.extremo['union'] for l in salida.etiquetas if 'union' in l.extremo}
    salida.uniones=[u for u in salida.uniones if u.id in usados]
    # Un From nunca puede convertir una entrada sin conductor en cero silencioso.
    # --- mejora/osciloscopio ---
    tiene_paneles_locales=any(ruta for ruta,_ in paneles)
    if gotos or (tiene_paneles_locales and alias_nodos):
        ps={c.id:parametros(c,Expresiones({})) for c in salida.componentes};_,mapa=extraer_nodos(salida,ps)
    if gotos:
        for tag,n in gotos.items():
            u = 'union:' + uniones_enlace[tag]
            if u in mapa and not mapa[u]['driver']:
                alcance, _, etiqueta = tag
                raise ValueError(f'{n}: Goto sin origen de señal {alcance} para la etiqueta {etiqueta!r}')
    nombres_por_nivel={}
    if tiene_paneles_locales:
        for (ruta,nombre),final in renombres.items():
            nombres_por_nivel.setdefault(ruta,{})[nombre]=final
    for ruta,p in paneles:
        panel=copy.deepcopy(p)
        origen=None
        if ruta and isinstance(panel,dict) and isinstance(panel.get('senales'),list):
            nombres=nombres_por_nivel.get(ruta,{})
            nodos={n:mapa[extremo_clave(e)]['nombre'] for n,e in alias_nodos.get(ruta,{}).items()}
            originales=panel['senales']
            panel['senales']=[resolver_sonda(s,nombres,nodos) if isinstance(s,str) else s for s in originales]
            if origen_paneles is not None:
                origen=dict(ruta=ruta,nombres={v:k for k,v in nombres.items()},
                            nodos={v:k for k,v in nodos.items()},
                            senales={s:o for s,o in zip(panel['senales'],originales) if isinstance(s,str)})
        salida.osciloscopios.append(panel)
        if origen_paneles is not None:
            origen_paneles.append(origen)
    # --- fin mejora/osciloscopio ---
    return salida

def agrupar(doc,ids,nombre='Subsistema',pos=None):
    """Agrupa componentes seleccionados y crea fronteras por red atravesada.

    Se conservan ids, orden de estampado y nombres de red para equivalencia exacta.
    Las etiquetas previas se hacen globales explícitas al cruzar el nuevo ámbito.
    """
    ids=set(ids);e=Expresiones(doc.variables);ps={c.id:parametros(c,e) for c in doc.componentes};nets,mapa=extraer_nodos(doc,ps)
    elegidos=[c for c in doc.componentes if c.id in ids]
    if not elegidos:raise ValueError('Seleccione componentes para agrupar')
    if any(c.nombre==nombre for c in doc.componentes):raise ValueError('Nombre de subsistema duplicado')
    doc.metadatos.setdefault('_orden_compilacion',[c.id for c in aplanar(doc).componentes])
    # Identificadores de etiquetas estables al mover entre niveles.
    for l in doc.etiquetas:
        if not l.id:l.id=uuid.uuid4().hex
    doc.metadatos.setdefault('_orden_etiquetas',[l.id for l in doc.etiquetas])
    sub=Documento();sub.componentes=elegidos
    if pos is None:pos=[round(sum(c.posicion[j] for c in elegidos)/len(elegidos)/10)*10 for j in (0,1)]
    sid=uuid.uuid4().hex;interfaz=[];reemplazo={}
    # Toda unión pertenece al lado que tenga al menos una hoja seleccionada.
    internas={u.id for u in doc.uniones if any(x.startswith(tuple(c.id+'.' for c in elegidos)) for x in mapa.get('union:'+u.id,{}).get('extremos',[]))}
    def dentro(x):return x.get('componente') in ids or x.get('union') in internas
    for net in nets:
        xs=[x for x in net['extremos'] if (x.split('.')[0] in ids if not x.startswith('union:') else x[6:] in internas)]
        ys=[x for x in net['extremos'] if x not in xs]
        if not xs or not ys:continue
        # Frontera única por red; cables de cruce conservan su orden original.
        j=len(interfaz);pn='p'+str(j);proxyid=uuid.uuid4().hex;dom=net['dominio'];driver=net['driver'];direccion='bidireccional' if dom!='senal' else ('salida' if driver and driver[0].id in ids else 'entrada')
        q={'nombre':pn,'dominio':dom,'direccion':direccion,'posicion':[-110 if direccion!='salida' else 110,20*(j%10)-80],'interno':proxyid}
        interfaz.append(q);sub.componentes.append(Componente(proxyid,'puerto_subsistema','Puerto_'+pn,{'dominio':dom,'direccion':{'entrada':'salida','salida':'entrada'}.get(direccion,direccion)},[-160,20*j]))
        for key in xs:reemplazo[key]=(q,{'componente':proxyid,'puerto':'p'})
    for lado in (-1,1):
        qs=[q for q in interfaz if (-1 if q['direccion']!='salida' else 1)==lado]
        for j,q in enumerate(qs):q['posicion']=[110*lado,30*j-15*(len(qs)-1)]
    sub.uniones=[u for u in doc.uniones if u.id in internas];doc.uniones=[u for u in doc.uniones if u.id not in internas]
    exteriores=[]
    for w in doc.cables:
        a,b=dentro(w.desde),dentro(w.hasta)
        if a and b:sub.cables.append(w)
        elif not a and not b:exteriores.append(w)
        else:
            interior=w.desde if a else w.hasta;clave=extremo_clave(interior);q,proxy=reemplazo[clave]
            viejo=copy.deepcopy(interior);nuevo={'componente':sid,'puerto':q['nombre']}
            if a:w.desde=nuevo
            else:w.hasta=nuevo
            exteriores.append(w);sub.cables.append(Cable(uuid.uuid4().hex,viejo,proxy))
    internas_et=[];externas_et=[]
    for l in doc.etiquetas:
        l.alcance='global'
        if dentro(l.extremo):internas_et.append(l)
        else:externas_et.append(l)
    # Redes conectadas sólo por etiquetas también necesitan un puerto visible.
    sub.etiquetas=internas_et;doc.etiquetas=externas_et;doc.cables=exteriores
    doc.componentes=[c for c in doc.componentes if c.id not in ids]
    c=Componente(sid,'subsistema',nombre,{'interfaz':interfaz,'mascara':{}},list(pos),contenido=sub.a_dict());doc.componentes.append(c)
    return sid

def desagrupar(doc,id):
    """Retira exactamente un nivel; las fronteras pasan a uniones explícitas."""
    c=next(c for c in doc.componentes if c.id==id)
    if c.tipo!='subsistema':raise ValueError('Seleccione un subsistema')
    hijo=Documento.desde_dict(c.contenido.a_dict() if isinstance(c.contenido,Documento) else c.contenido)
    p=parametros(c,Expresiones(doc.variables));reemplazos={}
    for q in p['interfaz']:
        u=Union(uuid.uuid4().hex,list(c.posicion));doc.uniones.append(u);ex={'union':u.id}
        reemplazos[c.id+'.'+q['nombre']]=ex;reemplazos[q['interno']+'.p']=ex
    def extremo(e):return copy.deepcopy(reemplazos.get(extremo_clave(e),e))
    for w in doc.cables+hijo.cables:w.desde=extremo(w.desde);w.hasta=extremo(w.hasta)
    for l in doc.etiquetas+hijo.etiquetas:l.extremo=extremo(l.extremo)
    ev=Expresiones({**doc.variables,**p['mascara'],**hijo.variables})
    presentes={x.nombre for x in doc.componentes if x.id!=id};renombres={}
    for x in hijo.componentes:
        if x.tipo=='puerto_subsistema':continue
        anterior=x.nombre
        if anterior in presentes:x.nombre=c.nombre+'.'+anterior
        presentes.add(x.nombre);renombres[anterior]=x.nombre;x.parametros=parametros(x,ev)
        if x.tipo in ('goto','from') and x.parametros['alcance']=='local':x.parametros.update(etiqueta=c.nombre+'_'+x.parametros['etiqueta'],alcance='global')
        if x.tipo=='subsistema':x.parametros['mascara']={**{k:ev.variable(k) for k in {**doc.variables,**p['mascara'],**hijo.variables}},**x.parametros['mascara']}
    for x in hijo.componentes:
        for k in ('L1','L2','maquina'):
            if x.parametros.get(k) in renombres:x.parametros[k]=renombres[x.parametros[k]]
    for l in hijo.etiquetas:
        if l.alcance=='local':l.nombre=c.nombre+'.'+l.nombre;l.alcance='global'
    doc.componentes=[x for x in doc.componentes if x.id!=id]+[x for x in hijo.componentes if x.tipo!='puerto_subsistema']
    doc.cables+=hijo.cables;doc.uniones+=hijo.uniones;doc.etiquetas+=hijo.etiquetas
    prioridad={x:i for i,x in enumerate(doc.metadatos.get('_orden_compilacion',[]))};doc.componentes.sort(key=lambda x:prioridad.get(x.id,len(prioridad)))
    orden={x:i for i,x in enumerate(doc.metadatos.get('_orden_etiquetas',[]))};doc.etiquetas.sort(key=lambda x:orden.get(x.id,len(orden)))


def renovar_ids_subsistema(c):
    """Duplica una jerarquía sin compartir identificadores de hojas ni fronteras."""
    if c.tipo!='subsistema':return
    hijos=Documento.desde_dict(c.contenido.a_dict() if isinstance(c.contenido,Documento) else c.contenido);mapa={}
    def inventario(d):
        for x in d.componentes+d.uniones+d.cables:
            mapa[x.id]=uuid.uuid4().hex
            if isinstance(x,Componente) and x.tipo=='subsistema':inventario(Documento.desde_dict(x.contenido.a_dict() if isinstance(x.contenido,Documento) else x.contenido))
        for l in d.etiquetas:
            if l.id:mapa[l.id]=uuid.uuid4().hex
    inventario(hijos)
    def interfaz(x):
        for q in x.parametros.get('interfaz',[]):q['interno']=mapa[q['interno']]
    def extremo(e):
        k='componente' if 'componente' in e else 'union';e[k]=mapa[e[k]]
    def actualizar(d):
        for x in d.componentes+d.uniones+d.cables:
            x.id=mapa[x.id]
            if isinstance(x,Componente) and x.tipo=='subsistema':
                interfaz(x);sub=Documento.desde_dict(x.contenido.a_dict() if isinstance(x.contenido,Documento) else x.contenido);actualizar(sub);x.contenido=sub.a_dict()
        for w in d.cables:extremo(w.desde);extremo(w.hasta)
        for l in d.etiquetas:
            extremo(l.extremo)
            if l.id:l.id=mapa[l.id]
        # --- mejora/osciloscopio ---
        for panel in d.osciloscopios:
            id_scope=panel.get('componente_scope')
            if id_scope in mapa:
                panel['componente_scope']=mapa[id_scope]
        # --- fin mejora/osciloscopio ---
        for clave in ('_orden_compilacion','_orden_etiquetas'):
            if clave in d.metadatos:d.metadatos[clave]=[mapa.get(v,v) for v in d.metadatos[clave]]
    interfaz(c);actualizar(hijos);c.contenido=hijos.a_dict()


def sincronizar_interfaces(doc,nivel=0):
    """Deriva interfaces externas de los puertos editables del contenido."""
    if nivel>16:raise ValueError('Máximo 16 niveles de subsistemas')
    for bloque in doc.componentes:
        if bloque.tipo!='subsistema':continue
        hijo=bloque.contenido if isinstance(bloque.contenido,Documento) else Documento.desde_dict(bloque.contenido);sincronizar_interfaces(hijo,nivel+1)
        anteriores=bloque.parametros.get('interfaz',[]);nuevos=[];cambios={}
        for proxy in hijo.componentes:
            if proxy.tipo!='puerto_subsistema':continue
            viejo=next((q for q in anteriores if q['interno']==proxy.id),None);p=parametros(proxy,Expresiones({}));nombre=p['nombre_externo'] or (viejo['nombre'] if viejo else proxy.nombre)
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',nombre):raise ValueError(proxy.nombre+': nombre externo de puerto inválido')
            direccion={'entrada':'salida','salida':'entrada','bidireccional':'bidireccional'}[p['direccion']]
            q=copy.deepcopy(viejo) if viejo else {'posicion':[-90 if direccion!='salida' else 90,30*len(nuevos)]}
            q.update(nombre=nombre,dominio=p['dominio'],direccion=direccion,interno=proxy.id);nuevos.append(q)
            if viejo:cambios[viejo['nombre']]=nombre
        eliminados={q['nombre'] for q in anteriores if q['interno'] not in {q['interno'] for q in nuevos}}
        def borrado(e):return e.get('componente')==bloque.id and e.get('puerto') in eliminados
        doc.cables=[w for w in doc.cables if not borrado(w.desde) and not borrado(w.hasta)];doc.etiquetas=[l for l in doc.etiquetas if not borrado(l.extremo)]
        for w in doc.cables:
            for e in (w.desde,w.hasta):
                if e.get('componente')==bloque.id:e['puerto']=cambios.get(e['puerto'],e['puerto'])
        for l in doc.etiquetas:
            if l.extremo.get('componente')==bloque.id:l.extremo['puerto']=cambios.get(l.extremo['puerto'],l.extremo['puerto'])
        bloque.parametros['interfaz']=nuevos;bloque.contenido=hijo.a_dict()
