# Arquitectura de KAPSIM, fase 1.1

El núcleo es C99 y se distribuye como biblioteca compartida. La consola y Python
usan la misma API; Python no resuelve el circuito ni compila extensiones.
La especificación es [el informe guía](../../../01_fuentes/Investigacion_simulador_tipo_PLECS_Cpp.md),
leído completo antes del diseño. Sus referencias se indican por sección en las
estampas y en este documento. La elección C99 sustituye expresamente a C++.

## Módulos

| Archivo | Responsabilidad |
|---|---|
| `core/include/kapsim.h` | ABI 1, identificadores, estructuras con tamaño, objetos opacos |
| `modelo.c` | Parámetros, dominios, topología, dependencias de señales, extensiones |
| `estampas.c` | E, K, b, residuos no lineales y jacobianos analíticos |
| `lineal.c` | Interfaz de solver, LU densa con pivoteo parcial escalado, análisis de rango |
| `numerico.c` | Inicialización consistente, trapezoidal/Euler, Newton y caché LRU |
| `eventos.c` | Cola de prioridad, superficies puras, propuestas y confirmaciones discretas |
| `simulacion.c` | Aceptación/rechazo, localización de raíces, reinicio, save/restore |
| `resultados.c` | Filas t−/t+, señales y exportación |
| `netlist.c` | Parser C de `.ksim`, sin evaluador de código externo |
| `python/kapsim` | ctypes, constructor, copias NumPy y Matplotlib |

## Convenciones y ecuaciones

Se emplean SI instantáneo, `v=vp-vn`, corriente de p a n y potencia absorbida
`v*i` (§I.2, §II.1). Los senos distinguen pico y RMS. Los nodos tienen un dominio:
eléctrico (V, A), rotacional (rad/s, N·m), o térmico reservado. Las referencias
imponen potencial cero. Una rama eléctrica no puede terminar en un nodo mecánico.
Un modelo de transducción puede declarar puertos de ambos dominios explícitamente.

Las incógnitas contienen potenciales, corrientes de ramas y estados internos:

```text
E dz/dt + K(modos) z + N(t,z) = b(t)
```

E es singular y nunca se invierte (§I.4). Un capacitor tiene corriente algebraica
`ic`, estado `x=vp-vn`, restricción `vp-vn-x=0` y fila `C*dx/dt-ic=0`.
Un inductor conserva su corriente como estado y estampa `L*di/dt-vp+vn=0`.
La matriz mutua se añade al bloque inductivo E. Se verifica simetría por
construcción y positividad definida de la matriz completa, además de `|k|<1`.
El transformador tiene dos corrientes: `v1=n*v2`, `n*i1+i2=0` (§II.3.1).

La inercia usa la misma realización que el capacitor con potencial velocidad.
La fricción aporta conductancia B; un eje almacena la deformación angular y
aporta `par=k*x+c*(w1-w2)`, `dx/dt=w1-w2` (§III.4). El par aplicado positivo se
inyecta orientando la fuente desde la referencia hacia el eje.

Los estados de bloques continuos se integran en E global. La transferencia
continua usa forma canónica controlable: estados sucesivos, última fila con los
coeficientes del denominador normalizado y salida con término directo. Los
coeficientes se ordenan por potencias descendentes de s (§IV.2).

Clarke/Park son invariantes en amplitud, incluyen componente cero y conservan
`Pabc=1.5*(vd*id+vq*iq)+3*v0*i0` (§III.2). Se ofrecen funciones C y bloques
escalares que se conectan al grafo de señales. El modulador trifásico aplica
`v0=-(max(vabc)+min(vabc))/2`; Vdc puede proceder de la entrada 3 o de un
parámetro (§IV.9). Al superar la región lineal se escala radialmente la terna
por `max(Vdc,max(vabc)-min(vabc))`: se conservan proporciones y los duty quedan
en [0,1]. Se registra el cambio de modo de saturación. Con Vdc=0 el bloque
ordena 0.5 en las tres fases; Vdc negativo se rechaza. La función estricta de
compatibilidad mantiene el rechazo fuera de región; la nueva función saturada
informa la limitación mediante un indicador.

## Integración y solución

Para una fila diferencial, trapezoidal usa `2E/h+K`, con el residual no lineal
anterior en el historial. Las filas algebraicas se resuelven directamente en
el extremo nuevo; no se acumula una inconsistencia algebraica alternante
(§I.7–I.8). Euler implícito usa `E/h+K`.

