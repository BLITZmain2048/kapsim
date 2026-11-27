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

`gestor.parcial(id, desde=0, max_filas=8192)` devuelve `(Resultado|None, siguiente_fila)`. Repetir con el cursor devuelto reconstruye el historial original, incluidas caras simultáneas. El flujo puede no contener todavía filas; consulte estado antes de considerarlo terminado.
