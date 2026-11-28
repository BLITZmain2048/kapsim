# Instalación local offline

Python 3.10 de 64 bits. Desde la raíz del proyecto:

```powershell
python -m venv 02_trabajo/kapsim/.venv
02_trabajo/kapsim/.venv/Scripts/python -m pip install --no-index --find-links 05_referencias/_descargas_gui --find-links 05_referencias/_descargas --find-links 02_trabajo/fase4a/ruedas numpy PySide6_Essentials shiboken6 pyqtgraph fastapi uvicorn websockets httpx pytest pytest-qt matplotlib
```

Las cuatro partes de Essentials se concatenaron en orden, dentro de `02_trabajo/fase4a/ruedas`, y su SHA256 coincide con el manifiesto original. Las fuentes no se modificaron. Los wheels auxiliares tomli/exceptiongroup se reconstruyeron de instalaciones locales porque no estaban en las descargas; véase `DEPENDENCIAS_LOCALES.json`.

Verificación: `python -c "import PySide6.QtWidgets, pyqtgraph, fastapi, uvicorn"` con el Python del entorno. No se instala el metapaquete PySide6.

Desde `02_trabajo/kapsim`: `python herramientas/crear_wheel.py`, después `python -m pip install --no-index --no-deps dist/kapsim-0.5.0-py3-none-win_amd64.whl`. El wheel incluye la DLL. El creador local usa el formato wheel estándar y evita necesitar el paquete wheel ausente en este PC. Con herramientas de empaquetado disponibles también puede instalarse pyproject.toml mediante pip. Para compilar y probar todo: `python -B herramientas/compilar.py --probar`.

La DLL se busca primero en `KAPSIM_DLL` (ruta explícita), después junto al paquete o en su subcarpeta `bin`, y finalmente en `build`/`bin` del árbol de desarrollo. Se conserva `KAPSIM_LIB` como alias compatible. GCC y sus dependencias de ejecución deben estar disponibles; el compilador directo detecta GFortran/MinGW de este PC.

El token de API y los trabajos se guardan en el perfil **local de la aplicación dentro del directorio de trabajo configurado**, para respetar el alcance de archivos de este encargo. No se escribe en el perfil global de Windows.


La evidencia pytest se conserva por ejecución en `02_trabajo/fase4a/verificaciones/`
con fecha e id, o en la ruta explícita de KAPSIM_VALIDACION. Ya no se sobrescribe
el agregado histórico de fase 3. La DLL numérica conserva su identificación base
0.3.3 y ABI 1, ampliada con el observador; el paquete de esta etapa es 0.5.0.
Use la DLL reconstruida de 4A para el servicio, no una copia antigua sin observador.
\nAbra KAPSIM.exe en el árbol de desarrollo para iniciar la aplicación con su .venv. Para regenerar el binario, ejecute herramientas/compilar_lanzador.py con el mismo Python.\n