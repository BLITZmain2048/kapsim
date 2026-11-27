"""Medición alternada en procesos nuevos, sin modificar la referencia congelada."""
from pathlib import Path
import ctypes as ct
import io,json,os,shutil,statistics,subprocess,sys,tarfile

def politica():
    d={}
    if os.name=='nt':
        k=ct.WinDLL('kernel32',use_last_error=True);k.GetCurrentProcess.restype=ct.c_void_p;h=k.GetCurrentProcess()
        k.SetPriorityClass.argtypes=[ct.c_void_p,ct.c_ulong];k.GetPriorityClass.argtypes=[ct.c_void_p]
        d['prioridad_normal']=bool(k.SetPriorityClass(h,0x20));d['clase_prioridad']=int(k.GetPriorityClass(h))
        k.GetProcessAffinityMask.argtypes=[ct.c_void_p,ct.POINTER(ct.c_size_t),ct.POINTER(ct.c_size_t)];k.SetProcessAffinityMask.argtypes=[ct.c_void_p,ct.c_size_t]
        a,b=ct.c_size_t(),ct.c_size_t()
        if k.GetProcessAffinityMask(h,ct.byref(a),ct.byref(b)):
            mascara=a.value&-a.value
            d['afinidad_aplicada']=bool(k.SetProcessAffinityMask(h,mascara));d['mascara_solicitada']=mascara
            k.GetProcessAffinityMask(h,ct.byref(a),ct.byref(b));d['mascara_efectiva']=a.value
        else:d['error_afinidad']=ct.get_last_error()
    return d

def biblioteca(version,destino):
    import benchmark as b
    fuentes=destino/'fuentes';fuentes.mkdir(parents=True)
    if version=='v020':shutil.copytree(b.REFERENCIA/'v020/core',fuentes/'core')
    elif version=='actual':shutil.copytree(b.CODIGO/'core',fuentes/'core')
    else:
        datos=subprocess.check_output(['git','archive',version,'core'],cwd=b.CODIGO)
        with tarfile.open(fileobj=io.BytesIO(datos)) as tar:
            for m in tar.getmembers():
                assert (fuentes/m.name).resolve().is_relative_to(fuentes.resolve());tar.extract(m,fuentes)
    src=fuentes/'core/src'
    for archivo,nombre,indice in [('numerico.c','residual',0),('algebraico.c','norma',1),('estampas.c','ks_no_lineal',2)]:
        p=src/archivo
        if not p.exists():continue
        s=p.read_text('utf-8');import re
        patron=r'((?:static )?(?:double|void) '+nombre+r'\([^{}]*\)\s*\{)'
        s,n=re.subn(patron,lambda m:m[1]+f'\n ks_etapa[{indice}]++;',s,count=1)
        if n:s='extern unsigned long long ks_etapa[3];\n'+s;p.write_text(s,'utf-8')
    # La consistencia completa también evalúa un residual: no confundir
    # ausencia de la proyección rápida en v0.2 con cero evaluaciones.
    p=src/'numerico.c';s=p.read_text('utf-8')
    import re
    patron=r'(static double residuo_inicial\([^{}]*\)\s*\{)'
    s,n=re.subn(patron,lambda m:m[1]+'\n ks_etapa_iniciales++;',s,count=1);assert n
    p.write_text('extern unsigned long long ks_etapa_iniciales;\n'+s,'utf-8')
    p=src/'lineal.c';s=p.read_text('utf-8');ancla='static int factorizar(Lineal *s,const double *a,int n) {';assert ancla in s
    s='extern double ks_etapa_flops;\n'+s.replace(ancla,ancla+'\n ks_etapa_flops+=(double)n*n*n/3;');p.write_text(s,'utf-8')
    (src/'metricas_etapa.c').write_text('#include "interno.h"\nunsigned long long ks_etapa[3],ks_etapa_iniciales;double ks_etapa_flops;\nKS_API unsigned long long ks_metricas_iniciales(void){return ks_etapa_iniciales;}\nKS_API void ks_metricas_etapa(unsigned long long *p,double *f){memcpy(p,ks_etapa,sizeof(ks_etapa));*f=ks_etapa_flops;}\n','utf-8')
    gcc=shutil.which('gcc') or r'C:\Program Files (x86)\GFortran\13.2\x64\bin\gcc.exe'
    env=os.environ.copy();env['PATH']=str(Path(gcc).parent)+os.pathsep+env['PATH'];tmp=destino/'_temporales';tmp.mkdir();env.update(TMP=str(tmp),TEMP=str(tmp))
    lib=destino/'instrumentada.dll'
    subprocess.run([gcc,'-std=c99','-O2','-Wall','-Wextra','-Wpedantic','-shared','-DKS_COMPILAR_DLL','-I'+str(fuentes/'core/include'),*map(str,sorted(src.glob('*.c'))),'-o',str(lib),'-lm'],env=env,check=True)
    b.guardar(destino/'origen.json',dict(version=version,dll_sha256=b.sha(lib),fuentes={str(p.relative_to(fuentes)):b.sha(p) for p in fuentes.rglob('*') if p.is_file()}))
    return lib

def alternado(args):
    import benchmark as b
    if not 1<=args.pares<=10:raise SystemExit('Pares fuera de 1..10')
    destino=(b.TRABAJO/args.etiqueta).resolve()
    if not destino.is_relative_to(b.TRABAJO.resolve()) or destino.exists():raise SystemExit('Elija una etiqueta nueva dentro de fase3')
    destino.mkdir(parents=True)
    libs={k:biblioteca(v,destino/k) for k,v in [('A',args.version_base),('B',args.version_actual)]}
    resumen={}
    for caso in args.casos:
        resultados={'A':[],'B':[]}
        for i in range(args.pares):
            for k in ['A','B']:
                salida=destino/k/f'{caso}_{i}'
                subprocess.run([sys.executable,'-B',str(Path(b.__file__)),'trabajador','--caso',caso,'--biblioteca',str(libs[k]),'--salida',str(salida)],check=True)
                d=json.loads(salida.with_suffix('.json').read_text('utf-8'));resultados[k].append(d)
                if i==0:
                    for ext in ['.npz','.json','.eventos.csv']:shutil.copy2(salida.with_suffix(ext),destino/k/(caso+ext))
        entrada={}
        for k,ds in resultados.items():
            ts=[d['segundos'] for d in ds];med=statistics.median(ts)
            entrada[k]=dict(tiempos=ts,mediana=med,minimo=min(ts),maximo=max(ts),rango=max(ts)-min(ts),desviacion=statistics.pstdev(ts),dispersion_relativa=(max(ts)-min(ts))/med,metricas=ds[0]['contadores'],estadisticas=ds[0]['estadisticas'],politicas=[d['politica'] for d in ds])
            assert all(d['contadores']==ds[0]['contadores'] for d in ds),'Contadores no deterministas'
        entrada['cociente_medianas']=entrada['A']['mediana']/entrada['B']['mediana'];entrada['cociente_minimos']=entrada['A']['minimo']/entrada['B']['minimo'];resumen[caso]=entrada
        b.guardar(destino/'alternado.json',resumen);print(caso,entrada['cociente_medianas'],flush=True)
    b.comparar(destino/'B')
