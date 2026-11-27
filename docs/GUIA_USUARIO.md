# Guía de usuario de KAPSIM 0.4.0

Editor de esquemas y simulación local en Windows. Abra **KAPSIM.lnk** (sin consola) o **KAPSIM.bat**, ambos dentro de `02_trabajo/kapsim`. El acceso directo permanece dentro del proyecto; no se escribió en el escritorio. También puede ejecutar `kapsim gui [archivo.kapsim]` con el entorno `.venv` activado.

## Inicio y biblioteca

Doble clic en una miniatura abre un ejemplo. Los recientes se muestran debajo. Ctrl+N crea un esquema vacío; Ctrl+O abre .kapsim o importa .ksim. Los ejemplos conservan sus fuentes de cálculo originales.

![Inicio con ejemplos](capturas4c/inicio_claro.png)

Busque por nombre o categoría. Arrastre un símbolo al lienzo o haga doble clic para insertarlo. El inspector presenta los parámetros pertinentes; **Editar parámetros en conjunto** conserva acceso al descriptor completo, incluidos parámetros avanzados de máquinas. Las unidades son SI. Se admiten expresiones seguras, por ejemplo `1e-3*k`, y variables en Modelo → Variables. Un campo inválido se marca en rojo.

![Biblioteca e inspector](capturas4c/biblioteca_oscuro.png)

## Dibujar y conservar

La cuadrícula de edición es de 10 unidades. La rueda amplía alrededor del cursor; botón medio o espacio+arrastre desplaza. F ajusta todo el documento, incluidos nombres, valores y títulos. Los ejemplos grandes requieren acercarse para leer el detalle; los textos se definen con al menos 9 puntos al 100 %.

Clic en un puerto inicia un cable ortogonal; clics intermedios agregan quiebres. Termine en otro puerto o en un cable para crear una unión explícita. Esc cancela. Los cruces sin unión no conectan. Verde: eléctrico; naranja: mecánico; azul con flecha: señal. Los dominios incompatibles se rechazan. Las referencias se muestran como componentes de tierra conectados a la red.

Seleccione y arrastre uno o varios componentes. R gira; M espeja; Supr borra. Ctrl+C/V/D copia, pega o duplica con nombres e identificadores nuevos. Ctrl+Z/Y deshace/rehace. Nombres y valores siguen el componente; solo los nombres de puerto seleccionados o sus tooltips se muestran. El tema se cambia desde Vista.

Ctrl+S guarda; Ctrl+Shift+S guarda como. Se admiten borradores incompletos con problemas visibles. Cada 30 s se conserva una recuperación si hay cambios. Cerrar/reemplazar un documento solicita guardar los cambios. Las preferencias y los trabajos quedan dentro del proyecto.

![Buck](capturas4c/buck_claro.png)

![Puente H](capturas4c/puente_h_oscuro.png)

## Simular y detener

Pulse **Simular** o F5. El cálculo ocurre en un proceso trabajador, separado del hilo Qt y de la DLL del padre. La barra muestra progreso, tiempo simulado, tiempo de pared y una última muestra disponible. **Detener**, Shift+F5, termina el trabajo mediante el supervisor sin esperar que la GUI ejecute el integrador. El servicio aplica un plazo de pared. Los datos y el documento usado por cada trabajo se conservan en la carpeta local de simulaciones.

Las curvas completas se abren al terminar. Durante el cálculo se muestra una muestra de progreso; no se dibuja como si fuera un oscilograma completo. El servicio actual no entrega un historial parcial continuo de todos los canales. Para cambiar método, paso máximo o tolerancias use Modelo → Opciones del solver.

Un fallo muestra el mensaje del motor en Problemas y resalta los componentes identificados. No se presenta una simulación fallida como curva válida. Clic en el problema centra y selecciona su componente. Por ejemplo, una fuente ideal en paralelo con un capacitor se rechaza con sus nombres.

