"""Símbolos vectoriales de convención IEC 60617; geometría propia sobre cuadrícula.

El catálogo conserva también las variantes dependientes de forma de onda/entrada.
No es una certificación ni una reproducción de las láminas de la norma.
"""
import math

def linea(*pts):return {'tipo':'linea','puntos':[list(p) for p in pts]}
def circulo(x=0,y=0,r=26):return {'tipo':'arco','rectangulo':[x-r,y-r,2*r,2*r],'inicio':0,'angulo':360}
def texto(s,x=0,y=0,tamano=11):return {'tipo':'texto','posicion':[x,y],'texto':s,'centrado':True,'tamano':tamano}
def caja(s):return [{'tipo':'rectangulo','rectangulo':[-30,-25,60,50]},texto(s)]
def devanado(x,y=0):return [{'tipo':'arco','rectangulo':[x-10,y+j*10,20,10],'inicio':-90,'angulo':180} for j in range(-2,2)]
def simbolo(tipo,nombre='',p=None):
 p=p or {};s=[]
 if tipo in ('tierra','referencia_rotacional'):return [linea((0,0),(0,10)),linea((-20,10),(20,10)),linea((-12,20),(12,20)),linea((-4,30),(4,30))]
 if tipo=='R':return [linea((-40,0),(-25,0)),{'tipo':'rectangulo','rectangulo':[-25,-10,50,20]},linea((25,0),(40,0))]
 if tipo=='C':return [linea((-40,0),(-8,0)),linea((-8,-22),(-8,22)),linea((8,-22),(8,22)),linea((8,0),(40,0))]
 if tipo=='L':return [linea((-40,0),(-30,0)),*[{'tipo':'arco','rectangulo':[x,-10,15,20],'inicio':0,'angulo':180} for x in (-30,-15,0,15)],linea((30,0),(40,0))]
 if tipo in ('diodo','shockley','scr'):
  s=[linea((-40,0),(-18,0)),linea((-18,-18),(12,0),(-18,18),(-18,-18)),linea((12,-20),(12,20)),linea((12,0),(40,0))]
  if tipo=='scr':s +=[linea((12,-12),(0,-24),(0,-40))]
  return s
 if tipo=='interruptor':return [linea((-40,0),(-20,0)),circulo(-20,0,2),linea((-18,-3),(18,-20)),circulo(20,0,2),linea((20,0),(40,0)),linea((0,-40),(0,-27)),linea((-10,-27),(10,-27))]
 if tipo in ('mosfet','igbt','igbt_canal'):
  # Puertos p→n: el diodo de rueda libre conduce n→p (antiparalelo).
  s=[linea((-40,0),(-15,0),(-15,-15)),linea((15,-15),(15,0),(40,0)),linea((-18,-28),(18,-28)),linea((0,-40),(0,-28))]
  if tipo=='mosfet':s +=[linea((-15,-15),(-7,-15)),linea((-3,-15),(3,-15)),linea((7,-15),(15,-15))]
  else:s +=[linea((-15,-15),(15,-15)),linea((10,-8),(15,0),(20,-8))]
  if tipo!='igbt_canal':s +=[linea((-30,0),(-30,28),(-10,28)),linea((10,18),(-10,28),(10,38),(10,18)),linea((-10,18),(-10,38)),linea((10,28),(30,28),(30,0))]
  return s
 if tipo in ('V','I','par','velocidad'):
  s=[linea((-40,0),(-26,0)),linea((26,0),(40,0))]
  if p.get('_controlada'):s +=[linea((-26,0),(0,-26),(26,0),(0,26),(-26,0))]
  else:s +=[circulo()]
  if tipo in ('I','par'):s +=[linea((-15,0),(15,0)),linea((7,-7),(15,0),(7,7))]
  elif str(p.get('onda','dc')).startswith('seno'):s +=[texto('~',tamano=22)]
  else:s +=[texto('+',-12,0,14),texto('−',13,0,14)]
  return s
 if tipo in ('amperimetro','voltimetro','sensor_velocidad','sensor_angulo'):
  return [linea((-40,0),(-26,0)),circulo(),texto({'amperimetro':'A','voltimetro':'V','sensor_velocidad':'ω','sensor_angulo':'θ'}[tipo],tamano=17),linea((26,0),(40,0))]
 if tipo in ('transformador','acopladas'):
  return [*devanado(-12),*devanado(12),linea((-40,-20),(-22,-20)),linea((-40,20),(-22,20)),linea((22,-20),(40,-20)),linea((22,20),(40,20)),circulo(-23,-27,2),circulo(23,27 if p.get('n',p.get('k',1))<0 else -27,2),linea((-3,-24),(-3,24)),linea((3,-24),(3,24))]
 if tipo in ('dc_fija','dc_campo','pmsm','induccion','sincrona','bldc'):
  glifo=p.get('_glifo',{'dc_fija':'M =','dc_campo':'M =','pmsm':'M 3~','induccion':'M 3~','sincrona':'SM','bldc':'BLDC'}[tipo])
  return [circulo(r=30),texto(glifo,tamano=12),linea((-30,18),(-40,30)),linea((-25,24),(-40,38))]
 if tipo=='osciloscopio':return [{'tipo':'rectangulo','rectangulo':[-30,-25,60,50]},linea((-22,10),(-12,10),(-12,-10),(0,-10),(0,10),(15,10),(15,-10),(25,-10)),texto('Scope',0,37,10)]
 if tipo=='subsistema':return [{'tipo':'rectangulo','rectangulo':[-100,-p.get('_alto',110)/2,200,p.get('_alto',110)]},texto(p.get('_glifo',p.get('_nombre','Subsistema')).replace('_',' '),tamano=14)]
 if tipo in ('goto','from'):
  return [linea((-35,-14),(25,-14),(38,0),(25,14),(-35,14),(-35,-14)),texto(p.get('etiqueta','señal'),tamano=12)]
 if tipo=='puerto_subsistema':return [circulo(r=12),texto('↔',tamano=12),linea((12,0),(40,0))]
 if tipo=='constante':return caja(str(p.get('valor',0)))
 if tipo=='ganancia':return [linea((-30,-25),(30,0),(-30,25),(-30,-25)),texto('K',-5,0,14)]
 if tipo=='suma':return [circulo(r=25),linea((-40,0),(-25,0)),linea((-40,20),(-15,20)),texto('+',-13,-7,10),texto('−' if len(p.get('pesos',[]))>1 and p['pesos'][1]<0 else '+',-5,15,10)]
 if tipo=='integrador':return caja('1/s')
 if tipo in ('transferencia','transferencia_discreta'):return [{'tipo':'rectangulo','rectangulo':[-30,-25,60,50]},texto('N(s)' if tipo=='transferencia' else 'N(z)',0,-12,10),linea((-24,0),(24,0)),texto('D(s)' if tipo=='transferencia' else 'D(z)',0,13,10)]
 if tipo=='saturacion':return [{'tipo':'rectangulo','rectangulo':[-30,-25,60,50]},linea((-24,15),(-10,15),(10,-15),(24,-15))]
 if tipo=='pwm':return [{'tipo':'rectangulo','rectangulo':[-30,-25,60,50]},linea((-24,15),(-12,-15),(0,15),(12,-15),(24,15))]
 if tipo=='comparador':return [linea((-30,-25),(30,0),(-30,25),(-30,-25)),texto('+',-18,-10,10),texto('−',-18,12,10)]
 if tipo in ('clarke','park','inversa_park'):return caja({'clarke':'abc→αβ','park':'αβ→dq','inversa_park':'dq→abc'}[tipo])
 if tipo in ('pi','pll','pr','zoh','retardo','integrador_discreto','tiempo_muerto','modulador_trifasico','producto','constante','sensor_maquina','hall'):
  return caja({'pi':'PI','pll':'PLL','pr':'PR','zoh':'ZOH','retardo':'z⁻¹','integrador_discreto':'Σ·Ts','tiempo_muerto':'Td','modulador_trifasico':'SVPWM','producto':'×','constante':'k','sensor_maquina':'ω / T','hall':'Hall'}[tipo])
 if tipo=='inercia':return [linea((-40,0),(-18,0)),{'tipo':'rectangulo','rectangulo':[-18,-26,36,52]},linea((-12,-26),(-12,26)),linea((12,-26),(12,26)),texto('J'),linea((18,0),(40,0))]
 if tipo in ('friccion','coulomb','ventilador'):
  return [linea((-40,0),(-15,0)),linea((-15,-20),(-15,20),(20,20),(20,-20)),linea((0,-14),(0,14)),linea((0,0),(40,0)),texto('B' if tipo=='friccion' else 'Tc' if tipo=='coulomb' else 'ω²',0,-32,10)]
 if tipo=='eje':return [linea((-40,0),(-25,0),(-20,-14),(-10,14),(0,-14),(10,14),(20,-14),(25,0),(40,0)),texto('k,c',0,30,10)]
 if tipo=='reductor':return [circulo(-10,0,17),circulo(15,0,12),texto('n',0,-30),linea((-40,-20),(-27,-20)),linea((27,-20),(40,-20))]
 if tipo=='subsistema':return [{'tipo':'rectangulo','rectangulo':[-100,-p.get('_alto',110)/2,200,p.get('_alto',110)]},texto(p.get('_glifo',p.get('_nombre','Subsistema')).replace('_',' '),tamano=14)]
 if tipo in ('goto','from'):
  return [linea((-35,-14),(25,-14),(38,0),(25,14),(-35,14),(-35,-14)),texto(p.get('etiqueta','señal'),tamano=12)]
 if tipo=='puerto_subsistema':return [circulo(r=12),texto('↔',tamano=12),linea((12,0),(40,0))]
 if tipo=='constante':return caja(str(p.get('valor',0)))
 if tipo=='ganancia':return [linea((-30,-25),(-30,25),(30,0),(-30,-25)),texto('K',-8,0,14)]
 if tipo=='suma':return [circulo(r=24),texto('Σ',tamano=17),texto('+',-29,-22,9),texto('+',-29,22,9)]
 if tipo in ('transferencia','transferencia_discreta'):
  return [{'tipo':'rectangulo','rectangulo':[-30,-28,60,56]},texto('B(s)' if tipo=='transferencia' else 'B(z)',0,-13,10),linea((-25,0),(25,0)),texto('A(s)' if tipo=='transferencia' else 'A(z)',0,16,10)]
 if tipo=='saturacion':return [{'tipo':'rectangulo','rectangulo':[-30,-25,60,50]},linea((-23,17),(-10,17),(10,-17),(23,-17)),linea((-23,0),(23,0))]
 if tipo=='pwm':return [{'tipo':'rectangulo','rectangulo':[-30,-25,60,50]},linea((-23,15),(-12,-15),(0,15),(12,-15),(23,15)),linea((-23,-4),(23,-4))]
 if tipo=='comparador':return [linea((-30,-25),(-30,25),(30,0),(-30,-25)),texto('>',-8,0,16),texto('+',-23,-14,9),texto('−',-23,15,9)]
 if tipo=='osciloscopio':return [{'tipo':'rectangulo','rectangulo':[-30,-25,60,50]},linea((-23,13),(-14,13),(-14,-10),(-2,-10),(-2,13),(10,13),(10,-10),(23,-10)),texto('Scope',0,38,10)]
 glifos={'integrador':'1/s','integrador_discreto':'∫Ts','pi':'PI','producto':'×','zoh':'ZOH','retardo':'z⁻¹','clarke':'abc→αβ','park':'αβ→dq','inversa_park':'dq→αβ','modulador_trifasico':'SVPWM','pll':'PLL','pr':'PR','tiempo_muerto':'Td','constante':'k','sensor_maquina':'M → y','hall':'Hall','externo':'E,K'}
 return caja(glifos.get(tipo,nombre or tipo))

