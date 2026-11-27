# Máquinas y accionamientos EMT — fase 2

Implementación: `core/src/maquinas.c`, API `core/include/kapsim.h`, constructor
`python/kapsim/maquinas.py`. Referencia normativa del proyecto: informe guía,
§III.1–III.13 y §IV.10–IV.13. Todos los modelos se evalúan en C99 y sus estados
pertenecen al mismo descriptor que el circuito, los controles y la mecánica.
Python construye, convierte unidades y presenta resultados.

## Convenciones y puertos

Convención de motor: corriente eléctrica entrante y potencia eléctrica absorbida
positivas; `Te>0` entrega par al eje. El nodo rotacional tiene potencial ω [rad/s]
y flujo par [N m]. Se conecta una inercia externa; las máquinas no añaden J ni
fricción ocultas. θ es mecánico, θe=pθ y ωe=pω; `p` cuenta pares de polos.
`theta0` se expresa en radianes mecánicos. El eje y su referencia son los dos
últimos puertos de todas las máquinas.

Clarke invariante en amplitud y Park (§III.2):

```text
α = (2/3)·(a − b/2 − c/2), β = (b − c)/√3, cero = (a+b+c)/3
d = α cos θe + β sin θe, q = −α sin θe + β cos θe
α = d cos θe − q sin θe, β = d sin θe + q cos θe
a = α+cero, b = −α/2+√3 β/2+cero, c = −α/2−√3 β/2+cero
vabc·iabc = (3/2)·(vd id+vq iq)+3 v0 i0
```

Las corrientes dq son picos instantáneos, no valores RMS. Los puertos abc de
inducción y síncrona representan estrellas aisladas de tres hilos; no incluyen
secuencia cero. PMSM permite neutro accesible y secuencia cero. Un neutro
aislado impone suma de corrientes nula y necesita una referencia eléctrica de
modo común en el circuito completo. Los ejemplos declaran resistencias de
medida de 100 MΩ cuando el puente puede abrir sus seis canales.

| Tipo Python | Puertos en orden | Parámetros principales SI |
| --- | --- | --- |
| `dc_fija` | ap, an, eje, ref | R [Ω], La [H], Ke [V/(rad/s)] |
| `dc_campo` | ap, an, fp, fn, eje, ref | anteriores, Rf [Ω], Lf [H], Laf [H] |
| `pmsm` | a,b,c,[n],eje,ref | R, Ld,Lq,L0 [H], psi_m [Wb], pares_polos |
| `induccion` | a,b,c,[ar,br,cr],eje,ref | R,Rr [Ω], Ld=Ls,Lr,Lm [H], marco |
| `sincrona` | a,b,c,fp,fn,eje,ref | R, inductancias [H], resistencias [Ω] |
| `bldc` | a,b,c,[n],eje,ref | R, Ld=Lfásica [H], Ke, forma, pares_polos |

`neutro=1` agrega n en PMSM/BLDC; `cero=1` habilita el estado cero de PMSM con
neutro. `rotor_bobinado=1` agrega los tres puertos de rotor en inducción.
`La` y `Ke` son alias explícitos de `Ld` y `psi_m` en el constructor Python.
Los datos escalares se validan finitos, R>0 y L>0; también se validan dominios,
número de puertos, estados iniciales y pasividad magnética. No se regularizan
automáticamente los datos inválidos. En fase 3, R=0 requiere `ideal=True` en
Python o `ks_agregar_maquina_ideal` en C; se aplica también a los devanados
de rotor y amortiguadores activos. Las resistencias negativas se rechazan
incluso en el modelo ideal. Los enteros de configuración se validan antes
de ctypes (tipo, rango y representación ABI); bool no representa un entero.

## Máquina DC (§III.5)

```text
va = R ia + La·dia/dt + ke·ω,  Te = kt·ia,  ke=kt en SI
Flujo fijo: ke = Ke
Campo independiente: vf = Rf if + Lf·dif/dt, ke=kt=Laf·if
Wmag = La ia²/2 [+ Lf if²/2], Pcobre = R ia² [+ Rf if²]
```

El campo independiente tiene un puerto eléctrico real y estado de corriente.
Se representa excitación lineal sin saturación ni reacción de armadura. La
identidad de potencia incluye la energía y el cobre del campo. `ic_abc[0]`
impone ia; `ic_campo` impone if. Las salidas ib/ic son cero en DC.

## PMSM saliente (§III.6)

```text
ψd = Ld id + ψm, ψq = Lq iq, ψ0 = L0 i0
vd = R id + dψd/dt − ωe ψq
vq = R iq + dψq/dt + ωe ψd
v0 = R i0 + dψ0/dt
Te = (3/2)p[ψm iq + (Ld−Lq)id iq]
Wmag = (3/4)(Ld id²+Lq iq²)+(3/2)L0 i0²
Pcobre = (3/2)R(id²+iq²)+3R i0²
```

