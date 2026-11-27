"""Importación segura de texto .ksim y exportación de su subconjunto representable."""
from pathlib import Path
import re,math
from . import Modelo
from .documento import validar
from ..catalogo import obtener

_UNIDADES={'','V','A','ohm','F','H','s','Hz','rad','rad/s','Nm','kgm2','Nms/rad','Nm/rad','S','K','Vs','Wb','V/(rad/s)','Nms2/rad2'}
def numero(s,unidad=None):
    m=re.fullmatch(r'([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(.*)',s)
    if not m:raise ValueError('Número o unidad no admitidos: '+s)
    v=float(m[1]);u=m[2]
    sufijo=u
    if u not in _UNIDADES:
        if not u or u[0] not in 'pnumkMG' or u[1:] not in _UNIDADES:raise ValueError('Unidad no admitida: '+u)
        v*=dict(p=1e-12,n=1e-9,u=1e-6,m=1e-3,k=1e3,M=1e6,G=1e9)[u[0]]
    if unidad and unidad!='1' and sufijo:
        if sufijo not in _UNIDADES:sufijo=sufijo[1:]
        if sufijo!=unidad:raise ValueError('Unidad incompatible: se esperaba '+unidad)
    if not math.isfinite(v):raise ValueError('Número no finito')
    return v

def parametros_abi(tipo,p=(),onda='dc',periodo=0,origen=0,a=(),b=()):
    """Traduce slots de la ABI a nombres declarados, sin duplicar sus metadatos."""
    d=obtener(tipo);r={}
    for q in d.parametros:
        if q.slot is not None and q.slot<len(p):
            v=p[q.slot];r[q.nombre]=int(v) if q.tipo=='entero' else v
    if tipo=='suma':r['pesos']=list(p)+[1.]*(8-len(p))
    if any(q.nombre=='onda' for q in d.parametros):
        r['onda']=onda
        if onda=='escalon':
            r['valor']=p[0] if p else 0;r['despues']=p[1] if len(p)>1 else 0;r['t0']=p[2] if len(p)>2 else 0
            r.pop('frecuencia',None);r.pop('fase',None)
    if any(q.nombre=='Ts' for q in d.parametros):
        if periodo:r['Ts']=periodo
        r['origen']=origen
    if a:r['a']=list(a)
    if b:r['b']=list(b)
    return r

def etiquetar_redes(modelo,nodos,conexiones):
    """Conserva nombres y orden de nodos; disposición por etiquetas de red."""
    for j,(nombre,dominio,referencia) in enumerate(nodos):
        extremos=conexiones.get(nombre,[])
        if not extremos:
            if not referencia:raise ValueError('Nodo sin componentes: '+nombre)
            pseudo='ref_'+str(j);modelo.agregar('tierra' if dominio=='electrico' else 'referencia_rotacional',pseudo,pos=(0,100*j));extremos=[pseudo+'.p']
        for extremo in extremos:modelo.etiqueta(nombre,extremo,dominio,referencia)

