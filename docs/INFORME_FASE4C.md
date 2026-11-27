# Informe de fase 4C — KAPSIM 0.4.0

27 de noviembre de 2026. Base `1314af5`; editor Qt, simulación aislada y osciloscopios. El código C y CLI numérico coincide con la base: no se cambiaron ecuaciones, modelos, integración, horizontes ni tolerancias.

## Estado y acceso

La aplicación funciona con `02_trabajo/kapsim/KAPSIM.lnk` (sin consola), `KAPSIM.bat` o `kapsim gui [archivo.kapsim]`. El acceso directo se creó dentro del proyecto, sin escribir en el escritorio. El paquete Python/GUI es **0.4.0**; la biblioteca numérica conserva su versión 0.3.3 y las ampliaciones ya existentes en 4A/4B. Se instaló y probó offline el wheel final con backend Windows y escala 1,25.

Se completan los símbolos, los ejemplos de disposición explícita, la simulación por trabajadores, las sondas, los osciloscopios, el barrido y la guía. Hay límites de acabado y de rendimiento del lienzo grande que se detallan abajo; no se declara completado el objetivo de fluidez de 500 componentes/1000 cables.

## Diseño visual y documento

`catalogo/simbolos.py` define una sola geometría vectorial por familia; `gui/simbolos.py` la dibuja en lienzo, biblioteca e inicio. Se siguen convenciones IEC 60617 mediante dibujos propios coherentes; no se declara certificación ni reproducción de láminas normativas. Las variantes de fuentes y los parámetros de polaridad seleccionan el glifo del catálogo. MOSFET y IGBT compuestos muestran diodo inverso; el canal separado del inversor no duplica ese diodo. Hay SCR con compuerta, diodos, fuentes DC/seno/controladas, medidores, devanados con puntos, tierra, cinco máquinas con eje y bloques mecánicos/de control con glifos funcionales. `docs/SIMBOLOS.md` describe los límites de esta convención.

Nombres y valores quedan fuera del símbolo; una búsqueda simple desplaza rótulos ante colisiones con símbolos, otros textos y cables. Los rótulos son hijos del componente para seguir el arrastre. La fuente es de al menos 9 puntos al 100 %; al ajustar un accionamiento completo se reduce con el zoom y requiere acercarse. La resolución de colisiones es heurística: no garantiza una maquetación óptima en esquemas muy densos. Los nombres de puerto aparecen al seleccionar o por tooltip, y las entradas opcionales sin uso se ocultan en la vista normal.

La biblioteca muestra nombres en español y miniaturas sin duplicar identificadores. Inicio ofrece ejemplos y recientes con vista previa. Problemas permanece oculto si no hay errores y se abre compacto ante un fallo. La barra usa iconos SVG propios y tooltips con atajos, con Simular/Detener destacados. Se añadieron icono de aplicación, Acerca de, ayuda y enlace a documentación local. El cambio de tema invalida también la caché de símbolos Qt: hay regresión de contraste claro/oscuro.

Los diez documentos raíz y `examples/editor/accionamiento18.kapsim` tienen posiciones explícitas por función y conexión, sin distribución por índice en una grilla. Puente H: dos ramas verticales, carga central, bus a la izquierda y control inferior. PMSM: potencia arriba y control de izquierda a derecha abajo. Se agregan cables, uniones y componentes de referencia editables; se conservan parámetros, orden eléctrico y resultados. Los originales `.ksim` y `examples/maquinas/accionamientos.py` no se modifican. Los documentos editables previos se conservaron en `02_trabajo/2026-11-27_fase4c/ejemplos_4b/`.

## Simulación y osciloscopios