Sin productos, Shockley, Park ni otros residuos no lineales se usa la ruta
lineal. La LU está detrás de `SolverLineal`: factorizar, resolver y liberar.
El adaptador KLU podrá reemplazarla conservando el ensamblado. La LRU guarda
solamente configuraciones visitadas y compara vector completo de modos, h y
método; el hash sólo acelera la búsqueda (§I.5, N02). Tiene 16 entradas por
defecto y un máximo configurable de 64.

Newton usa jacobiano analítico y búsqueda de paso amortiguado por reducción de
residual (§I.9). Shockley incluye corriente de rama y tensión de unión: no se
elimina incorrectamente Rs. La exponencial usa continuación C1 sobre `x=40`
y una continuación racional por debajo de `x=-40`; residual y derivada siempre
emplean la misma ley. Es una protección numérica explícita fuera del rango
físico usual, no un modelo de avalancha ni recuperación.

El paso adaptativo compara un paso completo con dos medios pasos. Usa norma
RMS escalada de los estados diferenciales con tolerancia absoluta de potencial,
flujo o estado y tolerancia relativa. No mezcla saltos algebraicos con error
de integración. Se conserva el paso completo, de modo que la localización de
raíces reintegra exactamente la misma aproximación aceptada. El estimador es
local; una tolerancia local no garantiza el mismo límite de error global.
Los rechazos se cuentan y se registran individualmente en la bitácora, tipo 4.

## Inicialización y topologías

En t0 y tras cada discontinuidad se resuelve un sistema aumentado:

1. Ecuaciones del circuito y de control.
2. Valores impuestos de los estados diferenciales.
3. Derivadas de las restricciones algebraicas.

La eliminación de rango permite derivadas algebraicas libres pero rechaza
potenciales o corrientes físicas indeterminados (§I.6, §III.12). Esto permite
el modo DCM de inductor con corriente cero: la KCL diferenciada determina
`vL=0`. No se reemplaza una corriente inversa por `max(0,i)`.

Antes de simular se detectan islas sin referencia, ciclos C/V, inductores sin
camino y matrices de acoplamiento inválidas. La resolución aumentada detecta
incompatibilidades adicionales de condiciones iniciales y modos. Los errores
nombran nodos y componentes; no se insertan resistencias, fugas ni snubbers.
El caso de fuente de tensión en paralelo con capacitor se rechaza aun con IC
coincidente: es una restricción deliberada de la primera biblioteca.

No se admite un cambio que requiera un impulso o que abra una corriente
inductiva sin recorrido. El puente de diodos de ensayo contiene dos resistencias
**explícitas** de 100 MΩ: fijan el modo común de su carga aislada cuando todos
los diodos bloquean. Esos componentes están en la netlist y en sus resultados.

## Semántica de eventos (§I.10)

Cada circuito tiene un heap estable por `(tiempo, orden de inserción)`. Los
relojes calculan `origen+k*T`, nunca una suma repetida. Los flancos PWM se
calculan desde el origen de su ciclo, incluso si h no divide el período.

En un instante compartido por un muestreo y una conmutación:

1. Se integra hasta t− con el modo anterior y se conserva ese vector.
2. Todos los controladores y PWM leen ese mismo vector t−.
3. Se preparan y confirman una vez los cambios de sus memorias y salidas.
4. Las fuentes programadas se evalúan por su límite derecho.
5. Se resuelven restricciones y modos hasta estabilizar; se diagnostican ciclos.
6. Sólo si cambia una salida, un modo o una fuente se registran t−/t+.
   Un reloj inerte confirma sus memorias y agenda la siguiente muestra, pero
   conserva una sola fila suave y no provoca proyección ni reinicio.
7. El próximo avance usa dos medios pasos de Euler implícito; después vuelve
   al método elegido. El historial posterior se obtiene del nuevo modo.

Por tanto un PI que actualiza su salida junto con un PWM no modifica el duty
del ciclo que comienza en ese mismo instante: el PWM leyó el PI anterior.
También los bloques discretos en cascada leen los valores anteriores cuando
coinciden sus relojes. Se pueden especificar offsets diferentes con `origen`;
no depende del orden accidental de declaración. El PI emplea exactamente
salida con I_k, saturación, y preparación de I_(k+1) de §IV.4.

