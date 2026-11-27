# Informe de fase 4B — editor nativo de KAPSIM

27 de noviembre de 2026. Paquete Python/Qt **0.4.0b1**, sobre núcleo 0.3.3 ampliado con el observador de 4A y la corrección del último ULP. No se modificaron ecuaciones, parámetros físicos ni tolerancias.

## Estado y uso

4A quedó cerrada en `ad27630`, con informe en `03_entregables/INFORME_FASE4A.md`; se conservaron los originales y los hitos anteriores. El editor 4B funciona desde `02_trabajo/kapsim/KAPSIM.bat`, o con `kapsim gui [archivo.kapsim]` en el entorno `.venv`. Ejemplo inicial recomendado: `examples/editor/buck_esquema.kapsim`.

La etapa entrega edición y persistencia. La simulación desde la ventana, osciloscopios y gráficas interactivas corresponden a **4C**. Python y REST/WebSocket de 4A continúan operativos y aislados en procesos trabajadores.

## Arquitectura y funciones

El documento JSON `.kapsim` es la fuente persistente de verdad. `gui/documento.py` mantiene la sesión y la pila `QUndoStack`; cada edición confirmada aplica un `QUndoCommand` con estados anterior/posterior. El movimiento transitorio es una vista previa, y se confirma al soltar. Una selección múltiple o división de cable con unión es un único comando. La escena se reconstruye desde el documento; no guarda un segundo modelo eléctrico.

`gui/lienzo.py` implementa símbolos y puertos declarados en el catálogo, cuadrícula de 10, selección rectangular, zoom centrado en el cursor, paneo, ajuste a la vista y cableado ortogonal. Un cable puede terminar en un puerto o en otro cable, que se divide creando una unión explícita. Mover, rotar y espejar actualiza los extremos conectados y conserva ortogonalidad. Los dominios usan colores distintos; las señales muestran flechas desde el emisor, incluso si se dibujaron al revés o atraviesan uniones. Una conexión incompatible se rechaza antes de modificar el documento.

`gui/ventana.py` contiene biblioteca con búsqueda incremental/arrastre/doble clic, inspector con unidades y tooltips, expresiones y variables seguras, edición conjunta de parámetros relacionados, opciones del solver, problemas en vivo con selección del componente, archivos/recientes/importación y recuperación. Se pueden conservar borradores incompletos; los errores siguen visibles. El guardado es atómico mediante QSaveFile, y hay autoguardado cada 30 segundos si hay cambios, recuperación ofrecida al iniciar e indicador/confirmación de cambios sin guardar.

Los temas claro y oscuro usan QSS propio, tipografía del sistema y 15 iconos SVG propios. Qt 6 gestiona HiDPI. El backend Windows del paquete instalado se comprobó con escala 1,25; abrir/editar/cerrar no cargó `kapsim._motor` ni la DLL. En offscreen se consulta Segoe UI/Arial existentes si Qt no enumera fuentes; no se instalan fuentes.

Los identificadores se remapean al pegar; nombres y etiquetas no referenciales se hacen únicos para evitar conexiones involuntarias con el original. El portapapeles usa JSON de datos marcado `KAPSIM/1`. Ningún contenido se ejecuta. Parámetros numéricos pasan por el evaluador seguro de 4A y la geometría no finita se rechaza antes de llegar a Qt.

| Atajo | Acción |
|---|---|
| Ctrl+N/O/S; Ctrl+Shift+S | Nuevo, abrir, guardar, guardar como |
| Ctrl+Z/Y; Ctrl+Shift+Z | Deshacer/rehacer |
| Ctrl+C/V/D | Copiar/pegar/duplicar |
| R / M / Supr | Rotar 90°, espejar, borrar |
| W / Esc | Cablear / cancelar |
| L / F | Etiqueta / ajustar a la vista |
| Rueda; botón medio o espacio+arrastre | Zoom; paneo |

Los atajos de una letra solo actúan en el lienzo para permitir escribir expresiones en el inspector. Véase `docs/EDITOR.md`.

## Corrección del último ULP

