"""API de alto nivel: documentos persistentes y simulación aislada."""
from pathlib import Path
import uuid,copy
from .documento import Documento,Componente,Cable,Etiqueta,Union,validar,posicion_puerto,parametros
from .expresiones import Expresiones
from ..catalogo import obtener

class Modelo:
    """Modelo editable independiente de la DLL. Los parámetros admiten expresiones SI.

    ``conectar`` recibe referencias ``nombre.puerto``. Los cruces de cables sin una
    unión explícita no conectan. ``simular`` ejecuta la DLL en un proceso separado.
    """
    def __init__(self,documento=None):
        """Crea un modelo vacío o adopta un Documento v2 sin cargar la DLL.

        El documento es mutable; la simulación toma una copia independiente.
        Use abrir() para leer y validar un archivo existente.
        """
        self.documento=documento or Documento()
    @property
    def variables(self):
        """Diccionario de variables numéricas o expresiones sin código ejecutable."""
        return self.documento.variables
    def agregar(self,tipo,nombre,*,pos=(0,0),rotacion=0,espejo=False,**params):
        """Agrega un componente del catálogo y devuelve su identificador estable.

        tipo es una clave de CATALOGO; nombre debe ser único. pos usa unidades
        gráficas (cuadrícula de 10), rotacion admite 0/90/180/270 y espejo es bool.
        params contiene nombres declarados y valores SI o expresiones. La
        evaluación y los rangos se comprueban al validar/compilar/simular.
        """
        obtener(tipo)
        if any(c.nombre==nombre for c in self.documento.componentes):raise ValueError('Nombre duplicado: '+nombre)
        c=Componente(uuid.uuid4().hex,tipo,nombre,params,list(pos),rotacion,espejo)
        self.documento.componentes.append(c);return c.id
    def _extremo(self,referencia):
        if isinstance(referencia,dict):return copy.deepcopy(referencia)
        nombre,sep,puerto=referencia.rpartition('.')
        c=next((c for c in self.documento.componentes if c.nombre==nombre),None)
        if not sep or c is None:raise ValueError('Componente o puerto inexistente: '+referencia)
        if puerto not in {q.nombre for q in obtener(c.tipo).puertos_activos(parametros(c,Expresiones(self.variables)))}:raise ValueError(nombre+'.'+puerto+': puerto inexistente')
        return {'componente':c.id,'puerto':puerto}
    def conectar(self,desde,hasta):
        """Conecta dos puertos con una polilínea ortogonal sobre la cuadrícula.

        Acepta nombre.puerto o extremos de unión devueltos por union(). Devuelve
        self para encadenar llamadas. validar() rechaza dominios incompatibles,
        puertos inexistentes y varias salidas que conduzcan la misma señal.
        """
        a,b=self._extremo(desde),self._extremo(hasta)
        def xy(e):
            if 'union' in e:return next(u.posicion for u in self.documento.uniones if u.id==e['union'])
            c=next(c for c in self.documento.componentes if c.id==e['componente'])
            return posicion_puerto(c,next(q for q in obtener(c.tipo).puertos_activos(parametros(c,Expresiones(self.variables))) if q.nombre==e['puerto']))
        x,y=xy(a),xy(b);p=[x,[y[0],x[1]],y]
        self.documento.cables.append(Cable(uuid.uuid4().hex,a,b,p));return self
    def etiqueta(self,nombre,puerto,dominio='electrico',referencia=False,alcance='local'):
        """Etiqueta una red; etiquetas iguales del mismo dominio conectan."""
        self.documento.etiquetas.append(Etiqueta(nombre,self._extremo(puerto),dominio,referencia,alcance));return self
    def union(self,pos=(0,0)):
        """Agrega una unión explícita y devuelve el extremo utilizable en conectar."""
        u=Union(uuid.uuid4().hex,list(pos));self.documento.uniones.append(u);return {'union':u.id}
    def subsistema(self,nombre):
        """Devuelve una vista editable del contenido, enlazada al documento padre."""
        c=next((c for c in self.documento.componentes if c.nombre==nombre and c.tipo=='subsistema'),None)
        if c is None:raise ValueError('Subsistema inexistente: '+str(nombre))
        if not isinstance(c.contenido,Documento):c.contenido=Documento.desde_dict(c.contenido)
        return Modelo(c.contenido)
    def agrupar(self,nombres,nombre='Subsistema',pos=None):
        """Agrupa nombres o ids y conserva el orden original del motor."""
        from .jerarquia import agrupar
        ids=[c.id for c in self.documento.componentes if c.id in nombres or c.nombre in nombres]
        return agrupar(self.documento,ids,nombre,pos)
    def desagrupar(self,nombre):
        """Retira un nivel de un subsistema identificado por nombre o id."""
        from .jerarquia import desagrupar
        c=next((c for c in self.documento.componentes if c.id==nombre or c.nombre==nombre),None)
        if c is None:raise ValueError('Subsistema inexistente: '+str(nombre))
        desagrupar(self.documento,c.id);return self
    def _componente_recursivo(self,nombre):
        if not isinstance(nombre,str):raise ValueError('Referencia de componente: requiere texto')
        if '/' in nombre:
            ruta,hoja=nombre.split('/',1);return self.subsistema(ruta)._componente_recursivo(hoja)
        directos=[c for c in self.documento.componentes if c.nombre==nombre]
        if directos:return directos[0]
        encontrados=[]
        for c in self.documento.componentes:
            if c.tipo=='subsistema':
                try:encontrados.append(self.subsistema(c.nombre)._componente_recursivo(nombre))
                except ValueError:pass
        if len(encontrados)!=1:raise ValueError('Componente inexistente o ambiguo; utilice ruta/contenido: '+nombre)
        return encontrados[0]
    def parametro(self,referencia,valor):
        """Asigna un parámetro, por ejemplo ``parametro('L1.L','1e-3*k')``."""
        if not isinstance(referencia,str):raise ValueError('parametro: se requiere referencia de texto')
        nombre,_,p=referencia.rpartition('.')
        c=self._componente_recursivo(nombre)
        if p not in {q.nombre for q in obtener(c.tipo).parametros}:raise ValueError('Parámetro inexistente: '+referencia)
        c.parametros[p]=valor;return self
    def validar(self):
        """Valida geometría, parámetros, conectividad, dominios y dependencias."""
        validar(self.documento);return self
    def guardar(self,ruta):
        """Guarda JSON v1 validado, sin perder identificadores ni metadatos."""
        self.documento.guardar(ruta)
    def compilar(self):
        """Crea un Circuito ctypes. El llamador debe cerrarlo al finalizar."""
        from ..catalogo.compilacion import compilar
        return compilar(self.documento)
    def simular(self,t_final=None,*,tiempo_limite=120,**opciones):
        """Simula en un trabajador cancelable; devuelve Resultado con copia numpy.

        t_final y las opciones del motor usan SI y sobrescriben el solver del
        documento solo para esta ejecución. tiempo_limite es el plazo de pared
        en segundos, incluido el arranque. Lanza RuntimeError ante cancelación,
        fallo del motor o plazo agotado. En Windows proteja la llamada con
        if __name__ == '__main__' en los scripts que la contienen.
        """
        from ..servicio import simular
        doc=Documento.desde_dict(self.documento.a_dict());doc.solver.update(opciones)
        if t_final is not None:doc.solver['tiempo_final']=t_final
        return simular(doc,tiempo_limite=tiempo_limite)

def abrir(ruta):
    """Abre un documento .kapsim o importa una netlist .ksim existente."""
    if Path(ruta).suffix.lower()=='.ksim':
        from .netlist import importar
        return importar(ruta)
    m=Modelo(Documento.cargar(ruta));return m.validar()

def barrido(modelo,parametros,procesos=2,*,tiempo_limite=120):
    """Evalúa el producto cartesiano de parámetros en procesos aislados.

    Devuelve una lista de Resultados en el orden de itertools.product; cada
    resultado incluye ``parametros_barrido``. Límite: 64 combinaciones.
    """
    from ..servicio import barrido as ejecutar
    return ejecutar(modelo,parametros,procesos,tiempo_limite)
