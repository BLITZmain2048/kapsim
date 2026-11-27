# Bitácora de identidad KAPSIM

## 27 de noviembre de 2026 · Marca

- Base del worktree `mejora/identidad`: `86ae76e`. El entorno Python compartido es de solo lectura para este encargo.
- Se dibujaron tres conceptos vectoriales propios con la paleta del editor: conmutación, pulso PWM y senoide. Se eligió conmutación por su silueta de K, que se conserva a 16 px en los dos fondos y en una tinta. El pulso y la senoide representan señales, pero ofrecen una silueta menos específica de la aplicación. Sus maestros quedan en `herramientas/marca_archivo/`.
- Se generaron las imágenes con QtSvg y los ICO con entradas PNG de 32 bits. La hoja comparativa a escala real se revisó visualmente y quedó en `04_notas/mejoras/identidad/conceptos_logo.png`, en el proyecto canónico.

## 27 de noviembre de 2026 · Escritorio y diagnóstico

- El lanzador se compila con MinGW-w64 GCC 13.2 y `windres` locales. Se verificaron el subsistema PE Windows GUI y las siete imágenes del icono embebido.
- El arranque establece el AppUserModelID `KAPSIM.Studio.Editor` antes de crear QApplication. Una ejecución nativa bajo `pythonw.exe` comprobó el identificador, la redirección de ambos flujos y el diálogo con detalle copiable para callbacks Qt, QThread y `threading.Thread`.
- Las tres regresiones de identidad pasaron en Qt offscreen. Los tres ejecutables C terminaron con código 0. Se comprobó que el wheel incluye los recursos de marca, sin instalarlo.
- El plan de accesos directos y asociación se ejecutó en simulación para alta y retirada. Las rutas se resuelven mediante las carpetas conocidas del usuario, incluido Escritorio redirigido.
- La sonda Win32 abrió el editor desde el ejecutable y comprobó que el padre inmediato y el editor eran `pythonw.exe`. `AttachConsole` devolvió el error 6. Dos documentos con rutas relativas, espacios y Unicode se abrieron en sus ventanas, y la ruta a un entorno ausente produjo un MessageBox y salida 1.
- El bloque de GUI e identidad terminó con 45/45 pruebas. El Buck simulado bajo `pythonw.exe` produjo 17.257 filas hasta 0,04 s. La recompilación del lanzador conservó su SHA-256 y el wheel local contiene los 16 recursos de marca.
- Informe, capturas y evidencia en `04_notas/mejoras/identidad/` del proyecto canónico.
