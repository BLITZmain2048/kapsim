"""Adaptadores del catálogo hacia la ABI C99; no dependen de Qt."""
from . import obtener,CANALES
from ..modelo.documento import validar

def compilar_tipo(d,circuito,c,p,nodos,contexto):
    """Construye un componente validado. Las señales se conectan en una segunda pasada."""
    k=d.constructor;n=c.nombre
    if k in ('referencia','acoplar','sensor','scope'):return None
    if k=='pr':return circuito.pr(n,None,p['Kp'],p['Kr'],p['omega0'],p['ancho'])
    if k=='externo':return circuito.modelo(n,nodos,p['dominios'],p['E'],p['K'],p['b'],p['diferenciales'],p['ic'] or None)
    if k=='basico':
        slots={q.slot:p[q.nombre] for q in d.parametros if q.slot is not None}
        valores=[slots.get(i,0.) for i in range(max(slots,default=-1)+1)]
        if c.tipo=='suma':valores=p['pesos']
        if 'onda' in p and p['onda']=='escalon':valores=[p['valor'],p['despues'],p['t0']]
        return circuito.agregar(c.tipo,n,nodos,p=valores,onda=p.get('onda','dc'),periodo=p.get('Ts',0.),origen=p.get('origen',0.),a=p.get('a',[]),b=p.get('b',[]))
    if k=='maquina':
        return circuito.maquina(c.tipo,n,nodos,**p)
    if k=='semiconductor':return circuito.semiconductor(c.tipo,n,*nodos,None,ron=p['Ron'],goff=p['Goff'],vf=p['Vf'])
    if k=='carga':return circuito.carga_rotacional(n,*nodos,tipo=c.tipo,k=p['k'],epsilon=p['epsilon'])
    if k=='reductor':return circuito.reductor(n,nodos,p['relacion'])
    raise ValueError('Constructor desconocido: '+k)

def compilar(doc):
    """Valida y compila el documento completo; libera el circuito ante cualquier error."""
    from .._motor import Circuito
    from ..modelo.jerarquia import aplanar
    doc=aplanar(doc)
    ps,nets,mapa=validar(doc);motor=Circuito();handles={};componentes={c.nombre:c for c in doc.componentes}
    try:
        for net in nets:
            if net['dominio']!='senal':motor.nodo(net['nombre'],net['dominio'],net['referencia'])
        for c in doc.componentes:
            d=obtener(c.tipo);nodos=[mapa[c.id+'.'+q.nombre]['nombre'] for q in d.puertos_activos(ps[c.id]) if q.dominio!='senal']
            handles[c.id]=d.compilar(motor,c,ps[c.id],nodos,handles)
        for c in doc.componentes:
            p=ps[c.id];d=obtener(c.tipo)
            if d.constructor=='acoplar':motor.acoplar(p['L1'],p['L2'],p['k'])
            if d.constructor=='sensor':
                if p['maquina'] not in componentes:raise ValueError(c.nombre+': máquina inexistente '+p['maquina'])
                maquina=handles[componentes[p['maquina']].id]
                if p['canal'] not in maquina.canales:raise ValueError(c.nombre+': canal de máquina inexistente')
                ix=(CANALES+['hall_a','hall_b','hall_c']).index(p['canal'])
                handles[c.id]=motor.agregar(c.tipo,c.nombre,p=[ix,maquina.id])
        for net in nets:
            if net['dominio']!='senal' or not net['driver']:continue
            origen,puerto=net['driver'];h=handles[origen.id]
            salida=h.senal(puerto.nombre) if obtener(origen.tipo).constructor=='maquina' else h
            for destino,q in net['puertos']:
                if q.direccion=='entrada' and obtener(destino.tipo).constructor!='scope':motor.conectar(salida,handles[destino.id],int(q.nombre[1:]))
        motor.compilar()
        return motor
    except BaseException:
        motor.cerrar();raise
