# Análisis de resultados

El osciloscopio y la API Python usan las muestras originales del simulador. Las
curvas dibujadas se reducen por mínimos y máximos consecutivos, incluyendo ambas
caras de los saltos de evento. El módulo NumPy `kapsim.analisis` puede usarse
sin GUI ni DLL sobre ejes temporales ordenados y simultáneos.
Para trazas densas, Qt pinta los mismos vértices con segmentos contiguos.

## Osciloscopio

- **Tiempo** muestra paneles con leyendas a la derecha, dos cursores y una
  lectura rápida. El eje temporal es común. Organice las señales por unidad
  con **Configurar paneles…**.
- Las sondas de un subsistema conservan sus referencias locales al guardar.
  El aplanado usa el mapa del compilador para identificar la instancia
  después de duplicarla o renombrarla.
- **Mediciones** usa la ventana visible o el intervalo entre cursores. Seleccione
  una traza y use **Configurar traza** para elegir sus medidas o excluirla.
- **Espectro** toma una instantánea de la traza y el intervalo seleccionados al
  pulsar **Calcular**. Ajuste f₀, orden máximo, ciclos y ventana. Para corriente,
  ingrese I_L en A RMS para obtener TDD. Puede graficar RMS, pico o porcentaje
  de la fundamental en modo por bin. Los modos IEC ofrecen también la vista
  de grupos y subgrupos interarmónicos.
- **XY** sigue el orden temporal de dos trazas de la misma corrida, con
  sus unidades en ejes separados. Seleccione las señales α y β de un bloque
  Clarke o, para un lazo B–H, H en X y B en Y.
- **Corrida anterior** superpone como línea discontinua el último resultado
  completo compatible. Las sondas derivadas usan el documento de cada corrida.
  En barridos sucesivos se empareja por etiqueta. Las corridas canceladas no
  reemplazan la referencia de comparación.
- **Eventos** lee cambios de modo (tipo 1) y de salidas de control confirmadas
  (tipo 3) de la bitácora. Pase el puntero por el marcador para ver el componente
  y la transición. Cuando la vista contiene más de 80 instantes, el contador
  muestra cuántos se dibujan. Acerque la vista para distinguir cambios próximos.
  La vista de flujo aún no recibe la bitácora. Los marcadores se habilitan
  cuando llega el resultado completo.
- El barrido añade cada serie cuando el trabajador confirma sus primeras filas.
  A una cadencia de hasta cuatro actualizaciones por segundo conserva como
  máximo 100.000 filas por serie y 200.000 en conjunto. Al terminar todas las
  corridas con éxito se muestran sus resultados completos. Una cancelación o
  fallo conserva una vista rotulada parcial.
- **Exportar** dispone de PNG (3200 px de ancho, metadatos de 300 dpi), SVG
  vectorial y copia al portapapeles. El gráfico corresponde a Tiempo, Espectro
  o XY según la pestaña. En Mediciones se exporta la vista de la traza elegida.
  Los CSV de mediciones y espectro incluyen el intervalo
  evaluado; el CSV de trazas conserva todas las muestras disponibles, incluidas
  las caras de evento.

## API Python

```python
from kapsim.analisis import fft, medir, escalon

m = medir(res.t, res["i:L1"], inicio=0.4, fin=0.6, histeresis=0.15)
a = res.thd("i:L1", f0=50, inicio=0.4, fin=0.6, orden=50, il=12.0)
sub = res.thd("i:L1", f0=50, agrupacion="subgrupo", orden=40)
bins = fft(res.t, res["i:L1"], f0=50, ciclos=10, ventana="hann")
p = res.potencia(("v:L1", "i:L1"), ("v:L2", "i:L2"), ("v:L3", "i:L3"),
                 f0=50, ciclos=10, conexion="4h")
e = escalon(res.t, res["y:velocidad"], tiempo_escalon=0.1, inicial=0,
            final=150, banda_pct=2)
```

