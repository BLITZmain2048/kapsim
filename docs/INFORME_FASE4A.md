# Informe fase 4A — documentos, API y ejecución aislada

Base: 4155832. Paquete 0.4.0a1, API REST /v1, documento JSON v1. Cierre consolidado el 27-11-2026 a partir de las evidencias conservadas del encargo interrumpido.

## Implementación

Entorno offline en `.venv`: Qt Essentials 6.12, shiboken6, pyqtgraph, numpy, FastAPI, uvicorn, websockets, httpx, pytest y pytest-qt. SHA256 de descargas y concatenación Qt comprobados. Dos dependencias ausentes se reconstruyeron de instalaciones locales: procedencia en `02_trabajo/fase4a/DEPENDENCIAS_LOCALES.json`. No se instaló PySide6 metapaquete.

Catálogo de 58 tipos/variantes, con puertos, dominios, parámetros SI, símbolos vectoriales y adaptadores. `docs/CATALOGO.md` es generado. Documento .kapsim con ids, geometría, cables, uniones, etiquetas, variables, paneles, solver y metadatos. Analizador aritmético propio sin eval/exec; validación compartida y grafo de señales. Diez ejemplos convertidos. Importación/exportación .ksim, incluida mecánica y descriptores lineales; máquinas permanecen en .kapsim.

API Modelo/abrir/barrido/Resultado y compatibilidad ctypes. Trabajadores spawn, progreso sin cambiar la malla, cancelación mediante terminación real y plazo de pared. La ampliación C es un observador de pasos aceptados. El padre que edita o sirve documentos no carga la DLL. NPZ sin pickle, CSV, unidades y eventos; decimación min/max conserva picos y caras.

Servidor exclusivamente 127.0.0.1, token aleatorio Bearer, Host/Origin restringidos, sin CORS, rutas relativas resueltas dentro del directorio, límites de cuerpo/cola/simultaneidad/plazo. ACL por SID real; restablece permisos explícitos y retira herencia. REST y WebSocket comprobados también con uvicorn y sockets reales, además de TestClient. OpenAPI local sin CDN.

## Verificación conservada

| Banco | Resultado | Evidencia |
|---|---|---|
| Python completo | 223/223 | fase4a/bateria_definitiva.log |
| Ejecutables C | 3/3 | mismo registro |
| Nuevos contratos 4A | 37/37 | fase4a/hito2.log y batería completa |
| Revisor fase 1.1 | 22/22; 74 archivos intactos | fase4a/revision_final.log |
| Revisor de raíces | 42 riesgos + 13 variantes | fase4a/revision_raices.log |
| Fidelidad v0.2.0 | 33/33 | fase3/fase4a_entrega/fidelidad.json |
| Trayectorias v0.3.3 | seis idénticas bit a bit | fase4a/FIDELIDAD_RESUMEN.json |
| Validación externa conservada | diez trayectorias idénticas y métricas aprobadas | fase4a/validacion_externa.json |
| Paquete instalado, CLI y servidor real | correcto | fase4a/servidor_instalado.log |

La excepción de eventos FOC respecto a v0.2.0 es la documentada previamente; no aparecen diferencias nuevas frente a v0.3.3. La externa reutiliza referencias completas inmutables y repite las diez trayectorias KAPSIM; no vuelve a generar ngspice/motulator. Conserva la salvedad Trap del puente H de v0.3.3.

## Uso

Desde `02_trabajo/kapsim`, con `.venv` activado: `python -B herramientas/compilar.py --probar`. Empaquetar: `python herramientas/crear_wheel.py`; instalar el wheel con pip --no-index --no-deps. `kapsim run examples/pmsm_foc.kapsim -o salida.csv`; `kapsim servidor --directorio ../../02_trabajo/fase4a/api_local`. Véanse INSTALACION.md, FORMATO_KAPSIM.md, API_PYTHON.md y API_REST.md.

## Límites y desviaciones

- 4A no incluye GUI: editor Qt en 4B y simulación/osciloscopios en 4C.
- Perfil del token dentro del directorio autorizado del proyecto, para respetar la restricción de escritura; no en el perfil global de Windows.
- Buck/boost originales abortan al intentar el último ULP de 40 ms en v0.3.3. Los documentos 4A declaran nextafter(0.04,0), diferencia 6.94e-18 s, y se comparan sobre ese horizonte común. La corrección del núcleo es el siguiente hito solicitado.
- Descriptores externos JSON son lineales: no se serializan callbacks ejecutables. Señales genéricas no infieren dimensiones; estados sin metadatos específicos se marcan SI. WebSocket transmite una vista reciente acotada, no todas las filas.
- El fallo de trabajador se provoca con salida abrupta; no se fuerza una violación de memoria de Windows. El proceso padre continúa y acepta trabajos posteriores.
- La última corrida denominada entrega se interrumpió; los resultados citados son las corridas completas anteriores, no el registro parcial. El cambio posterior de conftest afecta únicamente el destino de evidencia, comprobado con pruebas dirigidas: evita sobrescribir históricos.

Los originales de ejemplos y las carpetas de revisiones se conservan. Un agregado legacy actualizado por la primera prueba se recuperó desde la entrega aprobada; trazabilidad en RESTAURACION_AGREGADO.json.


## Continuidad verificada al cerrar 4B

La base 4A se repitió dentro de la batería completa de 276 pruebas Python y tres C, sin fallos. El wheel 0.4.0b1 conserva la API Python/REST de 4A; el defecto de finalización Qt y las defensas de los trabajadores están documentados en INFORME_FASE4B.md e INCIDENTE_QT_4B.md. La GUI no inicia simulaciones en esta etapa.