El documento sigue siendo la fuente persistente. Las ediciones y la configuración de paneles, rangos y cursores pasan por `QUndoCommand`. La escena es una vista. `gui/simulacion.py` supervisa el `Gestor` de 4A con QTimer; copia el documento al comenzar y no importa `kapsim._motor` en el padre. Los trabajadores mantienen SetErrorMode y faulthandler. Cancelar termina los trabajadores mediante el supervisor, sin bloquear el hilo Qt en un join. Se muestran progreso, tiempo simulado, tiempo de pared y última muestra. Los errores conservan nombres de componentes, resaltado y selección; una actualización de validación no borra el fallo del motor.

Las curvas completas aparecen al terminar. Durante la corrida el servicio solo suministra una última muestra parcial, no un historial completo de todos los canales; se muestra ese dato como progreso y no se inventa un oscilograma continuo. El plazo por defecto de GUI es 120 s de pared, ajustable dentro del límite de 300 s. El barrido acepta hasta 32 valores con dos trabajadores simultáneos y superpone trazas identificadas. Cada resultado conserva su propio documento, de modo que una corriente derivada utiliza el parámetro de esa variante.

`osciloscopio` es un receptor declarativo de cuatro señales opcionales: no estampa incógnitas en C. Las sondas por menú contextual ofrecen magnitudes compatibles del cable/componente: tensión, corrientes registradas o derivadas exactamente de R, y par/velocidad/corrientes dq de máquinas. El canal y el diodo se combinan con su orientación correcta. Las referencias omitidas en las columnas del motor se interpretan como potencial cero. Para corrientes no disponibles independientemente, como C o una fuente de corriente, se utiliza amperímetro explícito; no se presenta una derivada aproximada como medición exacta.

`gui/osciloscopio.py` ofrece ventanas flotantes o acoplables pyqtgraph, varios paneles, eje temporal compartido, múltiples trazas, colores estables, leyendas, unidades, autoescala, zoom/paneo, dos cursores sincronizados, Δt, Δy y 1/|Δt|. Media, RMS, mínimo, máximo y pico se calculan sobre la ventana visible y los datos originales, ponderados por Δt. Para segmentos lineales se integra y² como `(a²+ab+b²)/3`; las dos caras del evento se conservan y su intervalo cero no añade peso. La decimación min/max solo afecta al dibujo y conserva extremos. Exportar CSV conserva las trazas completas; PNG exporta la gráfica.

La configuración de paneles es un diálogo JSON validado, documentado con ejemplos. Falta un selector visual de trazas; no se disimula esta limitación con controles sin función. Los cursores/rangos se guardan en `.kapsim` y deshacer/rehacer actualiza también la ventana abierta.

## Pruebas y reproducibilidad

Comando único desde `02_trabajo/kapsim`: `.venv\Scripts\python.exe -B herramientas/compilar.py --probar`. Las pruebas Qt usan `QT_QPA_PLATFORM=offscreen`. La corrida definitiva recompiló desde cero y salió con código 0. Una advertencia de deprecación Starlette/httpx ya existente no es un fallo.

| Verificación | Resultado | Evidencia |
|---|---:|---|
| Batería completa Python | **302/302** | `bateria_definitiva.log`, 204,54 s |
| Pruebas C de API, LU y jacobianos | **3/3** | mismo registro; error máximo jacobiano PMSM 1,05237e-10 |
| Incremento frente a 4B | **26 pruebas** | 23 casos Qt/servicio 4C + 3 de símbolos |
| Cada uno de los diez ejemplos desde GUI frente a API | **10/10, bit a bit** | `test_fase4c.py` dentro de batería completa |
| Documentos rediseñados frente a originales, incluido accionamiento 18 | **11/11, bit a bit** | `referencias.log` |
| Copia independiente de `ejecutar_revision.py` | **302/302 + 22 adversos** | `revision_fase1_1_final.log`; 74 archivos protegidos intactos |
| Riesgos / variantes / raíz mínima | **42/42 + 13/13** | `revision_final.log`, 557 archivos protegidos intactos |
| Fidelidad contra v0.2.0 | **33/33 canales** | `02_trabajo/fase3/fase4c_entrega/fidelidad.json` |
| Seis trayectorias frente a v0.3.3 | **6/6, bit a bit** | `trayectorias_bit_a_bit.json` |
| Banco externo | **10/10** | `validacion_externa_cierre.json`, salvedad Trap abajo |
| Wheel instalado, GUI Windows real | **correcto** | `instalado.json`: buck hasta 0,04 s exactos, 17.257 filas, dos trazas, sin motor en padre |
| Capturas | **30 PNG, 1600×1000** | `04_notas/fase4c_capturas/` |