![Error diagnosticado](capturas4c/error_claro.png)

## Scope y sondas

Inserte **Osciloscopio** en la biblioteca y conecte una salida de señal a u0…u3. Es un receptor gráfico: no agrega incógnitas al motor. Para magnitudes físicas, botón derecho sobre un cable o componente → **Medir tensión / corriente / par / velocidad** y elija una magnitud disponible. La sonda se guarda en el documento y aparece en la próxima simulación.

Las máquinas exponen par, velocidad y corrientes dq; una resistencia admite corriente derivada exactamente de sus tensiones y R. El diodo antiparalelo y el canal se registran por separado; la sonda de corriente del semiconductor compuesto usa la suma orientada de sus ramas. Cuando una corriente no se registra de forma independiente, como la del capacitor o una fuente de corriente, utilice un amperímetro explícito y conecte su señal al Scope. No se inventa una derivada numérica para presentarla como corriente exacta.

Puede abrir de nuevo los resultados con **Osciloscopio**. Las ventanas pueden flotar o acoplarse arrastrando su título. Cada panel contiene varias trazas, leyenda y unidades; todos comparten el eje temporal. Rueda/arrastre permiten zoom y paneo; Autoescala recupera los límites. El tema sigue al editor.

![PMSM y osciloscopio acoplado](capturas4c/pmsm_foc_oscuro.png)

Arrastre los dos cursores verticales. La barra muestra Δt, Δy y 1/|Δt| para la traza elegida. La fila inferior muestra media, RMS, mínimo, máximo y pico absoluto **de la ventana visible**. Media y RMS se ponderan por tiempo sobre los datos originales, conservando ambas caras de eventos; el dibujo usa decimación min/max para conservar picos. Los cursores se sincronizan entre paneles.

![Cursores y medidas](capturas4c/cursores_oscuro.png)

**Configurar paneles** edita la lista JSON de nombres y señales. Ejemplo:

```json
[
  {"nombre": "Salida", "senales": ["v:out"]},
  {"nombre": "Corriente", "senales": ["i:L"]}
]
```

También se admiten sondas `v@R1`, `i@R1`, `w@B1` y `T@B1` para componentes compatibles. Los cursores y rangos modificados se guardan con el documento mediante comandos de deshacer. Exportar PNG guarda la gráfica; Exportar CSV conserva las trazas completas con sus tiempos originales, sin usar los datos reducidos del dibujo.

## Barridos

Pulse **Barrido**, indique `Componente.parámetro` y valores SI separados por coma, por ejemplo `R.R` y `20,40,60`. Las expresiones pasan por el evaluador seguro. Se ejecutan hasta dos procesos simultáneos, con un máximo de 32 valores en el diálogo. El osciloscopio superpone y etiqueta las series. Las sondas derivadas usan los parámetros de cada trabajo.

## Atajos y ayuda

| Atajo | Acción |
|---|---|
| Ctrl+N/O/S, Ctrl+Shift+S | Nuevo, abrir, guardar, guardar como |
| Ctrl+Z/Y, Ctrl+Shift+Z | Deshacer y rehacer |
| Ctrl+C/V/D | Copiar, pegar, duplicar |
| R / M / Supr | Girar, espejar, borrar |
| W / Esc / L / F | Cable, cancelar, etiqueta, ajustar |
| F5 / Shift+F5 | Simular / detener |

Ayuda muestra los atajos; Documentación abre esta guía local y Acerca de muestra la versión. Para API y formato consulte API_PYTHON.md, API_REST.md y FORMATO_KAPSIM.md. La instalación offline está en INSTALACION.md.

Esta versión no incluye edición libre de vértices de cables existentes ni jerarquías/subesquemas. La configuración de paneles es textual; la edición visual de listas de trazas y la transmisión del historial completo durante el cálculo quedan como mejoras futuras. Los dibujos siguen la convención IEC documentada en SIMBOLOS.md; no se declara certificación normativa.
