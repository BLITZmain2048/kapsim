# Shockley y convergencia Newton — v0.3.3

El modelo mantiene `v = vj + Rs i` e `i = Is (exp(vj/(N VT)) − 1)`
(§II.4.3). No se cambian sus parámetros, la continuación C1 de la exponencial
fuera de ±40, ni el Jacobiano de esa ley. No se añaden resistencias físicas.
El residual escalado verdadero debe ser <1e-11; el limitador sólo elige
candidatos Newton, nunca justifica aceptar un residual mayor.

## Limitador de unión

`shockley.c` comparte un limitador tipo pnjlim entre el paso transitorio,
la proyección algebraica y ambas rutas de consistencia/inicialización.
Usa `vcrit = N VT log(N VT/(sqrt(2) Is))`. La evaluación separa logaritmos
para evitar desbordar el cociente. En directa grande usa el límite
logarítmico clásico de Berkeley (`log1p` respecto del valor previo positivo);
desde inversa admite saltar cerca de la zona de conducción, en vez de
recorrer cientos de incrementos fijos de 0,15 V. La guardia inversa crece
con la magnitud anterior. Es una adaptación al amortiguamiento del descriptor,
no una copia completa del algoritmo de carga de dispositivos de SPICE.

Referencia primaria: [rutinas de soporte de ngspice, DEVpnjlim](https://github.com/ngspice/ngspice/blob/master/src/spicelib/devices/devsup.c).

El menor cociente permitido por las uniones amortigua la dirección global.
Si una unión no se limitó, no se reconstruye su incremento restando dos
valores redondeados: un incremento sub-ULP no debe detener otras incógnitas.
Armijo y la comprobación del residual verdadero se conservan. La consistencia
con Shockley resuelve correcciones Newton y acumula los productos del RHS en
precisión extendida; así evita restar soluciones absolutas grandes al imponer
una diferencia de tensión nula en un capacitor. No se relaja el umbral.

## Arranque y continuación

Los circuitos con Shockley y método trapezoidal comienzan con dos medios pasos
Euler implícitos, igual que el reinicio tras una discontinuidad (§I.7–I.8).
Esto amortigua el modo alternante de trapezoidal cuando, por ejemplo, L/Roff
es de 1 ns y el paso solicitado es 100 ns. Las IC se preservan exactamente.
No se filtran cruces de corriente. Los circuitos sin Shockley conservan el
arranque anterior; Euler implícito no necesita este arranque adicional.

Si la consistencia directa falla, se prueba una homotopía sobre las uniones:
`i = I_Shockley(vj) + gmin vj`, con gmin en S: 1, 0,1, ... , 1e-12, **0**.
Mantiene tiempo, IC y modos; no confirma actualizaciones discretas. Cada
etapa invalida los factores afectados y exige el mismo residual <1e-11.
Sólo se entrega el estado de la última etapa, resuelta con gmin exactamente
cero. Es una ayuda numérica temporal; no queda una fuga oculta en el circuito.
Si una etapa falla, restaura el vector previo, retira gmin y devuelve error.
Esta ruta no pretende resolver todas las topologías inadmisibles.

## Configuración y observación

La estructura ABI 1 de opciones no cambia. En C:

```c
ks_limites_newton(c, 100, 30, 100, 150);
/* paso, proyección algebraica, consistencia completa, cada etapa homotópica */
```

El cuarto límite puede ser 0 para desactivar el respaldo; los otros son
positivos. Máximo admitido por límite: 1000000. Python valida enteros antes de
ctypes y rechaza bool, no finitos y valores no representables:

```python
r = c.simular(tiempo_final=.01, paso_max=1e-6,
              newton_paso=100, newton_algebraico=30,
              newton_consistencia=100, newton_continuacion=150)
```

Esos son los valores predeterminados. `newton_sin_reuso=True` sigue siendo
independiente de los límites y de `cache_max`. `ks_diagnostico_newton` devuelve
etapas de continuación, gmin actual y último residual Newton comprobado;
Python los expone como `etapas_homotopia`, `gmin_homotopia` y `residuo_newton`.
El último residual no es el máximo de toda la trayectoria. La ruta lineal no
necesita Newton. Los contadores, límites y último residual se respaldan;
restaurar sigue reproduciendo la continuación bit a bit. Fuera de una
resolución interna, gmin siempre es cero.

La regresión fuerza una inicialización con límites directos de una iteración:
sin continuación falla; con ella completa 14 etapas, gmin final=0, residual
verdadero <1e-11 y corriente igual al resultado directo con error <1e-13 A.
Las regresiones de potencia usan 24/400 V, seis Shockley trifásicos y una
unión inicialmente a aproximadamente −600 V. Véase el informe v0.3.3 para
medidas externas y límites de la referencia ngspice.
