# API de KAPSIM en cinco minutos

## 1. Inicia el servidor desde KAPSIM

Abre **Herramientas → API** o pulsa el indicador **API detenida** de la barra de
estado. En **Modelos en** puedes elegir la carpeta con tus archivos `.kapsim`.
Deja el puerto en **Automático** y pulsa **Iniciar servidor**. Cuando aparezca
**API escuchando**, el panel mostrará la dirección local.

## 2. Autoriza el navegador

Pulsa **Copiar token** y luego **Abrir documentación**. Pega el token en
**Token Bearer** y pulsa **Autorizar**. Abre `GET /v1/info` y ejecuta la
operación. La respuesta incluye la versión y los límites del servidor.

Los botones **Copiar URL**, **Copiar token** y **Copiar ejemplo** están en el
mismo panel. El ejemplo puede leerse y ejecutarse en Python, MATLAB, curl o
PowerShell. Lee la sesión desde el archivo privado de la carpeta seleccionada.

## 3. Simula el buck desde Python

Desde la carpeta donde iniciaste KAPSIM, usa el mismo entorno de Python con
el extra `kapsim[api]`. En caso de usar una carpeta de trabajo personalizada,
puedes indicar el archivo de sesión con `Cliente(sesion=...)`.

```python
from kapsim.cliente import Cliente

with Cliente() as api:
    print(api.info())
    resultado = api.simular(api.ejemplo("buck"), senales=["v:out"])
    print(resultado.t[-1], resultado["v:out"][-1], resultado.unidades["v:out"])
```

También puedes ejecutar `python examples/api/simular_buck.py` desde el
repositorio. El buck incorporado está disponible aunque no tengas archivos
en el directorio de trabajo.

## MATLAB, PowerShell y curl

- En MATLAB, desde la raíz del repositorio, ejecuta
  `addpath('examples/api'); r = kapsim_simular()`. Para una carpeta personalizada
  pasa la ruta de `.perfil/sesion.json` a `kapsim_simular`.
- En PowerShell, ejecuta `.\examples\api\kapsim.ps1` para simular el buck o
  `.\examples\api\curl.ps1` para consultar la versión con curl.
- En una consola POSIX, ejecuta `sh examples/api/curl.sh`. Los scripts aceptan
  la variable `KAPSIM_SESION` con la ruta del archivo de sesión.

Puedes volver al panel para detener el servidor o regenerar el token. La
opción de inicio automático queda desactivada al instalar. La GUI cierra el
servidor que inició al salir.

Consulta los contratos [REST](API_REST.md) y [Python](API_PYTHON.md) para
simulaciones en segundo plano, flujos WebSocket, barridos y errores.