El aborto de buck/boost a 40 ms se reprodujo con la DLL v0.3.3 conservada. Después de un evento, el reinicio utiliza dos medios Euler; cuando el intervalo restante es de un ULP, su punto medio puede redondear al inicio y generar un paso nulo. Se usa un único Euler cuando no existe punto medio representable. El estimador adaptativo evita también dividir ese intervalo: compara Euler/trapecio completos con estimación conservadora O(h²), manteniendo la misma norma y tolerancias.

Buck y boost alcanzan **0.04 s exactos**, con cero rechazos en la regresión fija; el prefijo es bit a bit idéntico al horizonte anterior. Se retiró `ajuste_horizonte` de los metadatos y el nextafter de la conversión. Hay pruebas de ambos métodos/adaptación y eventos a un ULP antes de 0.1, 0.3, 0.7 y 1/3 s. No se ignora ni se rellena un intervalo físico con una muestra inventada.

## Incidente de acceso a memoria

Se detuvo la ampliación del editor para investigar el diálogo comunicado por el usuario. Las aserciones de copiar/pegar pasaban, pero Python terminaba después con `0xC0000005`. La reproducción mínima solo usaba QApplication/QMimeData/clipboard; no cargaba el motor. Un depurador local observó el fallo fatal de segunda oportunidad en **python310.dll + 0x289fb** durante la finalización. El registro Aplicación no aportó un PID de WER asociado en la ventana consultada; no se inventa esa atribución. La correlación temporal y el módulo reproducido se detallan en `03_entregables/INCIDENTE_QT_4B.md`.

Se corrigió la propiedad del contenedor: QClipboard.setText crea el contenedor en Qt en lugar de conservar un QMimeData Python. No se vacía el portapapeles del usuario al salir. La reproducción corregida y tres procesos nuevos de copiar/pegar/cerrar salen con código 0. La confirmación de arrastres se difiere al siguiente ciclo para no destruir el item emisor durante su propio evento.

Los trabajadores configuran `SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX)` antes de cargar la DLL. Faulthandler conserva abierto `fallo_nativo.log` durante C y lo cierra al terminar. El fallo intencional es salida 37, no una violación de acceso. El supervisor conserva cancelación/plazo; un fallo nativo no se convierte en resultados válidos. La notificación de éxito se publica después de liberar el circuito; un error al liberar no se anuncia como éxito.

## Verificación

| Banco | Resultado | Evidencia dentro del proyecto |
|---|---:|---|
| Compilación C99 limpia | Correcta | fase4b/bateria_final_verificada.log |
| Python completo (incluye 42 GUI/CLI y 9 ULP/equivalencia) | 276/276 | mismo registro; validacion_final_verificada.json |
| Ejecutables C | 3/3 | mismo registro; kapsim/build/verificacion.json |
| Copia independiente, Python completo | 276/276 | fase3/revision_20261127_160155/reproducir.py.log |
| Adversos fase 1.1 | 22/22 | fase4b/revision_cierre_4b.log; 74 archivos protegidos íntegros |
| Riesgos / variantes / raíz mínima | 42/42 y 13/13 | fase4b/revision_raices.log; 557 archivos protegidos íntegros |
| Fidelidad, unión de mallas y caras | 33/33 | fase3/fase4b_entrega/fidelidad.json |
| Trayectorias frente a v0.3.3 | 6/6 bit a bit | fase4b/fidelidad_entrega_resumen.json |
| Banco externo conservado | 10/10 | fase4b/validacion_externa_cierre.json; externa_cierre_verificada.log |
| Ejemplos originales en el editor | 10/10 sin problemas | test_gui.py parametrizado |
| Wheel instalado, Qt Windows/HiDPI sin DLL | Correcto | fase4b/lanzador_instalado.json |
| Servidor instalado HTTP/WebSocket y CLI | Correcto | fase4b/servidor_instalado.log; cli_instalado.log |
| Capturas completas | 8/8, 1600×1000 | 04_notas/fase4b_capturas/ |

La prueba de interacción construye un RC con inserción, cableado por ratón, giro y edición en inspector; deshace hasta igualdad exacta con el documento inicial y rehace hasta igualdad exacta con el final; guarda/reabre y compara bit a bit con el documento creado por API. También se ensayan movimiento múltiple, unión automática, copiar/pegar, dominios, expresiones hostiles, borradores, recuperación, diálogos, atajos, temas y cierre de procesos. Los diez ejemplos originales abren sin problemas de documento. Los dos ejemplos adicionales de editor conservan todos los resultados del original/banco, bit a bit.

