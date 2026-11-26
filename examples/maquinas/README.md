# Ejemplos de máquinas

Ejecutar `python -B examples/maquinas/graficar.py` desde la carpeta de código,
con `PYTHONPATH=python` y la DLL compilada. Véase el README principal para
PowerShell. El constructor común está en `accionamientos.py` y los parámetros
se expresan en SI. `--caso` acepta `induccion`, `pmsm_foc`, `sincrona` o
`bldc_hall`; `--solo-graficos` usa los NPZ existentes sin volver a simular.

| Ejemplo | Horizonte / paso máximo | Descripción de la figura |
| --- | --- | --- |
| [Inducción](induccion.png) | 2,5 s / 50 µs | Velocidad desde reposo, par oscilante de arranque, corrientes abc y tensiones durante los últimos 40 ms; la línea discontinua indica velocidad síncrona. |
| [PMSM FOC](pmsm_foc.png) | 0,2 s / 10 µs | Referencia de velocidad de 50 rad/s a los 10 ms, respuesta del eje, par, corrientes de fase y seguimiento dq. Inversor explícito de 48 V, PWM centrada de 10 kHz y tiempo muerto de 2 µs. |
| [Generador síncrono](sincrona.png) | 0,15 s / 20 µs | Velocidad impuesta 50π rad/s, par negativo según convención de motor, corrientes hacia la carga de 10 Ω/fase y tensiones de los últimos 40 ms; campo de 4 V. |
| [BLDC Hall](bldc_hall.png) | 0,1 s / 10 µs | Aceleración, par con rizado, corrientes de fase y tres señales Hall. Estas últimas se desplazan verticalmente 0, 1,3 y 2,6 únicamente para distinguirlas. Conducción de 180° por fase. |

Destino de ingeniería general: PNG de 1600×1600 píxeles, 160 ppp, sin destino
editorial específico. Las curvas usan color y estilos de línea distintos.
Se inspeccionaron los PNG generados para comprobar rótulos, unidades, leyendas
y ausencia de recortes. No se declara una certificación de accesibilidad.

No se filtra, suaviza, diezma ni remuestrea ninguna trayectoria. Las dos
ampliaciones de tensión están declaradas en el título del panel. No hay
intervalos de incertidumbre: se muestra una realización determinista de cada
modelo, no datos experimentales. Los ejemplos con arranque no pretenden que
todo el horizonte sea régimen permanente.

En `03_entregables/ejemplos_fase2/`, cada caso conserva:

- NPZ con todas las columnas del descriptor y filas t−/t+; `nombres` identifica
  las columnas de `datos`.
- CSV de señales seleccionadas, con 17 cifras significativas y ε_E; la
  selección de columnas no elimina pasos ni caras de eventos.
- CSV de bitácora, metadatos de solver, tiempos de ejecución y hashes de la
  biblioteca y del constructor. `SHA256.json` identifica los artefactos.

Las energías de estas cuatro trayectorias son diagnósticos adicionales. Las
pruebas de aceptación y refinamiento h/h/2 están en `tests/` y en
`03_entregables/INFORME_FASE2.md`. La realimentación anti-windup del FOC usa
la tensión disponible del modulador, incluyendo anticipación; no estima la
caída adicional de tensión del tiempo muerto ni de los semiconductores.