Los eventos de estado usan superficies de corriente, tensión, límites de
saturación o comparación. En v0.3.2 se aísla primero el primer subintervalo con cambio de signo
entre ocho muestras de las superficies; Illinois trabaja sólo ahí.
La raíz propuesta se verifica integrando desde el estado confirmado, hasta
`min(evento_tol,1e-13 s)`.
Las raíces dentro de `evento_tol` de la primera se agrupan y confirman en un
solo instante antes de iterar modos. El extremo canónico y su lado se pasan
explícitamente a todos los subpasos: no se reconstruye t como dos sumas de h/2.
La selección en igualdad conserva el modo; la dirección del cruce permite
salir de la ambigüedad a corriente cero. MOSFET e IGBT tienen canal y diodo
separados; el canal MOSFET es bilateral, el IGBT es unilateral (§II.5.2).

Una orden de apagado de tiempo muerto invalida cualquier encendido pendiente
mediante una generación. Los eventos invalidados se descartan del heap antes
de avanzar; no provocan un reinicio numérico innecesario (§IV.8).

Las evaluaciones de estampas, residuos, jacobianos y superficies son puras.
Sólo el avance aceptado modifica estados. La búsqueda de modos, cuando el
candidato inicial es singular, usa un respaldo BFS con presupuesto configurable.
La ruta principal actualiza las superficies violadas, sin enumerar combinaciones.
`ks_limites_modos` fija iteraciones y candidatos de respaldo (256 y 4096 por
defecto); se detectan ciclos comparando el vector completo. El presupuesto
puede agotarse: se devuelve un diagnóstico y no se regulariza la topología.

## Resultados, reinicio y fase 2

Se guardan todos los pasos aceptados y ambas caras de eventos, sin remuestreo.
Las medias y energías de pruebas se integran ponderando por tiempo (§IV.13).
`ks_salida` selecciona columnas CSV; la API conserva el vector completo.

`ks_guardar/ks_restaurar` incluyen estados físicos, todas las memorias discretas,
cola, generaciones, reloj, paso, reinicio, opciones, resultados y bitácora.
Se puede restaurar después de otra inicialización del mismo circuito. La
caché de factorizaciones, los factores de rango y el factor privado de Newton
se copian con sus patrones, claves y orden LRU. Se restauran también el modo
de diagnóstico y los contadores. La continuación reproduce resultados,
bitácora y estadísticas bit a bit, incluso después de reinicializar.
Los snapshots son objetos en memoria, no un formato persistente entre procesos.

`ks_agregar_modelo_dinamico` ofrece un descriptor suave con vectores de tamaño
dinámico: puertos con dominio, incógnitas internas, E/K/b copiadas y estados
con IC y callback de residual/jacobiano. Puede declarar abc, neutro y puerto
rotacional en una sola instancia. Los callbacks deben ser puros y su contexto
inmutable debe vivir tanto como el circuito. El uso previsto en esta fase es
autónomo; excitaciones temporales se conectan mediante las fuentes nativas.
E debe ser constante y los estados diferenciales explícitos. Se reservan para
fase 2 los modelos de máquina y la validación de su balance electromecánico.

## Límites comprobables

- Solver denso con memoria dinámica: coste O(n²) de almacenamiento y O(n³)
  de factorización. No es adecuado para redes masivas. No tiene cotas fijas
  de nodos, componentes, PWL, transferencias, retardos o puertos externos;
  los índices int y la memoria disponible siguen siendo límites reales.
- No reducción general de índice alto, saltos impulsivos ni solución de todos
  los lazos algebraicos; se rechazan los no admitidos.
- Detector de cruces por signo: tangencias y varios cruces dentro de un paso
  pueden requerir menor `paso_max`. No hay garantía universal para señales
  oscilatorias arbitrarias. El refinamiento temporal sigue siendo obligatorio.
- Las discontinuidades reales usan reinicios Euler. Los relojes inertes no
  disipan energía. Los ensayos RC/RL con tres pasos verifican orden 2; los
  convertidores conmutados requieren además refinamiento temporal.
- Sin recuperación inversa, carga de compuerta, pérdidas tabuladas, térmica ni
  saturación magnética. La biblioteca EMT de máquinas se describe abajo.
- Ensayos analíticos y energéticos propios; no comparación ejecutada con PLECS.

