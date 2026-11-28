# Bitácora de correcciones de KAPSIM 0.4.1

Rama `mejora/correcciones` desde `86ae76e`. Alcance de la auditoría: 03, 04, 16, 31 y 32.

| Revisión | Cambio |
| --- | --- |
| `6234382` | Separa las claves Goto/From por alcance e instancia de subsistema. |
| `b2091d2` | Usa un presupuesto compartido al abrir y guardar. Hace atómico el guardado Python. Comparte el contrato de opciones con la ABI. |
| `74808d8` | Comprueba longitudes UTF-8 y nombres reservados. Añade los casos de regresión y copia el inversor del auditor. |

El presupuesto local continúa en 4 MiB para lectura y escritura. Los borradores
del editor se guardan por la misma ruta de serialización. La API Python valida
el modelo y sustituye el destino sólo después de comprobar el tamaño. Se
conserva el límite público de 40 bytes de los nombres de documento y se verifica
el límite de los identificadores generados de la ABI.

Informe y evidencia en `04_notas/mejoras/correcciones/`.
