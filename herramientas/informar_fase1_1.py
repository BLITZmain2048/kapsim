"""Consolida medidas verificadas; conserva los entregables históricos de fase 1."""
from pathlib import Path
import hashlib
import json
import shutil

CODIGO=Path(__file__).resolve().parents[1]
RAIZ=CODIGO.parents[1]
TRABAJO=RAIZ/'02_trabajo/fase1_1'
ENTORNO=TRABAJO/'regresion_revisor'
SALIDA=RAIZ/'03_entregables'


def main():
    aceptacion=json.loads((TRABAJO/'aceptacion.json').read_text('utf-8'))
    assert aceptacion['aceptacion']=='correcta'
    v=json.loads((SALIDA/'validacion_fase1_1.json').read_text('utf-8'))
    assert v['salida_pytest']==v['fallos']==0
    antes=json.loads((TRABAJO/'antes/adversos.json').read_text('utf-8'))
    despues=json.loads((ENTORNO/'adversos.json').read_text('utf-8'))
    def dato(banco,caso):return banco[caso]['resultado']
    def numero(x):return f'{x:.12g}'
    tabla=[
        ('LC, reloj inerte: deriva relativa máxima',dato(antes,'lc_reloj_inerte')['deriva_rel_max'],dato(despues,'lc_reloj_inerte')['deriva_rel_max'],'<1e-9; 500 períodos'),
        ('RC con reloj: primer orden observado',dato(antes,'orden_rc_con_reloj')['ordenes'][0],dato(despues,'orden_rc_con_reloj')['ordenes'][0],'1.95–2.05'),
        ('RC con reloj: segundo orden observado',dato(antes,'orden_rc_con_reloj')['ordenes'][1],dato(despues,'orden_rc_con_reloj')['ordenes'][1],'1.95–2.05'),
    ]
    filas=['# Informe KAPSIM fase 1.1', '',
           f'Parte A completada: compilación C99 sin avisos con GCC 13.2, {v["pruebas_ejecutadas"]}/{v["pruebas_ejecutadas"]} pruebas Python, 1/1 ejecutable de prueba C y 22/22 casos adversos aceptados. C1, I1, I2, I3 y M1 corregidos. No se modificaron los 74 archivos de la revisión protegida.', '',
           'La revisión independiente completa y ambos scripts se leyeron antes de corregir. Como los scripts escriben junto a su propio archivo, se ejecutaron copias byte a byte en `02_trabajo/fase1_1/regresion_revisor/`. Su código y su banco no se alteraron. El comprobador adicional interpreta como éxito el ValueError por NaN que el script del revisor registra deliberadamente bajo la clave `error`.', '',
           '## Comparación antes/después', '',
           '| Caso | Antes | Después | Criterio |','|---|---:|---:|---|']
    for nombre,a,b,limite in tabla:filas.append(f'| {nombre} | {numero(a)} | {numero(b)} | {limite} |')
    for k,h in enumerate([.02,.01,.005]):
        a=dato(antes,'orden_rc_con_reloj');b=dato(despues,'orden_rc_con_reloj')
        filas.append(f'| RC error final h={h} | {numero(a["errores"][k])} | {numero(b["errores"][k])} | Solución analítica |')
        filas.append(f'| RC caras falsas h={h} | {a["filas_evento_interiores"][k]} | {b["filas_evento_interiores"][k]} | 0 |')
    filas += [
        '| ZOH T=0.1 y 0.3 s en escalón 0.3 s | Ambos leían 1 | Ambos leen 0, dos órdenes de creación | Leer t− |',
        '| Dos diodos, diferencia entre tiempos OFF | 6.37e-14 s, dos instantes | 0, un instante | Igualdad exacta |',
        '| Uso tras cerrar Python | OSError, violación de acceso | RuntimeError: Circuito cerrado | Excepción controlada |',
        '| Modulador con NaN | Aceptaba terna contaminada | ValueError | Rechazar no finitos |', '',
        '## Correcciones y alcance', '',
        '- A1: se distingue calendario futuro de llegada al evento. Un reloj inerte confirma memoria sin caras, proyección ni Euler. Sólo un cambio real reinicia dos medios pasos de Euler.',
        '- A2: el extremo canónico y su lado llegan explícitamente a cada subpaso. Se verifican h=0.037, 0.019, 0.023 y 0.061 s, ambos órdenes de declaración.',
        '- A3: las raíces dentro de `tolerancia_evento` de la primera se agrupan antes de estabilizar modos; se registra únicamente el modo confirmado.',
        '- A4: NULL en C, uso tras cierre en Python, parámetros y matrices no finitos, errores de búsqueda/CSV y asignaciones de memoria comprobadas. Las transformaciones detectan desbordamientos.',
        '- A5: memoria dinámica en nodos, componentes, incógnitas, coeficientes, retardos, grafo, selecciones, modelos externos, caché y snapshots. Se conserva ABI 1 mediante adaptadores; las nuevas funciones de vectores eliminan las cotas de sus contenedores antiguos. Python y el parser usan la ruta nueva. Se ejercitan 200 nodos, 1.000 incógnitas, 513 puntos PWL, orden 12, FIR larga, retardo 64, 10 puertos y 40 estados internos.',
        '- A5 modos: actualización por superficies, detección de ciclos y respaldo BFS sólo ante candidato singular, con presupuesto configurable mediante `ks_limites_modos` (256 iteraciones, 4096 candidatos por defecto). No existe la cota de 12 unilaterales. Pasa red trifásica, rectificador de seis diodos, bus C y seis IGBT con seis diodos, PWM con tiempo muerto y tres cargas RL durante 40 ms. Las impedancias de red y resistencias de medida están declaradas, sin regularizaciones ocultas.',
        '- A6: entrada 3 del modulador = Vdc variable; saturación radial y evento en el límite de la región lineal. Vdc=0 produce orden neutra 0.5; Vdc negativo se rechaza. La función estricta anterior se conserva y la función saturada devuelve indicador explícito.',
        '- A7: integradores con rampa muestra a muestra; cinco vectores ancla de Clarke/Park; diferencias finitas a ambos lados de los empalmes ±40 de Shockley; duración DCM ponderada por Δt; duración del puente H por signo; RC/RL con tres pasos y RC con PWM conectado en tramo suave.', '',
        '## Revisión del boost DCM', '',
        'En fase 1 el error frente a A.1 era 0.0084119871 con h=2.5 µs y 0.0042196751 con h/2. Tras A1 baja a 0.00046112785 y 0.00011586424 respectivamente. La explicación anterior, centrada en los reinicios frecuentes del convertidor, era incompleta: C1 forzaba Euler en pasos suaves por la mera presencia de un evento futuro. Esa disipación artificial queda eliminada. Permanecen reinicios por discontinuidades reales y la diferencia entre la fórmula DCM promediada y el circuito con rizado; no se atribuye toda la diferencia restante a una sola causa. Se incluye un tercer refinamiento y se conservan el umbral original de 1% y la exigencia de reducción al refinar.', '',
        '## Medidas de la batería completa', '',
        '| Caso | Magnitud | Valor medido | Límite declarado |','|---|---|---:|---|']
    for m in v['medidas']:filas.append(f'| {m["caso"]} | {m["magnitud"]} | {numero(m["valor"])} | {m["limite"]} |')
    filas += ['', '## Reproducción y archivos', '',
        'Desde la raíz del proyecto:', '', '```powershell',
        'python -B -X utf8 02_trabajo/kapsim/herramientas/compilar.py --probar',
        'python -B -X utf8 02_trabajo/fase1_1/ejecutar_revision.py', '```', '',
        'Código: `02_trabajo/kapsim/`; cambios de diseño: `docs/ARQUITECTURA.md`, `docs/FORMATO_NETLIST.md`. Evidencia: `03_entregables/kapsim_fase1_1/`, incluidos binarios, medidas, adversos antes/después, manifiesto y bitácoras. La fase 1 original y la auditoría se conservan.', '',
        '## Límites que permanecen', '',
        'La eliminación de cotas estáticas no convierte LU densa en un solver disperso. Su memoria es O(n²) y su coste de factorización O(n³). El presupuesto de modos puede agotarse y se diagnostica. La detección por signos requiere paso máximo adecuado para tangencias o varios cruces dentro de un paso. No se admiten impulsos ni topologías sin solución; se rechazan. Los nombres conservan su límite de longitud documentado y la caché LRU es deliberadamente acotada.', '',
        'Los ensayos no prueban ausencia universal de errores. Las máquinas de la Parte B no forman parte de este hito; la API de descriptor dinámico permite integrarlas monolíticamente sin las cotas anteriores.', '']
    (SALIDA/'INFORME_FASE1_1.md').write_text('\n'.join(filas),encoding='utf-8')
    paquete=SALIDA/'kapsim_fase1_1';paquete.mkdir(exist_ok=True)
    fuentes={
        'kapsim_core.dll':CODIGO/'build/kapsim_core.dll','kapsim.exe':CODIGO/'build/kapsim.exe',
        'pruebas_c.exe':CODIGO/'build/pruebas_c.exe','VALIDACION.json':SALIDA/'validacion_fase1_1.json',
        'verificacion.json':CODIGO/'build/verificacion.json','adversos_antes.json':TRABAJO/'antes/adversos.json',
        'adversos_despues.json':ENTORNO/'adversos.json','aceptacion.json':TRABAJO/'aceptacion.json',
        'compilacion_pruebas.log':TRABAJO/'verificacion.log','reproduccion_revisor.log':ENTORNO/'reproducir.py.log',
        'adversos_revisor.log':ENTORNO/'adversos.py.log','manifest_revisor.json':ENTORNO/'manifest.json',
    }
    manifiesto={}
    for nombre,p in fuentes.items():
        shutil.copy2(p,paquete/nombre);manifiesto[nombre]=hashlib.sha256(p.read_bytes()).hexdigest()
    (paquete/'SHA256.json').write_text(json.dumps(manifiesto,indent=2),encoding='utf-8')
    print(f'Informe y evidencia: {v["pruebas_ejecutadas"]} pruebas Python correctas')


if __name__=='__main__':main()