`analisis.thd(t, y, ...)` y `analisis.potencia(t, (v, i), ...)` aceptan arreglos
directamente. Las funciones reciben valores SI. Los cocientes sin referencia y
los tiempos que no se alcanzan se identifican con `None`. La salida del PLL se
registra en rad para índice 0 y en rad/s para índice 1. Resultados parciales,
NPZ y mediciones conservan esa unidad.

## Medidas y escalón

Media, RMS y potencia usan integración exacta del interpolante lineal por
tramos. Se usa la cara derecha en el inicio de una ventana y la izquierda al
final. Un salto de duración nula no aporta área. El RMS incluye DC. El pico es
el máximo absoluto, la cresta es pico/RMS y el rizado RMS es
`100·I_AC/|I_media|`; también se informa `100·I_pp/|I_media|`.
Si la media es nula, el rizado relativo queda indefinido. La frecuencia
requiere al menos dos cruces ascendentes confirmados por una histéresis
simétrica en torno a cero; la API permite desplazar el nivel y ajustar el
semiancho en unidades de señal. Por defecto el semiancho es 5 % del pico a pico.
Con varios cruces confirmados por período, indique f₀ explícitamente para la FFT.

La respuesta al escalón normaliza respecto del salto firmado y usa el primer
cruce de 10 % y 90 %. El sobrepaso se refiere al cambio de valor inicial a
final. El establecimiento se mide desde el escalón hasta la última entrada en
la banda, siempre que el registro permanezca luego dentro de ella. Para una
comparación teórica indique el valor final de referencia.

## Armónicos y distorsión

La DFT unilateral evalúa una rejilla uniforme semiabierta. Por defecto se usan
los últimos ciclos enteros de f₀ que caben en la ventana. En la API,
`sincronizar=False` usa toda la ventana, con posibilidad de fuga espectral y
sesgo por desalineación con los bins. Hann y flat-top compensan la ganancia
coherente de amplitud; su energía de varios bins no se usa como agrupación IEC.
La magnitud pico equivale a √2 veces RMS para bins interiores. DC y el bin de
Nyquist de una longitud par se tratan como casos singulares. Para señales
adaptativas se interpola linealmente respetando las caras de eventos. Aumentar
el tamaño de la FFT no recupera información ausente en los pasos originales.
Revise el mayor intervalo original, la banda resoluble y la estabilidad de f₀.

**IEC 61000-4-7:2002 + AMD1:2008 (ed. 2.1)** prescribe agrupación sobre una
ventana rectangular sincronizada de 10 ciclos para 50 Hz o 12 para 60 Hz
(~200 ms, ~5 Hz por bin). Un grupo armónico agrega en cuadratura los bins
dentro de medio intervalo armónico, usando media potencia en ambos extremos.
El subgrupo agrega el bin central y sus vecinos inmediatos. Los grupos
interarmónicos contienen los bins estrictamente entre centros consecutivos.
Los subgrupos interarmónicos excluyen además los bins inmediatamente contiguos
a los centros. Se incluye el tramo entre DC y la fundamental. Estas agregaciones
son valores RMS; se omite el pico agregado.

- **THD_F** = 100·√(∑₂ᴴ Xₕ²)/X₁. El orden H puede llegar a 50 y el argumento
  `agrupacion` selecciona bin, grupo o subgrupo. Para comparar con IEEE 519 o
  IEC 61000-2-2 conserve el método de agregación y el orden de la referencia.
  Los grupos completos pueden incluir energía interarmónica.
- **THD_R** = 100·√(∑₂ᴴ Xₕ²)/Xᵣₘₛ, con RMS temporal total de la misma ventana,
  incluido DC y contenido fuera de los órdenes seleccionados. Es una métrica
  adicional de KAPSIM.
- **TDD** = 100·√(∑₂ᴴ Iₕ²)/I_L. I_L es la corriente máxima de demanda en el
  PCC en A RMS, según IEEE 519-2022. Use H=50 para evaluar hasta el orden 50 y
  bin o subgrupo según la metodología aplicada en el PCC. Si se muestran
  grupos IEC completos, TDD y la comparación individual usan los subgrupos.

### Límites individuales IEEE 519-2022

