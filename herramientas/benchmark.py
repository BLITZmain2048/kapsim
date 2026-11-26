"""Banco reproducible de seis casos; referencia conservada y comparación por canal.

Desde la carpeta de código: python -B herramientas/benchmark.py referencia
Después: python -B herramientas/benchmark.py medir --etiqueta hito1
La referencia compila el commit fase 2 con contadores, sin cambiar ecuaciones.
Los tiempos incluyen iniciar/avanzar y copia NumPy; excluyen archivos y gráficos.
"""
from pathlib import Path
import argparse
import ctypes as ct
import hashlib
import io
import json
import os
import statistics
import subprocess
import sys
import tarfile
import time

CODIGO=Path(__file__).resolve().parents[1]
RAIZ=CODIGO.parents[1]
TRABAJO=RAIZ/'02_trabajo/fase3'
REFERENCIA=TRABAJO/'referencia'
CASOS={
 'buck':(.03,2e-6,['v:out','i:L']),
 'unilaterales18':(.04,5e-6,['bus','i:L0','i:L1','i:L2']),
 'induccion':(2.5,5e-5,['y:M.'+n for n in ['ia','ib','ic','par','velocidad','energia']]),
 'bldc':(.1,1e-5,['y:M.'+n for n in ['ia','ib','ic','par','velocidad','energia']]),
 'sincrona':(.15,2e-5,['y:M.'+n for n in ['ia','ib','ic','par','velocidad','energia']]+['x:M:7']),
 'foc':(.2,1e-5,['y:M.'+n for n in ['ia','ib','ic','id','iq','par','velocidad','energia']]),
}