Los umbrales internos de modo son `1e-10` en la superficie; la eliminación de
rango usa pivote escalado `1e-13` y consistencia de filas dependientes `1e-7`.
No sustituyen las tolerancias de integración. Las pequeñas corrientes negativas
al localizar un cero se cuantifican en el informe, no se ocultan en el registro.

## API y memoria, fase 1.1

Las estructuras ABI 1 se conservan para los clientes existentes. Sus campos
inline a[16]/b[16] y los puertos/estados del descriptor antiguo son únicamente
contenedores de compatibilidad. `ks_agregar_dinamico` y
`ks_agregar_modelo_dinamico` copian vectores externos sin esas cotas; Python y
el parser C usan la ruta dinámica. Las memorias discretas, snapshots, mapas,
cola, grafo y selecciones de salida crecen mediante asignaciones comprobadas.
La caché LRU sigue siendo acotada deliberadamente.

Las funciones C validan NULL y los valores no finitos. Un fallo de búsqueda
o CSV fija el error del circuito cuando existe un propietario. Sin circuito
no hay un objeto donde almacenar error: se devuelve NULL, -1 o cero según
el contrato del accesor. El wrapper Python lanza RuntimeError al usar un
circuito cerrado; sus resultados son copias NumPy y sobreviven al cierre.

## Máquinas y robustez del acoplamiento, fase 2

`maquinas.c` construye descriptores dinámicos nativos de DC, PMSM, inducción,
síncrona y BLDC. Sus puertos eléctricos/rotacionales contribuyen a KCL y sus
flujos, corrientes diferenciales y ángulo pertenecen a z. Los jacobianos usan
diferenciación automática directa en C. Los sensores son restricciones
algebraicas globales; Hall y los quiebres BLDC aportan superficies angulares.
No existe otro integrador de máquina o de par. Save/restore global incluye
los estados, modos Hall y memorias discretas. El contexto de parámetros es
inmutable y propiedad del circuito.

La inicialización (§III.12) comprueba el bloque diferencial de masa. Cuando
el punto es de índice 1 resuelve primero IC y restricciones algebraicas; si
son singulares conserva el sistema aumentado de índice 2 (incluido DCM).
La eliminación de rango utiliza temporales `long double`, con API y datos
double y los mismos umbrales de rango. En compiladores donde long double no
amplía double no se ha verificado esta mejora de redondeo.

El criterio inicial evalúa las restricciones algebraicas escaladas con K y
el jacobiano de N. Las filas dinámicas determinan derivadas, y los estados
impuestos se preservan exactamente. Los candidatos Newton retraen las
identidades algebraicas de observadores y funciones del grafo (por ejemplo
W proporcional a i²) sin avanzar tiempo ni alterar estados físicos, modos
o memoria confirmada. Así un observador de pendiente inicial cero no bloquea
el amortiguamiento del sistema físico.

La estabilización intenta superficies violadas y, si la topología propuesta
es inconsistente, una resolución simultánea semisuave de complementariedad
Fischer–Burmeister para las ramas unilaterales habilitadas. Su resultado sólo
propone modos: se vuelve a resolver el modelo ON/OFF exacto y se comprueban
las superficies. La búsqueda acotada configurable queda como último recurso.
No se añade conductancia de regularización. Se conserva la causa original
cuando el error no corresponde a un problema de modos.

PLL SRF se ejecuta en sus relojes C; PR usa la transferencia continua global.
El PI admite una cuarta entrada opcional con el voltaje limitado disponible
para retrocálculo. Los bloques que coinciden temporalmente leen el mismo t−,
se confirman una vez y sus salidas forman t+. El PWM y tiempo muerto siguen
la cola canónica de eventos de fase 1.1. Los detalles físicos, unidades,
inicialización y restricciones están en [MODELOS_MAQUINAS.md](MODELOS_MAQUINAS.md).

## Rendimiento, fase 3

La proyección algebraica, localización densa verificada, espacios por circuito,
Newton modificado y cachés se describen en [RENDIMIENTO.md](RENDIMIENTO.md).
Conservan el descriptor, los estados físicos y la semántica de eventos. Los
factores numéricos también se respaldan para reproducir exactamente una
continuación después de reinicializar.