Verifique en una copia autorizada las tablas de **§5.2** para tensión por
nivel del PCC y **§5.3** para corriente por nivel del PCC e I_SC/I_L, incluidas
las notas para armónicos pares. La interfaz acepta un JSON editable para evitar
publicar umbrales que no se han cotejado con esa edición. Use un arreglo de
filas con los siguientes campos.

| Campo | Convención |
| --- | --- |
| `magnitud` | `"tension"` o `"corriente"`. |
| `kv_min`, `kv_max` | Límite inferior excluido y superior incluido, en kV. Omita extremos abiertos. |
| `isc_il_min`, `isc_il_max` | Límite inferior incluido y superior excluido para corriente. Omita extremos abiertos. |
| `orden_min`, `orden_max` | Órdenes incluidos, de 2 a 50. |
| `paridad` | `"par"`, `"impar"` o `"todas"` (por defecto). Evite solapar filas. |
| `limite_pct` | Límite individual tabulado para la magnitud, banda, orden y paridad. |

En tensión la comparación usa 100·Vₕ/V_ref. Indique en V RMS la referencia
aplicable a la conexión y al criterio de la tabla. Para una referencia nominal
fase-neutro en una red trifásica equilibrada de 400 V línea a línea, use
`nivel_kv=0.4` para la banda y `v_ref=400/√3` para la traza fase-neutro.
El porcentaje del espectro sigue referido a la fundamental medida. En
corriente la comparación usa 100·Iₕ/I_L e I_SC/I_L selecciona la banda.
Falta de cobertura produce **sin evaluación**.
La comparación individual corresponde a esta ventana. IEEE 519-2022 requiere
también las magnitudes totales, el PCC y la evaluación estadística temporal
correspondiente. La GUI presenta resultados de simulación para preevaluación.

## Potencias IEEE 1459-2010

Use polaridades coherentes con corriente positiva hacia la carga. En un
circuito monofásico, P es la media de v·i, S = Vᵣₘₛ·Iᵣₘₛ y FP = P/S. Para
tres fases se informa S = Sₑ = 3·Vₑ·Iₑ y se integra la suma de las potencias
instantáneas. En tres hilos, Vₑ² = (Vₐᵦ²+Vᵦ꜀²+V꜀ₐ²)/9 e Iₑ² =
(Iₐ²+Iᵦ²+I꜀²)/3. En cuatro hilos, Vₑ² =
[3(Vₐ²+Vᵦ²+V꜀²)+Vₐᵦ²+Vᵦ꜀²+V꜀ₐ²]/18 e Iₑ² =
(Iₐ²+Iᵦ²+I꜀²+ρ·Iₙ²)/3, con ρ = Rₙ/Rfase. `rho_neutro` vale 1 por
defecto. En tres hilos con dos pares, use (vₐ꜀, iₐ), (vᵦ꜀, iᵦ).
Con tres pares use a, b y c en orden y tensiones al mismo punto. Para cuatro
hilos el punto común debe ser el neutro físico.

Los fasores RMS fundamentales se integran en la ventana coherente. P₁ y Q₁
son las partes real e imaginaria de ∑ V₁·conj(I₁). **Q₁ es reactiva
fundamental algebraica**, positiva para carga inductiva según la polaridad
adoptada. Se informa también Q₁⁺. S₁ es aparente fundamental y en tres fases
equivale a Sₑ₁. El FP de desplazamiento es P₁/S₁ monofásico y P₁⁺/S₁⁺
trifásico. La potencia no activa N = √(S²−P²) y la aparente no fundamental
S_N = √(S²−S₁²) se informan por separado, junto con D_I, D_V y S_H
(componentes de corriente, tensión e interacción). P y P₁ se expresan en W,
Q₁ en var y S, S₁, N y las componentes de distorsión en VA.

## Referencias

- IEC 61000-4-7:2002 + AMD1:2008, ed. 2.1. Métodos e instrumentación para
  medición de armónicos e interarmónicos.
- IEC 61000-2-2:2002 + AMD1:2017 + AMD2:2018, ed. 2.2. Niveles de compatibilidad
  de perturbaciones conducidas en redes públicas de baja tensión.
