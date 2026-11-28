# Documento .kapsim v2

JSON UTF-8 con `formato: "kapsim"` y `version: 2`. El esquema publicable está en `python/kapsim/modelo/esquema_v2.json`; las comprobaciones semánticas viven en `validar`, que usa exclusivamente el catálogo. Se conservan los metadatos al guardar/cargar. No se acepta una versión futura; v0 experimental migra elementos/conexiones a componentes/cables.

- Componentes: id estable independiente del nombre, tipo de catálogo, parámetros, posición, rotación 0/90/180/270 y espejo.
- Puertos físicos eléctricos y rotacionales; señales con dirección entrada/salida. Los puertos condicionales de neutro/rotor se activan con parámetros. El descriptor externo genera p0…pN desde su lista de dominios.
- Cables: extremos `{componente, puerto}` o `{union}` y polilínea ortogonal. Las coordenadas no deciden conectividad; un cruce geométrico sin unión no conecta.
- Etiquetas: nombre, extremo, dominio, referencia. Etiquetas iguales del mismo dominio conectan aunque estén separadas; una red no puede mezclar dominios ni dos salidas de señal. Los puertos físicos requieren conexión o etiqueta. Una etiqueta aislada no sustituye la validación topológica del motor: el trabajador diagnostica islas, cortes y restricciones incompatibles.
- Variables: números o expresiones. Analizador propio de +, -, *, /, %, ** o ^, paréntesis, pi/e, sqrt/sin/cos/exp/log y referencias. Sin atributos, índices, importaciones ni código ejecutable; dependencias cíclicas y números no finitos son errores. Límites de profundidad/costo evitan expresiones descontroladas.
- Osciloscopios: lista de paneles `{nombre, senales}`; cada señal usa un nombre medible del catálogo/motor. También conserva rangos, cursores y autoescala por panel.
- Solver: nombres de `opciones()`; parámetros en SI. Metadatos libres JSON para contexto, sin ejecución.

`kapsim.modelo.netlist.importar` convierte .ksim 1 y conserva orden/nombres de nodos y componentes. La disposición inicial usa cuadrícula y etiquetas para evitar cables físicos que atraviesen toda la hoja. `exportar` produce texto sin máquinas para tipos nativos y PR (expandido a transferencia). Rechaza explícitamente máquinas, descriptores externos, cargas no lineales y reductores, que el parser C .ksim actual no representa; no los elimina silenciosamente.

El archivo local admite hasta 4 MiB de JSON UTF-8 al abrir y guardar. Al
superarlos, se indican los canales PWL de mayor tamaño cuando los hay. Guardar,
Guardar como y el guardado desde Python sustituyen el destino de forma atómica
después de comprobar el presupuesto. El documento admite 512 componentes,
8192 cables/uniones y 512 variables. Cada petición API admite hasta 1 MiB.


La lista medibles del catálogo enumera columnas nativas exactas: para una rama
sin corriente como incógnita (R, fuente I, fricción, fuente de par), inserte un
amperímetro/sensor si necesita ese canal. Los potenciales de sus redes están
siempre disponibles. No se publican derivadas numéricas aproximadas como
mediciones exactas. En MOSFET/IGBT se exponen canal y diodo separados.

Extensiones textuales de 4A: ventilador/coulomb aceptan k y epsilon; reductor
acepta cuatro nodos y relacion. El descriptor externo lineal usa nodos separados
por comas, E/K aplanadas por filas, b, diferenciales e ic. Su importación y
exportación se prueban contra la misma API C. Ningún texto contiene callbacks.


Desde 4B los documentos buck/boost recuperan exactamente 0.04 s. El reinicio usa
un solo Euler si su punto medio no es representable. El ajuste histórico de 4A
queda documentado en su informe; no se usa en el formato actual.


## Versión 2: jerarquía y enlaces nominales

La lectura migra automáticamente v0/v1 a v2. Un componente `subsistema` contiene
`contenido` (otro documento), una lista `interfaz` de puertos con nombre, dominio,
dirección, posición e id del `puerto_subsistema` interno, y `mascara` con variables
numéricas/expresiones seguras aplicadas al contenido. Máximo 16 niveles; no se
ejecuta código. Los parámetros de máscara se editan en el inspector y el nombre
del bloque es su nombre de componente. El compilador aplana antes de crear C.

Las etiquetas tienen `alcance: local|global` explícito (predeterminado local). Las
locales se prefijan con la ruta del nivel; las globales unen niveles. `goto` recibe
u0 y `from` entrega y; ambos llevan `etiqueta` y `alcance`. Se rechazan From sin
Goto, emisores duplicados, dominios incompatibles y lazos algebraicos del plano.
Los enlaces nominales no introducen incógnitas ni estados. En el diálogo de
etiquetas, `global:nombre` selecciona el alcance global.

Ctrl+G agrupa selección, Ctrl+Shift+G desagrupa un nivel. Doble clic entra y la
barra inferior de migas vuelve a cualquier ancestro. La pila de deshacer pertenece
al documento completo, también al editar dentro. Guardar conserva toda la raíz.
Al agrupar un esquema previo se promueven sus etiquetas existentes a globales
explícitas para conservar exactamente las conexiones previas; las nuevas siguen
siendo locales por defecto. Se guardan el orden de componentes y etiquetas para
conservar orden de estampado, columnas y caras de eventos.

`esquema_v2.json` describe el formato recursivo y `esquema_v1.json` conserva la
lectura anterior. Los nombres de componentes y etiquetas de red del documento
admiten hasta 40 bytes UTF-8. El límite incluye el prefijo al aplanar etiquetas
locales y componentes de nombre repetido. Las ramas y sensores generados por
dispositivos compuestos reservan su identificador en el plano. Las sondas
`.canal` y `.diodo` conservan esos nombres.

Al insertar un puerto de subsistema en su contenido, el editor sincroniza la interfaz del padre. `nombre_externo` permite nombrarlo; cambiar dominio/dirección o borrarlo actualiza el contenedor mediante un único comando deshacible.

El límite semántico de 512 componentes aplica al plano compilado, incluidos los contenidos. La jerarquía no amplía ese presupuesto.

## Geometría del editor

El campo opcional `rotulos` de un componente guarda `nombre` y/o `valor` como
pares `[x, y]` relativos al origen del símbolo. Sin un par guardado, el editor
calcula la posición automáticamente.

`metadatos.anotaciones` contiene hasta 128 anotaciones por hoja. Cada una usa
`id`, `tipo` (`texto` o `area`), `texto`, `posicion` y `tamano` como
`[ancho, alto]`. El aplanado, la conectividad y el motor prescinden de la
geometría de edición. Los documentos anteriores se abren con las posiciones
automáticas y sin anotaciones nuevas.
