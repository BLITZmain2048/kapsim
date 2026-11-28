# KAPSIM 0.5.0 — esquemas, potencia, máquinas y control

Simulador de circuitos conmutados y control, núcleo C99 compartido sin dependencias
externas numéricas, consola y envoltorio ctypes. SI instantáneo, MNA descriptor,
LU densa, eventos y estados continuos/discretos en un solo motor.

## Inicio rápido

1. En esta carpeta, haga doble clic en **KAPSIM.exe**. El lanzador abre el editor sin consola con el entorno local `.venv`. También puede arrastrar uno o varios archivos `.kapsim` al ejecutable.
2. Abra un ejemplo desde Inicio y pulse **Simular** o F5. El osciloscopio dispone de Tiempo, Mediciones, Espectro y XY. Ctrl+K abre la paleta y Ctrl+F busca en el esquema.
3. Abra **Herramientas → API** para iniciar el servidor local y consultar su URL, token y ejemplos de cliente. **Ayuda → API · Primeros pasos** explica cómo llamar a la API.

La guía describe el editor, el análisis de armónicos y la instalación del wheel sin conexión. [Guía de usuario](docs/GUIA_USUARIO.md) · [Instalación](docs/INSTALACION.md).

El informe reúne las verificaciones de la versión 0.5.0. La rueda para Windows se conserva junto al informe. [Informe 0.5.0](../../03_entregables/INFORME_V0_5_0.md) · [Wheel 0.5.0](../../03_entregables/kapsim_v050/kapsim-0.5.0-py3-none-win_amd64.whl)

## Compilar y probar

Desde esta carpeta, en esta máquina:

```powershell
.\build.bat --probar
```

Detecta `gcc` o usa el GCC 13.2 de GFortran ya instalado. `CC` permite elegir otro
GCC compatible. No instala programas. Necesita Python 3, NumPy, Matplotlib y
pytest para la capa Python/pruebas. Los archivos intermedios quedan en `build/`
y `_temporales/` dentro del proyecto. El núcleo sólo enlaza libc y libm.

Con una instalación completa de CMake y un compilador en PATH:

```powershell
cmake -S . -B build_cmake -G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release
cmake --build build_cmake -j 2
ctest --test-dir build_cmake --output-on-failure
```

El CMake 3.25 distribuido con MATLAB en esta máquina permite compilar pero no
incluye `ctest.exe`. Aquí se usa `build.bat --probar` para ejecutar la batería.
También se probó la DLL producida por CMake mediante la prueba C y pytest.
Linux/macOS y MSVC no fueron compilados durante este encargo.

## Ejecutar

```powershell
.\build\kapsim.exe run examples\buck.ksim -o ..\..\03_entregables\buck.csv
$env:PYTHONPATH="$PWD\python"
python examples\graficar.py
```

`KAPSIM_LIB` selecciona una biblioteca distinta. Los CSV y bitácoras de los
ejemplos se conservan en `03_entregables/ejemplos_fase1`; los PNG se conservan
allí y en `examples/` según el encargo. Los archivos inválidos producen error.

```python
from kapsim import Circuito

with Circuito() as c:
    c.nodo('g', referencia=True)
    c.nodo('a')
    c.nodo('b')
    c.agregar('V', 'fuente', ('a', 'g'), p=[1])
    c.agregar('R', 'serie', ('a', 'b'), p=[1000])
    c.agregar('C', 'filtro', ('b', 'g'), p=[1e-6, 0])
    r = c.simular(tiempo_final=.005, paso_max=1e-5)
    print(r['v:b'][-1], c.estadisticas)
```

Los resultados NumPy son copias independientes. Las filas `lado=-1/+1` son los
límites izquierdo/derecho de eventos y pueden compartir t. No se debe promediar
aritméticamente una salida adaptativa para obtener potencia media: se integra
ponderando por tiempo.

La [arquitectura](docs/ARQUITECTURA.md), el [formato](docs/FORMATO_NETLIST.md) y
los [contratos](docs/CONTRATOS_MODELOS.md) describen ecuaciones, parámetros,
semántica y límites. El [informe de entrega](../../03_entregables/INFORME_FASE1.md)
contiene medidas y cobertura. No se afirma equivalencia comercial con PLECS.

## Máquinas y accionamientos