Se almacena el flujo incremental xd=ψd−ψm para mantener exactamente el arranque
desenergizado; es una traslación constante, con dxd/dt=dψd/dt. Las salidas de
flujo restituyen ψd. La energía magnética entregada excluye la constante del
imán y conserva la identidad eléctrica–mecánica. Con Ld=Lq desaparece el par
de reluctancia. Sin neutro/cero se imponen i0=ψ0=0.

## Inducción jaula y rotor bobinado (§III.7)

Los cuatro flujos son estados. Todas las magnitudes del rotor están referidas
al estator. Ls y Lr son inductancias **totales**, no fugas: Lσs=Ls−Lm y
Lσr=Lr−Lm. Se exige Ls>Lm>0, Lr>Lm y Ls Lr−Lm²>0.

```text
ψsd=Ls isd+Lm ird, ψsq=Ls isq+Lm irq
ψrd=Lm isd+Lr ird, ψrq=Lm isq+Lr irq
vsd=Rs isd+dψsd/dt−ωk ψsq, vsq=Rs isq+dψsq/dt+ωk ψsd
vrd=Rr ird+dψrd/dt−(ωk−ωe)ψrq
vrq=Rr irq+dψrq/dt+(ωk−ωe)ψrd
Te=(3/2)p(ψsd isq−ψsq isd)
Wmag=(3/4)(ψs·is+ψr·ir)
Pcobre=(3/2)[Rs|is|²+Rr|ir|²]
```

`marco='estacionario'`: θk=ωk=0; `'rotor'`: θk=θe, ωk=ωe;
`'sincrono'`: dθk/dt=`omega_marco`, constante suministrada [rad/s eléctricos].
En el último caso θk es otro estado global; no se reconstruye a partir de
evaluaciones con efectos laterales. Los puertos de rotor bobinado se
transforman con θk−θe. En jaula vrd=vrq=0. Las señales id/iq pertenecen al
marco seleccionado, mientras ia/ib/ic siempre son corrientes físicas abc.

Para comparar con circuito equivalente se usa el deslizamiento medido
s=(ωs−p·ω)/ωs, Vfase,rms=Vfase,pico/√2 y las mismas fugas y Rr referida.
Los promedios se calculan por integración temporal (§IV.13). El diagnóstico
cuantificado de régimen y refinamiento está en `INFORME_FASE2.md`.

## Síncrona de rotor bobinado (§III.8.1)

Orden de devanados: `[d,q,f,kd,kq]`, o `[d,q,f,kd,kq,kq2]` para un segundo
amortiguador q. El usuario entrega los parámetros fundamentales L y R. La
opción de rotor liso se construye igualando Ldd y Lqq y utilizando el orden 6;
el número de circuitos por sí solo no impone igualdad de inductancias.

```text
ψ=L i, G=diag(3/2,3/2,1,1,1[,1])
vd=Rs id+dψd/dt−ωe ψq, vq=Rs iq+dψq/dt+ωe ψd
vf=Rf if+dψf/dt; 0=Rkd ikd+dψkd/dt; 0=Rkq ikq+dψkq/dt [análoga kq2]
Te=(3/2)p(ψd iq−ψq id)
Wmag=iᵀGψ/2, Pcobre=Σ Gj Rj ij²
```

Se verifica reciprocidad **ponderada**: G·L debe ser simétrica definida
positiva. Se usa Cholesky y se rechaza una matriz inválida sin simetrizarla.
Las resistencias d/q deben coincidir con R del estator. El campo es físico;
los amortiguadores están cortocircuitados y disipan potencia no negativa.
No se aceptan directamente Xd, Xd′, Xd″ ni constantes de tiempo de placa: su
identificación a parámetros fundamentales queda fuera de esta entrega.

## BLDC abc y Hall (§III.9)

```text
ex = kx(θe)·ω, kx = −Ke·f(θe+φx), φabc=(0,−2π/3,+2π/3)
vx−vn = R ix+L·dix/dt+ex; Te=Σ kx ix
Wmag=L·Σix²/2, Pcobre=R·Σix²
```

`forma='sinusoidal'` usa seno; `'trapezoidal'` usa la forma continua de §III.9:
rampas de 60° y mesetas de 120°, normalizada a ±1. El origen y signo angular
coinciden con el informe; no se reemplaza el par por P/ω. En reposo Te es finito.
Con neutro aislado se impone suma ix=0 y se incluye el promedio de las tres
fcem en vn, también cuando no es cero. L es la inductancia efectiva de fase
del modelo simétrico; no representa una matriz de inductancias dependiente de
posición ni saturación.

Hall x vale 1 si sin(θe+φx)>0, y 0 en el otro semiperíodo (el límite exacto se
resuelve por el modo confirmado). Sus cruces y los quiebres trapezoidales se
localizan como eventos angulares mediante reintegración. El ejemplo declara
conducción de 180° por fase con seis estados y tiempo muerto de 2 µs; no se
presenta como conmutación de 120° con una fase abierta.

## Mecánica y controles (§III.4, §IV.10–IV.12)