Se verifica cancelación sin proceso vivo, fallos de trabajadores, identificación y persistencia de error, señales y medidas, exportaciones, barridos con sus propios parámetros, conexión Scope sin alterar resultados, configuración persistente y deshacer/rehacer. Para la rampa `y=2t+1` en [0,25;0,75], media=2, RMS=√(49/12), Δt=0,5 y Δy=1; errores de media/RMS analíticas <1e-14 y del panel <1e-12. Un registro de 10.001 muestras con picos +1000 y −900 conserva ambos en el dibujo reducido. Permanecen verdes las pruebas de edición y cierre Qt de 4B, incluida la regresión de portapapeles que evita el antiguo fallo nativo al finalizar.

Durante el desarrollo se conservaron también los registros fallidos: una prueba inicial del eje asumía un número arbitrario de primitivas; se cambió por un contrato geométrico. Las pruebas reforzadas detectaron la sonda de R con referencia no registrada y una carrera del validador que ocultaba el error del motor; se corrigieron ambas causas, no se relajaron tolerancias ni timeouts. Se corrigieron además títulos duplicados, contraste tras cambiar tema y rótulos que no seguían el arrastre.

### Fidelidad numérica

Se usa la unión de mallas de referencia h, h/2 y nueva, conservando t−/t+. Cada canal cumple `diferencia ≤ 0,5 × error(h,h/2)`. La tabla resume el mayor cociente diferencia/límite por caso; el JSON conserva los 33 canales y sus cifras.

| Caso | Canales | Mayor diferencia/límite | Eventos |
|---|---:|---:|---|
| buck | 2 | 9.75102e-06 | Iguales |
| unilaterales18 | 4 | 6.03382e-08 | Iguales |
| induccion | 6 | 2.52473e-06 | Iguales |
| bldc | 6 | 5.71738e-06 | Iguales |
| sincrona | 7 | 7.06722e-06 | Iguales |
| foc | 8 | 4.1345e-06 | Excepción histórica FOC |

FOC conserva la excepción acreditada en fase 3: 224 conmutaciones adicionales de la referencia con |i| <7,5e-10 A; PWM, tiempo muerto y muestreo coinciden con error de flancos <2e-16 s. Esta etapa no introduce diferencias: los seis NPZ, incluidos tiempos y caras de evento, son idénticos a v0.3.3. No se interpreta la aceleración incidental del benchmark ejecutado bajo carga de pruebas como una medición nueva de rendimiento.

### Validación externa

Se repitieron las diez trayectorias con el núcleo entregado; todas son idénticas a las de v0.3.3 y cumplen los criterios contra las referencias externas conservadas. La comparación se ejecutó con `05_referencias/venv` (scipy/motulator). No se afirma haber generado nuevas referencias ngspice: se conservan los originales y los criterios. El puente H mantiene el referente suplementario Trap validado en v0.3.3, pues el banco Gear original abortaba. NRMSE ≤0,5 %, media/RMS final ≤0,2 % donde son aplicables; cruces ≤1 % del período. Las unidades de esta tabla son porcentajes.

