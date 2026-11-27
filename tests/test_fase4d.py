"""Contratos jerárquicos de fase 4D, equivalencia y edición transaccional."""
from pathlib import Path
import copy,json,uuid
import numpy as np,pytest
from kapsim import abrir,Modelo
from kapsim.modelo.documento import Documento,Componente,Cable,Etiqueta,validar
from kapsim.modelo.jerarquia import agrupar,aplanar,desagrupar
from kapsim.gui.documento import Sesion

R=Path(__file__).resolve().parents[1]

def test_migracion_v1_y_ambito():
 d=Documento.desde_dict({'formato':'kapsim','version':1,'etiquetas':[]});assert d.version==2
 with pytest.raises(ValueError,match='Versión'):Documento.desde_dict({'formato':'kapsim','version':99})
 assert Documento.desde_dict(d.a_dict()).a_dict()==d.a_dict()

def test_agrupar_buck_bit_a_bit_y_desagrupar():
 m=abrir(R/'examples/buck.kapsim');original=copy.deepcopy(m.documento)
 with m.compilar() as c:a=c.simular(**m.documento.solver)
 id=agrupar(m.documento,[c.id for c in m.documento.componentes if c.nombre in ('R','C')],'Carga')
 validar(m.documento)
 with m.compilar() as c:b=c.simular(**m.documento.solver)
 assert a.nombres==b.nombres;np.testing.assert_array_equal(a.datos,b.datos)
 desagrupar(m.documento,id)
 with m.compilar() as c:b=c.simular(**m.documento.solver)
 np.testing.assert_array_equal(a.datos,b.datos)

def test_navegacion_edicion_undo_raiz(qtbot,tmp_path):
 from kapsim.gui.ventana import Ventana
 w=Ventana(directorio=tmp_path,recuperar=False);qtbot.addWidget(w,before_close_func=lambda x:setattr(x,'_cerrar_sin_preguntar',True));w.show()
 s=w.sesion;s.establecer(abrir(R/'examples/buck.kapsim').documento);antes=s.raiz.a_dict();id=s.agrupar([c.id for c in s.doc.componentes if c.nombre in ('R','C')],'Carga')
 w.entrar_subsistema(id);assert s.ruta==[id];r=next(c for c in s.doc.componentes if c.nombre=='R');s.propiedad(r.id,'R',30);assert next(c for c in s.doc.componentes if c.id==r.id).parametros['R']==30
 s.pila.undo();w.volver_nivel(0);s.pila.undo();assert s.raiz.a_dict()==antes
 s.pila.redo();w.entrar_subsistema(id);assert len(s.doc.componentes)>=2
 assert w.guardar_en(tmp_path/'jerarquia.kapsim');dd=Documento.cargar(tmp_path/'jerarquia.kapsim');assert dd.a_dict()==s.raiz.a_dict()
 w._cerrar_sin_preguntar=True;w.close()

def etiquetas_modelo():
 m=Modelo();m.agregar('R','Carga');m.agregar('tierra','GND');m.agregar('V','VDC',valor=1);m.conectar('Carga.p','VDC.p').conectar('Carga.n','VDC.n').conectar('Carga.n','GND.p');m.agregar('constante','K',valor=3);m.agregar('goto','G',etiqueta='ref');m.agregar('from','F',etiqueta='ref');m.agregar('ganancia','A',K=2)
 m.conectar('K.y','G.u0').conectar('F.y','A.u0');m.documento.solver.update(tiempo_final=.001,paso_max=.001,adaptativo=0);return m

def test_goto_from_sin_estados_y_diagnostico():
 m=etiquetas_modelo();p=aplanar(m.documento);assert [c.nombre for c in p.componentes]==['Carga','GND','VDC','K','A'];validar(m.documento)
 with m.compilar() as c:r=c.simular(**m.documento.solver)
 np.testing.assert_array_equal(r['y:A'],np.full(len(r.t),6))
 next(c for c in m.documento.componentes if c.nombre=='F').parametros['etiqueta']='ausente'
 with pytest.raises(ValueError,match='From sin Goto'):validar(m.documento)

def test_goto_local_aislado_global_conecta():
 m=etiquetas_modelo();id=agrupar(m.documento,[c.id for c in m.documento.componentes if c.nombre in ('F','A')],'Control')
 with pytest.raises(ValueError,match='From sin Goto'):validar(m.documento)
 for c in m.documento.componentes:
  if c.tipo=='goto':c.parametros['alcance']='global'
 sub=next(c for c in m.documento.componentes if c.id==id);d=Documento.desde_dict(sub.contenido)
 next(c for c in d.componentes if c.tipo=='from').parametros['alcance']='global';sub.contenido=d.a_dict();validar(m.documento)

def test_mascara_segura():
 m=etiquetas_modelo();id=agrupar(m.documento,[c.id for c in m.documento.componentes],'Control');c=m.documento.componentes[0];c.parametros['mascara']={'k':4};d=Documento.desde_dict(c.contenido);next(c for c in d.componentes if c.tipo=='ganancia').parametros['K']='k';c.contenido=d.a_dict()
 with m.compilar() as c:r=c.simular(**m.documento.solver)
 assert r['y:A'][-1]==12
 m.documento.componentes[0].parametros['mascara']={'k':"__import__('os')"}
 with pytest.raises(ValueError):m.compilar()

def test_desagrupar_un_nivel_equivalencia():
 from kapsim.modelo.jerarquia import agrupar,desagrupar
 m=abrir(R/'examples/buck.kapsim');d=m.documento
 with m.compilar() as c:a=c.simular(**d.solver)
 id=agrupar(d,[c.id for c in d.componentes if c.nombre in ('R','C')],'Carga');desagrupar(d,id)
 with m.compilar() as c:b=c.simular(**d.solver)
 assert a.nombres==b.nombres;np.testing.assert_array_equal(a.datos,b.datos)

def test_migracion_version_y_ambitos():
 from kapsim.modelo.documento import Etiqueta
 from kapsim.modelo.jerarquia import agrupar,aplanar
 d=abrir(R/'examples/buck.kapsim').documento;dato=d.a_dict();dato['version']=1;assert Documento.desde_dict(dato).version==2
 id=agrupar(d,[c.id for c in d.componentes if c.nombre in ('R','C')],'Carga')
 sub=next(c for c in d.componentes if c.id==id);contenido=Documento.desde_dict(sub.contenido);r=next(c for c in contenido.componentes if c.nombre=='R');contenido.etiquetas.append(Etiqueta('privada',{'componente':r.id,'puerto':'p'},alcance='local'));sub.contenido=contenido.a_dict()
 f=aplanar(d);assert any(l.nombre=='Carga.privada' for l in f.etiquetas)

def test_goto_sin_origen_y_doble_origen():
 m=etiquetas_modelo();m.documento.cables=[w for w in m.documento.cables if w.hasta.get('componente')!=next(c.id for c in m.documento.componentes if c.tipo=='goto')]
 with pytest.raises(ValueError,match='Goto sin origen'):validar(m.documento)
 m=etiquetas_modelo();m.agregar('goto','Otro',etiqueta='ref');m.conectar('K.y','Otro.u0')
 with pytest.raises(ValueError,match='Goto duplicado'):validar(m.documento)
