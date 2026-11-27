# Rendimiento y reproducción — v0.3.0

El núcleo conserva C99, libc/libm, el descriptor monolítico y LU densa con
pivoteo parcial. No se cambiaron las ecuaciones de máquinas ni el horizonte,
PWM, tiempo muerto o paso de los ejemplos. El informe medido está en
`03_entregables/INFORME_FASE3.md`, relativo a la raíz del proyecto canónico.

## Banco

Desde `02_trabajo/kapsim`:

```powershell
python -B herramientas/compilar.py --probar
python -B herramientas/benchmark.py referencia
python -B herramientas/benchmark.py medir --etiqueta mi_medicion
```

La primera orden ejecuta toda la batería. La segunda extrae el commit
`e3accde` (fase 2), instrumenta sólo cuentas y compila una DLL independiente.
Conserva las referencias completas existentes; no las reemplaza. Necesita
GCC y el historial Git local. La tercera exige una etiqueta nueva. Todo queda
dentro de `02_trabajo/fase3/`; los temporales permanecen en ese proyecto.

Se miden buck, rectificador/inversor de 18 unilaterales, inducción (2,5 s),
BLDC Hall, síncrona y PMSM FOC (0,2 s, 10 kHz, hmax=10 µs). Se conserva la
mediana de tres tiempos, salvo FOC con una ejecución. La ventana incluye
inicialización, integración y copia NumPy; excluye CSV/NPZ y gráficos. Los
tiempos de una máquina compartida dependen de la carga del sistema.

Las referencias h y h/2 almacenan los canales físicos relevantes y las
bitácoras completas. La comparación interpola conservando caras, en la unión
de las tres mallas. Para cada canal exige literalmente:

```text
max|nueva(h) − referencia(h)| ≤ 0,5 max|referencia(h) − referencia(h/2)|
```

No añade un suelo de tolerancia. Los conteos discretos se comparan por nombre
y tipo. `eventos_iguales=false` queda visible cuando existe una diferencia,
aunque el informe aporte una justificación física de corriente cero.

## Rutas numéricas

- `algebraico.c`: en eventos regulares mantiene todos los estados
  diferenciales exactamente fijos y resuelve las restricciones del modo nuevo.
  Un fallo o masa diferencial singular vuelve a la consistencia completa de
  `numerico.c`. La prueba de masa se calcula una vez por inicialización, pues
  E es constante. No se agregan caminos eléctricos de regularización.
- `denso.c`: agrupa superficies que cruzan en el paso candidato y localiza la
  primera mediante Hermite cúbica e Illinois. Las derivadas se obtienen del
  descriptor. En reinicio Euler usa interpolación lineal por medio paso. La
  interpolación propone tiempo, nunca un estado confirmado: se integra hasta
  ese extremo y se verifica la superficie. Si hace falta, corrige por secante;
  si falla, conserva la bisección con reintegración anterior. Se confirma la
  cara negativa para evitar eventos sin avance físico por redondeo. Los
  callbacks externos genéricos con dependencia temporal no declarada conservan
  la ruta anterior. No detecta tangencias o varios cruces ocultos en un paso.
- `espacios.c`: reserva memoria por circuito para pasos, proyecciones,
  localización y consistencia. E se conserva; K se reconstruye al cambiar el
  vector completo de modos; b(t) siempre se actualiza. Patrones conservadores
  de entradas posibles evitan multiplicar o limpiar ceros estructurales. Los
  callbacks nativos y la diferenciación automática reutilizan memoria propia.
  Los caminos de rango excepcionales y el crecimiento de resultados/cola
  todavía pueden asignar memoria; no se afirma ausencia universal de malloc.
- `numerico.c`: Newton modificado reutiliza LU entre iteraciones y pasos con
  el mismo modo, método y h. Refresca ante tasa de reducción >0,3, cambio de
  clave, fallo de Armijo o fallo numérico. Cada iteración calcula el residual
  verdadero y mantiene el umbral 1e-11. La LRU algebraica usa el modo como
  precondicionador y verifica con jacobiano verdadero antes de aceptar.
- La comparación de h admite diferencia relativa ≤1e-10 por redondeo. La ruta
  lineal corrige una vez con el residual de la matriz del h real, para conservar
  el LC ideal. No se redondea el tiempo ni se desplazan los eventos canónicos.
- Save/restore conserva factores, claves, orden LRU y metadatos Newton con
  copia propia: restaurar tras reinicializar reproduce incluso el último bit.

La semántica t−/t+ y el reinicio Euler tras discontinuidad real siguen siendo
los de §I.7–I.10. Los relojes coincidentes leen el mismo t− y se confirman una
sola vez. La localización densa no cambia esa regla.

## Contadores públicos

`ks_estadisticas` conserva su disposición ABI. `factorizaciones` ahora cuenta
LU y eliminaciones de rango realmente intentadas, incluidas pruebas de masa
y fallos. Una reutilización o solución triangular no es una factorización.

