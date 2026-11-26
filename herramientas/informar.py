"""Genera el informe con medidas reales y referencias a evidencia reproducible."""
from pathlib import Path
import json
import subprocess

raiz=Path(__file__).resolve().parents[1]
proyecto=raiz.parents[1]
salida=proyecto/'03_entregables'
validacion=json.loads((salida/'validacion_fase1.json').read_text(encoding='utf-8'))
compilacion=json.loads((salida/'VERIFICACION_COMPILACION.json').read_text(encoding='utf-8'))
evidencia=json.loads((raiz/'build/verificacion.json').read_text(encoding='utf-8'))
if validacion['salida_pytest'] or validacion['fallos'] or any(v for k,v in compilacion.items() if k!='ctest_disponible'):
    raise SystemExit('La evidencia no permite declarar una entrega verificada')
commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=raiz,text=True).strip()
n=validacion['pruebas_ejecutadas']
texto=f'''# KAPSIM — informe de fase 1

Fecha: 26 de noviembre de 2026. Código en `02_trabajo/kapsim`.
**Compilación correcta en Windows x64; {n+1}/{n+1} pruebas lógicas pasan:**
{n} casos pytest y una prueba ejecutable C, que contiene varias aserciones de API.
La batería se ejecutó tanto con la compilación directa como con los binarios
producidos por CMake. No se duplicó el conteo por repetirla.

Commit de fuentes/documentación: `{commit}`.
Verificación UTC: `{evidencia['fecha_utc']}`. No se instalaron herramientas.

## Implementación entregada

Biblioteca C99 compartida, API opaca apta para ctypes, consola
`kapsim run circuito.ksim -o salida.csv`, parser C, constructor Python,
copias NumPy y gráficos Matplotlib. Núcleo sin dependencias numéricas externas:
libc y libm; las importaciones del binario corresponden a Windows/UCRT.

El motor usa MNA descriptor E·dz+K(σ)·z=b y residuos/jacobianos analíticos
no lineales, LU densa con pivoteo parcial detrás de interfaz reemplazable,
ruta lineal y caché LRU acotada por vector completo de modos, h y método.
Trapezoidal es el método predeterminado; Euler implícito es seleccionable.
Hay duplicación de paso con norma escalada y rechazo registrado.

Se implementaron R/C/L con IC, acoplamientos SPD, transformador ideal,
fuentes DC/seno pico/seno RMS/escalón/PWL y controladas, sensores,
switch ideal, diodo ideal/PWL, Shockley con Rs, SCR, MOSFET e IGBT compuestos.
Los canales y diodos son ramas separadas. Mecánica: inercia, fricción,
fuentes, eje elástico y sensores. Control: constante, ganancia, suma,
producto, integrador y transferencia continuos, saturación, comparador,
PI con retrocálculo, integrador FE/BE/Tustin, transferencia discreta, ZOH,
retardo, PWM de flanco/centrada, tiempo muerto cancelable, Clarke/Park y
modulador trifásico de modo común, incluidos bloques conectables.

Los eventos conocidos usan cola de prioridad y tiempos origen+k·T.
Los de estado se localizan por bisección y reintegración. Los controladores
simultáneos leen t−; después se resuelven las restricciones y modos de t+.
La búsqueda de modos detecta ciclos. Tras el evento se reinicia con dos medios
pasos Euler. Se conservan ambas caras y bitácora, incluidos pasos rechazados.
Snapshots restauran estados, memorias, calendario, cancelaciones y resultados.

La inicialización resuelve las restricciones y sus derivadas con estados
impuestos. Detecta islas, ciclos C/V, inductores sin camino, inconsistencias
de apertura y dominios incompatibles. La CLI se prueba expresamente para
devolver error sin crear CSV en los tres circuitos inadmisibles obligatorios.
No existen resistencias ocultas ni recorte posterior de corrientes.

## Compilar y ejecutar

Herramientas encontradas fuera de PATH:

- GCC 13.2 x64: `C:/Program Files (x86)/GFortran/13.2/x64/bin/gcc.exe`.
- CMake 3.25: `C:/Program Files/MATLAB/R2026a/bin/win64/cmake/bin/cmake.exe`.
- Python 3.10.6, NumPy 2.2.6, Matplotlib 3.10.9 y pytest 9.1.1 disponibles.

Desde `02_trabajo/kapsim`, **un comando compila y ejecuta todas las pruebas**:

```powershell
.\\build.bat --probar
```

Se entrega además CMakeLists.txt con grupos de CTest. El paquete CMake de MATLAB
no trae `ctest.exe`; por ello no se declara una ejecución de CTest realizada.
La comprobación equivalente ejecutó la prueba C y pytest con la DLL CMake.
`python herramientas/verificar_entrega.py` reproduce ambas compilaciones,
conserva los registros y regenera los ejemplos en esta máquina.

```powershell
.\\build\\kapsim.exe run examples\\buck.ksim -o ..\\..\\03_entregables\\buck.csv
$env:PYTHONPATH="$PWD\\python"
python examples\\graficar.py
```

La biblioteca y ejecutable también se incluyen en `kapsim_fase1/bin` dentro de
la entrega y en el ZIP. Mantener juntos EXE y DLL. Los fuentes e historial
canónicos siguen en `02_trabajo/kapsim`; no se trasladaron al paquete.

## Cobertura de las doce validaciones obligatorias

| Nº | Familia | Resultado y criterio |
|---|---|---|
| 1 | RC/RL escalón | Pasan error analítico y orden 1,9..2,1 con h y h/2 |
| 2 | LC ideal | 50 períodos; deriva relativa energía <1e-9; error frecuencia <1e-5 |
| 3 | Acoplamiento/transformador | k de ambos signos, polaridad n positiva/negativa y potencia; errores <1e-10 |
| 4 | Media onda y puente RC | Instante contrastado analíticamente, corriente inversa numérica >−1e-7 A |
| 5 | Buck | Arranque, CCM, DCM con intervalo iL≈0, escalón de carga y promedio en CCM |
| 6 | Boost | CCM y DCM; error de media <1%, más reducción del error con h/2 |
| 7 | SCR | Gate retirado a 1 ms; conduce a 5 ms; extingue corriente a 10 ms |
| 8 | Puente H | Ambos signos durante tiempo muerto; asignación a diodos <1e-6 A; cero exacto probado |
| 9 | PI/PWM | Recurrencia muestra a muestra <1e-12; 20 flancos/10 ciclos; anchos <1e-15 s |
| 10 | Shockley | Newton vs punto fijo <1e-10 A y continuación exponencial C1 comprobada |
| 11 | Mecánica | Velocidad libre constante; balance de dos inercias <1e-5 J; disipación ≥0 |
| 12 | Inadmisibles | Fuente/C, isla y L abierto: diagnóstico con componentes, error de CLI y ausencia de curva |

También pasan fuentes, PWL, sensores, dominios, transferencias, integración
discreta, delay/ZOH, tiempo muerto cancelado, lazos algebraicos y de modos,
restauración bit a bit, unidades, bloques trifásicos y extensión descriptor.
Las tolerancias y referencias se fijan en las pruebas; no se relajaron sus
umbrales para obtener una aprobación.

## Medidas numéricas de la ejecución

Los valores siguientes se generan desde `validacion_fase1.json`, no de las
figuras. Un resultado cero significa igualdad dentro de la aritmética observada,
no precisión física infinita.

| Caso | Magnitud medida | Valor | Criterio de aceptación |
|---|---|---:|---|
'''
for m in validacion['medidas']:
    texto+=f"| {m['caso']} | {m['magnitud']} | {m['valor']:.9g} | {m['limite']} |\n"
