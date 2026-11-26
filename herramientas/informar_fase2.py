"""Cierra la entrega con cifras de ejecuciones verificadas, sin inventar resultados."""
from pathlib import Path
import hashlib
import json
import shutil

CODIGO=Path(__file__).resolve().parents[1]
RAIZ=CODIGO.parents[1]
ENTREGA=RAIZ/'03_entregables'


def leer(p):return json.loads(p.read_text('utf-8'))
def numero(x):return f'{x:.9g}'
def registro(p):
    datos=p.read_bytes()
    return datos.decode('utf-16' if datos.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')


def main():
    validacion=leer(ENTREGA/'validacion_fase2.json')
    assert validacion['salida_pytest']==0 and validacion['fallos']==0
    verificacion=leer(CODIGO/'build/verificacion.json')
    assert verificacion['pytest']==0 and verificacion['pruebas_c_ejecutadas']==3
    for nombre,esperado in verificacion['fuentes_sha256'].items():
        assert hashlib.sha256((CODIGO/nombre).read_bytes()).hexdigest()==esperado,('Fuente pendiente de verificar',nombre)
    assert f"{validacion['pruebas_ejecutadas']} passed" in registro(RAIZ/'02_trabajo/fase2/bateria_final.log')
    revisiones=sorted((RAIZ/'02_trabajo/fase2').glob('revision_*/aceptacion.json'))
    assert revisiones,'Todavía no terminó la revisión independiente'
    revision=revisiones[-1].parent;aceptacion=leer(revision/'aceptacion.json')
    assert aceptacion['aceptacion']=='correcta' and aceptacion['archivos_revision_sin_cambios']==74
    assert leer(revision/'03_entregables/validacion_fase1_1.json')['pruebas_ejecutadas']==validacion['pruebas_ejecutadas']
    diagnostico=leer(ENTREGA/'diagnostico_induccion.json')
    ejemplos={n:leer(ENTREGA/f'ejemplos_fase2/{n}_metadatos.json') for n in ['induccion','pmsm_foc','sincrona','bldc_hall']}
    medidas=validacion['medidas']

    def valor(caso,magnitud):
        return next(x['valor'] for x in medidas if x['caso']==caso and x['magnitud']==magnitud)

    def fila(caso,magnitud,limite):
        return f'| {caso}: {magnitud} | {numero(valor(caso,magnitud))} | {limite} | Pasa |'

    tabla=[
      fila('Clarke/Park','error potencia/inversa','<1e-12'),
      fila('DC fija','error RL bloqueado','<1e-6 A'),
      fila('DC campo','error RL bloqueado','<1e-6 A'),
      fila('PMSM vacío','error E_LL,rms','<2e-6 relativo'),
      '| PMSM: una vuelta mecánica, p=3 | error <1e-11 rad eléctricos | <1e-11 rad | Pasa |',
      '| PMSM: par saliente y Ld=Lq | error <1e-10 N m; reluctancia nula cuando Ld=Lq | <1e-10 N m | Pasa |',
      '| Inducción: tres marcos | máximo '+numero(max(x['valor'] for x in medidas if x['caso']=='Inducción equivalencia de marcos'))+' | <3e-5 relativo | Pasa |',
      '| Inducción: rotor bobinado cortocircuitado vs jaula | diferencia <1e-9 | <1e-9 en salidas SI | Pasa |',
      fila('Inducción arranque directo','error par vs equivalente h=2.5e-05','<0.002 relativo (0,2 %)'),
      '| Síncrona: reciprocidad ponderada y pasividad | Cholesky G·L y rechazo de asimetría, energía negativa y NaN, órdenes 5/6 | G·L SPD; Pcobre≥0 | Pasa |',
      '| Síncrona: cortocircuito trifásico | RMS primer ciclo '+numero(valor('Síncrona cortocircuito','RMS inicial h=2e-05'))+' A; RMS inicial > intermedia > final | decrecimiento estricto; pico h/h/2 difiere <0,2 % | Pasa |',
      fila('Síncrona rotor liso 6 circuitos','error energía normalizado','<1e-4; segundo q activo'),
      '| BLDC: reposo, seno y trapecio | par final >2 N m, finito con ω=0 | finito y positivo | Pasa |',
      '| BLDC: Hall angular | ≥6 flancos; abs(sin(θe+φ))<1e-8 en cada cruce | <1e-8 | Pasa |',
      fila('PMSM inversor PWM FOC','error velocidad tras establecimiento','<2 rad/s en 0,18–0,20 s'),
      fila('PMSM inversor PWM FOC','RMS id','<0.2 A en 0,18–0,20 s'),
      fila('PLL SRF','error recurrencia muestra a muestra','<1e-10'),
      fila('PR finito','error salida en resonancia tras establecimiento','<0.002'),
      fila('Reductor g=2','error potencia','<1e-11 W'),
      '| Ventilador y Coulomb, ambos signos | energía <1e-7 normalizada; Tω≥0 | <1e-7; pasividad | Pasa |',
      '| IC impuestas / secuencia cero PMSM | abc→dq al ángulo inicial <1e-12; descarga i0 vs exp <4e-8 A | límites indicados | Pasa |',
      '| Jacobiano global PMSM, prueba C | 1.05236708237e-10 relativo escalado vs diferencias finitas | <1e-7 | Pasa |',
    ]

    energias=[]
    for caso,h1,h2,limite in [
      ('DC fija','0.0002','0.0001','1e-5; razón <0.35'),
      ('DC campo','0.0002','0.0001','1e-5; razón <0.35'),
      ('PMSM Lq=0.005','4e-05','2e-05','1e-4; razón <0.35'),
      ('PMSM Lq=0.008','4e-05','2e-05','1e-4; razón <0.35'),
      ('Inducción arranque directo','5e-05','2.5e-05','1e-4; razón <0.35'),
      ('Síncrona cortocircuito','4e-05','2e-05','1e-3; razón <0.7'),
      ('BLDC Hall 180 grados','2e-05','1e-05','1e-3; razón <0.7')]:
        a=valor(caso,'error energía normalizado h='+h1);b=valor(caso,'error energía normalizado h='+h2)
        energias.append(f'| {caso} | {h1} / {h2} | {numero(a)} | {numero(b)} | {numero(b/a)} | {limite} |')

    dtabla=[]
    for v in diagnostico['ventanas']:
        dtabla.append('| '+ ' | '.join([
          str(v['ventana_s']),numero(v['omega_media_rad_s']),numero(v['aceleracion_media_rad_s2']),
          numero(v['cambio_RMS_corriente_relativo']),numero(v['par_medio_Nm']),numero(v['par_equivalente_Nm']),
          numero(100*v['error_relativo'])+' %'])+' |')

    fina=[]
    for h in ['5e-05','2.5e-05']:
        caso='Inducción arranque directo'
        fina.append('| '+ ' | '.join([h,
          numero(valor(caso,'deslizamiento medido h='+h)),numero(valor(caso,'par medio ponderado h='+h)),
          numero(valor(caso,'par equivalente h='+h)),numero(100*valor(caso,'error par vs equivalente h='+h))+' %',
          numero(valor(caso,'aceleración media final h='+h)),numero(valor(caso,'deriva envolvente RMS cinco ciclos h='+h))])+' |')

    etabla=[]
    for n,m in ejemplos.items():
        etabla.append(f"| [{n}](ejemplos_fase2/{n}.png) | {m['tiempo_final_s']} | {m['paso_max_s']} | {m['filas']} | {numero(m['epsilon_E_max'])} | {m['segundos']:.2f} |")

    texto=f'''# KAPSIM — informe de cierre de fase 2

Fecha: 26 de noviembre de 2026. Código C99, versión 0.2.0, ABI pública 1.
Proyecto canónico: kapsim. Referencia: `01_fuentes/Investigacion_simulador_tipo_PLECS_Cpp.md`,
§III.1–III.13; validación complementaria §II.8, §VI.5–VI.6 y controles §IV.

## Estado comprobado

La Parte A se completó antes de implementar las máquinas y conserva el commit
`6dd7595` (`fase 1.1`), su informe y su corte binario. La Parte B se entrega
compilada con {validacion['pruebas_ejecutadas']}/{validacion['pruebas_ejecutadas']} pruebas Python y 3/3 ejecutables de pruebas C,
sin fallos. Incluye los 98 casos de fase 1/1.1 y 27 casos adicionales. La
reproducción independiente volvió a compilar y ejecutar la batería completa
y su prueba C; los {aceptacion['casos_adversos']}/{aceptacion['casos_adversos']} casos adversos pasan, incluidos C1, I1, I2, I3 y M1.
No se cuenta esa repetición como pruebas nuevas. Los 74 archivos de
`04_notas/revision_fase1/` mantienen su inventario y SHA256 originales.

Evidencia: [validacion_fase2.json](validacion_fase2.json),
[batería completa](../02_trabajo/fase2/bateria_final.log),
[aceptación del revisor](../{revision.relative_to(RAIZ).as_posix()}/aceptacion.json).
El ejecutor `02_trabajo/fase1_1/ejecutar_revision.py` usa copias byte a byte de
los scripts protegidos en una carpeta nueva por ejecución. Conserva los
resultados históricos de fase 1.1 y verifica los códigos de salida que el
script original sólo imprime. No se modificaron scripts ni evidencia dentro
de la carpeta de revisión.

## Implementación entregada

Máquina DC de flujo fijo y campo independiente; PMSM con saliencia, neutro y
secuencia cero opcionales; inducción jaula/rotor bobinado en marcos estacionario,
rotórico y síncrono; síncrona con campo y amortiguadores, matrices fundamentales
de orden 5/6; BLDC abc sinusoidal/trapezoidal con Hall y eventos angulares.
Se agregan ventilador, fricción de Coulomb regularizada, reductor ideal,
sensores, PLL SRF discreta y PR continuo. El ejemplo FOC incluye lazos dq,
velocidad, anticipación, límites y anti-windup.

Todos los estados eléctricos, magnéticos y mecánicos forman parte del mismo
descriptor C. El par se evalúa y linealiza en el mismo Newton que las
corrientes y la velocidad. No hay integradores explícitos externos de máquina.
Los jacobianos usan diferenciación automática directa. Las IC abc se
transforman en C usando el ángulo inicial, y los flujos se calculan de ellas.
La API mantiene los tipos existentes y añade constructores de máquinas y
cargas; el contexto de parámetros es inmutable y los estados participan en
save/restore global.

Los contratos, ecuaciones, unidades, puertos, signos y límites están en
[MODELOS_MAQUINAS.md](../02_trabajo/kapsim/docs/MODELOS_MAQUINAS.md).
[ARQUITECTURA.md](../02_trabajo/kapsim/docs/ARQUITECTURA.md) explica la ruta de
inicialización de índice 1 y el respaldo aumentado de índice 2. La retracción
algebraica de observadores evita que identidades cuadráticas de energía
bloqueen Newton desde corriente cero, preservando los estados físicos.
El respaldo semisuave de complementariedad sólo propone modos; éstos se
vuelven a comprobar en el modelo ON/OFF exacto. No se agregan resistencias.

## Compilar y ejecutar

Entorno probado: {verificacion['compilador']}; Python {verificacion['python']},
NumPy y Matplotlib instalados. Núcleo con libc/libm, sin bibliotecas numéricas
externas. La compilación directa usa C99, -O2, -Wall, -Wextra y -Wpedantic;
no emitió advertencias. No se instalaron herramientas. La distribución de
CMake de MATLAB no incluye CTest; la ruta comprobada es:

```powershell
# Desde 02_trabajo/kapsim
.\\build.bat --probar
$env:PYTHONPATH="$PWD\\python"
$env:KAPSIM_LIB="$PWD\\build\\kapsim_core.dll"
python -B examples/maquinas/graficar.py
python -B herramientas/diagnosticar_induccion.py
# Desde la raíz canónica
python -B 02_trabajo/fase1_1/ejecutar_revision.py
```

MSVC, Linux y macOS no se compilaron durante esta fase. La precisión
extendida de la eliminación inicial depende de la implementación de
`long double` del compilador.

La consola de circuitos conserva `kapsim run archivo.ksim -o salida.csv`.
Los modelos nuevos se construyen por API C/Python; la sintaxis específica
de máquinas en `.ksim` queda pendiente. El README describe los cuatro ejemplos.

## Diagnóstico de inducción: sin relajar el 0,2 %

El caso de aproximadamente 1,35 % no estaba en régimen. Se reprodujo con
fronteras de ventana explícitas: 1,34062 % en 1,4–1,5 s, aceleración media
−1,61665 rad/s² y cambio de RMS entre primer/último ciclo de 1,41988 %.
Por tanto esa ventana no satisface la hipótesis del circuito equivalente.
Se extendió la simulación a 2,5 s y se empleó 2,4–2,5 s (cinco ciclos).

Mismos datos físicos en ambos modelos: Rs=Rr′=0,5 Ω, Ls=Lr′=0,11 H,
Lm=0,10 H, fugas de 0,01 H, p=2, 50 Hz, 80 V de fase pico =
56,5685424949 V de fase RMS, J=0,005 kg m² y B=0,01 N m s/rad.
Marco EMT estacionario. No se confundieron inductancias totales/fugas,
fase/línea, pico/RMS ni polos/pares de polos. En **cada corrida** se calcula
el deslizamiento a partir de la velocidad media medida.

```text
s=(ωs−p·ωmedida)/ωs
Zs=Rs+jωs(Ls−Lm), Zm=jωs Lm
Vth=Vfase,rms·Zm/(Zs+Zm), Zth=Zs·Zm/(Zs+Zm)
Te_eq=3|Vth|²(Rr′/s)/[(ωs/p)|Zth+Rr′/s+jωs(Lr′−Lm)|²]
Tmedio=Σ (Tk+Tk+1)·Δtk/2 / (tb−ta)
```

Paso grueso h=100 µs, resultados reproducidos por
[diagnosticar_induccion.py](../02_trabajo/kapsim/herramientas/diagnosticar_induccion.py)
y conservados en [diagnostico_induccion.json](diagnostico_induccion.json):

| Ventana [s] | ω media [rad/s] | Δω/Δt [rad/s²] | Deriva RMS relativa | Te medio [N m] | Te equivalente [N m] | Error |
| --- | --- | --- | --- | --- | --- | --- |
{chr(10).join(dtabla)}

Extender el horizonte elimina la componente transitoria pero deja 0,44135 %
con 100 µs. Su causa restante es la distorsión de frecuencia de trapezoidal:
para una sinusoide muestreada, la derivada discreta equivale a
Ωh=(2/h)tan(ωs h/2)=314,185106473 rad/s, frente a ωs=314,159265359 rad/s.
La diferencia relativa de 0,008225 % se amplifica al formar el pequeño
deslizamiento. Como contraste diagnóstico, evaluar el equivalente con Ωh
produce Te=1,54531393068 N m, frente a 1,54531393272 N m EMT: error
1,32016e-9 relativo. Este contraste explica el sesgo; **no sustituye** la
referencia continua usada para aceptar la prueba.

Se conserva el umbral original de 0,2 % y se refina el paso:

| Paso [s] | s medido | Te EMT [N m] | Te equivalente continuo [N m] | Error | Aceleración final [rad/s²] | Deriva RMS relativa |
| --- | --- | --- | --- | --- | --- | --- |
{chr(10).join(fina)}

Los errores caen aproximadamente por cuatro. Ambos pasos cumplen 0,2 %;
la aceleración es menor que 1e-3 rad/s², la deriva RMS menor que 1e-4 y
|Te−Bω| menor que 1e-6 N m. Las medias se ponderan por Δt (§IV.13).
No se usan deslizamiento nominal ni medias aritméticas de una malla adaptativa.
No se aumentó ninguna tolerancia para conseguir el resultado.

## Validación de §III.13 y controles

Los límites se fijan en los tests antes de ejecutarlos. Cuando una fila
indica una cota, ésta corresponde a una aserción ejecutada; las medidas
completas disponibles están en el anexo y JSON, sin atribuir precisión
adicional a una mera comprobación booleana.

| Prueba | Resultado/error medido o cota verificada | Tolerancia | Estado |
| --- | --- | --- | --- |
{chr(10).join(tabla)}

Las pruebas previas permanecen activas: orden RC/RL de tres pasos, LC con
reloj inerte durante 500 períodos, semiconductores/convertidores CCM y DCM,
raíces simultáneas, orden canónico de muestreo, errores de API/CSV, tamaños
dinámicos y accionamiento de 18 ramas unilaterales. Se conservan las
tolerancias de fase 1.1; véase su informe para el antes/después de la Parte A.

## Energía y refinamiento temporal

Se calcula el máximo defecto acumulado durante todo el horizonte, no sólo
el error final:

```text
W=Wmag+Jω²/2
D(t)=∫[Pe+Pm,externa−Pcobre−Bω²]dt − [W(t)−W(0)]
εE=max_t |D(t)| / max(∫(|Pe|+|Pm,externa|)dt, max_t|W(t)−W(0)|, 1e-9 J)
```

Pe incluye campo y los puertos eléctricos presentes. Con accionamiento de
velocidad impuesto, Pm,externa=−Teω; su energía no se omite. La cuadratura
es trapezoidal sobre la malla realmente aceptada y conserva t−/t+ (Δt=0
entre caras). Las pérdidas del circuito externo quedan fuera del balance
local de máquina. En las pruebas con J libre, su energía y B se incluyen.

| Máquina/caso | h / h/2 [s] | εE(h) | εE(h/2) | Cociente | Criterio fino y de refinamiento |
| --- | --- | --- | --- | --- | --- |
{chr(10).join(energias)}

Los cocientes cercanos a 0,25 verifican convergencia de segundo orden en estos
casos. Las pruebas conmutadas permiten un criterio menos estricto declarado,
por el reinicio Euler después de discontinuidades reales. BLDC bloqueado,
sinusoidal y trapezoidal, también da εE=3,11960e-8 (<1e-6).
El caso adicional síncrono de seis circuitos usa escala
∫(|Pe+Pm,externa|+Pcobre)dt y obtiene 1,51258e-6 (<1e-4); no se compara su
cociente con la tabla de cinco circuitos. El refinamiento de PMSM FOC completo
no se afirma: el refinamiento energético PMSM se ejecuta en el caso EMT
saliente de alimentación sinusoidal; el FOC añade prueba funcional PWM.

## Ejemplos conservados y gráficos

Cuatro PNG de 1600×1600 píxeles, nominalmente 160 dpi, revisados visualmente.
Cada caso entrega CSV, NPZ completo, bitácora, metadatos y hashes; los PNG
también están en `examples/maquinas/`. Sin suavizado ni remuestreo. Las ventanas
ampliadas están rotuladas y Hall declara su desplazamiento visual. Se ofrecen
descripciones textuales en el README de ejemplos. Los metadatos de cada figura
identifican la DLL usada al simular; el corte binario identifica la compilación
final verificada, con las mismas ecuaciones numéricas. Son figuras de ingeniería
generales, sin promesa de cumplimiento de una revista.

| Caso/gráfico | Horizonte [s] | h máximo [s] | Filas conservadas | εE del ejemplo | Tiempo de simulación/exportación [s] |
| --- | --- | --- | --- | --- | --- |
{chr(10).join(etabla)}

Los tiempos son orientativos: hubo ejecuciones concurrentes en esta máquina;
no se presentan como una medición de rendimiento aislada.

El FOC usa bus de 48 V, p=2, Rs=0,5 Ω, Ld=2 mH, Lq=3 mH, ψm=0,05 Wb,
J=0,001 kg m² y B=0,001 N m s/rad. PWM centrada de 10 kHz, tiempo muerto
de 2 µs y paso máximo de 10 µs. Control de corriente cada 100 µs, velocidad
cada 1 ms. Lazos dq diseñados con ancho de banda 1500 rad/s, anticipación
−ωeLqiq y +ωe(Ldid+ψm). Lazo mecánico con ωn=30 rad/s y ζ=0,8.
El horizonte de 0,2 s permite ver el establecimiento sin disminuir fidelidad.
La realimentación de anti-windup usa la tensión disponible tras saturación
radial, incluyendo anticipación; no compensa las caídas por tiempo muerto.

## Limitaciones y desviaciones declaradas

- Se usa C99 por decisión del usuario en lugar de C++. La biblioteca sigue
  siendo compartida y ctypes no requiere extensiones compiladas.
- PMSM almacena ψd−ψm para mejorar el acondicionamiento del arranque; las
  ecuaciones, energía y salidas físicas son equivalentes.
- Se emplean parámetros fundamentales lineales. Sin saturación, histéresis,
  pérdidas de hierro, mapas de eficiencia, ranurado, térmica ni flexión del eje.
- Inducción y síncrona son de tres hilos sin secuencia cero; el rotor bobinado
  de inducción usa variables referidas al estator. La conversión de datos
  síncronos X′/X″ a una matriz fundamental no está implementada.
- Coulomb es tanh(ω/ε), con ε declarado; no incluye adherencia estática.
  El reductor es ideal. BLDC usa inductancia efectiva de fase constante.
- La prueba de cortocircuito síncrono comprueba la evolución cualitativa de
  componentes rápida/lenta y pasividad, sin identificar constantes de tiempo
  de una máquina real. No hay comparación ejecutada con PLECS o laboratorio.
- LU densa y construcción de jacobianos consumen tiempo y memoria; FOC PWM
  puede requerir minutos. El solver disperso/KLU sigue siendo una extensión.
- La sintaxis de máquinas en el parser `.ksim` queda pendiente; API C/Python
  y los cuatro constructores de ejemplo están disponibles y probados.
- La entrega comprueba los criterios enumerados; no es una validación de
  seguridad ni una certificación de datos de placa. No hay pruebas fallidas
  ocultas ni tolerancias relajadas en el cierre.

## Trazabilidad y archivos clave

Código: [API](../02_trabajo/kapsim/core/include/kapsim.h),
[modelos C](../02_trabajo/kapsim/core/src/maquinas.c),
[envoltorio](../02_trabajo/kapsim/python/kapsim/maquinas.py),
[unidades](../02_trabajo/kapsim/python/kapsim/unidades.py),
[ejemplos](../02_trabajo/kapsim/examples/maquinas/README.md).
Los binarios y evidencia se conservan en [kapsim_fase2](kapsim_fase2/).
El commit de hito se titula `fase 2`; el hito intermedio de máquinas es
`f8de5f9`. Los originales e historiales previos se conservan.

Para los gráficos se aplicó la guía de integridad de la skill
`scientific-visualization`: preservación de datos, escalas explícitas,
redundancia de estilos e inspección visual. Referencia de software/procedimiento:
Kassis, T.; Agarwal, V.; He, Y.; Patel, D.; Brueckner, A. M. (2026),
[Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065).
No se utiliza esa referencia como validación de la física del simulador.

## Anexo: medidas completas de la batería

| Caso | Magnitud | Valor | Límite declarado |
| --- | --- | --- | --- |
'''
    texto+='\n'.join(f"| {x['caso']} | {x['magnitud']} | {numero(x['valor'])} | {x['limite']} |" for x in medidas)+'\n'
    (ENTREGA/'INFORME_FASE2.md').write_text(texto,'utf-8')

    destino=ENTREGA/'kapsim_fase2';destino.mkdir(exist_ok=True)
    for nombre in ['kapsim_core.dll','kapsim.exe','pruebas_c.exe','pruebas_lu.exe','pruebas_jacobianos.exe','verificacion.json']:
        shutil.copy2(CODIGO/'build'/nombre,destino/nombre)
    for origen,nombre in [
      (ENTREGA/'validacion_fase2.json','validacion.json'),(ENTREGA/'diagnostico_induccion.json','diagnostico_induccion.json'),
      (RAIZ/'02_trabajo/fase2/bateria_final.log','bateria_final.log'),
      (revision/'aceptacion.json','aceptacion_revision.json'),(revision/'adversos.json','adversos.json'),
      (revision/'reproducir.py.log','reproduccion_revisor.log'),(revision/'adversos.py.log','adversos_revisor.log'),
      (RAIZ/'02_trabajo/fase2/inspeccion_figuras.json','inspeccion_figuras.json')]:shutil.copy2(origen,destino/nombre)
    manifiesto={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in destino.iterdir() if p.is_file() and p.name!='SHA256.json'}
    (destino/'SHA256.json').write_text(json.dumps(manifiesto,indent=2),'utf-8')
    print(f"Informe y corte binario: {validacion['pruebas_ejecutadas']} Python, 3 C, {aceptacion['casos_adversos']} adversos")


if __name__=='__main__':main()