`ks_contadores_rendimiento(c, valores, cantidad)` requiere al menos seis
`uint64_t`: llamadas a `ks_paso`, LU reales, eliminaciones de rango, pruebas de
masa, llamadas a consistencia y refrescos de LU de Newton (paso/proyección).
`factorizaciones = lu_reales + rango`; las pruebas de masa ya están incluidas
en LU. Desde v0.3.2, `aciertos_cache` cuenta sólo aciertos LRU en pasos y
proyecciones. `reutilizaciones_newton` distingue el factor privado de Newton. `iteraciones_newton` cuenta evaluaciones de las
rutas Newton; no significa necesariamente una factorización por iteración.

## Contratos de parámetros

Los campos enteros se validan antes de ctypes: tipo integral, representación
en C int y rango semántico. Se admiten enteros NumPy; se rechazan flotantes y
bool en campos enteros. Los indicadores booleanos explícitos `referencia` e
`ideal` conservan su significado. Use `adaptativo=0` o `adaptativo=1`.

Las conversiones de placa combinan factores antes de multiplicar y comprueban
salidas finitas. Los devanados activos requieren R>0 salvo `ideal=True` en
Python o `ks_agregar_maquina_ideal` en C. Esa opción permite R=0 y conserva el
rechazo de resistencias negativas. La estructura pública de máquina mantiene
su ABI; la función alternativa expresa la decisión ideal explícitamente.

## Etapa 2 — v0.3.1

El modo alternado ejecuta A,B,A,B,A,B en procesos nuevos. A es una copia
instrumentada de v0.2.0; B se compila desde los fuentes actuales. En Windows
solicita prioridad normal y afinidad al primer núcleo permitido, y registra
el resultado efectivo en cada JSON:

```powershell
python -B herramientas/benchmark.py alternado --etiqueta etapa2/otra_corrida --pares 3
python -B herramientas/benchmark.py alternado --version-actual 1ec07ff --etiqueta etapa2/otra_v030 --pares 3
```

Informa mediana, mínimo, rango, desviación estándar, dispersión relativa y
cocientes de medianas/mínimos. Las métricas de trabajo distinguen residual de
Newton de paso, de proyección y llamadas al evaluador N; este último también
puede retornar ceros en un circuito lineal. El modelo de costo LU es Σn³/3,
no una cuenta de instrucciones reales; no incluye eliminación de rango.

En v0.3.1 el paso lineal usa h exacto en su clave y una sola solución. La
proyección lineal tampoco usa Newton. Conserva Kaa por modo y el respaldo de
rango en precisión extendida para restricciones de índice 2. Se evita volver
a ensayar índice 1 cuando Kaa acaba de resultar singular. No se regulariza.
Las claves lineales omiten estados discretos que sólo cambian b(t), y siempre
comparan el vector completo de modos que sí modifican K. La LRU sigue acotada.
La tolerancia relativa de h descrita arriba para v0.3.0 permanece sólo en
Newton no lineal, con su residual verdadero y refresco seguro.

LU conserva índices de entradas no nulas para soluciones triangulares; omite
productos por ceros exactos manteniendo el orden de los términos restantes.
Los nuevos factores de rango conservan escalas, pivotes y multiplicadores,
no una inversa. Save/restore incluye sus datos y los patrones de LU.

La localización verifica también una estimación temporal del residual físico
negativo, con la misma cota mínimo(tolerancia_evento,1e-13). Se integra hasta
el extremo; nunca se confirma Hermite como estado. Newton reutiliza el
residual de un candidato aceptado únicamente en la siguiente evaluación del
mismo punto, A, b y t; no entre pasos. Sus criterios de aceptación no cambian.

Véase `03_entregables/INFORME_FASE3_ETAPA2.md` para cifras, riesgos y límites.

El contador adicional `residuales_inicializacion` cubre el residual de la
consistencia completa, además del residual de paso y de proyección. En el
informe de etapa 2 se obtuvo como suplemento diagnóstico sin sustituir los
tiempos alternados originales. Las futuras corridas del banco lo incluyen
directamente; los evaluadores N y las verificaciones lineales no se confunden
con iteraciones de Newton.


## Localización y control de Newton — v0.3.2

Se aísla el primer subintervalo entre ocho muestras antes de Illinois; el
estado se confirma mediante integración. Los límites periódicos/angular y
los diagnósticos de intervalos sin certificado se explican en
[ARQUITECTURA.md](ARQUITECTURA.md). No se cambiaron tolerancias.

```powershell
python -B herramientas/benchmark.py alternado --version-base e273149 --etiqueta v032/otra_corrida --pares 2 --casos foc bldc
```

A se compila desde v0.3.1. La fidelidad de B sigue usando la referencia
inmutable v0.2.0, la unión de mallas y ambas caras. Los tipos 0–3 cuentan
como eventos discretos; los diagnósticos >=4 aparecen por separado en JSON
y permanecen en el CSV y en el contador total de eventos.

La opción `newton_sin_reuso=True` fuerza Jacobiano/LU nuevos en cada
corrección no lineal, tanto de paso como de proyección. Es independiente
de `cache_max`, y no invalida las cachés lineales. Se conservan el criterio
de residual verdadero, el amortiguamiento y las tolerancias de producción.
