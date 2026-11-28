# Guía de usuario de KAPSIM 0.5.0

Haga doble clic en **KAPSIM.exe** dentro de `02_trabajo/kapsim`. Usa el entorno local `.venv` y abre Qt sin consola. Para diagnóstico use **KAPSIM.bat**. También se admite arrastrar documentos a KAPSIM.exe o ejecutar `kapsim gui [archivo.kapsim]` con el entorno activado.

## Inicio y biblioteca

Doble clic en una miniatura abre un ejemplo. Los recientes se muestran debajo. Ctrl+N crea un esquema vacío; Ctrl+O abre .kapsim o importa .ksim. Los ejemplos conservan sus fuentes de cálculo originales.

![Inicio con ejemplos](capturas050/inicio_claro.png)

Busque por nombre o categoría. Arrastre un símbolo al lienzo o haga doble clic para insertarlo. El inspector presenta los parámetros pertinentes; **Editar parámetros en conjunto** conserva acceso al descriptor completo, incluidos parámetros avanzados de máquinas. Las unidades son SI. Se admiten expresiones seguras, por ejemplo `1e-3*k`, y variables en Modelo → Variables. Un campo inválido se marca en rojo.

![Biblioteca e inspector](capturas4c/biblioteca_oscuro.png)

## Dibujar y conservar

La cuadrícula de edición es de 10 unidades. La rueda amplía alrededor del cursor; botón medio o espacio+arrastre desplaza. F ajusta todo el documento, incluidos nombres, valores y títulos. Los ejemplos grandes requieren acercarse para leer el detalle; los textos se definen con al menos 9 puntos al 100 %.

Clic en un puerto inicia un cable ortogonal; clics intermedios agregan quiebres. Termine en otro puerto o en un cable para crear una unión explícita. Esc cancela. Los cruces sin unión no conectan. Verde: eléctrico; naranja: mecánico; azul con flecha: señal. Los dominios incompatibles se rechazan. Las referencias se muestran como componentes de tierra conectados a la red.

Seleccione y arrastre uno o varios componentes. R gira; M espeja; Supr borra. Ctrl+C/V/D copia, pega o duplica con nombres e identificadores nuevos. Ctrl+Z/Y deshace/rehace. Nombres y valores siguen el componente; solo los nombres de puerto seleccionados o sus tooltips se muestran. El tema se cambia desde Vista.

Arrastre el nombre o valor exterior de un componente para ajustar su rótulo. El desplazamiento se guarda relativo al símbolo. El menú contextual permite restablecer la posición automática y también ofrece rotación, espejo, agrupación, propiedades y búsqueda en biblioteca. Pase el puntero sobre el símbolo para consultar los puertos activos y las descripciones de parámetros.

Ctrl+N y Ctrl+O abren documentos en pestañas. Cada pestaña guarda su propia hoja, vista, selección e historial. El asterisco señala cambios sin guardar. Ctrl+S guarda la pestaña activa y Ctrl+Shift+S guarda como. Ctrl+W cierra la pestaña y solicita guardar si hay cambios. Cada 30 s se escribe una recuperación por pestaña modificada. Durante una simulación la pestaña queda activa hasta que termine o se detenga el cálculo.

### Valores SI en el inspector

Use punto decimal y prefijos sensibles a mayúsculas. `m` es mili (10⁻³) y `M` o `meg` son mega (10⁶). `u`, `µ` y `μ` indican micro. Por ejemplo, `4.7u` o `4.7 µF` guardan 0.0000047 F, `10k` o `10kΩ` guardan 10000 Ω, `2m2` representa 2.2 mili, `1meg` representa un millón y `100n` representa 10⁻⁷ en la unidad del campo.

La unidad es opcional y debe coincidir con la del campo. Use un espacio antes de una unidad cuyo símbolo también sea prefijo. El inspector rechaza unidades ajenas, prefijos inválidos y un exponente decimal combinado con un prefijo en el mismo literal. Las expresiones como `1e-3*k` se guardan como expresiones. El texto de presentación puede mostrar menos dígitos que el valor almacenado.

### Buscar, disponer y compartir