def guardar(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def preparar():
    import shutil
    fuentes=REFERENCIA/'v020'
    if (REFERENCIA/'referencia.dll').exists():return
    REFERENCIA.mkdir(parents=True,exist_ok=True)
    commit=subprocess.check_output(['git','rev-parse','e3accde'],cwd=CODIGO,text=True).strip()
    datos=subprocess.check_output(['git','archive',commit,'core','python','tests','examples'],cwd=CODIGO)
    fuentes.mkdir(exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(datos)) as tar:
        for m in tar.getmembers():
            destino=(fuentes/m.name).resolve()
            assert destino.is_relative_to(fuentes.resolve())
            tar.extract(m,fuentes)
    # Instrumentación sólo de cuentas. La revisión independiente usó el mismo
    # lugar de entrada; no se cambian operaciones ni decisiones numéricas.
    src=fuentes/'core/src'
    for archivo,ancla,indice in [
      ('numerico.c','int ks_paso(ks_circuito *c,double t,const double *z,double fin,int metodo,int lado,double *out) {',0),
      ('lineal.c','static int factorizar(Lineal *s,const double *a,int n) {',1),
      ('lineal.c','int ks_resolver_rango(double *entrada,double *salida,int n,int requeridas,double tol) {',2)]:
        p=src/archivo;s=p.read_text('utf-8');assert ancla in s
        s=s.replace(ancla,ancla+f'\n    ks_banco_cuentas[{indice}]++;')
        if 'extern unsigned long long ks_banco_cuentas[4];' not in s:s='extern unsigned long long ks_banco_cuentas[4];\n'+s
        p.write_text(s,'utf-8')
    p=src/'numerico.c';s=p.read_text('utf-8');s=s.replace('if(nd&&ks_lu_densa.factorizar(&prueba_masa,masa,nd))','if(nd)ks_banco_cuentas[3]++;\n    if(nd&&ks_lu_densa.factorizar(&prueba_masa,masa,nd))');p.write_text(s,'utf-8')
    (src/'banco.c').write_text('#include "interno.h"\nunsigned long long ks_banco_cuentas[4];\nKS_API void ks_banco_leer(unsigned long long *p){memcpy(p,ks_banco_cuentas,sizeof(ks_banco_cuentas));}\nKS_API void ks_banco_cero(void){memset(ks_banco_cuentas,0,sizeof(ks_banco_cuentas));}\n','utf-8')
    gcc=shutil.which('gcc') or r'C:\Program Files (x86)\GFortran\13.2\x64\bin\gcc.exe'
    entorno=os.environ.copy();entorno['PATH']=str(Path(gcc).parent)+os.pathsep+entorno['PATH']
    temporal=TRABAJO/'_temporales';temporal.mkdir(exist_ok=True)
    entorno.update(TMP=str(temporal),TEMP=str(temporal))
    subprocess.run([gcc,'-std=c99','-O2','-Wall','-Wextra','-Wpedantic','-shared','-DKS_COMPILAR_DLL','-I'+str(fuentes/'core/include'),*map(str,sorted(src.glob('*.c'))),'-o',str(REFERENCIA/'referencia.dll'),'-lm'],env=entorno,check=True)
    guardar(REFERENCIA/'origen.json',dict(commit=commit,instrumentacion='Contadores de llamadas a paso, LU, rango y masa; ecuaciones intactas',dll_sha256=sha(REFERENCIA/'referencia.dll')))


def trabajador(args):
    import numpy as np
    os.environ['KAPSIM_LIB']=str(Path(args.biblioteca).resolve())
    sys.path[:0]=[str(CODIGO/'python'),str(CODIGO/'tests'),str(CODIGO/'examples/maquinas')]
    from kapsim import _lib
    from circuitos import buck
    from test_accionamiento import accionamiento
    from accionamientos import arranque_induccion,bldc_hall,generador_sincrono,pmsm_foc
    fn={'buck':buck,'unilaterales18':accionamiento,'induccion':arranque_induccion,'bldc':bldc_hall,'sincrona':generador_sincrono,'foc':pmsm_foc}[args.caso]
    tf,h,canales=CASOS[args.caso];h/=args.divisor
    c=fn();c=c[0] if isinstance(c,tuple) else c
    with c:
        if hasattr(_lib,'ks_banco_cero'):_lib.ks_banco_cero()
        inicio=time.perf_counter();r=c.simular(tiempo_final=tf,paso_max=h,adaptativo=0);segundos=time.perf_counter()-inicio
        estad=c.estadisticas;cuentas=(ct.c_uint64*4)()
        if hasattr(_lib,'ks_banco_leer'):
            _lib.ks_banco_leer.argtypes=[ct.POINTER(ct.c_uint64)];_lib.ks_banco_leer(cuentas)
            detalle=dict(llamadas_paso=int(cuentas[0]),lu_reales=int(cuentas[1]),rango=int(cuentas[2]),pruebas_masa=int(cuentas[3]))
        else:
            detalle={k:estad[k] for k in ['llamadas_paso','lu_reales','rango','pruebas_masa']}
        detalle['factorizaciones_reales']=detalle['lu_reales']+detalle['rango']
        datos=np.column_stack([r['t'],r['lado']]+[r['v:p']-r['v:n'] if n=='bus' else r[n] for n in canales])
        salida=Path(args.salida);salida.parent.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(salida.with_suffix('.npz'),datos=datos,nombres=np.asarray(['t','lado']+canales))
        c.eventos(salida.with_suffix('.eventos.csv'))
        eventos=np.genfromtxt(salida.with_suffix('.eventos.csv'),delimiter=',',names=True,dtype=None,encoding='utf-8',ndmin=1)
        conteos={}
        for e in eventos:
            if int(e['tipo'])==4:continue
            clave=str(e['componente'])+'|'+str(e['tipo'])
            conteos[clave]=conteos.get(clave,0)+1
        resumen=dict(caso=args.caso,h=h,tiempo_final=tf,segundos=segundos,estadisticas=estad,contadores=detalle,cuentas_eventos=conteos,filas=len(datos),biblioteca_sha256=sha(Path(args.biblioteca)))
        guardar(salida.with_suffix('.json'),resumen)
        print(json.dumps(dict(caso=args.caso,h=h,segundos=segundos,contadores=detalle),ensure_ascii=False),flush=True)


def muestrear(t,x,q,lado):
    import numpy as np
    # Conservar la cara solicitada cuando existe exactamente ese instante.
    i=np.searchsorted(t,q,side='right' if lado>=0 else 'left')
    if lado>=0 and i and t[i-1]==q:return x[i-1]
    if lado<0 and i<len(t) and t[i]==q:return x[i]
    if i==0:return x[0]
    if i==len(t):return x[-1]
    return x[i-1]+(x[i]-x[i-1])*(q-t[i-1])/(t[i]-t[i-1])


def comparar(nuevo):
    import numpy as np
    resultados={}
    for caso in CASOS:
        if not (nuevo/(caso+'.npz')).exists():continue
        with np.load(REFERENCIA/(caso+'_h.npz')) as c,np.load(REFERENCIA/(caso+'_h2.npz')) as f,np.load(nuevo/(caso+'.npz')) as n:
            C,F,N=c['datos'],f['datos'],n['datos'];nombres=c['nombres'].tolist()
            canales={}
            for j,nombre in enumerate(nombres[2:],2):
                fino=np.array([muestrear(F[:,0],F[:,j],t,l) for t,l in C[:,:2]])
                actual=np.array([muestrear(N[:,0],N[:,j],t,l) for t,l in C[:,:2]])
                disc=float(np.max(abs(C[:,j]-fino)));dif=float(np.max(abs(C[:,j]-actual)))
                # Se informa la cota literal, sin sustituirla por una tolerancia
                # elegida para aprobar ni añadir un suelo artificial.
                canales[nombre]=dict(error_discretizacion=disc,diferencia_maxima=dif,limite=.5*disc,cumple=dif<=.5*disc)
        a=json.loads((REFERENCIA/(caso+'_h.json')).read_text('utf-8'));b=json.loads((nuevo/(caso+'.json')).read_text('utf-8'))
        resultados[caso]=dict(canales=canales,eventos_iguales=a['cuentas_eventos']==b['cuentas_eventos'],aceleracion=a['segundos']/b['segundos'])
    guardar(nuevo/'fidelidad.json',resultados)
    return resultados


def ejecutar(args):
    TRABAJO.mkdir(exist_ok=True)
    if args.accion=='referencia':preparar()
    destino=REFERENCIA if args.accion=='referencia' else TRABAJO/args.etiqueta
    destino.mkdir(parents=True,exist_ok=True)
    biblioteca=REFERENCIA/'referencia.dll' if args.accion=='referencia' else CODIGO/'build/kapsim_core.dll'
    for caso in args.casos:
        repeticiones=1 if caso=='foc' else 3
        tiempos=[]
        for i in range(repeticiones):
            prefijo=destino/(caso+'_h' if args.accion=='referencia' else caso)
            if i:prefijo=destino/(caso+f'_repeticion{i}')
            subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'trabajador','--caso',caso,'--biblioteca',str(biblioteca),'--salida',str(prefijo)],check=True)
            tiempos.append(json.loads(prefijo.with_suffix('.json').read_text('utf-8'))['segundos'])
        p=destino/((caso+'_h' if args.accion=='referencia' else caso)+'.json')
        d=json.loads(p.read_text('utf-8'));d['tiempos']=tiempos;d['segundos']=statistics.median(tiempos);guardar(p,d)
        if args.accion=='referencia':
            subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'trabajador','--caso',caso,'--biblioteca',str(biblioteca),'--salida',str(destino/(caso+'_h2')),'--divisor','2'],check=True)
    if args.accion!='referencia':comparar(destino)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('accion',choices=['referencia','medir','trabajador'])
    p.add_argument('--etiqueta',default='actual')
    p.add_argument('--casos',nargs='+',choices=list(CASOS),default=list(CASOS))
    p.add_argument('--caso',choices=list(CASOS));p.add_argument('--biblioteca');p.add_argument('--salida');p.add_argument('--divisor',type=float,default=1)
    args=p.parse_args()
    if args.accion=='trabajador':trabajador(args)
    else:ejecutar(args)


if __name__=='__main__':main()