NOMBRES={'R':'Resistencia','C':'Capacitor','L':'Inductor','V':'Fuente de tensión','I':'Fuente de corriente','par':'Fuente de par','velocidad':'Fuente de velocidad','constante':'Constante','interruptor':'Interruptor ideal','diodo':'Diodo por tramos','scr':'Tiristor SCR','igbt_canal':'Canal IGBT','mosfet':'MOSFET con diodo','igbt':'IGBT con diodo','inercia':'Inercia','friccion':'Fricción viscosa','amperimetro':'Amperímetro','voltimetro':'Voltímetro','sensor_velocidad':'Sensor de velocidad','sensor_angulo':'Sensor de ángulo','ganancia':'Ganancia','suma':'Suma','producto':'Producto','integrador':'Integrador continuo','transferencia':'Función de transferencia','saturacion':'Saturación','comparador':'Comparador','pi':'Regulador PI','integrador_discreto':'Integrador discreto','transferencia_discreta':'Transferencia discreta','zoh':'Retención ZOH','retardo':'Retardo de muestras','pwm':'PWM por portadora','tiempo_muerto':'Tiempo muerto','clarke':'Clarke','park':'Park','inversa_park':'Park inversa','modulador_trifasico':'Modulador trifásico','pll':'PLL SRF','ventilador':'Carga ventilador','coulomb':'Fricción de Coulomb','dc_fija':'Máquina DC de flujo fijo','dc_campo':'Máquina DC con campo','pmsm':'Máquina PMSM','induccion':'Máquina de inducción','sincrona':'Máquina síncrona','bldc':'Máquina BLDC','sensor_maquina':'Sensor de máquina','hall':'Sensores Hall','tierra':'Tierra eléctrica','referencia_rotacional':'Referencia mecánica','osciloscopio':'Osciloscopio'}