| Caso | Máx. NRMSE % | Máx. RMS final % | Máx. media final % | Resultado |
|---|---:|---:|---:|---|
| rlc_escalon | 0.000199287 | 1.766511e-05 | 8.012032e-09 | Pasa |
| rlc_seno | 0.000253855 | 4.278655e-05 | 4.978729e-05 | Pasa |
| rectificador_ref100k | 9.234878e-06 | 4.606521e-06 | 4.923246e-06 | Pasa |
| buck_ccm | 0.01319871 | 0.009492401 | 0.009367755 | Pasa |
| buck_dcm | 0.02054321 | 0.01515863 | 0.02694746 | Pasa |
| puente_h | 0.002359521 | 0.001382388 | 0.001496696 | Pasa |
| transformador | 2.452547e-06 | 2.682624e-06 | 5.784112e-06 | Pasa |
| induccion | 0.01489532 | 0.0004948497 | 0.0004948497 | Pasa |
| pmsm_impuesta | 5.935934e-06 | 2.924129e-10 | 2.92432e-10 | Pasa |
| pmsm_libre | 4.252411e-05 | 1.129663e-05 | 0.0001236629 | Pasa |

### Rendimiento del editor y capturas

500 componentes y 1000 cables, ventana 1600×1000, backend offscreen, 80 repintados síncronos de viewport con paneo y cuatro escalas: carga **3,155 s**, validación **0,069 s**, repintado mediano **33,34 ms**, p95 **83,44 ms**, máximo **138,02 ms**. No incluye latencia del monitor ni representa una garantía de FPS nativos. Frente a la escena simplificada 4B (0,191 s y 6,95 ms mediano), hay regresión visible por símbolos/rótulos y colisiones más complejos. **Queda pendiente recuperar fluidez en el caso grande**: perfilar construcción de rótulos/colisiones y dibujo antes de optimizar; mantener la equivalencia del documento y los tests de contraste/arrastre. Los ejemplos normales son utilizables, pero no se declara alcanzada la meta grande.

Se guardaron claro/oscuro: inicio, biblioteca/inspector, buck, boost, rectificadores, puente H, accionamiento 18, inducción, BLDC, generador, PMSM completo, PMSM con osciloscopio, cursores y error. Las capturas son widgets reales, no maquetas. PMSM-FOC conserva 0,2 s completos y 65.657 filas. En la captura de cursores Δt=0,02 s y Δy=−0,5658516 rad/s. Error real V1/C1: se resaltan ambos componentes y no se carga el motor en el proceso GUI. La evidencia incluye geometrías y visibilidad del dock; el tiempo del script de capturas incluye pintar/exportar y no es tiempo puro del solver.

## Rutas y continuación

- Código: `02_trabajo/kapsim/python/kapsim/gui/`, catálogo y compilador en `python/kapsim/catalogo/`.
- Manual con capturas: `02_trabajo/kapsim/docs/GUIA_USUARIO.md`; arquitectura y símbolos en ese mismo directorio.
- Evidencia de esta etapa: `02_trabajo/2026-11-27_fase4c/`; resultados de fidelidad: `02_trabajo/fase3/fase4c_entrega/`.
- Capturas completas: `04_notas/fase4c_capturas/`; copia de distribución: `03_entregables/kapsim_fase4c/`.
- Hitos: `543d37d` símbolos/esquemas; `fb80aa2` contrato geométrico; `c26b32a` simulación/osciloscopios; cierre con commit «fase 4C».

Pendientes exactos: (1) reducir el coste de cargar y repintar 500/1000; (2) canal de historial parcial completo para oscilogramas durante la corrida; (3) selector visual de trazas que reemplace la edición JSON; (4) resolución global de colisiones en esquemas densos. Se mantienen límites heredados: sin jerarquías/subesquemas ni edición libre de vértices de cables existentes. Las corrientes no registradas se miden con amperímetro explícito. La lectura completa de PMSM necesita zoom, y la pantalla de inicio no sustituye un navegador de proyectos.

Se deja lo implementado funcionando, probado y commiteado, sin cambios pendientes de código. No se escribieron archivos fuera del proyecto ni credenciales en la entrega; se conserva la carpeta de memoria sin modificaciones.
