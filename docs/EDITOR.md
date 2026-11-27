# Editor nativo Qt — etapa 4B

Desde `02_trabajo/kapsim`, abra `KAPSIM.bat` o ejecute `.venv/Scripts/python -B -m kapsim.cli gui [archivo.kapsim]`. El paquete instalado expone también `kapsim gui [archivo]`. Qt 6 gestiona HiDPI; los iconos son SVG propios y la tipografía es la del sistema. En el backend de pruebas offscreen se carga Segoe UI/Arial del sistema si Qt no enumera fuentes, sin copiar ni instalar fuentes.

## Editar un esquema

Busque en la biblioteca o arrastre un tipo al lienzo; doble clic inserta en el centro visible. Los tipos, puertos, parámetros, unidades, rangos y símbolos se leen del catálogo de 4A. La posición se ajusta a una cuadrícula de 10 unidades.

Arrastre componentes o selección múltiple. La rueda amplía alrededor del cursor; botón medio o espacio+arrastre desplaza la vista. F ajusta todo el esquema. Un rectángulo selecciona componentes y cables; Ctrl permite selección múltiple según las convenciones de Qt.

Clic en un puerto inicia un cable; la línea discontinua muestra el recorrido ortogonal. Clics intermedios añaden quiebres. Termine en otro puerto o en un cable: este último se divide y crea una unión dentro del mismo comando de deshacer. Esc cancela. W activa el cursor de cableado. Los puertos muestran nombre, dominio y dirección al mantener el cursor. Eléctrico: verde; mecánico: naranja; señal: azul con flecha desde el emisor. Una conexión entre dominios se rechaza con mensaje.

Botón derecho sobre un puerto, o L sobre un componente seleccionado, agrega una etiqueta. Etiquetas iguales del mismo dominio unen redes. g/GND/ref son referencias; también hay componentes tierra y referencia rotacional en la biblioteca. No se agrega ninguna resistencia implícita.

El inspector muestra parámetros, unidades y descripciones. Edite valores o expresiones seguras y confirme con Enter o al abandonar el campo. Un valor inválido queda en rojo con explicación y no modifica el modelo. Variables del modelo abre un editor de asignaciones `k = 2`, `Lbase = 1e-3*k`, con detección de ciclos y funciones permitidas. Las opciones del solver se editan desde Modelo o la barra.

## Archivo e historial

Ctrl+N/O/S crean, abren y guardan; Ctrl+Shift+S guarda como. Se importan .ksim. Se permiten guardar borradores incompletos: los problemas no desaparecen, pero no impiden conservar el trabajo. La validación numérica de topología completa pertenece al motor; este editor no inicia simulaciones ni carga la DLL.

Las ediciones son comandos transaccionales: movimiento múltiple y división de un cable se deshacen en un solo paso. Copiar/pegar remapea identificadores y nombres, conserva conexiones internas y renombra etiquetas que de otro modo cortocircuitarían la copia con el original. Las referencias se conservan. El portapapeles usa texto JSON con prefijo KAPSIM/1, sin ejecutar código.

Los cambios sin guardar llevan asterisco y se confirman al cerrar o reemplazar el documento. El guardado es atómico. Cada 30 s se escribe una copia de recuperación cuando hay cambios. Al reiniciar se ofrece la más reciente. Las preferencias y copias permanecen en `02_trabajo/fase4b/`, dentro del proyecto; los ensayos usan perfiles aislados. Las copias de otras sesiones se conservan hasta que el usuario decida su destino.

| Atajo | Acción |
|---|---|
| Ctrl+Z / Ctrl+Y / Ctrl+Shift+Z | Deshacer / rehacer |
| Ctrl+C / Ctrl+V / Ctrl+D | Copiar / pegar / duplicar |
| R / M / Supr | Rotar 90° / espejar / borrar |
| W / Esc | Cableado / cancelar |
| L / F | Etiqueta / ajustar a la vista |
| Ctrl+N / O / S | Nuevo / abrir / guardar |

R, M y los otros atajos de letra actúan solo sobre el lienzo para no interferir con expresiones escritas en el inspector. Los docks se pueden mover y ocultar desde Vista; el tema claro/oscuro se conserva.

## Alcance

Esta etapa implementa el editor. La simulación en GUI, gráficas y osciloscopios corresponden a 4C. No hay subesquemas jerárquicos, agrupación de macros ni edición libre de vértices de un cable ya existente: se puede redibujarlo y sus extremos siguen los componentes. Un puerto opcional eliminado conserva su cable en rojo para poder seleccionarlo y corregirlo. Los mensajes de problemas señalan el componente; la inicialización física completa se comprueba al compilar.

El incidente de salida Qt y su regresión están descritos en `03_entregables/INCIDENTE_QT_4B.md` y en el informe 4B. Se corrigió la propiedad del contenedor del portapapeles; no se oculta una caída de GUI con una curva o un mensaje de éxito.


Para cambiar dimensiones o límites relacionados, use **Editar parámetros en conjunto**
en el inspector. El objeto JSON completo se valida y confirma en un único comando;
permite cambiar puertos/matrices de un descriptor sin pasar por estados intermedios
incompatibles. El nuevo ejemplo `examples/editor/buck_esquema.kapsim` muestra cables
visibles y uniones; conserva bit a bit los resultados de la netlist original.