- IEEE Std 519-2022. IEEE Standard for Harmonic Control in Electric Power Systems.
- IEEE Std 1459-2010. IEEE Standard Definitions for the Measurement of Electric
  Power Quantities Under Sinusoidal, Nonsinusoidal, Balanced, or Unbalanced
  Conditions.

## Plantillas de límites armónicos

En **Osciloscopio → Espectro → Límites armónicos** seleccione **IEEE 519-2022**, **NTSyCS Chile (2020)** o **Personalizada**. Indique la tensión nominal del PCC en kV. Para comparar corriente agregue I_SC/I_L en el diálogo e I_L en A RMS en Espectro. En NTSyCS, indique V_ref nominal para tensión y q si el convertidor tiene más de seis pulsos. IEEE usa la fundamental V₁ en la comparación de tensión. Introduzca una tensión nominal de la misma conexión que la traza, por ejemplo fase-neutro. Personalizada conserva la tabla JSON editable y su importación.

- **IEEE 519-2022.** Tablas 1 y 2 según el recurso. El límite de un armónico par de corriente hasta h=6 es el 50 % de la fila. Para h>6 es el 100 %. La Tabla 3 conserva el hueco de I_SC/I_L 50–100 y 23≤h<35. La Tabla 4 se incluye vacía. La comparación de esos límites produce «no evaluable» y explica la falta del dato. Los multiplicadores estadísticos de corriente quedan pendientes de cotejo.
- **NTSyCS Chile (2020), Título 5-14.** Límites individuales de tensión sobre V_ref y THD sobre la fundamental. THD máximo de 8 % hasta 110 kV inclusive y 3 % por encima. Para corriente, los pares reciben el 25 % de la fila, los puntos desde 100 kV reciben un factor 0,5 y q>6 multiplica por √(q/6). Para el 95 % semanal use la función descrita abajo con valores consecutivos de 10 min. Verifique la vigencia y los artículos. La modificación de la NTSyCS se publicó el 3 de febrero de 2026. [Resolución Exenta CNE N.º 45](https://www.cne.cl/wp-content/uploads/2026/02/REx-CNE-N45-2026-Diario-Oficial.pdf).

**API de análisis.** `plantilla_armonica(norma, nivel_kv=..., relacion_isc_il=..., pulsos=...)` devuelve límites efectivos, avisos, fuentes y criterio estadístico. `comparar_norma(resultado_thd, norma, ...)` devuelve estados por orden y total para la ventana observada. El estado estadístico de una sola ventana es «no evaluable». Los órdenes 2–50 completos son necesarios para comparar los totales. `evaluar_semana_nts(tiempos_s, porcentajes, ...)` requiere 1008 instantes separados por 600 s y porcentajes por orden y THD o TDD ya agregados a 10 min. Los faltantes se indican como «no evaluable». `fuentes_armonicas()` y `avisos_armonicos(norma)` exponen el recurso y las comprobaciones pendientes.

El recurso del paquete `analisis/limites_armonicos.json` es una copia byte a byte de `01_fuentes/normas/limites_armonicos.json`. Procedencia recopilada en el JSON:

- IEEE, Tablas 1 y 2 y notas de pares. [Comsys](https://powerquality.blog/2023/06/01/power-quality-ieee-519-2022/) · [TCI](https://www.transcoil.com/?p=5456) · [Mirus](https://ww.mirusinternational.com/downloads/MIRUS-AN003-A-App-Note-IEEE-Std-519-2022-Revision.pdf) · [MB Drive Services](https://mb-drive-services.com/what-has-changed-in-ieee-519-between-2014-and-2022-editions/).
- IEEE, Tabla 3 y metodología de agregación. [ENMAX](https://prod2.enmax.com/ForYourBusinessSite/Documents/Power_quality_guidelines_EPC.pdf) · [mGrid](https://mgrid.org/?p=4990) · [Power Monitors](https://powermonitors.com/whitepapers/updates-changes-ieee-519-2014/).
- Chile, texto histórico. [CNE, NTSyCS septiembre de 2020](https://www.cne.cl/wp-content/uploads/2020/09/NTSyCS-Sept20.pdf).