def importar(ruta):
    """Importa .ksim 1 sin ejecutar código y ubica los componentes en cuadrícula."""
    texto=Path(ruta).read_text('utf-8-sig')
    if len(texto)>4*1024*1024:raise ValueError('Netlist demasiado grande')
    m=Modelo();nodos=[];conexiones={};enlaces=[];version=False
    aliases={'ron':'Ron','goff':'Goff','vf':'Vf','is':'Is','vt':'VT','rs':'Rs','vdc':'Vdc','kp':'Kp','ki':'Ki','kaw':'Kaw','ts':'Ts','metodo_discreto':'metodo','indice':'indice','angulo':'angulo'}
    for ln,line in enumerate(texto.splitlines(),1):
        tok=line.split('#',1)[0].split()
        if not tok:continue
        try:
            if not version:
                if tok!=['ksim','1']:raise ValueError('Se esperaba ksim 1')
                version=True;continue
            if tok[0]=='nodo':nodos.append((tok[1],tok[2],len(tok)==4 and tok[3]=='referencia'));continue
            if tok[0]=='externo':
                params={};nn=[]
                for item in tok[2:]:
                    k,v=item.split('=',1)
                    if k=='nodos':nn=v.split(',')
                    else:params[k]=[numero(x) for x in v.split(',')]
                dominios=dict((n,d) for n,d,_ in nodos);params['dominios']=[dominios[n] for n in nn];n=len(nn)+len(params.get('diferenciales',[]))
                for k in ('E','K'):params[k]=[params[k][j*n:(j+1)*n] for j in range(n)]
                if any(x not in (0,1) for x in params.get('diferenciales',[])):raise ValueError('Indicador diferencial no entero')
                params['diferenciales']=[int(x) for x in params.get('diferenciales',[])]
                m.agregar('externo',tok[1],pos=(160*(len(m.documento.componentes)%8),160*(len(m.documento.componentes)//8)),**params)
                for j,nodo in enumerate(nn):conexiones.setdefault(nodo,[]).append(tok[1]+'.p'+str(j))
                continue
            if tok[0]=='conectar':enlaces.append((tok[1]+'.y',tok[2]+'.u'+tok[3]));continue
            if tok[0]=='salida':m.documento.osciloscopios.append({'nombre':'Salida','senales':tok[1:]});continue
            if tok[0]=='solver':
                cambios={'final':'tiempo_final','cache':'cache_max','evento_tol':'tolerancia_evento','atol_v':'atol_potencial','atol_i':'atol_flujo','atol_x':'atol_estado'}
                for kv in tok[1:]:
                    k,v=kv.split('=',1);k=cambios.get(k,k);m.documento.solver[k]=v if k=='metodo' else int(numero(v)) if k in ('adaptativo','cache_max','pasos_max') else numero(v)
                continue
            if tok[0]=='acoplar':m.agregar('acopladas','acoplamiento_'+str(len(m.documento.componentes)),L1=tok[1],L2=tok[2],k=numero(tok[3]));continue
            tipo,nombre=tok[:2];d=obtener(tipo);phys=[q for q in d.puertos if q.dominio!='senal'];nn=tok[2:2+len(phys)];params={};slots={}
            for kv in tok[2+len(phys):]:
                k,v=kv.split('=',1)
                if k.startswith('p') and k[1:].isdigit():slots[int(k[1:])]=numero(v);continue
                if k in ('a','b'):params[k]=[numero(x) for x in v.split(',')];continue
                if k=='onda':params[k]=v;continue
                if k in ('valor','antes','amplitud'):k={'R':'R','C':'C','L':'L','inercia':'J','friccion':'B','ganancia':'K'}.get(tipo,'valor')
                if k=='n' and tipo=='shockley':k='N'
                k=aliases.get(k,k)
                if k=='ic' and tipo=='zoh':k='ic'
                q=next((q for q in d.parametros if q.nombre==k),None)
                if q is None:raise ValueError('Parámetro no admitido: '+k)
                vv=numero(v,q.unidad);params[k]=int(vv) if q.tipo=='entero' else vv
            if tipo=='suma' and slots:
                pesos=[1.]*8
                for ix,v in slots.items():pesos[ix]=v
                params['pesos']=pesos
            else:
                for ix,v in slots.items():
                    q=next((q for q in d.parametros if q.slot==ix),None)
                    if q is None:raise ValueError('Slot sin representación declarativa')
                    params[q.nombre]=int(v) if q.tipo=='entero' else v
            j=len(m.documento.componentes);m.agregar(tipo,nombre,pos=(160*(j%6)+100,160*(j//6)+100),**params)
            for q,n in zip(phys,nn):conexiones.setdefault(n,[]).append(nombre+'.'+q.nombre)
        except (ValueError,IndexError) as e:raise ValueError(f'{ruta}:{ln}: {e}') from None
    if not version:raise ValueError('Netlist sin versión')
    etiquetar_redes(m,nodos,conexiones)
    for a,b in enlaces:m.conectar(a,b)
    m.documento.metadatos={'origen':Path(ruta).name,'disposicion':'Cuadrícula con etiquetas de red; cruces sin unión no conectan'}
    return m.validar()

def exportar(modelo,ruta):
    """Exporta a .ksim sin máquinas. Rechaza extensiones sin sintaxis C equivalente."""
    from .jerarquia import aplanar
    doc=aplanar(modelo.documento);ps,nodos,mapa=validar(doc);lineas=['ksim 1']
    if any(obtener(c.tipo).constructor=='maquina' for c in doc.componentes):raise ValueError('El formato .ksim no admite máquinas; utilice .kapsim')
    for n in nodos:
        if n['dominio']!='senal':lineas.append('nodo '+n['nombre']+' '+n['dominio']+(' referencia' if n['referencia'] else ''))
    for c in doc.componentes:
        d=obtener(c.tipo);p=ps[c.id]
        if d.constructor=='referencia':continue
        if d.constructor=='scope':continue
        if d.constructor=='acoplar':lineas.append(f"acoplar {p['L1']} {p['L2']} {p['k']:.17g}");continue
        ns=[mapa[c.id+'.'+q.nombre]['nombre'] for q in d.puertos_activos(p) if q.dominio!='senal']
        if d.constructor=='carga':
            lineas.append(' '.join([c.tipo,c.nombre]+ns+[f"k={p['k']:.17g}",f"epsilon={p['epsilon']:.17g}"]));continue
        if d.constructor=='reductor':
            lineas.append(' '.join(['reductor',c.nombre]+ns+[f"relacion={p['relacion']:.17g}"]));continue
        if d.constructor=='externo':
            items=['externo',c.nombre,'nodos='+','.join(ns)]
            for key in ('E','K','b','diferenciales','ic'):
                vec=[v for fila in p[key] for v in fila] if key in ('E','K') else p[key]
                if vec:items.append(key+'='+','.join(format(v,'.17g') for v in vec))
            lineas.append(' '.join(items));continue
        if d.constructor not in ('basico','semiconductor','pr'):raise ValueError(c.nombre+': el formato .ksim no representa '+c.tipo)
        tipo=c.tipo;slots={q.slot:p[q.nombre] for q in d.parametros if q.slot is not None}
        if tipo=='suma':slots=dict(enumerate(p['pesos']))
        if p.get('onda')=='escalon':slots={0:p['valor'],1:p['despues'],2:p['t0']}
        a,b=p.get('a',[]),p.get('b',[])
        if tipo=='pr':
            tipo='transferencia';a=[1,2*p['ancho'],p['omega0']**2];b=[p['Kp'],2*p['ancho']*(p['Kp']+p['Kr']),p['Kp']*p['omega0']**2]
        ns=[mapa[c.id+'.'+q.nombre]['nombre'] for q in d.puertos_activos(p) if q.dominio!='senal']
        items=[tipo,c.nombre]+ns+[f'p{i}={v:.17g}' for i,v in sorted(slots.items())]
        if 'onda' in p:items.append('onda='+p['onda'])
        if 'Ts' in p:items.extend([f"ts={p['Ts']:.17g}",f"origen={p['origen']:.17g}"])
        for key,vec in [('a',a),('b',b)]:
            if vec:items.append(key+'='+','.join(format(v,'.17g') for v in vec))
        lineas.append(' '.join(items))
    for n in nodos:
        if n['dominio']=='senal' and n['driver']:
            src,_=n['driver']
            for dst,q in n['puertos']:
                if q.direccion=='entrada' and obtener(dst.tipo).constructor!='scope':lineas.append(f'conectar {src.nombre} {dst.nombre} {q.nombre[1:]}')
    cambios={'tiempo_final':'final','cache_max':'cache','tolerancia_evento':'evento_tol','atol_potencial':'atol_v','atol_flujo':'atol_i','atol_estado':'atol_x'}
    if any(k.startswith('newton_') or k=='pasos_max' for k in doc.solver):raise ValueError('Opciones diagnósticas no representables en .ksim')
    lineas.append('solver '+' '.join(cambios.get(k,k)+'='+str(v) for k,v in doc.solver.items()))
    Path(ruta).write_text('\n'.join(lineas)+'\n','utf-8')
