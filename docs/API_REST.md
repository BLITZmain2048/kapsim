# API REST y WebSocket local /v1

Iniciar con `kapsim servidor --puerto 8765 --directorio <carpeta de trabajo del proyecto>`. Escucha exclusivamente 127.0.0.1. Se genera un token aleatorio por sesión, se muestra una sola vez en la consola y se guarda con ACL restringida al usuario en `<directorio>/.perfil/sesion.json`. Por la restricción de este encargo a escribir dentro del proyecto, este es el perfil local de la aplicación; no se escribe en el perfil global de Windows.

Todas las rutas, incluidos `/docs`, `/openapi.json` y WebSocket, exigen `Authorization: Bearer TOKEN`. Host solo admite 127.0.0.1/localhost, con puerto opcional. Origin ajeno se rechaza y no se habilita CORS. Un archivo debe ser relativo al directorio configurado, terminar en .kapsim y permanecer dentro tras resolver enlaces; se rechazan rutas absolutas, unidades Windows y traversal. No existe endpoint de escritura de archivos arbitrarios. El token se protege de usuarios distintos; no protege de programas maliciosos que ya actúan con la misma cuenta.

```powershell
curl.exe -H "Authorization: Bearer TOKEN" http://127.0.0.1:8765/v1/info
curl.exe -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" -d '{"archivo":"rc.kapsim"}' http://127.0.0.1:8765/v1/simulaciones
```

| Método y ruta | Contrato |
|---|---|
| GET /v1/info | Versión y límites |
| GET /v1/catalogo | Definiciones declarativas, símbolos y puertos |
| POST /v1/validar | Documento directo o `{documento: …}`; errores 422 nombrados |
| POST /v1/simulaciones | `{documento: …}` o `{archivo: "relativo.kapsim"}`, `parametros` opcionales por nombre.p, `tiempo_limite`; devuelve id, 202 |
| GET /v1/simulaciones/{id} | Estado, progreso, estadísticas o error |
| POST /v1/simulaciones/{id}/cancelar | Cancelación real; DELETE al id es equivalente |
| GET /v1/simulaciones/{id}/resultados | formato=json/csv/npz, senales separadas por coma, puntos=2000; puntos=0 conserva todas las filas |
| POST /v1/barridos | Igual que simulación + `barrido: {"R1.R": [100,200]}`; producto cartesiano validado |
| GET /v1/ejemplos | Nombres disponibles |
| GET /v1/ejemplos/{nombre} | Documento del ejemplo, sin rutas arbitrarias |
| WS /v1/simulaciones/{id}/ws | Mensajes progreso y muestras; termina con estado terminal |
| GET /docs | OpenAPI legible sin CDN; JSON en /openapi.json |

```python
import httpx
with httpx.Client(base_url='http://127.0.0.1:8765', headers={'Authorization':'Bearer TOKEN'}) as c:
    id = c.post('/v1/simulaciones', json={'archivo':'rc.kapsim','parametros':{'R1.R':200}}).json()['id']
    print(c.get('/v1/simulaciones/'+id).json())
```

Predeterminados: 2 trabajadores simultáneos, 32 pendientes y 300 s de pared máximos; petición de 1 MiB. El endpoint de resultados permite 64 canales seleccionados. El WebSocket transmite bloques originales de hasta 2048 filas, con nombres de columnas y desde_fila para reensamblar. Conserva ambas caras y drena las filas anunciadas antes de cerrar tras un estado terminal. No sustituye la exportación final; un fallo o desconexión puede dejar un flujo parcial. El cliente debe enviar el token en el encabezado del handshake (Qt lo permite); no se expone en la URL. Los fallos nativos se diagnostican por salida del proceso trabajador.

El ACL del token se restablece antes de retirar herencia; así tampoco sobreviven permisos explícitos añadidos a un archivo previo. Se usa el SID real del proceso, no variables de entorno de identidad.
