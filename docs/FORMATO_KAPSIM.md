# Documento .kapsim v1

JSON UTF-8 con `formato: "kapsim"` y `version: 1`. El esquema publicable está en `python/kapsim/modelo/esquema_v1.json`; las comprobaciones semánticas viven en `validar`, que usa exclusivamente el catálogo. Se conservan los metadatos al guardar/cargar. No se acepta una versión futura; v0 experimental migra elementos/conexiones a componentes/cables.

- Componentes: id estable independiente del nombre, tipo de catálogo, parámetros, posición, rotación 0/90/180/270 y espejo.
- Puertos físicos eléctricos y rotacionales; señales con dirección entrada/salida. Los puertos condicionales de neutro/rotor se activan con parámetros. El descriptor externo genera p0…pN desde su lista de dominios.
- Cables: extremos `{componente, puerto}` o `{union}` y polilínea ortogonal. Las coordenadas no deciden conectividad; un cruce geométrico sin unión no conecta.
- Etiquetas: nombre, extremo, dominio, referencia. Etiquetas iguales del mismo dominio conectan aunque estén separadas; una red no puede mezclar dominios ni dos salidas de señal. Los puertos físicos requieren conexión o etiqueta. Una etiqueta aislada no sustituye la validación topológica del motor: el trabajador diagnostica islas, cortes y restricciones incompatibles.
- Variables: números o expresiones. Analizador propio de +, -, *, /, %, ** o ^, paréntesis, pi/e, sqrt/sin/cos/exp/log y referencias. Sin atributos, índices, importaciones ni código ejecutable; dependencias cíclicas y números no finitos son errores. Límites de profundidad/costo evitan expresiones descontroladas.
- Osciloscopios: lista de paneles `{nombre, senales}`; cada señal usa un nombre medible del catálogo/motor. Su disposición visual se añadirá en 4C.
- Solver: nombres de `opciones()`; parámetros en SI. Metadatos libres JSON para contexto, sin ejecución.

`kapsim.modelo.netlist.importar` convierte .ksim 1 y conserva orden/nombres de nodos y componentes. La disposición inicial usa cuadrícula y etiquetas para evitar cables físicos que atraviesen toda la hoja. `exportar` produce texto sin máquinas para tipos nativos y PR (expandido a transferencia). Rechaza explícitamente máquinas, descriptores externos, cargas no lineales y reductores, que el parser C .ksim actual no representa; no los elimina silenciosamente.

Límites: 4 MiB al cargar un archivo local, 1 MiB por petición API, 512 componentes, 8192 cables/uniones, 512 variables. Los límites protegen el uso local y no sustituyen la capacidad dinámica de la ABI C.


La lista medibles del catálogo enumera columnas nativas exactas: para una rama
sin corriente como incógnita (R, fuente I, fricción, fuente de par), inserte un
amperímetro/sensor si necesita ese canal. Los potenciales de sus redes están
siempre disponibles. No se publican derivadas numéricas aproximadas como
mediciones exactas. En MOSFET/IGBT se exponen canal y diodo separados.

Extensiones textuales de 4A: ventilador/coulomb aceptan k y epsilon; reductor
acepta cuatro nodos y relacion. El descriptor externo lineal usa nodos separados
por comas, E/K aplanadas por filas, b, diferenciales e ic. Su importación y
exportación se prueban contra la misma API C. Ningún texto contiene callbacks.


Los documentos generados buck/boost usan 0.039999999999999994 s: un ULP
(6.938893903907228e-18 s) antes de los 40 ms originales. El núcleo v0.3.3
aborta al intentar integrar ese último ULP en las netlists literales. El ajuste
está declarado en metadatos y en el informe, no se aplica de forma automática a
simulaciones del usuario. Se conserva la netlist original y se compara bit a bit
sobre ese horizonte común. Corregir el final sub-ULP del núcleo queda pendiente.
