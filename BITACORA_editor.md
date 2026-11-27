# Bitácora del editor de KAPSIM

## 27 de noviembre de 2026

- Base `86ae76e`, worktree `02_trabajo/ramas/editor`, rama `mejora/editor`. Entorno offline y DLL de este worktree según `../LEEME.md`.
- `1226cc5` incorporó el mapa entre nombres aplanados del motor y rutas de edición por ID. Dos regresiones pasaron, incluida una fuente en paralelo con un capacitor bajo tres subsistemas y un nombre repetido en otra hoja.
- Las referencias globales de una copia conservan su nombre. El editor identifica emisores Goto repetidos y redes globales reutilizadas. Los rótulos exteriores usan desplazamientos relativos al símbolo al arrastrarlos.
- Se incorporaron literales SI, paleta, búsqueda jerárquica, pestañas, alineación, distribución, guías, anotaciones, exportación y menú contextual. Las pestañas usan pilas de deshacer independientes. Durante un cálculo la pestaña permanece activa y conserva el resultado asociado.
- La exportación usa una escena limpia de la hoja activa. Se desactivó la caché gráfica durante la exportación para que Qt escriba símbolos y rótulos en forma vectorial. Siete casos específicos de pestañas, anotaciones, salida e interacción contextual pasaron juntos.
- La prueba automatizada de impresión usa un destino PDF de Qt. La enumeración nativa de impresoras generó `0x80040155` en esta sesión de Windows. La comprobación de un controlador físico queda pendiente.
- La acción de impresión indica que se requiere una sesión gráfica cuando Qt usa un backend sin pantalla. La regresión comprueba esa salida y el camino de impresión PDF.
- Los rótulos arrastrables conservan el objeto de texto nativo de Qt y su caché de pantalla. El gesto guarda su clave en los datos del objeto. La batería específica del editor dio 28/28 y los tres ejecutables C devolvieron 0.
- Auditoría 09. Renombrar resuelve dueño y canal por ID antes de editar el documento. El reproductor original cambió de `y:X.par` a `y:M.par` para el bloque independiente. La PMSM conservó muestras idénticas con los nombres correctos al renombrar, deshacer y rehacer. Pasaron los 31 casos específicos del editor.
- Evidencia, mediciones y resumen de archivos compartidos en `04_notas/mejoras/editor/`.
