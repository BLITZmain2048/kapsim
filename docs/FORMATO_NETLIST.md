# Formato `.ksim`, versión 1

Texto UTF-8, un registro por línea, identificadores sin espacios, `#` inicia
un comentario. La primera línea significativa es `ksim 1`. Se distinguen
mayúsculas: las primitivas eléctricas son `R C L V I`; los demás tipos se
escriben en minúsculas. El parser está íntegramente en C.

```text
ksim 1
nodo g electrico referencia
nodo entrada electrico
nodo salida electrico
V fuente entrada g onda=escalon antes=0V despues=1V t0=0s
R serie entrada salida valor=1kohm
C filtro salida g valor=1uF ic=0V
solver metodo=trapezoidal adaptativo=0 paso_max=10us final=5ms
salida v:salida i:fuente
```

Ejecución desde `02_trabajo/kapsim`:

```powershell
.\build\kapsim.exe run examples\buck.ksim -o ..\..\03_entregables\buck.csv
```

También se escribe `buck.csv.eventos.csv`. Una simulación que falla no exporta
una curva. El ejecutable devuelve 0 en éxito, 1 en error de modelo/archivo y 2
si los argumentos no coinciden con `run archivo -o salida`.

## Nodos, ramas y señales

```text
nodo nombre electrico
nodo nombre rotacional
nodo nombre electrico referencia
TIPO identificador p n parametro=valor ...
transformador T p1 n1 p2 n2 n=2
conectar origen destino puerto
acoplar L1 L2 0.8
```

Los nodos se declaran antes de las ramas. Un nodo pertenece a un solo dominio.
El dominio térmico está reservado y se rechaza. Toda isla necesita referencia.
Dos nombres declarados como referencia del mismo dominio tienen potencial cero.

La rama se orienta p→n: tensión `vp-vn`, corriente positiva entrando por p y
potencia absorbida `v*i` (§I.2, §II.1). La fuente de par se orienta referencia→eje
para aplicar par acelerador positivo. La dirección de una señal es independiente
de la orientación eléctrica. Los puertos de entrada de señal se numeran desde 0.
Las conexiones pueden referirse a bloques declarados posteriormente.

Cada componente admite ocho entradas como máximo. Una entrada omitida vale cero.
Alimentar una entrada desde un componente sin salida de señal es error: se usan
`amperimetro`, `voltimetro` o los sensores mecánicos. Las conexiones de señal no
unen nodos físicos. Los ciclos de dependencia instantánea se diagnostican.

## Números y unidades

Punto decimal, notación científica, unidades pegadas al número y SI interno:
`2.2ohm`, `100uF`, `1mH`, `10us`, `50Hz`, `170V`, `2kgm2`. Sin sufijo, el
valor se interpreta en la unidad SI del parámetro. Se reconocen prefijos
`p n u m k M G`; no se admite `µ` ni coma decimal.

Unidades reconocidas: `V A ohm F H s Hz rad rad/s Nm kgm2 Nms/rad Nm/rad S K`.
Los parámetros físicos con nombre verifican su dimensión. No hay conversión
implícita entre pico/RMS ni entre fases/líneas. Los campos genéricos `p0`…`p15`
siguen la tabla de `ks_config` y se interpretan en SI; son una vía de bajo nivel,
sin inferencia dimensional por nombre.

## Primitivas físicas