texto+='''
El sesgo boost DCM con h=2,5 us es aproximadamente 0,84%; al reducir h se reduce
el error. El reinicio Euler después de cada conmutación puede producir orden
global inferior a dos. La prueba de orden dos de trapezoidal se efectúa en
intervalos suaves, según §VI.6. El modelo DCM estacionario supone rizado pequeño;
la convergencia temporal sigue siendo necesaria al cambiar parámetros.

Las corrientes inversas mínimas de los diodos son residuos alrededor del cero
localizado, del orden de 1e-10 A, inferiores al límite explícito 1e-7 A. No se
ocultan con clipping. Para Goff>0 la fuga sería una característica declarada.

## Decisiones, desviaciones y límites

1. **C99 por decisión del usuario.** Se reemplaza C++ sin cambiar las convenciones
   de §I.2, §II.1 y §III.1–III.2. No se evaluaron kernels externos ni se ejecutó
   un benchmark contra PLECS; el encargo fijó un núcleo propio sin dependencias.
2. **Estados explícitos.** C tiene tensión de estado y corriente algebraica;
   esto amplía MNA y hace verificable el reinicio. Se diferencia KCL para el
   tercer modo DCM. No es una reducción general de DAE de índice alto.
3. **Semántica temporal fijada.** Control y PWM simultáneos leen t−. Por ello
   un duty recién calculado por el PI en ese instante se aplica en el siguiente
   ciclo PWM. No se atribuye esta política a un comportamiento interno de PLECS.
4. **Región admitida y límites de tamaño.** 192 nodos/componentes, 768 incógnitas,
   LU densa, máximo 12 unilaterales en la búsqueda combinatoria de respaldo y
   64 iteraciones de modo. PWL ≤16 puntos, transferencias ≤8, delay ≤16 muestras.
5. **Detector por cruces.** Tangencias o varios cruces dentro de h pueden no
   localizarse. Se exige fijar paso máximo y comprobar refinamiento. No se
   garantiza detección universal de eventos para oscilaciones arbitrarias.
6. **Shockley estático y continuación explícita.** Sin cargas, recuperación,
   avalancha ni temperatura dinámica. Fuera de exp(±40) cambia la ley numérica
   de forma C1 y coherente con su jacobiano; el ensayo extremo sólo comprueba
   esa continuación, no su validez como dispositivo real.
7. **Modulador trifásico.** El bloque usa Vdc constante, región lineal y salida
   escalar por instancia. Las funciones C son utilizables con Vdc variable por
   llamada. No se implementó sobremodulación ni limitación vectorial de un FOC.
8. **Topologías ideales.** Se rechazan ciclos C/V estáticos y aperturas con
   energía incompatible. Las dos resistencias de referencia de 100 Mohm en el
   puente RC son ramas explícitas para fijar su modo común aislado; forman
   parte del ensayo y están declaradas en la netlist. No hay regularizaciones
   automáticas. No se modelan impactos ni impulsos de corriente/tensión.
9. **Plataforma y alcance.** Se compiló Windows x64/GCC. Linux/macOS, MSVC,
   equivalencia con otro simulador y rendimiento industrial quedan sin validar.
   No hay recuperación inversa, térmica, pérdidas tabuladas ni máquinas en fase 1.
10. **Relojes y memoria.** Las cascadas discretas simultáneas leen estados
    anteriores. Snapshots son de memoria, del mismo circuito y proceso;
    no son un formato portable. La caché se invalida al restaurar y sus contadores
    de coste pueden diferir, aunque la trayectoria se reproduce bit a bit.

No hay pruebas fallidas en esta entrega. Los límites anteriores siguen abiertos
como ampliaciones o validaciones pendientes y no se presentan como resueltos.

## API preparada para fase 2

`ks_agregar_modelo` admite hasta ocho puertos con dominio, 32 incógnitas
internas, E/K/b copiadas y callback puro de residual/jacobiano. Los estados
explícitos participan en el solver monolítico, inicialización y save/restore.
E es constante; el uso validado del callback es autónomo. Fuentes temporales
se conectan con los modelos nativos. Se probó una estampa externa por ctypes.

| Máquina futura | Puertos y estados previstos sobre esta API | Validación pendiente |
|---|---|---|
| DC | Eléctricos p/n, nodo rotacional; corriente y posición | ke=kt, rotor bloqueado, regeneración y balance |
| PMSM | a/b/c, neutro si corresponde, nodo rotacional; id/iq/i0 y ángulo | Convenciones §III.2, par y potencia, cero-secuencia |
| Inducción | a/b/c/neutro y nodo rotacional; flujos estator/rotor | Dos marcos, reciprocidad y pérdidas de cobre |
| Síncrona | abc/neutro, campo y nodo rotacional; flujos y amortiguadores | Reciprocidad ponderada G·L y energía de campo |
| BLDC | abc/neutro y nodo rotacional; corrientes y posición | Forma de fcem, par finito en reposo y eventos angulares |

Los nodos rotacionales y sus inercias ya están implementados; las ecuaciones
de máquinas, sus datos y sus ensayos se reservan para fase 2. No se necesita
acoplar un integrador explícito independiente que retrase artificialmente el par.
Las superficies y memorias específicas de nuevas máquinas deberán incorporarse
al catálogo de eventos durante esa fase; el callback suave no promete resolverlas.

## Archivos y procedencia

- Código e historial: `02_trabajo/kapsim`, commits por hito.
- Documentos: `docs/ARQUITECTURA.md`, `docs/FORMATO_NETLIST.md`,
  `docs/CONTRATOS_MODELOS.md` y README.
- Compilados: `kapsim_fase1/bin`; copia empaquetada `kapsim_fase1.zip`.
- Cinco ejemplos PNG en `02_trabajo/kapsim/examples`, también conservados con
  CSV y bitácoras en `03_entregables/ejemplos_fase1`.
- Evidencia: `COMPILACION_PRUEBAS.txt`, `COMPILACION_CMAKE.txt`,
  `VERIFICACION_COMPILACION.json`, `validacion_fase1.json` y manifiesto de hashes.
- Guía trasladada sin modificar a `01_fuentes/Investigacion_simulador_tipo_PLECS_Cpp.md`,
  2.556 líneas, SHA-256
  `2558acf398dcb34d9dd702a6e31de9bfe8ef994b52b254f5deb4f78eee40cdc8`.
- Decisiones y límites numéricos en `04_notas/FASE1_DECISIONES.md`.
'''
(salida/'INFORME_FASE1.md').write_text(texto,encoding='utf-8')
print(f'Informe generado: {n+1}/{n+1} pruebas lógicas')
