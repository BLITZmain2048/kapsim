"""Conserva los ejemplos originales y genera esquemas editables en cuadrícula."""
from pathlib import Path
import sys,ctypes as ct,copy,json
import numpy as np
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'python'));sys.path.insert(0,str(R/'examples/maquinas'))
from kapsim import Circuito
from kapsim.modelo import Modelo
from kapsim.modelo.netlist import importar,parametros_abi,etiquetar_redes
from kapsim.catalogo import obtener
from kapsim.maquinas import ConfigMaquina,TIPOS
from kapsim import _lib

class Captura(Circuito):
    """Intercepta el constructor existente; el JSON nunca conserva código Python."""
    def __init__(self):
        super().__init__();self.m=Modelo();self.ns=[];self.redes={};self.ids={};self.pendientes=[]
    def nodo(self,nombre,dominio='electrico',referencia=False):
        id=super().nodo(nombre,dominio,referencia);self.ns.append((nombre,dominio,referencia));return id
    def registrar(self,tipo,nombre,nodos,params):
        i=len(self.m.documento.componentes);self.m.agregar(tipo,nombre,pos=(160*(i%8)+80,160*(i//8)+80),**params)
        ps=obtener(tipo).puertos_activos(params)
        for nodo,q in zip(nodos,[q for q in ps if q.dominio!='senal']):self.redes.setdefault(nodo,[]).append(nombre+'.'+q.nombre)
    def agregar(self,tipo,nombre,nodos=(),p=(),entradas=(),onda='dc',periodo=0.,origen=0.,a=(),b=()):
        id=super().agregar(tipo,nombre,nodos,p,entradas,onda,periodo,origen,a,b)
        self.registrar(tipo,nombre,nodos,parametros_abi(tipo,p,onda,periodo,origen,a,b));self.ids[id]=nombre+'.y'
        for j,x in enumerate(entradas):
            if x is not None:self.pendientes.append((x,nombre+'.u'+str(j)))
        return id
    def conectar(self,origen,destino,puerto=0):
        super().conectar(origen,destino,puerto)
        dst=self.ids[self._id(destino)].rsplit('.',1)[0];self.pendientes.append((origen,dst+'.u'+str(puerto)))
    def maquina(self,tipo,nombre,nodos,**params):
        M=super().maquina(tipo,nombre,nodos,**params)
        # Defaults de la API C copiados al documento para reproducibilidad exacta.
        q=ConfigMaquina();_lib.ks_maquina_defecto(ct.byref(q),TIPOS[tipo]);d={}
        for k,t in ConfigMaquina._fields_:
            if k in ('tamano','tipo','orden','inductancias','resistencias'):continue
            v=getattr(q,k);d[k]=list(v) if k.startswith('ic_') and k!='ic_campo' else v
        d['marco']=['estacionario','rotor','sincrono'][d['marco']];d['forma']=['trapezoidal','sinusoidal'][d['forma']]
        params=dict(params)
        for x,y in [('La','Ld'),('Ke','psi_m')]:
            if x in params:params[y]=params.pop(x)
        d.update({k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in params.items()})
        self.registrar(tipo,nombre,nodos,d)
        for canal,id in M.canales.items():self.ids[id]=nombre+'.'+canal
        return M
    def finalizar(self):
        etiquetar_redes(self.m,self.ns,self.redes)
        for src,dst in self.pendientes:self.m.conectar(self.ids[self._id(src)],dst)
        return self.m.validar()

def principal():
    for p in (R/'examples').glob('*.ksim'):
        m=importar(p)
        if p.stem in ('buck','boost'):
            original=m.documento.solver['tiempo_final'];ajustado=float(np.nextafter(original,0.))
            m.documento.solver['tiempo_final']=ajustado
            m.documento.metadatos['ajuste_horizonte']={'solicitado_original':original,'usado':ajustado,'diferencia_s':ajustado-original,'motivo':'v0.3.3 aborta con el último paso sub-ULP a 40 ms; se conserva el original y se excluye solo ese ULP, sin modificar el núcleo'}
        m.guardar(p.with_suffix('.kapsim'))
    import accionamientos as a
    a.Circuito=Captura
    casos=[('arranque_induccion',a.arranque_induccion,2.5,50e-6),('pmsm_foc',a.pmsm_foc,.2,10e-6),('bldc_hall',a.bldc_hall,.1,10e-6),('generador_sincrono',a.generador_sincrono,.15,20e-6)]
    for nombre,constructor,tf,h in casos:
        with constructor()[0] as c:
            m=c.finalizar();m.documento.solver.update(tiempo_final=tf,paso_max=h,adaptativo=0)
            m.documento.metadatos.update(origen='examples/maquinas/accionamientos.py:'+nombre,disposicion='cuadrícula, etiquetas de red y cables de señal')
            m.documento.osciloscopios=[{'nombre':'Máquina','senales':['y:M.velocidad','y:M.par','y:M.ia']}]
            m.guardar(R/'examples'/(nombre+'.kapsim'));print(nombre,len(m.documento.componentes))
if __name__=='__main__':principal()