- **Ctrl+K** abre la paleta. Escriba el nombre de un componente, una acción o un ejemplo. La búsqueda tolera acentos omitidos, abreviaciones y errores simples de escritura. Use las flechas y Enter para ejecutar el resultado.
- **Ctrl+F** busca nombres, tipos y parámetros en todas las hojas. Puede buscar `L=0.002` o el nombre de un parámetro. Enter abre la hoja del resultado y selecciona su componente.
- **Editar → Alinear y distribuir** dispone los símbolos seleccionados por sus bordes o centros y reparte los huecos entre tres o más símbolos. Las guías aparecen durante el arrastre cerca de centros coincidentes. **Shift+F** encuadra la selección.
- **Editar → Anotaciones** inserta texto libre o un área de fondo. Arrastre el texto o el borde de un área para moverla. Doble clic abre el texto y las dimensiones. Las anotaciones se guardan en su hoja y admiten deshacer, copiar, duplicar y borrar.
- **Archivo → Exportar hoja** guarda solo la hoja visible, incluida la de un subsistema. PNG usa hasta 4096 píxeles en su lado mayor. SVG y PDF conservan el dibujo vectorial. **Ctrl+P** abre la impresión cuando QtPrintSupport está disponible. La salida usa fondo blanco.

![Buck](capturas4c/buck_claro.png)

![Puente H](capturas4d/puente_h_oscuro.png)

## Simular y detener

Pulse **Simular** o F5. El cálculo ocurre en un proceso trabajador, separado del hilo Qt y de la DLL del padre. La barra muestra progreso, tiempo simulado, tiempo de pared y una última muestra disponible. **Detener**, Shift+F5, termina el trabajo mediante el supervisor sin esperar que la GUI ejecute el integrador. El servicio aplica un plazo de pared. Los datos y el documento usado por cada trabajo se conservan en la carpeta local de simulaciones.

Durante una corrida individual se abre una vista **parcial** que recibe bloques originales del trabajador. Conserva las últimas 100.000 filas y se actualiza hasta cuatro veces por segundo; al terminar se sustituye por el resultado completo. Cancelar conserva una vista rotulada como parcial/cancelada, nunca como éxito. Los barridos actualizan cada serie parcial y muestran el conjunto completo al terminar. Para cambiar método, paso máximo o tolerancias use Modelo → Opciones del solver.

Un fallo muestra el mensaje del motor en Problemas y abre la hoja del primer componente identificado. Los componentes afectados de esa hoja se resaltan en rojo. Haga clic en otra fila del diagnóstico para abrir su hoja y seleccionar su componente. Por ejemplo, una fuente ideal en paralelo con un capacitor se rechaza con sus nombres.

![Error diagnosticado](capturas4c/error_claro.png)

## Scope y sondas

Inserte **Osciloscopio** en la biblioteca y conecte una salida de señal a u0…u3. Es un receptor gráfico: no agrega incógnitas al motor. Para magnitudes físicas, botón derecho sobre un cable o componente → **Medir tensión / corriente / par / velocidad** y elija una magnitud disponible. La sonda se guarda en el documento y aparece en la próxima simulación.

Las máquinas exponen par, velocidad y corrientes dq; una resistencia admite corriente derivada exactamente de sus tensiones y R. El diodo antiparalelo y el canal se registran por separado; la sonda de corriente del semiconductor compuesto usa la suma orientada de sus ramas. Cuando una corriente no se registra de forma independiente, como la del capacitor o una fuente de corriente, utilice un amperímetro explícito y conecte su señal al Scope. No se inventa una derivada numérica para presentarla como corriente exacta.

Puede abrir de nuevo los resultados con **Osciloscopio**. Las ventanas pueden flotar o acoplarse arrastrando su título. Cada panel contiene varias trazas, leyenda y unidades; todos comparten el eje temporal. Rueda/arrastre permiten zoom y paneo; Autoescala recupera los límites. El tema sigue al editor.

![PMSM y osciloscopio acoplado](capturas4d/pmsm_superior_oscuro.png)

Arrastre los dos cursores verticales. La barra muestra Δt, Δy y 1/|Δt| para la traza elegida. La fila inferior muestra media, RMS, mínimo, máximo y pico absoluto **de la ventana visible**. Media y RMS se ponderan por tiempo sobre los datos originales, conservando ambas caras de eventos; el dibujo usa decimación min/max para conservar picos. Los cursores se sincronizan entre paneles.

![Cursores y medidas](capturas4d/cursores_oscuro.png)

**Configurar paneles** abre un árbol de señales con búsqueda y casillas; el selector de panel permite añadir y distribuir trazas. También puede mantener **Shift** y arrastrar un puerto de señal conectado desde el lienzo al osciloscopio. Las leyendas muestran nombres y unidades de ingeniería. Autoescala calcula el rango Y de cada panel sólo sobre el intervalo temporal visible; el eje temporal es común.

También se admiten sondas `v@R1`, `i@R1`, `w@B1` y `T@B1` para componentes compatibles. Los cursores y rangos modificados se guardan con el documento mediante comandos de deshacer. Exportar PNG guarda la gráfica; Exportar CSV conserva las trazas completas con sus tiempos originales, sin usar los datos reducidos del dibujo.

## Barridos