La fase 2 incorpora DC fija/campo independiente, PMSM saliente, inducción jaula
y rotor bobinado, síncrona con campo y amortiguadores y BLDC con Hall. Las
ecuaciones eléctricas y mecánicas se resuelven juntas en C; los constructores
Python no integran estados. Véase [modelos y convenciones](docs/MODELOS_MAQUINAS.md)
y el [informe de fase 2](../../03_entregables/INFORME_FASE2.md).

Después de compilar, desde esta carpeta:

```powershell
$env:PYTHONPATH="$PWD\python"
$env:KAPSIM_LIB="$PWD\build\kapsim_core.dll"
python -B examples\maquinas\graficar.py
```

Genera arranque directo de inducción, PMSM con inversor PWM y FOC, generador
síncrono con carga y BLDC con conmutación Hall. `--caso pmsm_foc` ejecuta sólo
ese ejemplo; `--solo-graficos` vuelve a dibujar los datos conservados. El FOC
simula 0,2 s con PWM de 10 kHz, paso máximo de 10 µs y tiempo muerto de 2 µs;
su rendimiento se mide con el banco de fase 3 descrito abajo.

Los PNG quedan en `examples/maquinas/` y en
`03_entregables/ejemplos_fase2/`. Esa entrega contiene CSV con columnas
seleccionadas, NPZ con todas las incógnitas y caras de eventos, bitácoras,
metadatos y SHA256. No se suavizan ni remuestrean las curvas. Los cuatro
circuitos están en `examples/maquinas/accionamientos.py`. Las máquinas se
construyen mediante API C/Python; su sintaxis específica en `.ksim` queda
pendiente. `kapsim.unidades` convierte explícitamente datos de placa a SI.

La batería completa se ejecuta con `build.bat --probar`. Desde la raíz del
proyecto canónico, la regresión independiente adicional es:

```powershell
python -B 02_trabajo/fase1_1/ejecutar_revision.py
```

El ejecutor conserva una carpeta nueva por corrida y usa copias idénticas de
los scripts protegidos de revisión, sin editar `04_notas/revision_fase1/`.

## Rendimiento — fase 3 (v0.3.0)

Desde esta carpeta:

```powershell
python -B herramientas/compilar.py --probar
python -B herramientas/benchmark.py referencia
python -B herramientas/benchmark.py medir --etiqueta mi_medicion
```

El banco conserva trayectorias h/h2 de fase 2 y mide seis casos, con mediana
de tres ejecuciones salvo FOC. Elija una etiqueta nueva para cada medición.
Compara todos los canales seleccionados y los conteos discretos; conserva
las diferencias justificadas de eventos a corriente cero como datos visibles.
Consulte [rutas y contratos numéricos](docs/RENDIMIENTO.md) y el
[informe de fase 3](../../03_entregables/INFORME_FASE3.md) para tiempos,
fidelidad y límites. Se mantienen los mismos ejemplos y opciones de paso.
Las resistencias de máquina nulas requieren ahora `ideal=True` explícito.

Los ejemplos regenerados de v0.3.0 quedan en `examples/maquinas/fase3/` y
`03_entregables/ejemplos_fase3/`. Con PYTHONPATH y KAPSIM_LIB configuradas:

```powershell
python -B examples/maquinas/graficar.py --destino ../../03_entregables/ejemplos_fase3_otra
```

Use un destino nuevo para conservar las entregas anteriores. La batería de
cierre contiene 148 pruebas Python y tres ejecutables C; el revisor añade 22
casos adversos. El informe cuantifica las diferencias de eventos a corriente
cero y el rendimiento, sin afirmar igualdad literal de bitácoras.

## Rendimiento v0.3.1

Desde esta carpeta, `python -B herramientas/benchmark.py alternado --etiqueta
etapa2/otra_corrida --pares 3` compara v0.2.0 y los fuentes actuales en procesos
nuevos intercalados, con prioridad/afinidad registradas. No reemplaza la
referencia inmutable. `--version-actual 1ec07ff` permite medir v0.3.0.
La batería actual tiene 152 pruebas Python y tres ejecutables C, más 22 casos
adversos del revisor. Consulte [el informe de etapa 2](../../03_entregables/INFORME_FASE3_ETAPA2.md)
y [la documentación numérica](docs/RENDIMIENTO.md).


## Raíces y diagnóstico — v0.3.2

El comparador a 1 kHz detecta 20 cruces en 10 ms con todos los pasos solicitados
por el revisor, incluido 1,3 ms. El paso efectivo de fuentes seno con superficies
activas se limita a T/8; Hall limita el avance a 15 grados eléctricos.
Los intervalos generales sin certificado interior se advierten en la bitácora.
Consulte las clases 5–8 y sus limitaciones en [arquitectura](docs/ARQUITECTURA.md).

