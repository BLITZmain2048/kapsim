# Bitácora de mejora/osciloscopio

## 27 de noviembre de 2026

- Base de trabajo `86ae76e`, fase 4D. Se leyeron el contexto, la guía de
  usuario, el informe de 4D y las capturas de cursores de ambos temas.
- `5f7dc68` incorporó el módulo NumPy `kapsim.analisis`, las pruebas
  analíticas y los métodos `Resultado.thd()` y `Resultado.potencia()`.
- `f09f96c` conectó Tiempo, Mediciones, Espectro y XY. Se incorporaron
  leyendas en una columna externa, exportaciones, comparación por corrida,
  marcadores de bitácora y una ventana rodante por serie en barridos.
- Ajuste de rendimiento posterior. El min/max usa bloques contiguos y el
  intervalo visible. Las medidas de cursor interpolan sólo dos puntos y
  reutilizan el resumen temporal mientras la traza y los límites coinciden.
  Se consolidaron las integrales de media y RMS y los cruces con histéresis.
- Las decisiones sobre IEEE 519, IEC 61000-4-7, IEC 61000-2-2 e IEEE 1459
  figuran en `docs/ANALISIS.md`. Las tablas de límites se cargan mediante
  JSON editable y requieren cotejo con la edición 2022 antes de aplicarlas.
- La carpeta del proyecto `04_notas/mejoras/osciloscopio/` conserva las
  capturas, el banco y el informe de cierre. Los experimentos se ejecutaron
  con la DLL del worktree y el Python compartido de LEEME.md, sin red.
- Auditoría 02, 05 y 15. Se reprodujeron `bordes.py` y `contratos.py` desde
  copias temporales. Se añadió la regresión del salto en ambos sentidos,
  persistencia de sondas por instancia y las unidades del PLL en directo,
  flujo y NPZ.
- El cierre de trabajos en Windows confirma la salida del proceso si
  `TerminateProcess` devuelve `WinError 5` durante la terminación concurrente.
  Se conserva el error si el proceso continúa vivo.
- Después de publicar un desenlace, el trabajador dispone de una espera
  acotada para liberar sus recursos antes de que el supervisor intente
  una terminación forzada. La regresión distingue ambos recorridos.