| Tipo | Puertos | Parámetros principales |
|---|---|---|
| `R` | p n eléctricos | `valor` [ohm] >0 |
| `C` | p n eléctricos | `valor` [F] >0, `ic` [V] impuesta |
| `L` | p n eléctricos | `valor` [H] >0, `ic` [A] impuesta |
| `transformador` | p1 n1 p2 n2 | `n=N1/N2`, distinto de cero; signo indica polaridad |
| `V`, `I` | p n eléctricos | onda y parámetros abajo; entrada 0 opcional controla V/A |
| `interruptor` | p n eléctricos | `ron` [ohm] ≥0, `goff` [S] ≥0; entrada 0, umbral 0.5 |
| `diodo`, `scr`, `igbt_canal` | p n eléctricos | `ron`, `goff`, `vf` [V] ≥0; SCR/IGBT entrada 0 compuerta |
| `shockley` | ánodo cátodo | `is` [A]>0, `n`>0, `vt` [V]>0, `rs` [ohm]≥0 |
| `mosfet`, `igbt` | p n eléctricos | compuestos canal/diodo con parámetros `ron`, `goff`, `vf` |
| `amperimetro` | p n eléctricos | rama ideal de tensión cero, salida corriente p→n |
| `voltimetro` | p n eléctricos | sin carga, salida `vp-vn` |
| `inercia` | p n rotacionales | `valor` J [kgm2]>0, `ic` [rad/s] |
| `friccion` | p n rotacionales | `valor` B [Nms/rad]≥0 |
| `par`, `velocidad` | p n rotacionales | mismas ondas que I/V, unidades Nm y rad/s |
| `eje` | p n rotacionales | `k` [Nm/rad]≥0, `c` [Nms/rad]≥0, `theta0` deformación inicial [rad] |
| `sensor_velocidad` | p n rotacionales | salida diferencia de velocidades |
| `sensor_angulo` | p n rotacionales | integra diferencia de velocidades; `ic` [rad] |

`mosfet Q p n` crea `Q.canal` y `Q.diodo` con diodo n→p. `conectar gate Q 0`
controla el canal. Ambos son ramas distintas y sus corrientes se registran
por separado. El modelo compuesto usa la misma Ron para ambas ramas; para
parametrizarlas independientemente se declaran las dos primitivas.
El MOSFET tiene canal bilateral; el IGBT, canal directo unilateral (§II.5.2).

`acoplar L1 L2 k` refiere inductores ya declarados. Se exige `|k|<1` y matriz L
global definida positiva. Un transformador ideal usa restricciones, no k=1.
Las IC son estados físicos impuestos, no estimaciones intercambiables.

## Fuentes

```text
V continua a g onda=dc valor=24V
V seno a g onda=seno_pico amplitud=170V frecuencia=50Hz fase=0rad offset=0V
V seno_rms a g onda=seno_rms amplitud=120V frecuencia=60Hz
I escalon a g onda=escalon antes=0A despues=2A t0=10ms
V perfil a g onda=pwl a=0s,1ms,2ms b=0V,1V,0V
```

`seno_pico`: `A*sin(2*pi*f*t+fase)+offset`. `seno_rms` multiplica A por sqrt(2).
PWL interpola linealmente, conserva los extremos fuera de su rango y admite
dos o más pares con tiempos estrictamente crecientes. Cada cambio real de pendiente es discontinuidad; los puntos colineales no reinician la integración.
`constante` admite estas ondas para generar señales; su nombre conserva la
forma simple por defecto. Una entrada de control conectada a V/I/par/velocidad
sustituye su valor por la señal, en SI.

## Bloques de control

| Tipo | Parámetros y entradas |
|---|---|
| `constante` | `valor`; sin entrada; ondas opcionales |
| `ganancia` | `valor=K`; entrada 0=u |
| `suma` | `p0`…`p7` pesos, por defecto +1; entradas 0…7 |
| `producto` | entradas 0 y 1; residual y jacobiano analíticos |
| `integrador` | `ic`; entrada 0; estado global continuo |
| `transferencia` | `a=... b=...`; entrada 0, estado inicial nulo |
| `saturacion` | `min max`; entrada 0; cruces de límites son eventos |
| `comparador` | salida 1 si entrada 0 > entrada 1; empate conserva modo |
| `pi` | `kp ki kaw min max ic ts origen`; entradas referencia, medición, anticipación |
| `integrador_discreto` | `ic metodo_discreto=0/1/2 ts origen`, FE/BE/Tustin |
| `transferencia_discreta` | `a=... b=... ts origen`; entrada 0; memorias iniciales nulas |
| `zoh` | `ts origen`; entrada 0, valor inicial cero antes de la primera muestra |
| `retardo` | `muestras>=1 ic ts origen`; entrada 0 |
| `pwm` | `ts=Tsw origen centrado=0/1`; entrada 0 duty, retenido por período |
| `tiempo_muerto` | `tiempo=td`; entrada lógica 0; apagado inmediato, encendido retrasado |
| `clarke` | `indice=0/1/2` → alfa/beta/cero; entradas a,b,c |
| `park` | `indice=0/1/2` → d/q/cero; entradas alfa,beta,cero,ángulo |
| `inversa_park` | `indice=0/1/2` → a/b/c; entradas d,q,cero,ángulo |
| `modulador_trifasico` | `indice=0/1/2`, `vdc` constante [V]; entradas va*,vb*,vc* |