La LU con h cercano exige corrección con A(h) real en la ruta lineal. Newton
modificado acepta sólo el residual verdadero con el mismo umbral y refresca
por tasa >0,3 o fallo de Armijo. LC 500 períodos, orden RC/RL, raíces canónicas
y simultáneas, save/restore y 33 canales contra h/h2 cubren estas rutas. Las
topologías inválidas conservan el error y la consistencia completa de respaldo.
El FOC puede elegir modos distintos a corriente cero por redondeo (§II.5.2):
conserva flancos y relojes, pero no promete identidad literal de la bitácora.
El informe de fase 3 cuantifica la excepción y mantiene visibles los conteos.

En v0.3.1 la proyección lineal tiene una ruta directa sin Newton, con factores
de rango reutilizables para índice 2. El paso lineal cachea h exacto, sin
segunda corrección. Se conservan pivotes, precisión extendida y comprobación
de RHS inconsistente. LU conserva patrones no nulos y el respaldo los copia.
El residual Newton de un candidato aceptado se conserva sólo para el mismo
punto en la siguiente iteración. La estimación temporal de raíces mantiene
la cara negativa y requiere integrar hasta el evento. Los riesgos y sus
regresiones están en el informe de fase 3, etapa 2 y RENDIMIENTO.md.


## Localizador y diagnóstico, v0.3.2

Las fuentes seno nativas con superficies activas limitan el paso efectivo
por T/8, incluso con adaptativo=0. El límite es conservador: considera
la menor T de las fuentes presentes, sin podar todo el grafo de dependencias.
PWM, muestreo y tiempo muerto ya tienen tiempos exactos en la cola. Un reloj
inerte no añade disipación ni reinicios. Las máquinas con eventos angulares
limitan el avance previsto a 15 grados eléctricos; se rechaza el candidato
si excede ese ángulo, para cubrir aceleraciones. Los senos y su DAG simple
(constante, ganancia, suma y producto) se evalúan analíticamente dentro de
la búsqueda; los estados continuos usan el interpolante.

El muestreo cronológico elige el primer subintervalo entre las superficies.
Si muestra un cruce interior con extremos válidos se subdivide y reintenta.
En ramas afines de diodo/SCR/IGBT se comprueba el signo de la derivada de la
cúbica (incluido su vértice): sólo con certificado de monotonía se permiten
las anclas físicas del paso original en la corrección secante. Las demás
correcciones permanecen en el subintervalo aislado; si no convergen se reduce
el paso. No se confirma un vector interpolado.

No hay garantía universal de detectar pares de raíces de callbacks arbitrarios
o transiciones más estrechas que la partición. Para preservar el costo de los
circuitos de potencia, los pasos sin candidato por extremos ni comparador o
saturación no construyen Hermite completo: dejan una advertencia tipo 8 de
intervalo no certificado. Un medio paso Euler que viole una superficie con
extremos válidos deja una advertencia tipo 5; no se subdivide indefinidamente
una cancelación algebraica cercana a cero. Esa advertencia también puede
corresponder a un cruce real y exige refinamiento del usuario. Se eligió la
alternativa de diagnóstico permitida por I1; no se afirma que esos intervalos
estén libres de eventos. El interpolante lineal de respaldo, usado si no se
pueden calcular derivadas consistentes, deja una advertencia tipo 7.

La bitácora CSV conserva estos diagnósticos (una advertencia por clase e
inicialización, además de los rechazos efectivos). Tipo 5: subdivisión o
violación interior; tipo 6: límite periódico/angular aplicado (`paso` solicitado,
`error` límite efectivo); tipo 7: respaldo lineal; tipo 8: intervalo general
sin certificado interior (`paso` = ancho). No producen caras t−/t+ ni una
actualización discreta. El banco compara eventos discretos de tipos 0–3 y
presenta los tipos >=4 por separado, sin quitarlos del CSV ni del contador total.

`c.simular(..., newton_sin_reuso=True)` o `c.iniciar` con esa opción fuerza
Jacobiano y LU nuevos en cada corrección Newton, tanto de paso como algebraica.
No fuerza correcciones si el residual ya cumple el criterio, ni desactiva
las cachés de circuitos lineales o de matrices E/K. Es independiente de
`cache_max`. En C se usa `ks_newton_sin_reuso(c, 1)` antes de iniciar.
La estructura ABI de opciones permanece intacta. `aciertos_cache` cuenta
ahora sólo aciertos LRU; `ks_reutilizaciones_newton` y la clave Python
`reutilizaciones_newton` cuentan el factor privado. En v0.3.1 estaban mezclados.
Save/restore incluye esta configuración, ambos contadores y los factores.


