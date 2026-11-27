# Convención de símbolos y disposición

Los símbolos propios del catálogo usan convención IEC 60617 como estilo predeterminado: resistencia rectangular, fuentes circulares/rombo controlado, medidores circulares, devanados y puntos de polaridad, contactos y semiconductores. No se declara certificación ni se reproducen láminas de la base normativa. Cualquier revisión de geometría se hace en catalogo/simbolos.py, consumido por biblioteca, lienzo y miniaturas.

La fuente cambia de +/− a ~ con su forma de onda y a rombo cuando está conectada la entrada controlada. Las máquinas muestran su función y eje. Los bloques usan glifos legibles, con texto de al menos 9 puntos al 100 %. Nombre/valor permanecen fuera y horizontales al girar. El colocador prueba posiciones alternativas frente a símbolos, textos y caminos de cables. En vistas muy alejadas puede ser necesario ampliar; no se promete una disposición óptima global de rótulos.

Los diez ejemplos raíz conservan orden, ids, parámetros, etiquetas y solver; sus posiciones son explícitas por nombre y función. Se conservó la versión editable 4B en 02_trabajo/2026-11-27_fase4c/ejemplos_4b y en git. Las conexiones físicas añadidas hacen visibles las redes etiquetadas; solo las uniones explícitas conectan cruces. Los originales .ksim y accionamientos.py no se alteran.
