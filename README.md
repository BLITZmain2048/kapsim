# KAPSIM — fase 1

Simulador de circuitos conmutados y control, núcleo C99 compartido sin dependencias
externas numéricas, consola y envoltorio ctypes. SI instantáneo, MNA descriptor,
LU densa, eventos y estados continuos/discretos en un solo motor.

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
