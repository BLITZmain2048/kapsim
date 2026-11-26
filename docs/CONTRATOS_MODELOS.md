# Contratos de modelos (§VI.2)

Todas las instancias tienen identificador, configuración validada, puertos con
dominio, índices de incógnitas y memoria propia. `ks_estampar` calcula E/K/b;
`ks_no_lineal` agrega residual y jacobiano; `ks_superficie` evalúa eventos sin
modificar estado. `ks_eventos_tiempo` y la estabilización preparan y confirman
las actualizaciones. `ks_guardar/ks_restaurar` conserva z, modos, memorias,
relojes, cola, generaciones de cancelación, h, reinicio, opciones y resultados.
Los callbacks externos tienen contexto inmutable, no memoria discreta oculta.

Puertos de rama: p,n; tensión/velocidad `ep-en`; flujo positivo p→n. Señales
escalares dirigidas, independientes de las conexiones físicas. Estados físicos
impuestos en IC, sin resistencias ni disipaciones añadidas por el solver.

## Electricidad y semiconductores

| Modelo / sección | Parámetros SI válidos | Estados e inicialización | Estampa/residual y jacobiano | Eventos y actualización |
|---|---|---|---|---|
| R, §II.2.1 | R [ohm] >0 | Ninguno | K nodal con G=1/R; lineal | Ninguno |
| C, §II.2.2 | C [F] >0, v0 [V] | vC; corriente algebraica | C·dvC−i=0, vp−vn−vC=0 | vC continuo; reconstruir iC posterior |
| L, §II.2.2 | L [H] >0, i0 [A] | iL | L·diL−vp+vn=0 | iL continuo, vL puede saltar |
| Acoplamiento, §II.3.1 | k adimensional, abs(k)<1; matriz SPD | Corrientes de cada L | Eij=Eji=k·sqrt(Li·Lj) | Sin actualización propia |
| Transformador, §II.3.1 | n≠0 con signo de polaridad | i1,i2 algebraicas | v1−n·v2=0; n·i1+i2=0 | Restricciones ideales |
| V/I y controladas, §II.2.1 | Amplitud [V/A], f [Hz] ≥0, fase [rad], t0 [s] ≥0 | V añade i algebraica; I no añade estado | v−u=0 o inyección de corriente; entrada de señal opcional | Escalón y quiebres PWL en calendario |
| Amperímetro, §II.1 | Sin parámetros | Corriente algebraica | Fuente V=0 en serie; salida y=i | Sin memoria |
| Voltímetro, §II.1 | Sin parámetros | Salida algebraica | y−vp+vn=0, sin carga | Sin memoria |
| Interruptor, §I.5/§II.5.1 | Ron [ohm]≥0, Goff [S]≥0 | i algebraica en ambos modos; sigma discreto | ON: v−Ron·i=0; OFF: i−Goff·v=0 | Compuerta a 0.5; confirmar modo estable |
| Diodo, §II.4.1–2 | Vf [V]≥0, Ron≥0, Goff≥0 | i algebraica, modo discreto | OFF i=Goff·v; ON v−Ron·i=Vf·(1−Ron·Goff) | OFF v−Vf; ON i−Goff·Vf. En empate conserva modo |
| Shockley, §II.4.3 | Is [A]>0, n>0, VT [V]>0, Rs [ohm]≥0 | i,vj algebraicas | v−Rs·i−vj=0; i−Is·(exp(vj/nVT)−1)=0; derivada consistente de la continuación | Sin carga ni recuperación; Newton amortiguado |
| SCR, §II.5.3 | Vf,Ron,Goff como diodo | Modo con enclavamiento | Relaciones del diodo | Compuerta habilita encendido; quitarla no apaga; extinción de corriente libera enclavamiento |
| MOSFET, §II.5.2 | Ron/Goff de canal; diodo explícito | Dos corrientes y dos modos | Canal bilateral más diodo n→p | No asigna corriente al diodo sólo por el signo del terminal |
| IGBT, §II.5.2 | Vf/Ron/Goff; diodo explícito | Dos corrientes y modos | Canal unilateral habilitado y diodo n→p | Apagado por compuerta o extinción; diodo independiente |

Las fuentes senoidales distinguen expresamente pico/RMS. PWL tiene tiempos
estrictamente crecientes y hasta 16 puntos. Un estado inicial incompatible,
una fuente ideal contradictoria o una apertura inductiva no se regularizan.
La fuga Goff es siempre visible; con Goff=0 no hay corriente inversa física.
En el cero exacto de un MOSFET se prefiere el modo previo; no se inventa reparto
de pérdidas entre dos ramas ideales paralelas (§II.5.2).

## Mecánica rotacional (§III.1 y §III.4)