## Robustez Shockley, v0.3.3

El limitador pnjlim se comparte en paso, proyección e inicialización. La
consistencia Shockley usa correcciones incrementales; una homotopía gmin
opcional sólo acepta la solución final con gmin=0 y el residual verdadero
<1e-11. No se cambian la exponencial, su Jacobiano ni los parámetros físicos.
El arranque trapezoidal con Shockley usa dos medios Euler para amortiguar
capas rápidas de L/Roff sin generar marcadores de conducción artificiales.
Los demás circuitos conservan su arranque. Los límites Newton son configurables
sin ampliar estructuras ABI; límites, diagnóstico y contadores forman parte
del respaldo. Véase [SHOCKLEY_Y_NEWTON.md](SHOCKLEY_Y_NEWTON.md).


## Capa de documentos y servicios — fase 4A

`catalogo` contiene los metadatos y el adaptador de cada tipo. `modelo` conserva
JSON v1, valida expresiones mediante descenso recursivo y obtiene redes con unión
de conjuntos. La geometría es independiente de la conectividad: cruces sin unión
no conectan. El compilador hace dos pasadas: componentes físicos/estados y después
señales, de modo que el orden visual no impone el orden de dependencias. Se
conserva el orden de nodos etiquetados y de componentes para reproducir los
constructores anteriores. Las máquinas se compilan por la API nativa, sin
integradores adicionales ni código Python persistido en el documento.

La fachada `import kapsim` carga el adaptador ctypes solo a petición. El editor
futuro, el servidor y Resultado pueden importarse sin abrir la DLL. `servicio`
lanza procesos spawn con una cola acotada: cada uno compila y simula un documento
inmutable y escribe NPZ sin pickle. Un hilo del padre supervisa progreso, plazo y
salida del proceso. Cancelar termina realmente el trabajador. Los archivos de
trabajo se conservan en el directorio configurado; no hay limpieza automática de
fuentes ni resultados.

La ampliación de integración C es `ks_observar_progreso`: un observador de solo lectura
llamado cada N pasos aceptados y al finalizar, que puede solicitar cancelación.
No se fracciona el horizonte ni se fuerza un paso para informar progreso. El
observador no debe modificar/reentrar el mismo circuito. Su puntero y contexto
son recursos externos de la aplicación y no forman parte del estado numérico
save/restore; las cachés, factores y contadores numéricos conservan el contrato
anterior. La prueba C compara todas las filas bit a bit con/sin observador.

El WebSocket transmite una vista reciente acotada y progreso; NPZ/CSV son el
registro completo con ambas caras y bitácora. Min/max conserva picos y pares de
caras. Su presupuesto puede superarse por la unión de canales/eventos.

El proceso servidor escucha solo loopback; token Bearer, filtro Host/Origin,
archivos relativos y resueltos dentro del directorio, sin CORS ni evaluación de
código. El perfil de sesión permanece dentro del proyecto por la restricción de
escritura de este encargo. Se aplican límites al cuerpo, cola, simultaneidad y
plazo. El editor Qt y sus osciloscopios usan este servicio sin cargar el motor en el hilo GUI.

El parser C también reconoce descriptores lineales y las cargas/reductor existentes; son nuevas rutas de construcción, con las mismas estampas y sin cambiar el algoritmo numérico.

## Final a un ULP — 4B

Si los dos medios Euler requieren un punto medio igual a un extremo por redondeo,
se ejecuta un único Euler hasta el extremo canónico. No se omite el intervalo ni
se desplaza el evento o el horizonte. Las regresiones buck/boost alcanzan 40 ms
sin rechazos y conservan bit a bit el prefijo de la trayectoria.


## Editor Qt — etapa 4B

El editor importa catálogo/documento, nunca el adaptador ctypes. Sesion agrupa cada
edición en un comando QUndoStack con antes/después; la escena es una proyección
reconstruible y los ids no cambian al mover, rotar, guardar o deshacer. El movimiento
se confirma fuera del evento del item para no destruir su emisor. Cablear hacia un
cable crea la unión y divide la polilínea dentro de una sola transacción. Los puertos
condicionales y los símbolos proceden del catálogo. Parámetros acoplados pueden
editarse atómicamente; el mismo validador seguro comprueba sus expresiones.

