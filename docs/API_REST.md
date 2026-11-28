# API REST y WebSocket local /v1

En la GUI abre **Herramientas → API**, elige el directorio de trabajo e inicia el
servidor. En consola puedes usar `kapsim servidor --puerto 8765 --directorio datos_api`
desde la carpeta de trabajo. Ambos escuchan en `127.0.0.1`. Consulta
[Primeros pasos](API_PRIMEROS_PASOS.md) para Python, MATLAB, curl y PowerShell.

## Sesión y documentación interactiva

El servidor publica `<directorio>/.perfil/sesion.json` cuando está escuchando.
El archivo tiene `url`, `token` y `pid`. El perfil restringe el acceso a la
cuenta local que ejecuta KAPSIM. Desde el panel puedes copiar ambos valores
o regenerar el token. La rotación invalida las credenciales anteriores,
cierra sus WebSockets y deja que los trabajos en curso sigan ejecutándose.
El cierre normal elimina `sesion.json`.

Envía `Authorization: Bearer TOKEN` en cada solicitud y en el handshake
WebSocket. El encabezado `Host` admite `127.0.0.1` y `localhost` con un puerto
válido opcional. El servicio acepta solicitudes sin `Origin` y del mismo
origen. CORS permanece desactivado. Guarda el token en el perfil privado y
evita incluirlo en URL o archivos de código.

**Abrir documentación** abre `/ayuda-api`. La pantalla inicial es pública en
loopback y pide pegar el token. Carga `/openapi.json` con el encabezado Bearer y
aplica ese encabezado al ejecutar operaciones. `/docs`, `/openapi.json` y
`/v1/*` requieren token. La interfaz interactiva incluida funciona sin internet.
Para usar la distribución oficial de Swagger UI, indica en `KAPSIM_SWAGGER_UI`
la carpeta local con `swagger-ui-bundle.js` y `swagger-ui.css`, y vuelve a
iniciar el servidor. El navegador carga ambos recursos desde el servicio local.

## Operaciones

| Método y ruta | Contrato |
| --- | --- |
| `GET /v1/salud` | Disponibilidad. Devuelve `{"estado":"ok"}`. |
| `GET /v1/info` | Producto, versión, versión del documento y límites. |
| `GET /v1/catalogo` | Tipos, parámetros, unidades, símbolos y puertos. |
| `GET /v1/modelos?limite=100&offset=0` | Rutas relativas de los modelos del directorio y `siguiente` para paginar. El máximo por página es 1000. |
| `GET /v1/modelos/{archivo}` | Documento de un modelo a partir de su ruta relativa. Los espacios y otros caracteres se codifican como URL. |
| `GET /v1/ejemplos` | Nombres de los ejemplos incorporados. |
| `GET /v1/ejemplos/{nombre}` | Documento JSON de un ejemplo, por ejemplo `buck`. |
| `POST /v1/validar` | Acepta un documento directo o el cuerpo de simulación. Devuelve validez, cantidad de componentes y nodos. |
| `POST /v1/simulaciones` | Encola una simulación. Devuelve 202 y el identificador. |
| `GET /v1/simulaciones/{id}` | Estado, progreso y, cuando están disponibles, estadísticas o causa del fallo. |
| `POST /v1/simulaciones/{id}/cancelar` | Cancela el trabajo y devuelve su estado. `DELETE /v1/simulaciones/{id}` es equivalente. |
| `GET /v1/simulaciones/{id}/resultados` | Resultados en JSON, CSV o NPZ. Devuelve 409 hasta que el trabajo esté completado. |
| `POST /v1/barridos` | Encola la cuadrícula cartesiana. Devuelve 202 y los identificadores en ese orden. |
| `WS /v1/simulaciones/{id}/ws` | Progreso y filas originales de la simulación. |

La lista de modelos omite enlaces y carpetas internas. Un `archivo` debe ser
relativo al directorio elegido, terminar en `.kapsim` y permanecer dentro de
la carpeta tras resolver enlaces. El servicio rechaza rutas absolutas, nombres
reservados, traversal y accesos a sus carpetas internas.

## Solicitar una simulación

La petición admite `documento` como objeto JSON o `archivo` como ruta relativa
servida. Los campos opcionales son `parametros` y `tiempo_limite` (segundos de
pared por trabajador). El siguiente cuerpo supone un archivo local
`convertidores/buck.kapsim` en el directorio del servidor.

```json
{
  "archivo": "convertidores/buck.kapsim",
  "parametros": {"L.L": 0.001},
  "tiempo_limite": 60
}
```

Para usar el buck incorporado, obtén `GET /v1/ejemplos/buck` y envía su objeto
como valor de `documento`. Todas las sobrescrituras se aplican a una copia
para esa petición.

| Campo en `parametros` o `barrido` | Destino |
| --- | --- |
| `L.L` | Parámetro `L` del componente `L`. |
| `Planta/Carga/R.R` | Parámetro `R` del componente `R` en el subsistema anidado. |
| `Planta/Carga.mascara.r_carga` | Variable existente `r_carga` de la máscara de `Carga`. |
| `variables.k` | Variable existente `k` del documento raíz. |

Una referencia corta como `K.K` requiere que el componente `K` sea único
en todo el árbol. Ante varias coincidencias, el error 422 incluye
`candidatas` con rutas como `A/A1/K.K`, `A/A2/K.K` y `B/K.K`. Las rutas
explícitas siguen exactamente sus niveles. Usa `./K.K` para elegir la
instancia del nivel raíz cuando su nombre también aparece en un subsistema.

Para un barrido, añade `"barrido":{"L.L":[0.0005,0.001,0.002]}`. Todas las
combinaciones se validan antes de encolar los trabajos. Los estados terminales
son `completada`, `error`, `cancelada` y `tiempo_agotado`.

## Resultados y streaming

- `formato=json` entrega `senales`, `unidades`, `datos` por filas y `eventos`.
- `formato=csv` entrega el encabezado y las filas.
- `formato=npz` entrega `datos`, `nombres`, `unidades` y `eventos`. Los dos últimos
  son textos JSON. Usa `numpy.load(..., allow_pickle=False)`.

El tiempo siempre es la primera columna. `senales=v:out,i:L` selecciona
hasta 64 señales. `puntos=2000` es el presupuesto por señal de la decimación
mín/máx (rango de 4 a 20 000). La unión de picos y caras de eventos puede
superar el presupuesto. Usa `puntos=0` para conservar todas las filas.

El WebSocket transmite objetos `tipo: "progreso"` y `tipo: "muestras"`.
Cada bloque incluye `senales`, `unidades`, `datos` y `desde_fila`, con hasta
2048 filas originales. El servidor drena las filas anunciadas antes de
cerrar la conexión tras el estado terminal. El resultado descargable es la
referencia para exportar una corrida completa y sus eventos.

## Errores y límites

Las respuestas HTTP de error usan `application/problem+json` (RFC 9457).
`campo` indica qué debe revisarse y `causa` contiene el diagnóstico.

```json
{
  "type": "about:blank",
  "title": "Contenido inválido",
  "status": 422,
  "detail": "Seleccione json, csv o npz",
  "campo": "formato",
  "causa": "Seleccione json, csv o npz"
}
```

El servidor admite por defecto 2 trabajadores simultáneos, 32 trabajos
no terminales, 1 MiB por petición y hasta 300 s de pared por trabajador.
Una geometría, expresión o magnitud fuera de rango devuelve 422. Los
diagnósticos HTTP omiten las rutas absolutas del sistema. En el contrato
WebSocket, el acceso no autorizado se rechaza durante el handshake o
se cierra con código 1008 tras una rotación.
