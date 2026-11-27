# API Python de alto nivel

La importación de `kapsim`, `Modelo` y el servicio no carga Qt ni la DLL. Solo el adaptador ctypes, o el proceso trabajador, carga la biblioteca. La API anterior `Circuito`, `opciones`, `transformar` y los módulos `maquinas`/`unidades` siguen disponibles.

```python
import kapsim as ks

modelo = ks.Modelo()
modelo.variables['k'] = 2
modelo.agregar('V', 'Fuente', valor=1, pos=(0, 0))
modelo.agregar('R', 'R1', R='100*k', pos=(160, 0))
modelo.agregar('C', 'C1', C=1e-6, pos=(320, 0))
modelo.agregar('tierra', 'G', pos=(320, 160))
modelo.conectar('Fuente.p', 'R1.p')
modelo.conectar('R1.n', 'C1.p')
modelo.conectar('Fuente.n', 'C1.n')
modelo.conectar('C1.n', 'G.p')
modelo.etiqueta('g', 'G.p', referencia=True)
modelo.etiqueta('out', 'C1.p')
modelo.parametro('R1.R', '100*k')
modelo.guardar('rc.kapsim')
```

Este bloque se ejecuta literalmente en pytest. Para simular en Windows, la llamada debe estar protegida por `if __name__ == '__main__':` cuando se ejecuta un script; los procesos usan spawn.

```python
if __name__ == '__main__':
    modelo = ks.abrir('rc.kapsim')
    res = modelo.simular(t_final=0.001, paso_max=1e-5, adaptativo=0)
    print(res['v:out'][-1], res.t[-1])
    res.exportar('salida.npz')
    res.exportar('salida.csv')
    res.graficar(['v:out'], 'rc.png')
    resultados = ks.barrido(modelo, {'R1.R': [100, 200]}, procesos=2)
```

`Resultado.datos` es una copia numpy, `nombres` conserva nombres del motor, `unidades` usa SI y `eventos` contiene la bitácora. NPZ no contiene objetos/pickle. CSV conserva las dos caras del evento. La decimación `kapsim.servicio.decimar` devuelve la unión de mínimos/máximos de todos los canales y las caras; su límite es un presupuesto por canal y puede superarse para conservar eventos.

Para observar/cancelar sin bloquear: `with Gestor(directorio) as gestor: id = gestor.crear(modelo.documento); gestor.estado(id); gestor.cancelar(id)`. Los estados son pendiente, ejecutando, completada, error, cancelada y tiempo_agotado. La cancelación termina el proceso; no deja una integración ejecutándose en segundo plano. Un resultado parcial no se presenta como completo. El plazo incluye arranque del proceso y escritura de resultados.

Los tipos, parámetros, unidades, puertos y símbolos se consultan en `kapsim.catalogo.CATALOGO`; `docs/CATALOGO.md` se genera desde ese módulo. Las máquinas se agregan igual que el resto: `modelo.agregar('pmsm','M',R=.5,Ld=.002,Lq=.003,psi_m=.05)`, conectando abc, w y ref. Los canales `M.id`, `M.iq`, `M.par` son puertos de señal. Para nombres de máquina con puntos, la referencia se separa por el último punto.


Formato v2: `modelo.agrupar(['R1','C1'], 'Carga')` devuelve el id de subsistema. `modelo.subsistema('Carga')` ofrece una vista enlazada de su contenido; `modelo.parametro('Carga/R1.R', '100*k')` edita una hoja por ruta. `modelo.desagrupar('Carga')` elimina un nivel. La máscara del padre prevalece sobre valores locales y usa el mismo evaluador seguro; no se ejecuta código. `modelo.etiqueta('red','R1.p',alcance='global')` declara alcance explícito.

`modelo.parametro('K.K', 9)` requiere un componente `K` único en el árbol.
Con varias coincidencias lanza `ValueError` con las rutas candidatas sin
modificar el modelo. `B/K.K` apunta solo al componente directo en `B` y
`./K.K` apunta al nivel raíz. Los barridos y el cliente REST aplican la
misma resolución.

