# Catálogo de componentes

Generado por kapsim.catalogo. Cuadrícula de símbolos: 10 unidades. Parámetros y estados usan SI.

## R — R

Categoría: Pasivos. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| R | real | ohm | 1.0 | 0 .. None | True |

Medibles: Sin columna propia; utilice potenciales de red o medidores

## C — C

Categoría: Pasivos. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| C | real | F | 1e-06 | 0 .. None | True |
| ic | real | V | 0 | None .. None | True |

Medibles: i:{nombre}

## L — L

Categoría: Pasivos. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| L | real | H | 0.001 | 0 .. None | True |
| ic | real | A | 0 | None .. None | True |

Medibles: i:{nombre}

## inercia — inercia

Categoría: Mecánica. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (-40, 0) |
| n | rotacional | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| J | real | kgm2 | 0.01 | 0 .. None | True |
| ic | real | rad/s | 0 | None .. None | True |

Medibles: i:{nombre}

## friccion — friccion

Categoría: Mecánica. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (-40, 0) |
| n | rotacional | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| B | real | Nms/rad | 0.001 | 0 .. None | True |

Medibles: Sin columna propia; utilice potenciales de red o medidores

## V — V

Categoría: Fuentes. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| u0 | senal | entrada | (0, -40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| valor | real | V | 0 | None .. None | True |
| onda | enum | 1 | dc | None .. None | False |
| frecuencia | real | Hz | 50 | 0 .. None | True |
| fase | real | rad | 0 | None .. None | True |
| offset | real | V | 0 | None .. None | True |
| despues | real | V | 1 | None .. None | True |
| t0 | real | s | 0 | 0 .. None | True |
| a | vector | s | [] | None .. None | True |
| b | vector | V | [] | None .. None | True |

Medibles: i:{nombre}

## I — I

Categoría: Fuentes. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| u0 | senal | entrada | (0, -40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| valor | real | A | 0 | None .. None | True |
| onda | enum | 1 | dc | None .. None | False |
| frecuencia | real | Hz | 50 | 0 .. None | True |
| fase | real | rad | 0 | None .. None | True |
| offset | real | A | 0 | None .. None | True |
| despues | real | A | 1 | None .. None | True |
| t0 | real | s | 0 | 0 .. None | True |
| a | vector | s | [] | None .. None | True |
| b | vector | A | [] | None .. None | True |

Medibles: Sin columna propia; utilice potenciales de red o medidores

## par — par

Categoría: Fuentes. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (-40, 0) |
| n | rotacional | bidireccional | (40, 0) |
| u0 | senal | entrada | (0, -40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| valor | real | Nm | 0 | None .. None | True |
| onda | enum | 1 | dc | None .. None | False |
| frecuencia | real | Hz | 50 | 0 .. None | True |
| fase | real | rad | 0 | None .. None | True |
| offset | real | Nm | 0 | None .. None | True |
| despues | real | Nm | 1 | None .. None | True |
| t0 | real | s | 0 | 0 .. None | True |
| a | vector | s | [] | None .. None | True |
| b | vector | Nm | [] | None .. None | True |

Medibles: Sin columna propia; utilice potenciales de red o medidores

## velocidad — velocidad

Categoría: Fuentes. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (-40, 0) |
| n | rotacional | bidireccional | (40, 0) |
| u0 | senal | entrada | (0, -40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| valor | real | rad/s | 0 | None .. None | True |
| onda | enum | 1 | dc | None .. None | False |
| frecuencia | real | Hz | 50 | 0 .. None | True |
| fase | real | rad | 0 | None .. None | True |
| offset | real | rad/s | 0 | None .. None | True |
| despues | real | rad/s | 1 | None .. None | True |
| t0 | real | s | 0 | 0 .. None | True |
| a | vector | s | [] | None .. None | True |
| b | vector | rad/s | [] | None .. None | True |

Medibles: i:{nombre}

## constante — constante

Categoría: Fuentes. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| valor | real | 1 | 0 | None .. None | True |
| onda | enum | 1 | dc | None .. None | False |
| frecuencia | real | Hz | 50 | 0 .. None | True |
| fase | real | rad | 0 | None .. None | True |
| offset | real | 1 | 0 | None .. None | True |
| despues | real | 1 | 1 | None .. None | True |
| t0 | real | s | 0 | 0 .. None | True |
| a | vector | s | [] | None .. None | True |
| b | vector | 1 | [] | None .. None | True |

Medibles: y:{nombre}

## interruptor — interruptor

Categoría: Semiconductores. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| u0 | senal | entrada | (0, -40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| Ron | real | ohm | 0 | 0 .. None | True |
| Goff | real | S | 0 | 0 .. None | True |
| Vf | real | V | 0 | 0 .. None | True |

Medibles: i:{nombre}

## diodo — diodo

Categoría: Semiconductores. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| Ron | real | ohm | 0 | 0 .. None | True |
| Goff | real | S | 0 | 0 .. None | True |
| Vf | real | V | 0 | 0 .. None | True |

Medibles: i:{nombre}

## scr — scr

Categoría: Semiconductores. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| u0 | senal | entrada | (0, -40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| Ron | real | ohm | 0 | 0 .. None | True |
| Goff | real | S | 0 | 0 .. None | True |
| Vf | real | V | 0 | 0 .. None | True |

Medibles: i:{nombre}

## igbt_canal — igbt_canal

Categoría: Semiconductores. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| u0 | senal | entrada | (0, -40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| Ron | real | ohm | 0 | 0 .. None | True |
| Goff | real | S | 0 | 0 .. None | True |
| Vf | real | V | 0 | 0 .. None | True |

Medibles: i:{nombre}

## mosfet — mosfet

Categoría: Semiconductores. Constructor: semiconductor.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| u0 | senal | entrada | (0, -40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| Ron | real | ohm | 0 | 0 .. None | True |
| Goff | real | S | 0 | 0 .. None | True |
| Vf | real | V | 0 | 0 .. None | True |

Medibles: i:{nombre}.canal, i:{nombre}.diodo

## igbt — igbt

Categoría: Semiconductores. Constructor: semiconductor.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| u0 | senal | entrada | (0, -40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| Ron | real | ohm | 0 | 0 .. None | True |
| Goff | real | S | 0 | 0 .. None | True |
| Vf | real | V | 0 | 0 .. None | True |

Medibles: i:{nombre}.canal, i:{nombre}.diodo

## shockley — Diodo Shockley

Categoría: Semiconductores. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| Is | real | A | 1e-12 | 0 .. None | True |
| N | real | 1 | 1.0 | 0 .. None | True |
| VT | real | V | 0.02585 | 0 .. None | True |
| Rs | real | ohm | 0 | 0 .. None | True |

Medibles: i:{nombre}

## transformador — Transformador ideal

Categoría: Pasivos. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p1 | electrico | bidireccional | (-40, -20) |
| n1 | electrico | bidireccional | (-40, 20) |
| p2 | electrico | bidireccional | (40, -20) |
| n2 | electrico | bidireccional | (40, 20) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| n | real | 1 | 1 | None .. None | True |

Medibles: i:{nombre}, i2:{nombre}

## acopladas — Acoplamiento inductivo

Categoría: Pasivos. Constructor: acoplar.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| L1 | texto | 1 |  | None .. None | False |
| L2 | texto | 1 |  | None .. None | False |
| k | real | 1 | 0.9 | -1 .. 1 | True |

Medibles: Sin columna propia; utilice potenciales de red o medidores

## eje — Eje elástico

Categoría: Mecánica. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (-40, 0) |
| n | rotacional | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| k | real | Nm/rad | 1 | 0 .. None | True |
| c | real | Nms/rad | 0 | 0 .. None | True |
| theta0 | real | rad | 0 | None .. None | True |

Medibles: i:{nombre}

## amperimetro — amperimetro

Categoría: Medidores. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| y | senal | salida | (0, 40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|

Medibles: y:{nombre}

## voltimetro — voltimetro

Categoría: Medidores. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| y | senal | salida | (0, 40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|

Medibles: y:{nombre}

## sensor_velocidad — sensor_velocidad

Categoría: Medidores. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (-40, 0) |
| n | rotacional | bidireccional | (40, 0) |
| y | senal | salida | (0, 40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|

Medibles: y:{nombre}

## sensor_angulo — sensor_angulo

Categoría: Medidores. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (-40, 0) |
| n | rotacional | bidireccional | (40, 0) |
| y | senal | salida | (0, 40) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| ic | real | rad | 0 | None .. None | True |

Medibles: y:{nombre}

## ganancia — ganancia

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| K | real | 1 | 1 | None .. None | True |

Medibles: y:{nombre}

## suma — suma

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| u1 | senal | entrada | (-40, 20) |
| u2 | senal | entrada | (-40, 40) |
| u3 | senal | entrada | (-40, 60) |
| u4 | senal | entrada | (-40, 80) |
| u5 | senal | entrada | (-40, 100) |
| u6 | senal | entrada | (-40, 120) |
| u7 | senal | entrada | (-40, 140) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| pesos | vector | 1 | [1, 1, 1, 1, 1, 1, 1, 1] | None .. None | True |

Medibles: y:{nombre}

## producto — producto

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| u1 | senal | entrada | (-40, 20) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|

Medibles: y:{nombre}

## integrador — integrador

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| ic | real | 1 | 0 | None .. None | True |

Medibles: y:{nombre}

## transferencia — transferencia

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| a | vector | 1 | [1, 1] | None .. None | True |
| b | vector | 1 | [1] | None .. None | True |

Medibles: y:{nombre}

## saturacion — saturacion

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| min | real | 1 | -1 | None .. None | True |
| max | real | 1 | 1 | None .. None | True |

Medibles: y:{nombre}

## comparador — comparador

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| u1 | senal | entrada | (-40, 20) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|

Medibles: y:{nombre}

## pi — pi

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| u1 | senal | entrada | (-40, 20) |
| u2 | senal | entrada | (-40, 40) |
| u3 | senal | entrada | (-40, 60) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| Kp | real | 1 | 0 | None .. None | True |
| Ki | real | 1 | 0 | None .. None | True |
| Kaw | real | 1 | 0 | 0 .. None | True |
| min | real | 1 | -1 | None .. None | True |
| max | real | 1 | 1 | None .. None | True |
| ic | real | 1 | 0 | None .. None | True |
| Ts | real | s | 0.0001 | 0 .. None | True |
| origen | real | s | 0 | 0 .. None | True |

Medibles: y:{nombre}

## integrador_discreto — integrador_discreto

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| ic | real | 1 | 0 | None .. None | True |
| metodo | entero | 1 | 0 | 0 .. 2 | True |
| Ts | real | s | 0.0001 | 0 .. None | True |
| origen | real | s | 0 | 0 .. None | True |

Medibles: y:{nombre}

## transferencia_discreta — transferencia_discreta

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| a | vector | 1 | [1] | None .. None | True |
| b | vector | 1 | [1] | None .. None | True |
| Ts | real | s | 0.0001 | 0 .. None | True |
| origen | real | s | 0 | 0 .. None | True |

Medibles: y:{nombre}

## zoh — zoh

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| ic | real | 1 | 0 | None .. None | True |
| Ts | real | s | 0.0001 | 0 .. None | True |
| origen | real | s | 0 | 0 .. None | True |

Medibles: y:{nombre}

## retardo — retardo

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| muestras | entero | 1 | 1 | 1 .. None | True |
| ic | real | 1 | 0 | None .. None | True |
| Ts | real | s | 0.0001 | 0 .. None | True |
| origen | real | s | 0 | 0 .. None | True |

Medibles: y:{nombre}

## pwm — pwm

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| centrado | entero | 1 | 0 | 0 .. 1 | True |
| Ts | real | s | 0.0001 | 0 .. None | True |
| origen | real | s | 0 | 0 .. None | True |

Medibles: y:{nombre}

## tiempo_muerto — tiempo_muerto

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| tiempo | real | s | 0 | 0 .. None | True |

Medibles: y:{nombre}

## clarke — clarke

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| u1 | senal | entrada | (-40, 20) |
| u2 | senal | entrada | (-40, 40) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| indice | entero | 1 | 0 | 0 .. 2 | True |

Medibles: y:{nombre}

## park — park

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| u1 | senal | entrada | (-40, 20) |
| u2 | senal | entrada | (-40, 40) |
| u3 | senal | entrada | (-40, 60) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| indice | entero | 1 | 0 | 0 .. 2 | True |
| angulo | real | rad | 0 | None .. None | True |

Medibles: y:{nombre}

## inversa_park — inversa_park

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| u1 | senal | entrada | (-40, 20) |
| u2 | senal | entrada | (-40, 40) |
| u3 | senal | entrada | (-40, 60) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| indice | entero | 1 | 0 | 0 .. 2 | True |
| angulo | real | rad | 0 | None .. None | True |

Medibles: y:{nombre}

## modulador_trifasico — modulador_trifasico

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| u1 | senal | entrada | (-40, 20) |
| u2 | senal | entrada | (-40, 40) |
| u3 | senal | entrada | (-40, 60) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| indice | entero | 1 | 0 | 0 .. 2 | True |
| Vdc | real | V | 1 | 0 .. None | True |

Medibles: y:{nombre}

## pll — pll

Categoría: Control. Constructor: basico.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| u1 | senal | entrada | (-40, 20) |
| u2 | senal | entrada | (-40, 40) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| omega_nominal | real | rad/s | 314.159 | None .. None | True |
| Kp | real | 1 | 1 | None .. None | True |
| Ki | real | 1 | 1 | None .. None | True |
| vmin | real | V | 0.001 | 0 .. None | True |
| omega_min | real | rad/s | 0 | None .. None | True |
| omega_max | real | rad/s | 1000 | None .. None | True |
| theta0 | real | rad | 0 | None .. None | True |
| indice | entero | 1 | 0 | 0 .. 1 | True |
| Ts | real | s | 0.0001 | 0 .. None | True |
| origen | real | s | 0 | 0 .. None | True |

Medibles: y:{nombre}

## pr — Regulador PR

Categoría: Control. Constructor: pr.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| u0 | senal | entrada | (-40, 0) |
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| Kp | real | 1 | 1 | None .. None | True |
| Kr | real | 1 | 1 | None .. None | True |
| omega0 | real | rad/s | 314.159 | 0 .. None | True |
| ancho | real | rad/s | 1 | 0 .. None | True |

Medibles: y:{nombre}

## ventilador — ventilador

Categoría: Mecánica. Constructor: carga.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (-40, 0) |
| n | rotacional | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| k | real | Nms2/rad2 | 0 | 0 .. None | True |
| epsilon | real | rad/s | 0.01 | 0 .. None | True |

Medibles: Sin columna propia; utilice potenciales de red o medidores

## coulomb — coulomb

Categoría: Mecánica. Constructor: carga.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (-40, 0) |
| n | rotacional | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| k | real | Nm | 0 | 0 .. None | True |
| epsilon | real | rad/s | 0.01 | 0 .. None | True |

Medibles: Sin columna propia; utilice potenciales de red o medidores

## reductor — Reductor ideal

Categoría: Mecánica. Constructor: reductor.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p1 | rotacional | bidireccional | (-40, -20) |
| n1 | rotacional | bidireccional | (-40, 20) |
| p2 | rotacional | bidireccional | (40, -20) |
| n2 | rotacional | bidireccional | (40, 20) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| relacion | real | 1 | 1 | None .. None | True |

Medibles: Sin columna propia; utilice potenciales de red o medidores

## dc_fija — dc_fija

Categoría: Máquinas. Constructor: maquina.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| w | rotacional | bidireccional | (-40, 30) |
| ref | rotacional | bidireccional | (-40, 50) |
| par | senal | salida | (60, 0) |
| velocidad | senal | salida | (60, 10) |
| angulo_electrico | senal | salida | (60, 20) |
| id | senal | salida | (60, 30) |
| iq | senal | salida | (60, 40) |
| ia | senal | salida | (60, 50) |
| ib | senal | salida | (60, 60) |
| ic | senal | salida | (60, 70) |
| energia | senal | salida | (60, 80) |
| perdidas | senal | salida | (60, 90) |
| psi_d | senal | salida | (60, 100) |
| psi_q | senal | salida | (60, 110) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| R | real | ohm | 1 | 0 .. None | True |
| pares_polos | entero | 1 | 2 | 1 .. None | True |
| Ld | real | H | 0.01 | 0 .. None | True |
| Lq | real | H | 0.01 | 0 .. None | True |
| L0 | real | H | 0.01 | 0 .. None | True |
| psi_m | real | Wb | 0.1 | None .. None | True |
| Rr | real | ohm | 1 | 0 .. None | True |
| Lr | real | H | 0.11 | 0 .. None | True |
| Lm | real | H | 0.1 | 0 .. None | True |
| Rf | real | ohm | 1 | 0 .. None | True |
| Lf | real | H | 1 | 0 .. None | True |
| Laf | real | H | 0.1 | None .. None | True |
| omega_marco | real | rad/s | 0 | None .. None | True |
| theta0 | real | rad | 0 | None .. None | True |
| marco | enum | 1 | estacionario | None .. None | False |
| forma | enum | 1 | trapezoidal | None .. None | False |
| neutro | entero | 1 | 0 | 0 .. 1 | True |
| cero | entero | 1 | 0 | 0 .. 1 | True |
| rotor_bobinado | entero | 1 | 0 | 0 .. 1 | True |
| ideal | booleano | 1 | False | None .. None | False |
| ic_abc | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_rotor | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_campo | real | A | 0 | None .. None | True |
| ic_amortiguadores | vector | 1 | [0, 0, 0] | None .. None | True |

Medibles: y:{nombre}.par, y:{nombre}.velocidad, y:{nombre}.angulo_electrico, y:{nombre}.id, y:{nombre}.iq, y:{nombre}.ia, y:{nombre}.ib, y:{nombre}.ic, y:{nombre}.energia, y:{nombre}.perdidas, y:{nombre}.psi_d, y:{nombre}.psi_q

## dc_campo — dc_campo

Categoría: Máquinas. Constructor: maquina.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (-40, 0) |
| n | electrico | bidireccional | (40, 0) |
| fp | electrico | bidireccional | (-20, -40) |
| fn | electrico | bidireccional | (20, -40) |
| w | rotacional | bidireccional | (-40, 30) |
| ref | rotacional | bidireccional | (-40, 50) |
| par | senal | salida | (60, 0) |
| velocidad | senal | salida | (60, 10) |
| angulo_electrico | senal | salida | (60, 20) |
| id | senal | salida | (60, 30) |
| iq | senal | salida | (60, 40) |
| ia | senal | salida | (60, 50) |
| ib | senal | salida | (60, 60) |
| ic | senal | salida | (60, 70) |
| energia | senal | salida | (60, 80) |
| perdidas | senal | salida | (60, 90) |
| psi_d | senal | salida | (60, 100) |
| psi_q | senal | salida | (60, 110) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| R | real | ohm | 1 | 0 .. None | True |
| pares_polos | entero | 1 | 2 | 1 .. None | True |
| Ld | real | H | 0.01 | 0 .. None | True |
| Lq | real | H | 0.01 | 0 .. None | True |
| L0 | real | H | 0.01 | 0 .. None | True |
| psi_m | real | Wb | 0.1 | None .. None | True |
| Rr | real | ohm | 1 | 0 .. None | True |
| Lr | real | H | 0.11 | 0 .. None | True |
| Lm | real | H | 0.1 | 0 .. None | True |
| Rf | real | ohm | 1 | 0 .. None | True |
| Lf | real | H | 1 | 0 .. None | True |
| Laf | real | H | 0.1 | None .. None | True |
| omega_marco | real | rad/s | 0 | None .. None | True |
| theta0 | real | rad | 0 | None .. None | True |
| marco | enum | 1 | estacionario | None .. None | False |
| forma | enum | 1 | trapezoidal | None .. None | False |
| neutro | entero | 1 | 0 | 0 .. 1 | True |
| cero | entero | 1 | 0 | 0 .. 1 | True |
| rotor_bobinado | entero | 1 | 0 | 0 .. 1 | True |
| ideal | booleano | 1 | False | None .. None | False |
| ic_abc | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_rotor | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_campo | real | A | 0 | None .. None | True |
| ic_amortiguadores | vector | 1 | [0, 0, 0] | None .. None | True |

Medibles: y:{nombre}.par, y:{nombre}.velocidad, y:{nombre}.angulo_electrico, y:{nombre}.id, y:{nombre}.iq, y:{nombre}.ia, y:{nombre}.ib, y:{nombre}.ic, y:{nombre}.energia, y:{nombre}.perdidas, y:{nombre}.psi_d, y:{nombre}.psi_q

## pmsm — pmsm

Categoría: Máquinas. Constructor: maquina.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| a | electrico | bidireccional | (-20, -40) |
| b | electrico | bidireccional | (0, -40) |
| c | electrico | bidireccional | (20, -40) |
| n | electrico | bidireccional | (40, -40) |
| w | rotacional | bidireccional | (-40, 30) |
| ref | rotacional | bidireccional | (-40, 50) |
| par | senal | salida | (60, 0) |
| velocidad | senal | salida | (60, 10) |
| angulo_electrico | senal | salida | (60, 20) |
| id | senal | salida | (60, 30) |
| iq | senal | salida | (60, 40) |
| ia | senal | salida | (60, 50) |
| ib | senal | salida | (60, 60) |
| ic | senal | salida | (60, 70) |
| energia | senal | salida | (60, 80) |
| perdidas | senal | salida | (60, 90) |
| psi_d | senal | salida | (60, 100) |
| psi_q | senal | salida | (60, 110) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| R | real | ohm | 1 | 0 .. None | True |
| pares_polos | entero | 1 | 2 | 1 .. None | True |
| Ld | real | H | 0.01 | 0 .. None | True |
| Lq | real | H | 0.01 | 0 .. None | True |
| L0 | real | H | 0.01 | 0 .. None | True |
| psi_m | real | Wb | 0.1 | None .. None | True |
| Rr | real | ohm | 1 | 0 .. None | True |
| Lr | real | H | 0.11 | 0 .. None | True |
| Lm | real | H | 0.1 | 0 .. None | True |
| Rf | real | ohm | 1 | 0 .. None | True |
| Lf | real | H | 1 | 0 .. None | True |
| Laf | real | H | 0.1 | None .. None | True |
| omega_marco | real | rad/s | 0 | None .. None | True |
| theta0 | real | rad | 0 | None .. None | True |
| marco | enum | 1 | estacionario | None .. None | False |
| forma | enum | 1 | trapezoidal | None .. None | False |
| neutro | entero | 1 | 0 | 0 .. 1 | True |
| cero | entero | 1 | 0 | 0 .. 1 | True |
| rotor_bobinado | entero | 1 | 0 | 0 .. 1 | True |
| ideal | booleano | 1 | False | None .. None | False |
| ic_abc | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_rotor | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_campo | real | A | 0 | None .. None | True |
| ic_amortiguadores | vector | 1 | [0, 0, 0] | None .. None | True |

Medibles: y:{nombre}.par, y:{nombre}.velocidad, y:{nombre}.angulo_electrico, y:{nombre}.id, y:{nombre}.iq, y:{nombre}.ia, y:{nombre}.ib, y:{nombre}.ic, y:{nombre}.energia, y:{nombre}.perdidas, y:{nombre}.psi_d, y:{nombre}.psi_q

## induccion — induccion

Categoría: Máquinas. Constructor: maquina.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| a | electrico | bidireccional | (-20, -40) |
| b | electrico | bidireccional | (0, -40) |
| c | electrico | bidireccional | (20, -40) |
| ra | electrico | bidireccional | (-20, -60) |
| rb | electrico | bidireccional | (0, -60) |
| rc | electrico | bidireccional | (20, -60) |
| w | rotacional | bidireccional | (-40, 30) |
| ref | rotacional | bidireccional | (-40, 50) |
| par | senal | salida | (60, 0) |
| velocidad | senal | salida | (60, 10) |
| angulo_electrico | senal | salida | (60, 20) |
| id | senal | salida | (60, 30) |
| iq | senal | salida | (60, 40) |
| ia | senal | salida | (60, 50) |
| ib | senal | salida | (60, 60) |
| ic | senal | salida | (60, 70) |
| energia | senal | salida | (60, 80) |
| perdidas | senal | salida | (60, 90) |
| psi_d | senal | salida | (60, 100) |
| psi_q | senal | salida | (60, 110) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| R | real | ohm | 1 | 0 .. None | True |
| pares_polos | entero | 1 | 2 | 1 .. None | True |
| Ld | real | H | 0.11 | 0 .. None | True |
| Lq | real | H | 0.01 | 0 .. None | True |
| L0 | real | H | 0.01 | 0 .. None | True |
| psi_m | real | Wb | 0.1 | None .. None | True |
| Rr | real | ohm | 1 | 0 .. None | True |
| Lr | real | H | 0.11 | 0 .. None | True |
| Lm | real | H | 0.1 | 0 .. None | True |
| Rf | real | ohm | 1 | 0 .. None | True |
| Lf | real | H | 1 | 0 .. None | True |
| Laf | real | H | 0.1 | None .. None | True |
| omega_marco | real | rad/s | 0 | None .. None | True |
| theta0 | real | rad | 0 | None .. None | True |
| marco | enum | 1 | estacionario | None .. None | False |
| forma | enum | 1 | trapezoidal | None .. None | False |
| neutro | entero | 1 | 0 | 0 .. 1 | True |
| cero | entero | 1 | 0 | 0 .. 1 | True |
| rotor_bobinado | entero | 1 | 0 | 0 .. 1 | True |
| ideal | booleano | 1 | False | None .. None | False |
| ic_abc | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_rotor | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_campo | real | A | 0 | None .. None | True |
| ic_amortiguadores | vector | 1 | [0, 0, 0] | None .. None | True |

Medibles: y:{nombre}.par, y:{nombre}.velocidad, y:{nombre}.angulo_electrico, y:{nombre}.id, y:{nombre}.iq, y:{nombre}.ia, y:{nombre}.ib, y:{nombre}.ic, y:{nombre}.energia, y:{nombre}.perdidas, y:{nombre}.psi_d, y:{nombre}.psi_q

## sincrona — sincrona

Categoría: Máquinas. Constructor: maquina.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| a | electrico | bidireccional | (-20, -40) |
| b | electrico | bidireccional | (0, -40) |
| c | electrico | bidireccional | (20, -40) |
| fp | electrico | bidireccional | (-40, 0) |
| fn | electrico | bidireccional | (40, 0) |
| w | rotacional | bidireccional | (-40, 30) |
| ref | rotacional | bidireccional | (-40, 50) |
| par | senal | salida | (60, 0) |
| velocidad | senal | salida | (60, 10) |
| angulo_electrico | senal | salida | (60, 20) |
| id | senal | salida | (60, 30) |
| iq | senal | salida | (60, 40) |
| ia | senal | salida | (60, 50) |
| ib | senal | salida | (60, 60) |
| ic | senal | salida | (60, 70) |
| energia | senal | salida | (60, 80) |
| perdidas | senal | salida | (60, 90) |
| psi_d | senal | salida | (60, 100) |
| psi_q | senal | salida | (60, 110) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| R | real | ohm | 1 | 0 .. None | True |
| pares_polos | entero | 1 | 2 | 1 .. None | True |
| Ld | real | H | 0.01 | 0 .. None | True |
| Lq | real | H | 0.01 | 0 .. None | True |
| L0 | real | H | 0.01 | 0 .. None | True |
| psi_m | real | Wb | 0.1 | None .. None | True |
| Rr | real | ohm | 1 | 0 .. None | True |
| Lr | real | H | 0.11 | 0 .. None | True |
| Lm | real | H | 0.1 | 0 .. None | True |
| Rf | real | ohm | 1 | 0 .. None | True |
| Lf | real | H | 1 | 0 .. None | True |
| Laf | real | H | 0.1 | None .. None | True |
| omega_marco | real | rad/s | 0 | None .. None | True |
| theta0 | real | rad | 0 | None .. None | True |
| marco | enum | 1 | estacionario | None .. None | False |
| forma | enum | 1 | trapezoidal | None .. None | False |
| neutro | entero | 1 | 0 | 0 .. 1 | True |
| cero | entero | 1 | 0 | 0 .. 1 | True |
| rotor_bobinado | entero | 1 | 0 | 0 .. 1 | True |
| ideal | booleano | 1 | False | None .. None | False |
| ic_abc | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_rotor | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_campo | real | A | 0 | None .. None | True |
| ic_amortiguadores | vector | 1 | [0, 0, 0] | None .. None | True |
| inductancias | matriz | 1 | [[0.02, 0, 0.05, 0.004, 0], [0, 0.015, 0, 0, 0.002], [0.075, 0, 1, 0, 0], [0.006, 0, 0, 0.003, 0], [0, 0.003, 0, 0, 0.003]] | None .. None | True |
| resistencias | vector | 1 | [0.5, 0.5, 2, 2, 2] | None .. None | True |

Medibles: y:{nombre}.par, y:{nombre}.velocidad, y:{nombre}.angulo_electrico, y:{nombre}.id, y:{nombre}.iq, y:{nombre}.ia, y:{nombre}.ib, y:{nombre}.ic, y:{nombre}.energia, y:{nombre}.perdidas, y:{nombre}.psi_d, y:{nombre}.psi_q

## bldc — bldc

Categoría: Máquinas. Constructor: maquina.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| a | electrico | bidireccional | (-20, -40) |
| b | electrico | bidireccional | (0, -40) |
| c | electrico | bidireccional | (20, -40) |
| n | electrico | bidireccional | (40, -40) |
| w | rotacional | bidireccional | (-40, 30) |
| ref | rotacional | bidireccional | (-40, 50) |
| par | senal | salida | (60, 0) |
| velocidad | senal | salida | (60, 10) |
| angulo_electrico | senal | salida | (60, 20) |
| id | senal | salida | (60, 30) |
| iq | senal | salida | (60, 40) |
| ia | senal | salida | (60, 50) |
| ib | senal | salida | (60, 60) |
| ic | senal | salida | (60, 70) |
| energia | senal | salida | (60, 80) |
| perdidas | senal | salida | (60, 90) |
| psi_d | senal | salida | (60, 100) |
| psi_q | senal | salida | (60, 110) |
| hall_a | senal | salida | (60, 120) |
| hall_b | senal | salida | (60, 130) |
| hall_c | senal | salida | (60, 140) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| R | real | ohm | 1 | 0 .. None | True |
| pares_polos | entero | 1 | 2 | 1 .. None | True |
| Ld | real | H | 0.01 | 0 .. None | True |
| Lq | real | H | 0.01 | 0 .. None | True |
| L0 | real | H | 0.01 | 0 .. None | True |
| psi_m | real | Wb | 0.1 | None .. None | True |
| Rr | real | ohm | 1 | 0 .. None | True |
| Lr | real | H | 0.11 | 0 .. None | True |
| Lm | real | H | 0.1 | 0 .. None | True |
| Rf | real | ohm | 1 | 0 .. None | True |
| Lf | real | H | 1 | 0 .. None | True |
| Laf | real | H | 0.1 | None .. None | True |
| omega_marco | real | rad/s | 0 | None .. None | True |
| theta0 | real | rad | 0 | None .. None | True |
| marco | enum | 1 | estacionario | None .. None | False |
| forma | enum | 1 | trapezoidal | None .. None | False |
| neutro | entero | 1 | 0 | 0 .. 1 | True |
| cero | entero | 1 | 0 | 0 .. 1 | True |
| rotor_bobinado | entero | 1 | 0 | 0 .. 1 | True |
| ideal | booleano | 1 | False | None .. None | False |
| ic_abc | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_rotor | vector | 1 | [0, 0, 0] | None .. None | True |
| ic_campo | real | A | 0 | None .. None | True |
| ic_amortiguadores | vector | 1 | [0, 0, 0] | None .. None | True |

Medibles: y:{nombre}.par, y:{nombre}.velocidad, y:{nombre}.angulo_electrico, y:{nombre}.id, y:{nombre}.iq, y:{nombre}.ia, y:{nombre}.ib, y:{nombre}.ic, y:{nombre}.energia, y:{nombre}.perdidas, y:{nombre}.psi_d, y:{nombre}.psi_q, y:{nombre}.hall_a, y:{nombre}.hall_b, y:{nombre}.hall_c

## sensor_maquina — sensor_maquina

Categoría: Medidores. Constructor: sensor.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| maquina | texto | 1 |  | None .. None | False |
| canal | texto | 1 | velocidad | None .. None | False |

Medibles: y:{nombre}

## hall — hall

Categoría: Medidores. Constructor: sensor.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| y | senal | salida | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| maquina | texto | 1 |  | None .. None | False |
| canal | texto | 1 | hall_a | None .. None | False |

Medibles: y:{nombre}

## externo — Descriptor lineal externo

Categoría: Extensiones. Constructor: externo.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p0 | electrico | bidireccional | (-40, 0) |
| p1 | electrico | bidireccional | (40, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|
| dominios | lista_texto | 1 | ['electrico', 'electrico'] | None .. None | False |
| E | matriz | 1 | [[0, 0], [0, 0]] | None .. None | True |
| K | matriz | 1 | [[1, -1], [-1, 1]] | None .. None | True |
| b | vector | 1 | [0, 0] | None .. None | True |
| diferenciales | vector | 1 | [] | None .. None | True |
| ic | vector | 1 | [] | None .. None | True |

Medibles: Sin columna propia; utilice potenciales de red o medidores

## tierra — tierra

Categoría: Referencias. Constructor: referencia.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | electrico | bidireccional | (0, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|

Medibles: Sin columna propia; utilice potenciales de red o medidores

## referencia_rotacional — referencia_rotacional

Categoría: Referencias. Constructor: referencia.

| Puerto | Dominio | Dirección | Posición |
|---|---|---|---|
| p | rotacional | bidireccional | (0, 0) |

| Parámetro | Tipo | SI | Predeterminado | Rango | Expresión |
|---|---|---|---|---|---|

Medibles: Sin columna propia; utilice potenciales de red o medidores