Se guardan borradores incompletos de forma atómica, con problemas visibles. Las
preferencias/recuperación son locales al proyecto. La configuración de QSettings
usa un archivo INI explícito, sin escribir en el registro de Windows. Qt 6 maneja
HiDPI; SVG propios y fuente del sistema. En el cierre de 4B, la integración y los osciloscopios en GUI
quedaban para 4C; se describen implementados en la sección siguiente.

El portapapeles usa JSON marcado y un contenedor nativo creado por Qt. Se retiró
QMimeData Python de esa ruta tras reproducir un fallo de finalización con Qt 6.12
(descrito en el informe). Los trabajadores desactivan cuadros de error de Windows
antes de cargar la DLL y habilitan faulthandler en un archivo del trabajo; solo
publican éxito después de liberar el motor.

En integración adaptativa, si no existe mitad representable del intervalo, se
compara Euler con trapecio sobre el intervalo completo. Es un estimador conservador
O(h²) con las mismas normas y tolerancias; no se omite el control de error.


## Fase 4C: resultados y coordinación Qt

SimulacionGUI coordina Gestor mediante QTimer; nunca importa el motor ctypes. El documento se copia antes de ejecutar. Cancelar usa un hilo auxiliar para que terminar/join del proceso no bloquee el evento del botón. Los fallos conservan sus nombres y se resaltan sobre ids del documento simulado. El éxito solo llega tras liberar el circuito.

El Scope es un constructor gráfico sin estampa ni incógnitas. Sus entradas se resuelven desde el grafo de señales y se omiten al conectar al C. Los paneles guardan señales, cursores y rangos; las modificaciones son comandos de documento. Resultado conserva los datos completos: min/max se usa solo para dibujo; media y RMS integran la interpolación lineal de las muestras con ponderación temporal y dt=0 para caras coincidentes. Las sondas derivadas de barrido usan el documento de cada trabajador.

El catálogo define nombres, glifos y variantes de fuentes; el mismo pintor produce lienzo y miniaturas. Los textos de nombre/valor son hijos del componente para seguir su arrastre y se colocan evitando símbolos/textos/caminos. Al cambiar tema se invalida cada caché de Qt. La pantalla de inicio conserva PNG de miniaturas como bytes, sin objetos QPixmap globales después de finalizar Qt.

Las curvas completas se muestran al terminar; el progreso transmite bloques originales, conservando ambas caras de eventos. Los osciloscopios usan pyqtgraph y pueden flotar o acoplarse. No cambia el núcleo numérico ni su ABI.


## Jerarquía, ciclo de vida y flujo — 4D

Documento v2 es la fuente única. Sesion mantiene raíz/ruta; todos los comandos guardan antes/después de la raíz, incluso desde un hijo. El compilador aplana puertos, etiquetas y máscaras antes de crear el circuito, sin agregar estados. Metadatos de orden preservan estampado y columnas. El índice de escena, los cachés de símbolos, fondo, formas de cables y rótulos son vistas descartables; movimientos sólo actualizan objetos incidentes.

El tema QSS pertenece a QApplication y se aplica sólo cuando cambia el tema. Cerrar una ventana detiene sus timers y trabajadores y programa su destrucción con WA_DeleteOnClose. close/deleteLater toleran repetición de clientes; no se conservan widgets de ventanas cerradas. La prueba independiente que provocaba access violation y la destrucción de 60 ventanas cubren esta ruta; no sustituyen una garantía sobre todos los fallos internos de Qt.

El trabajador escribe bloques confirmados a flujo.bin y publica el número de filas disponibles después de flush. Gestor.parcial lee bloques limitados; WebSocket los transmite en orden y la GUI consulta a 4 Hz. La vista GUI conserva hasta 100.000 filas recientes; Resultado final conserva el registro completo. No se modifican C, estados, tiempos ni tolerancias. Cancelación y fallos siguen aislados por proceso.

Los Scope conservan curvas, ejes y cursores durante actualizaciones. La reducción min/max ordena por tiempo y conserva picos; connect=all con segmentación desactivada dibuja una línea continua. Autoescala Y usa los datos originales del intervalo X visible. Medidas ponderadas usan muestras originales, no el dibujo reducido.

Las entradas numéricas se comprueban antes de convertir a double; los enteros enormes producen ValueError contextual/HTTP422. La ABI Python conserva RuntimeError para opciones float NaN/Inf del método simular por compatibilidad. Los errores REST de archivo exponen nombres relativos; sólo el registro local contiene el detalle de sistema.
