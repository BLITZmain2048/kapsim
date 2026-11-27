"""Contrato gráfico declarativo: variantes, glifos y legibilidad."""
from kapsim.catalogo import CATALOGO
from kapsim.catalogo.simbolos import simbolo

def test_simbolos_de_potencia_y_control_sin_cajas_genericas():
 for tipo in ('interruptor','mosfet','igbt','scr','diodo','V','I','transformador','acopladas','inercia','friccion','eje','reductor'):
  assert any(p['tipo'] in ('linea','arco') for p in simbolo(tipo)),tipo
 assert any(len(p.get('puntos',[]))>=8 for p in simbolo('eje'))
 for tipo in CATALOGO:
  for p in simbolo(tipo):
   if p['tipo']=='texto':assert p.get('tamano',11)>=9
 assert CATALOGO['R'].nombre=='Resistencia'

def test_fuentes_y_maquinas_variantes_del_catalogo():
 assert any(p.get('texto')=='+' for p in simbolo('V',p={'onda':'dc'}))
 assert any(p.get('texto')=='~' for p in simbolo('V',p={'onda':'seno_pico'}))
 assert not any(p['tipo']=='arco' for p in simbolo('V',p={'_controlada':True}))
 assert any(p.get('texto')=='G 3~' for p in simbolo('sincrona',p={'_glifo':'G 3~'}))
 for tipo,glifo in [('ganancia','K'),('integrador','1/s'),('pi','PI'),('retardo','z⁻¹'),('pll','PLL')]:assert any(p.get('texto')==glifo for p in simbolo(tipo))


def test_antiparalelo_y_polaridad():
 for t in ('mosfet','igbt'):
  assert any(p.get('puntos')==[[10,18],[-10,28],[10,38],[10,18]] for p in simbolo(t))
 assert not any(p.get('puntos')==[[10,18],[-10,28],[10,38],[10,18]] for p in simbolo('igbt_canal'))
 assert simbolo('transformador',p={'n':-1})!=simbolo('transformador',p={'n':1})
