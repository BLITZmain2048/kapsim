# KAPSIM 0.4.1 — Fase 4D

Cierre sobre b83f17c (0.4.0), 27 de noviembre de 2026. Se implementaron las prioridades 1–5 y las correcciones I1/I2/M1/M2/M3 del revisor. Core y CLI C permanecen idénticos; no se modificaron tolerancias ni modelos físicos. Originales, memoria y revisiones se conservaron.

## Jerarquía y uso

Documento `.kapsim` v2 es la fuente única: contenido recursivo, interfaz con puertos eléctricos/mecánicos/señal, máscara segura y migración automática v0/v1. El compilador aplana antes de crear el motor, conservando orden de estampado y columnas; los bloques estructurales no agregan estados. Las máscaras prevalecen sobre valores locales y heredan variables del padre.

Ctrl+G agrupa; Ctrl+Shift+G desagrupa un nivel. Doble clic entra y las migas vuelven. QUndoStack pertenece a la raíz: guardar, simular y deshacer desde un hijo conservan todo el documento. Insertar/editar/borrar puertos internos sincroniza la interfaz del padre. El inspector permite máscaras y nombre externo. Goto/From admite alcance local/global explícito: se diagnostican emisores duplicados, Goto sin From, From sin Goto y Goto sin conductor. Al agrupar esquemas previos sus etiquetas pasan a globales explícitas para conservar exactamente las redes anteriores; duplicar un bloque con etiquetas globales conserva esos enlaces.

PMSM-FOC: ocho subsistemas, potencia arriba y control abajo. Accionamiento18: cinco. Puente H: compuertas mediante etiquetas. Constantes muestran el valor dentro. Interior dq dispuesto explícitamente. Contra documentos 4C: FOC 65.657 filas, accionamiento 10.510 y H 4.513, bit a bit. Originales conservados en `02_trabajo/2026-11-27_fase4d/ejemplos_4c/`.

## Osciloscopio y flujo

Línea continua con connect=all, segmentación desactivada y min/max ordenado, conservando picos y caras. Leyendas legibles, selector de árbol con casillas/búsqueda/paneles y Shift+arrastrar un puerto conectado al Scope. Autoescala Y usa sólo el intervalo X visible, incluso con señal constante. Configuración guardada mediante comandos de la raíz.

Antes, el par visible 0.01153…0.04008 Nm se mostraba con eje −0.0515…0.8093 Nm. Ahora queda aproximadamente 0.00981…0.04179 Nm. Cursores: 160 ms, 180 ms, Δt=20 ms, Δy=−565.852 mrad/s y 50 Hz. Velocidad en 0.15…0.2 s: media 51.31973491 rad/s y RMS 51.32121574 rad/s. Medidas ponderadas sobre datos originales, independientes de la reducción gráfica.

El trabajador escribe muestras confirmadas en flujo.bin y anuncia filas después de flush. Gestor.parcial y WebSocket entregan bloques ordenados. GUI a 4 Hz: hasta 100.000 filas recientes durante una corrida individual y resultado completo al finalizar. Cancelación/fallo conserva una vista rotulada parcial; la prueba reconstruye todo el resultado bit a bit desde el flujo.

## Revisión independiente

I1 reproducido en copia de b83f17c: access violation en app.setStyleSheet, misma secuencia del revisor (`revisor_qt_antes_3.log`). Tras 60 cierres se retenían 600 objetos de nivel superior y 5.760 widgets; después quedan 0/0. QSS pertenece a QApplication y se reaplica sólo al cambiar tema. WA_DeleteOnClose, timers detenidos y close/deleteLater idempotentes. Regresión: cada ventana y todos sus widgets propios destruidos en 60 ciclos con cambios repetidos de tema. Secuencia independiente: 11/11. No se atribuye un puntero C++ no observado: se documentan reproducción, ciclo de vida medido y corrección verificada.

I2: comprobar magnitud antes de convertir a double. Los seis casos 10**400 (parámetro/solver/posición, validar/simular) pasan de HTTP500 a 422 con campo; salud posterior 200. Python lanza ValueError contextual; simular con NaN/Inf float conserva RuntimeError por compatibilidad ctypes.

M1/M2: errores públicos de archivo relativos; detalle sólo en registro local. Tipos inválidos del cargador se normalizan a ValueError con campo/componente. M3: prefijos SI en lienzo/inspector (1 mH, 100 µF, ideal para 0 Ω); enfocar sin editar no modifica el valor original.

Scripts extremos y fuzz 417 integrados en tests/revisor4, sólo rutas/importación de config adaptadas. Ejecución aislada: 650 variantes, 596 ValueError y 54 aceptadas, sin excepción inesperada. No se editaron los originales.

## Rendimiento del lienzo