`c.simular(..., newton_sin_reuso=True)` fuerza factores frescos por corrección,
independientemente de `cache_max`. `aciertos_cache` mide LRU y
`reutilizaciones_newton` mide el factor privado. Véase el
[informe v0.3.2](../../03_entregables/INFORME_V0_3_2.md) para regresiones,
dos pares alternados FOC/BLDC y 33 canales de fidelidad.


## Robustez Shockley — v0.3.3

Limitación logarítmica de unión en todas las rutas Newton, correcciones
incrementales de consistencia y respaldo por continuación gmin que termina
en cero. El arranque trapezoidal con Shockley amortigua capas rápidas mediante
dos medios Euler. Las tolerancias y el modelo físico se conservan.

Los límites se configuran con `newton_paso`, `newton_algebraico`,
`newton_consistencia` y `newton_continuacion` (100/30/100/150 por defecto).
Véanse [detalle numérico](docs/SHOCKLEY_Y_NEWTON.md) y
[validación v0.3.3](../../03_entregables/INFORME_V0_3_3.md).


## Documentos y API local — fase 4A

Entorno offline preparado en `.venv` (Qt Essentials, pyqtgraph y FastAPI).
Consulte [instalación](docs/INSTALACION.md), [API Python](docs/API_PYTHON.md),
[formato .kapsim](docs/FORMATO_KAPSIM.md), [catálogo](docs/CATALOGO.md) y
[API REST/WebSocket](docs/API_REST.md). Esta etapa entrega la base compartida;
el editor de esquemas Qt corresponde a 4B.

Desde esta carpeta, con el entorno activado:

```powershell
python -B herramientas/compilar.py --probar
python herramientas/crear_wheel.py
python -m pip install --no-index --no-deps --force-reinstall dist/kapsim-0.5.0-py3-none-win_amd64.whl
kapsim run examples/arranque_induccion.kapsim -o salida.csv
kapsim servidor --puerto 8765 --directorio ../../02_trabajo/fase4a/api_local
```

Los seis convertidores y cuatro accionamientos tienen documentos editables
`examples/*.kapsim`. Los originales se conservan. Los scripts que llamen a
`Modelo.simular`/`barrido` deben proteger su entrada con `if __name__ == '__main__':`
en Windows. La API ctypes `Circuito` sigue disponible para uso directo.


## Editor nativo — etapa 4B

Abra `KAPSIM.bat`, o con el entorno activado:

```powershell
kapsim gui examples/editor/buck_esquema.kapsim
```

Biblioteca por categorías, cableado ortogonal con uniones, etiquetas/referencias,
inspector con expresiones, variables, solver, deshacer/rehacer, recuperación y temas
claro/oscuro. Véase [el manual del editor](docs/EDITOR.md). La simulación dentro de
la ventana y los osciloscopios corresponden a 4C; el servicio Python/REST de 4A sigue
operativo. La corrección del reinicio a un ULP permite buck/boost exactamente a 40 ms.


## Escritorio — fase 4C, versión 0.4.0

Abra `KAPSIM.exe` o `KAPSIM.bat`; `kapsim gui examples/buck.kapsim` abre un ejemplo. Símbolos de convención IEC, ejemplos dispuestos por topología, biblioteca con miniaturas, Simular/Detener, osciloscopios con cursores/medidas y barridos. El motor corre en trabajadores. Consulte [la guía con capturas](docs/GUIA_USUARIO.md) y [el contrato de símbolos](docs/SIMBOLOS.md). `python -B herramientas/compilar.py --probar` ejecuta C y Python/Qt offscreen. Durante el cálculo el osciloscopio muestra bloques parciales por serie. Al finalizar aparecen todas las muestras.


### Jerarquía y flujo de resultados

`KAPSIM.exe` o `kapsim gui examples/pmsm_foc.kapsim`. Ctrl+G agrupa, doble clic entra, las migas vuelven y Ctrl+Shift+G desagrupa. El formato v2 migra v1 automáticamente. Goto/From y etiquetas admiten alcance local/global. El Scope ofrece árbol de señales, actualización parcial durante corrida y autoescala por panel; Shift+arrastrar un puerto añade una traza. Los valores se presentan con prefijos SI. La guía [GUIA_USUARIO.md](docs/GUIA_USUARIO.md) documenta límites y manejo del cableado.
