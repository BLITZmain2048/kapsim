# Ejemplos ejecutables

`python examples/graficar.py`, después de compilar, ejecuta las cinco netlists
mediante la misma API y genera PNG, CSV y bitácoras. No utiliza ecuaciones
especiales de convertidor en el núcleo: cada topología se compone de ramas.

| Archivo | Fenómeno |
|---|---|
| `buck.ksim` | Arranque, entrada temporal en DCM, CCM y escalón de carga a 20 ms |
| `boost.ksim` | Arranque y elevación de tensión, CCM |
| `rectificador.ksim` | Media onda con filtro RC y resistencia serie explícita |
| `rectificador_puente.ksim` | Puente RC con referencias de modo común explícitas |
| `puente_h.ksim` | Corriente en ambos sentidos, canal/diodo y tiempo muerto |

Los tests adicionales cambian las cargas del buck y boost para validar DCM y
las expresiones estacionarias. La gráfica del buck acerca la PWM alrededor del
escalón; el puente H acerca una compuerta al tiempo muerto de 4 ms. Las curvas
completas permanecen en los CSV. Las dos resistencias de 100 Mohm del puente RC
forman parte declarada del circuito de prueba; no las añade el motor.