500 componentes, 1000 cables, 1600×1000, 80 repintados sincrónicos, paneo y cuatro escalas. Backend offscreen, DPR1; no representa FPS del monitor. Tres procesos independientes sin baterías concurrentes.

| Medida | 4C | 4D, mediana de tres procesos |
|---|---:|---:|
| Carga |3.155 s|0.719515 s|
| Repintado mediano |33.34 ms|4.6706 ms|
| p95 |83.44 ms|14.9263 ms|

| Proceso | Carga s | Mediana ms | p95 ms |
|---|---:|---:|---:|
|1|0.885280|6.2956|46.2275|
|2|0.719515|4.6706|14.6476|
|3|0.717733|4.6207|14.9263|

Perfil previo: reconstrucción 3.876 s inclusivos, colisiones de rótulos ~3 s y cuadrícula 0.503 s/93 dibujados. Índice BSP, cachés de símbolo/fondo/forma del cable, consultas espaciales, índice de cables incidentes y actualización local. Sin recorrer todo el modelo en cada repintado. Se publica el p95 aunque la meta solicitada sea mediana ≤10 ms.

Cableado: arrastrar segmento o vértice interno mantiene ortogonalidad y extremos fijos; Esc cancela, soltar confirma un comando. Gestos Qt, deshacer/rehacer y equivalencia numérica al cambiar sólo geometría verificados.

## Pruebas

Comando completo: `.venv/Scripts/python.exe -B herramientas/compilar.py --probar`.

| Banco | Resultado |
|---|---|
| Python completo final |340/340|
| Ejecutables C |3/3; jacobiano PMSM 1.05237e−10|
| ejecutar_revision.py |338/338 y 22/22 adversos; 74 archivos protegidos intactos|
| Riesgos / variantes |42/42 y 13/13; 557 archivos protegidos intactos|
| Específicas 4D |25/25; migración exacta de diez ejemplos repetida|
| Secuencia Qt independiente |11/11, sin access violation|
| Extremos JSON |6/6 HTTP422; salud200|
| Fuzz417 |650/650 sin excepción imprevista|
| Fidelidad |33/33|
| Externa conservada |10/10|

`ejecutar_revision.py` conserva scripts/hashes originales; aceptación y conteo de su copia en revision_definitiva.log. Se conservaron fallos intermedios: tres contratos de mensaje/tipo de excepción/aserción Qt corregidos y una ruta de DLL del banco copiado. No se ajustaron tolerancias.

### Fidelidad por canal

Unión de mallas h/h2/nueva y ambas caras; límite 0.5×error de discretización v0.2.0 inmutable. Seis matrices completas idénticas a v0.3.3. Eventos coinciden salvo excepción histórica FOC: 224 conmutaciones de referencia con |i|<7.5e−10 A; PWM/tiempo muerto/muestreo conservan flancos con diferencia <2e−16 s. No se amplía la excepción.

| Caso | Canal | Diferencia máxima | Límite |
|---|---|---:|---:|
|buck|v:out|9.830359e-12|0.0005058255|
|buck|i:L|1.273641e-09|0.0001306162|
|unilaterales18|bus|7.254641e-12|0.001038992|
|unilaterales18|i:L0|1.753842e-11|0.0004923862|
|unilaterales18|i:L1|1.674927e-11|0.0005468175|
|unilaterales18|i:L2|3.808065e-11|0.0006311199|
|induccion|y:M.ia|1.454703e-08|0.005788451|
|induccion|y:M.ib|1.440039e-08|0.005775347|
|induccion|y:M.ic|1.453744e-08|0.005758017|
|induccion|y:M.par|1.401752e-09|0.002428946|
|induccion|y:M.velocidad|9.618617e-09|0.01979227|
|induccion|y:M.energia|2.228893e-10|0.001117834|
|bldc|y:M.ia|3.719798e-10|0.0001351022|
|bldc|y:M.ib|4.980283e-10|0.0001225503|
|bldc|y:M.ic|6.318555e-10|0.0001464195|
|bldc|y:M.par|3.700662e-11|6.472656e-06|
|bldc|y:M.velocidad|8.334666e-11|5.043e-05|
|bldc|y:M.energia|1.241007e-11|3.334815e-06|
|sincrona|y:M.ia|1.338818e-10|1.894404e-05|
|sincrona|y:M.ib|1.505684e-10|4.025976e-05|
|sincrona|y:M.ic|3.383294e-11|5.366142e-05|
|sincrona|y:M.par|4.76601e-11|1.626713e-05|
|sincrona|y:M.velocidad|0|0|
|sincrona|y:M.energia|7.260414e-12|2.770461e-06|
|sincrona|x:M:7|2.331468e-12|1.372578e-06|
|foc|y:M.ia|9.933526e-10|0.0002805726|
|foc|y:M.ib|9.571671e-10|0.0002975412|
|foc|y:M.ic|9.832721e-10|0.0002913511|
|foc|y:M.id|9.663745e-10|0.0002337344|
|foc|y:M.iq|3.146895e-10|0.0002106486|
|foc|y:M.par|4.701903e-11|3.241621e-05|
|foc|y:M.velocidad|1.355716e-11|0.0009562545|
|foc|y:M.energia|2.334313e-13|3.933082e-06|