La biblioteca previa mantiene J, fricción B, fuentes de par/velocidad, eje
elástico y sensores. Se agregan ventilador T=kω|ω| y Coulomb regularizado
T=k·tanh(ω/ε), k≥0, ε>0. Ambos tienen Tω≥0. La regularización es declarada y
no modela adherencia estática. El reductor ideal satisface ω1=gω2 y
gT1+T2=0, g>0: potencia conservada e inercia reflejada J2/g².

El PLL SRF es discreto: εPLL=vq/√(vα²+vβ²), ωraw=ωnom+Kp εPLL+I,
ω=clip(ωraw,ωmin,ωmax). Integra I por Euler hacia delante cuando no satura o
cuando el error devuelve la frecuencia al intervalo. Bajo Vmin congela I y
conserva la última frecuencia. Publica el ángulo actual y avanza el ángulo
para la siguiente muestra. Las salidas ángulo/frecuencia usan instancias C
idénticas con el mismo reloj. No se promete detección de secuencia negativa.

PR continuo finito:
G(s)=Kp+2Kr·ωb·s/(s²+2ωb·s+ω0²), ωb>0. Se construye su realización canónica
controlable mediante el bloque de transferencia C y estados globales.

El FOC de `examples/maquinas/accionamientos.py` usa PMSM Ld≠Lq, lazos de
corriente a 10 kHz, velocidad a 1 kHz, anticipaciones −ωeLqiq y
ωe(Ldid+ψm), PI con retrocálculo y modulador con saturación radial y modo
común. La cuarta entrada opcional del PI recibe la tensión limitada total
reconstruida de los duties; no incluye la caída instantánea del tiempo muerto.
Los seis IGBT tienen diodos separados, y PWM centrada y tiempos muertos se
ejecutan como eventos. Los controladores simultáneos leen t−, actualizan una
sola vez y publican t+; el eje y el par se resuelven monolíticamente en cada
paso. Esta semántica puede introducir la latencia digital prevista, nunca un
integrador mecánico externo retrasado.

## Inicialización, Newton y memoria (§III.12)

`ic_abc`, `ic_rotor`, `ic_campo` e `ic_amortiguadores` son corrientes físicas.
C calcula abc→dq con el ángulo inicial y ψ=L·i antes de imponer los estados.
Arranque desenergizado: corrientes y flujos incrementales nulos. IC no
equilibradas se rechazan si la conexión no admite secuencia cero. J y las
fuentes externas determinan la velocidad inicial consistente.

Los residuos y jacobianos se obtienen por diferenciación automática directa
en C (números duales, sin diferencias finitas en el solver). E es constante y
todos los acoplamientos eléctricos, magnéticos y mecánicos aparecen en N y
∂N/∂z. Las observaciones W, pérdidas, Te y sus sensores son identidades
algebraicas. Una retracción satisface esas identidades en candidatos Newton
sin avanzar ni modificar estados físicos, modos o relojes confirmados.

La inicialización de índice 1 resuelve primero restricciones algebraicas e IC
cuando el bloque de masa diferencial es regular; los casos de índice mayor
conservan el sistema aumentado, incluyendo DCM. Se comprueban residual
algebraico, finitud y rango; las IC se conservan exactamente. La eliminación
de rango usa precisión `long double`, con interfaz `double`; en compiladores
donde ambos tipos coincidan no se ha verificado la misma ventaja de redondeo.
No se cambiaron los umbrales de rango ni se añadieron impedancias ocultas.

Estados e historial pertenecen al circuito y se incluyen en `guardar`/
`restaurar`. Contextos y parámetros se copian y permanecen inmutables. La API
mantiene el ABI 1 anterior y agrega `ks_maquina_config` y constructores nuevos.

## Uso y límites de esta entrega

```python
M = c.maquina('pmsm', 'M', ['a','b','c','w','ref'],
              R=.5, Ld=.002, Lq=.003, psi_m=.05, pares_polos=2)
par = M.senal('par')       # señal conectable a controles C
omega = M.leer(r, 'velocidad')  # copia NumPy después de simular
```

Canales: `par`, `velocidad`, `angulo_electrico`, `id`, `iq`, `ia`, `ib`, `ic`,
`energia`, `perdidas`, `psi_d`, `psi_q`; BLDC añade `hall_a/b/c`.
En `kapsim.unidades`: rpm↔rad/s, fase/línea, pico/RMS, estrella/triángulo para
corriente equilibrada, V/krpm→Ke y Ke→ψm. Se rechaza convertir un dato BLDC
trapezoidal ambiguo de línea RMS sin especificar fase pico.

Los nuevos modelos se construyen por API C/Python; el parser `.ksim` de fase
1 todavía no tiene una declaración específica de máquina. Los ejemplos de
esta fase son constructores Python reproducibles. No hay interfaz gráfica,
solver disperso, saturación, histéresis, pérdidas de hierro, ranurado, modelos
térmicos ni validación experimental/comparación ejecutada con PLECS. El solver
es LU denso, con reutilización y localización densa verificadas en fase 3
(véase `RENDIMIENTO.md`). Las pruebas cuantifican los límites
numéricos; no constituyen certificación de parámetros de una máquina real.