Park admite `angulo` constante [rad] cuando la entrada 3 está omitida. Se crean
tres instancias con distinto `indice` para representar las tres salidas de una
transformación. El modulador recibe referencias abc en 0,1,2 y Vdc opcional
en la entrada 3 (`conectar medida_bus modulador 3`). Sin conexión usa `vdc`.
Si `max(v*)-min(v*)>Vdc`, satura radialmente la terna y registra ese modo.
Con Vdc=0 produce duty 0.5; Vdc negativo es error.

Ejemplo de PWM y PI:

```text
constante referencia valor=10
voltimetro medida out g
pi regulador kp=0.01 ki=5 kaw=50 min=0 max=1 ic=0 ts=100us
conectar referencia regulador 0
conectar medida regulador 1
pwm PWM ts=100us centrado=1
conectar regulador PWM 0
conectar PWM S 0
```

En muestras coincidentes todos leen `t−`. Por tanto PWM ve el PI anterior en
esa coincidencia. Esta elección es deliberada y se valida por prueba; véase
[ARQUITECTURA.md](ARQUITECTURA.md). Los relojes se calculan como `origen+k*ts`.
El duty se limita a [0,1] y se actualiza al inicio del período. Los extremos
0 y 1 no producen flancos redundantes. El bloque de tiempo muerto es por
compuerta; dos instancias sobre órdenes complementarias forman una rama.

Transferencia continua: a y b en potencias descendentes de s, propia, orden dinámico,
`a0!=0`, realización canónica controlable. Transferencia discreta: coeficientes
en potencias ascendentes de z⁻¹; `yk=(sum(bj*uk-j)-sum(aj*yk-j))/a0` (§IV.5).
Para el PI se aplica exactamente salida con Ik y preparación de Ik+1 (§IV.4).

## Solver y resultados

```text
solver metodo=trapezoidal adaptativo=1 rtol=1e-5 atol_v=1e-7 atol_i=1e-9 atol_x=1e-8 paso_max=10us paso_min=1e-13s evento_tol=1e-11s cache=16 final=100ms
salida v:out i:L y:regulador
```

`metodo=euler` selecciona Euler implícito. Tras una discontinuidad se usan dos
medios pasos Euler y se reconstruye el historial con el estado posterior.
`ts`, Tsw y h son independientes. Reducir `paso_max` puede ser necesario para
detectar varios cruces de estado; el control de error local no prueba su ausencia.

Los nombres de columna son `t`, `lado`, `v:nodo`, `w:nodo`, `i:componente`,
`i2:transformador`, `x:componente:indice` y `y:bloque`. Sin selección se exportan
todas las incógnitas. Una selección desconocida es error. `lado=-1/+1` indica
t−/t+ y cero un punto suave. Una misma t puede aparecer más de una vez.

Bitácora: `t,componente,tipo,anterior,confirmado,paso,error`.
Tipos: 0 fuente programada, 1 modo físico confirmado, 2 muestra discreta,
3 flanco de señal, 4 paso rechazado. En tipo 4, anterior es motivo (0 fallo
lineal/Newton, 1 error local), paso es h y error la norma estimada o infinito.

El formato no guarda posiciones gráficas, FMI, datos tabulados externos ni
snapshots binarios. Los estados restaurables se gestionan en memoria con la API.

El parser lee líneas, listas y conexiones con memoria dinámica. PWL,
transferencias y retardos tienen tamaño limitado por memoria e índices, sin
las cotas 16/8/16 de fase 1. NaN e infinito se rechazan. Un muestreo sin cambio
de salida conserva una sola fila con `lado=0`; t−/t+ indica un cambio real.

En fase 2 los modelos de máquina y las nuevas cargas rotacionales se
construyen mediante la API C o `Circuito.maquina`, `carga_rotacional` y
`reductor` de Python. Este formato aún no incorpora una declaración de sus
puertos/matrices. Los cuatro ejemplos reproducibles están en
`examples/maquinas/accionamientos.py`; véase `MODELOS_MAQUINAS.md`.