Pulse **Barrido**, indique `Componente.parámetro` y valores SI separados por coma, por ejemplo `R.R` y `20,40,60`. Las expresiones pasan por el evaluador seguro. Se ejecutan hasta dos procesos simultáneos, con un máximo de 32 valores en el diálogo. El osciloscopio superpone y etiqueta las series. Las sondas derivadas usan los parámetros de cada trabajo.

## Atajos y ayuda

| Atajo | Acción |
|---|---|
| Ctrl+N/O/S, Ctrl+Shift+S | Nuevo, abrir, guardar, guardar como |
| Ctrl+W / Ctrl+P | Cerrar pestaña / imprimir hoja |
| Ctrl+K / Ctrl+F | Paleta de comandos / buscar en el modelo |
| Ctrl+Z/Y, Ctrl+Shift+Z | Deshacer y rehacer |
| Ctrl+C/V/D | Copiar, pegar, duplicar |
| R / M / Supr | Girar, espejar, borrar |
| W / Esc / L / F | Cable, cancelar, etiqueta, ajustar |
| Shift+F | Zoom a la selección |
| F5 / Shift+F5 | Simular / detener |

Ayuda muestra los atajos; Documentación abre esta guía local y Acerca de muestra la versión. Para API y formato consulte API_PYTHON.md, API_REST.md y FORMATO_KAPSIM.md. La instalación offline está en INSTALACION.md.

## Subsistemas y etiquetas

Seleccione componentes y pulse **Ctrl+G** para agruparlos. **Ctrl+Shift+G** desagrupa un nivel. Doble clic abre el contenido; las migas inferiores vuelven a los ancestros. Guardar, simular y deshacer siempre actúan sobre la raíz completa. Puede insertar un subsistema vacío y añadir dentro puertos de subsistema: nombre externo, dominio y dirección definen su interfaz. La dirección se expresa respecto del contenido; el padre presenta la dirección complementaria.

El inspector permite editar la máscara (variables seguras) del subsistema. Sus valores prevalecen sobre los valores locales del contenido; hereda también variables del padre. La API admite rutas `Carga/R.R` para parámetros internos.

Goto recibe una señal y From entrega la señal con la misma etiqueta. Su alcance es local por defecto; global une niveles. Para etiquetas de red use L; `global:nombre` solicita alcance global. Al agrupar esquemas previos sus etiquetas se vuelven globales explícitas para conservar conexiones exactas. Al duplicar, las etiquetas globales conservan su nombre y el editor avisa si la copia reutiliza una red global o agrega un emisor Goto al mismo nombre. Problemas indica las hojas donde se repite la etiqueta.

![PMSM: nivel superior](capturas050/pmsm_foc_oscuro.png)

![Control de corriente](capturas4d/pmsm_corriente_dq_oscuro.png)

## Ajustar cables

Seleccione un cable; arrastre un segmento o un vértice interno. El editor mantiene la ortogonalidad y fija los extremos en sus puertos. Esc cancela la vista previa; soltar confirma un comando deshacible. El cambio geométrico no altera conectividad.

## Límites de esta entrega

La vista parcial se limita a 100.000 filas recientes por serie. Las exportaciones finales contienen todas las muestras. El arrastre al Scope se inicia desde puertos de señal conectados, no desde cualquier nombre de componente. El lienzo conserva la convención gráfica descrita en SIMBOLOS.md, sin declarar certificación normativa.
\n\n## Análisis y API local\n\nEn **Mediciones** seleccione la traza y el intervalo visible o entre cursores. **Espectro** calcula FFT, THD y TDD. En **Límites armónicos** elija IEEE 519-2022, NTSyCS Chile (2020) o su tabla personalizada. Revise los avisos visibles al seleccionar una edición. La ventana corta aporta una comparación puntual. El criterio semanal de NTSyCS requiere la serie de valores de 10 minutos. **XY** usa muestras simultáneas de una corrida. Puede mostrar el resultado anterior, marcar conmutaciones y exportar gráficos y tablas. [Métodos y procedencia](ANALISIS.md).\n\n**Herramientas → API** muestra el estado de escucha y los controles de arranque y parada. Seleccione la carpeta de modelos y pulse **Iniciar servidor**. Puede dejar el puerto en Automático. Copie la URL y el token dentro del panel, o use el cliente Python que descubre el archivo de sesión local. El panel permite regenerar el token y copiar ejemplos para Python, MATLAB, curl y PowerShell. [Primeros pasos](API_PRIMEROS_PASOS.md).\n

![Mediciones por traza](capturas050/mediciones_oscuro.png)

![Espectro con THD y comparación de una ventana](capturas050/espectro_claro.png)

![Panel API con el token oculto](capturas050/api_claro.png)