### Banco externo

Se repitieron diez trayectorias KAPSIM contra referentes conservados; no es una nueva ejecución de ngspice. Puente H conserva la salvedad Trap de v0.3.3. Todas las trayectorias coinciden bit a bit con v0.3.3 y conservan sus cruces.

| Caso | NRMSE máximo % | Error RMS régimen máximo % | Resultado |
|---|---:|---:|---|
|rlc_escalon|0.000199287|1.766511e-05|Pasa|
|rlc_seno|0.000253855|4.278655e-05|Pasa|
|rectificador_ref100k|9.234878e-06|4.606521e-06|Pasa|
|buck_ccm|0.01319871|0.009492401|Pasa|
|buck_dcm|0.02054321|0.01515863|Pasa|
|puente_h|0.002359521|0.001382388|Pasa|
|transformador|2.452547e-06|2.682624e-06|Pasa|
|induccion|0.01489532|0.0004948497|Pasa|
|pmsm_impuesta|5.935934e-06|2.924129e-10|Pasa|
|pmsm_libre|4.252411e-05|1.129663e-05|Pasa|

## Entrega y pendientes

20 capturas reales 1600×1000 claro/oscuro en `04_notas/fase4d_capturas/`, diez también en docs/capturas4d: PMSM superior/interior, accionamiento, H, cursores y error resaltado. Guía, formato, arquitectura y API actualizados. Versión 0.4.1; wheel con DLL, ejemplos y guías. KAPSIM.bat/.lnk siguen dentro del proyecto. Evidencia: `02_trabajo/2026-11-27_fase4d/`.

Wheel 0.4.1 instalado offline con pip check correcto. Prueba del paquete instalado (sin PYTHONPATH ni rutas de DLL): Qt nativo Windows, DPR1.25, buck hasta0.04s exactos,17.257 filas y dos trazas; motor ausente del proceso GUI. No se mostraron ventanas en el escritorio durante la sonda. La batería emite una advertencia de deprecación de Starlette/httpx; no se descargaron dependencias. El arnés local usa JSON compacto para evitar reindentar el historial en cada variante; datos, semilla y criterios conservados.

- Vista parcial acotada a 100.000 filas; final/exportación completos. Barridos se superponen al finalizar, sin múltiples flujos parciales.
- Arrastre al Scope desde puertos de señal conectados; magnitudes físicas mediante sondas contextuales.
- Rótulos con heurística espacial; puede requerirse ajuste manual en esquemas densos. Globales explícitos conservan enlaces al duplicar.
- Un error del motor dentro de un subsistema conserva el nombre, pero no navega automáticamente a la hoja para resaltarla. Siguiente concreto: mapear nombres a rutas jerárquicas en el panel de problemas.
- Límite heredado del documento: 512 componentes en el plano, 16 niveles y nombres de motor de 40 bytes. La jerarquía no amplía esos presupuestos.
- Estadísticas sobre interpolación lineal de muestras originales; no se inventa reconstrucción del estado continuo entre pasos.
- Rendimiento medido offscreen; seguir cola p95 y comportamiento nativo del monitor/driver al aumentar tamaño. No se promete un máximo de 10 ms por frame.


## Observación final sobre la salida del arnés

Una sesión de PowerShell (bateria_final.log) devolvió código externo1 pese a que pytest imprimió340/340 pasadas y guardó salida_pytest=0. No se encontró un evento de aplicación coincidente en Windows. No se ha demostrado su causa y no se descarta esa discrepancia como irrelevante. Las dos ejecuciones completas anteriores338/338 finalizaron con código0, también la copia del revisor con22adversos y ambas sondas del wheel instalado.

Una repetición adicional para observar directamente la salida del proceso, sin repetir el fuzz, excedió el plazo auxiliar270s y se detuvo por timeout; no se cuenta como batería pasada. Sus registros se conservan. La repetición nativa de ciclo de vida/curva/interfaz terminó3/3 y código de proceso0, incluyendo60ventanas y cambios de tema. No se observó otra access violation en estas repeticiones.

**Pendiente de cierre del arnés:** repetir el comando completo mediante subprocess con captura explícita de returncode, sin un timeout corto y con tiempo suficiente; correlacionar cualquier salida no nula con faulthandler y eventos de Windows. El conteo340/340 es un resultado de pytest verificado, no una afirmación de que la discrepancia del lanzador esté resuelta. No se cambiaron tolerancias, modelos ni pruebas para ocultarla.
