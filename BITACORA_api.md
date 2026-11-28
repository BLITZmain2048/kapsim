# Bitácora de mejora/api

## 27 de noviembre de 2026

- Base `86ae76e`. Se revisaron la guía de worktrees, los contratos REST y
  Python, el informe de fase 4A y la revisión independiente. Se mantuvieron
  los casos de los scripts `ataques.py` y `extremos.py` de `tests/revisor4`.
- La REST amplía el inventario de modelos y aplica sobrescrituras de
  parámetros y máscaras a una copia por petición. `/docs`, `/openapi.json`,
  `/v1/*` y WebSocket conservan el control Bearer. La entrada del navegador
  carga el esquema después de autorizar la sesión.
- La GUI administra el proceso por stdin. La rotación cambia el token sin
  detener corridas en curso. El puerto automático queda seleccionado por
  defecto y el inicio al abrir el editor requiere activación.
- El cliente Python y los ejemplos leen el perfil local. En el cliente
  Python, una cadena señala un archivo servido y un `Path` sube el JSON de
  un archivo local.
- En Windows, los primeros ensayos detectaron que el envío del documento a
  `spawn` podía bloquear el estado mientras arrancaba el hijo. REST usa la
  ruta de la copia de entrada que `Gestor` ya guarda por trabajo. El
  servidor Windows lanza el trabajador existente con un subproceso sin
  consola y usa su salida JSON para entregar progreso y desenlace a
  `Gestor`. Las llamadas directas a `Gestor` conservan su inicio habitual.
- Los ensayos de equivalencia detectaron una carrera de cierre en Windows.
  `Gestor` espera la salida natural de los procesos que ya publicaron su
  estado terminal y vuelve a comprobar su estado tras un fallo de
  `TerminateProcess`. El ensayo pesado `pmsm_foc` usa un plazo explícito
  de 240 s para comparar las cuatro salidas bit a bit.
- El arnés de red espera al servidor real antes de ejecutar los casos
  originales y decodifica `netstat` e `icacls` con la página OEM de Windows.
- El servidor divide los bloques WebSocket anchos en función del número de
  señales. Una corrida corta PMSM reconstruyó la matriz de 102 columnas
  bit a bit mediante el cliente oficial.
- La regresión general detectó la ausencia de `errores_archivo.log`.
  Se restauró el diagnóstico local. La repetición verificó el registro
  y la respuesta HTTP sin rutas del sistema.
- El ítem 01 de la auditoría reprodujo `[1,1,9]` con `K.K`. La nueva
  búsqueda devuelve todas las coincidencias antes de tocar el modelo.
  El mismo `contratos.py` verificó el error con tres rutas y `[1,1,1]`.
  Se añadió una prueba de la ruta exacta y del rechazo antes de encolar
  por Python, REST y ambos barridos.
- La evidencia, las verificaciones y los pendientes del cierre se conservan
  en `04_notas/mejoras/api/` del proyecto.