La batería produce una advertencia de deprecación de Starlette/TestClient sobre httpx; no hay fallos ni cambios de dependencias para silenciarla. Los archivos de revisores protegidos permanecen intactos.

### Fidelidad numérica

La comparación usa la unión de mallas y ambas caras, contra la referencia inmutable v0.2.0: diferencia máxima por canal ≤0,5 veces el error h frente a h/2. `fase4b_entrega/fidelidad.json` conserva las cifras de los 33 canales; `fase4b/fidelidad_entrega_resumen.json` agrega la comparación bit a bit contra v0.3.3.

| Caso | Canales aprobados | Máximo diferencia/límite | Trayectoria bit a bit a v0.3.3 |
|---|---:|---:|---|
| Buck | 2/2 | 9.752e-6 | Sí |
| 18 unilaterales | 4/4 | 6.034e-8 | Sí |
| Inducción | 6/6 | 2.525e-6 | Sí |
| BLDC | 6/6 | 5.718e-6 | Sí |
| Síncrona | 7/7 | 7.068e-6 | Sí |
| FOC | 8/8 | 4.135e-6 | Sí |

Los eventos coinciden con v0.3.3 en los seis casos. Se conserva la excepción FOC ya acreditada frente a v0.2.0 (224 conmutaciones de chattering prácticamente a corriente cero); no aparece una excepción nueva. Las diez trayectorias externas se repitieron idénticas a v0.3.3 y las métricas se recalcularon contra ngspice/motulator conservados: **10/10**. Se conserva explícitamente la referencia Trap suplementaria del puente H: la corrida Gear original externa no se completaba. No se presenta ese banco como una nueva ejecución completa de ngspice.

### Rendimiento del editor

500 componentes y 1000 cables, ventana 1600×1000, backend offscreen de este PC: carga **0.191 s**, validación **0.021 s**. En 80 repintados con paneo y cuatro escalas: mediana **6.95 ms**, p95 **15.45 ms**, máximo **21.90 ms**. La caché Qt por coordenadas de dispositivo redujo la mediana previa de 30.22 ms. Es tiempo de repintado síncrono, no una medición del refresco físico del monitor ni una garantía bajo cualquier carga.

El ajuste del FOC destapó una cuadrícula demasiado densa al alejar mucho la vista: ahora la separación visual crece con el zoom y solo se dibuja el área visible; el ajuste de edición sigue siendo 10. La regresión cubre escalas extremas y el repintado del FOC.

### Capturas

En `04_notas/fase4b_capturas/`, ocho PNG de **1600×1000**, ventana completa con biblioteca e inspector: buck, puente H, accionamiento rectificador/inversor de 18 unilaterales y PMSM-FOC, cada uno en claro y oscuro. Los cuatro documentos registran cero problemas. `02_trabajo/fase4b/capturas_rendimiento_final.json` conserva recuentos y medidas; `capturar_y_medir.py` permite repetirlas.

## Entrega, límites y continuación

Código y pruebas en `02_trabajo/kapsim`, evidencia en `02_trabajo/fase4b`, rueda y documentos de entrega en `03_entregables/kapsim_fase4b/`. Todas las escrituras permanecieron en este proyecto; las revisiones y referencias se usaron sin editar. El paquete se instaló offline, pip check no encontró dependencias rotas, y se verificaron el lanzador Qt Windows y el servidor HTTP/WebSocket reales.

La validación física completa de una topología se realiza al compilar en el motor; el panel distingue esa comprobación de los problemas del documento. El inspector de máquinas conserva los campos comunes de su descriptor ABI, incluidos algunos que solo intervienen en otros tipos. Los ejemplos convertidos grandes usan cuadrícula y etiquetas de red; el buck adicional ofrece cableado físico visible. No se incluye edición libre de vértices de cables existentes: se redibujan y sus extremos siguen a los componentes. No hay jerarquías/macros.

**Siguiente paso 4C:** conectar el editor al Gestor existente, selección de señales/paneles de osciloscopio, visualización con decimación min/max, progreso/cancelación y resultados, conservando la ejecución en trabajadores. No hay un integrador ni lógica numérica dentro de la GUI.