`gestor.parcial(id, desde=0, max_filas=8192)` devuelve `(Resultado|None, siguiente_fila)`. Repetir con el cursor devuelto reconstruye el historial original, incluidas caras simultáneas. El flujo puede no contener todavía filas; consulte estado antes de considerarlo terminado.

## Cliente oficial para el servidor local

`kapsim.cliente.Cliente` usa httpx para HTTP y websockets para los flujos.
Está disponible con el extra `kapsim[api]`. Inicia primero el servicio desde
**Herramientas → API** o desde la CLI. Consulta [Primeros pasos](API_PRIMEROS_PASOS.md).

```python
from pathlib import Path
from kapsim.cliente import Cliente

with Cliente() as api:
    print(api.salud(), api.info())
    print(len(api.catalogo()))
    print(api.modelos())
    doc = api.ejemplo("buck")
    assert api.validar(doc)["valido"]
    res = api.simular(doc, parametros={"L.L": 1e-3}, senales=["v:out"])
    print(res.nombres, res.unidades, res.datos.shape)

    # La cadena es una ruta en el directorio del servidor.
    # El objeto Path indica un archivo JSON que lee este cliente.
    local = Path("examples/buck.kapsim")
    id = api.simular(local, esperar=False)
    print(api.progreso(id))
    completo = api.esperar(id, tiempo_espera=60)
```

Sin credenciales explícitas, `Cliente()` busca `.perfil/sesion.json` y
`datos_api/.perfil/sesion.json` en el directorio actual y sus padres.
Puedes indicar `Cliente(sesion=...)`, `Cliente(directorio=...)` o
`KAPSIM_SESION`. También se admite `Cliente(url, token)`. Una conexión
abierta con descubrimiento vuelve a leer el token si se regenera en el
mismo servidor.

`simular` y `validar` aceptan un diccionario, `Documento`, `Modelo`, `Path`
local o una cadena de ruta relativa en el servidor. `archivo="sub/buck.kapsim"`
equivale a la ruta relativa. `simular(..., esperar=False)` devuelve el id.
Usa `resultados(id)` para descargar el último resultado y `cancelar(id)` para
terminar un trabajo. `puntos=0` conserva todas las filas. `tiempo_limite` es
el plazo del servidor y `tiempo_espera` es el plazo del cliente.

```python
def observar(mensaje):
    if mensaje["tipo"] == "progreso":
        print(mensaje["estado"], mensaje["progreso"])
    else:
        print(mensaje["desde_fila"], mensaje["datos"].shape)

with Cliente() as api:
    doc = api.ejemplo("buck")
    resultado = api.simular(doc, callback=observar, tiempo_espera=60)
    resultados = api.barrido(doc, {"L.L": [0.5e-3, 1e-3, 2e-3]},
                             senales=["v:out"])
```

También se puede usar `transmitir(id, observar)` sobre una simulación ya
encolada. Los bloques contienen datos NumPy, nombres, unidades y el índice
inicial. Los resultados del barrido llevan `parametros_barrido` y se devuelven
en orden cartesiano. Con `esperar=False` se obtienen los identificadores.

Captura `ErrorAPI` como base. `ErrorSesion` y `ErrorConexion` identifican
problemas de descubrimiento o transporte. `ErrorAutenticacion`,
`ErrorPeticion`, `ErrorRecurso` y `ErrorEstado` exponen `status`, `campo`
y `causa` HTTP. `ErrorSimulacion`, `SimulacionCancelada` y `TiempoAgotado`
indican el desenlace del trabajador. `ErrorEspera` indica un plazo del
cliente y conserva el `id` del trabajo.
En una referencia ambigua, `ErrorPeticion.candidatas` contiene las rutas
exactas que se pueden usar en la siguiente solicitud.