| Modelo | Parámetros / estados | Ecuaciones y jacobiano | Evento / memoria |
|---|---|---|---|
| Inercia | J [kg·m²]>0, w0 [rad/s]; estado w | J·dw−par=0, wp−wn−w=0; lineal | Continuidad de velocidad |
| Fricción | B [N·m·s/rad]≥0 | par=B·(wp−wn), disipación B·dw² | Sin memoria |
| Fuente de par | Nm, ondas o señal | Inyección de flujo mecánico | Mismo calendario que I |
| Fuente de velocidad | rad/s, ondas o señal | wp−wn=u, par de rama algebraico | Mismo calendario que V |
| Eje elástico | k [Nm/rad]≥0, c [Nms/rad]≥0, x0 [rad]; estado deformación | dx=wp−wn; par=k·x+c·(wp−wn); lineal | Estado x restaurable |
| Sensor velocidad | Dos puertos rotacionales | y=wp−wn sin carga | Sin memoria |
| Sensor ángulo | theta0 [rad]; theta continuo | dtheta=wp−wn | Estado integrado globalmente |

La energía es J·w²/2 y k·x²/2. Los modelos no incorporan automáticamente fricción
seca, holguras, carcasa móvil ni torques de carga sin signo definido.

## Control (§IV)

| Modelo / sección | Parámetros y estados | Residual / ejecución | Eventos |
|---|---|---|---|
| Constante, §IV.2 | Valor; también formas fuente | y=u(t) | Calendario si escalón/PWL |
| Ganancia/suma, §IV.2 | Ganancia o hasta ocho pesos | y−K·u / y−sum(pj·uj), jacobiano constante | Sin memoria |
| Producto, §IV.2 | Dos entradas | y−u·v; derivadas −v,−u | Newton global |
| Integrador, §IV.2 | x0; estado continuo y | dy−u=0, estampa en E/K | Sin paso directo |
| Transferencia, §IV.2 | a,b; estados canónicos, IC=0 | dx=A·x+B·u, y=C·x+D·u | Paso directo sólo si D≠0 |
| Saturación, §IV.2 | min≤max, modo −1/0/+1 | y=min, y=u o y=max; jacobiano por modo | Superficies de ambos límites |
| Comparador, §IV.2 | Entradas u0,u1; modo | y=0/1; empate conserva modo | Cruce de u0−u1 |
| PI, §IV.4 | Kp,Ki; Kaw≥0 para retrocálculo, límites, I0, Ts>0 | raw=Kp·e+Ik+ff; uk=clip(raw); Ik+1=Ik+Ts·(Ki·e+Kaw·(uk−raw)) | Una actualización por reloj confirmado |
| Integrador discreto, §IV.4 | IC, FE/BE/Tustin, Ts>0 | Primera muestra publica IC; después aplica recurrencia correspondiente | Memoria uk−1 y contador restaurables |
| Transferencia discreta, §IV.5 | a0≠0, a,b orden≤8, memorias iniciales cero | Ecuación en z⁻¹, dos historiales separados | Reloj Ts |
| ZOH, §IV.6 | Ts>0, memoria | y(t)=uk hasta siguiente muestra | Reloj y salida retenida |
| Retardo, §IV.7 | d entero 1..16, IC, Ts>0 | yk=uk−d, búfer de muestras | Una escritura por muestra |
| PWM, §IV.8 | Ts=Tsw>0, origen≥0, flanco/centrado; duty retenido | Flancos calculados desde origen+k·T y duty del ciclo | Eventos exactos; extremos 0/1 sin pulsos falsos |
| Tiempo muerto, §IV.8 | td≥0, salida, orden previa, generación | Apaga inmediatamente; encendido demorado y cancelable | Cola con generación, sin actualizar desde una evaluación |
| Clarke, §III.2 | Índice 0..2, tres entradas | Lineal, invariante en amplitud | Sin memoria |
| Park/inversa, §III.2 | Índice 0..2, ángulo fijo o señal | Residual trigonométrico; jacobiano respecto a terna y ángulo | Sin memoria oculta |
| Modulador trifásico, §IV.9 | Índice 0..2, Vdc>0 constante | Inyección común; jacobiano de la rama activa max/min | Fuera de región lineal es error |

El criterio de paso directo del grafo distingue un estado continuo de su entrada.
Los bloques discretos coincidentes leen el mismo límite izquierdo: unir dos de
ellos no significa ejecutar una cascada secuencial durante la misma muestra.
Los productos y transformaciones no cambian memorias desde Newton.

Los extremos máximos de tablas, órdenes y memorias se validan antes de asignar
índices. El contrato externo suave documentado en `kapsim.h` permite añadir
ecuaciones monolíticas de máquinas sin introducir un solver explícito aislado.
