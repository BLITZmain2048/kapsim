"""Verificación final de ambas compilaciones y evidencia conservada en entregas."""
from pathlib import Path
import json
import os
import subprocess
import sys

raiz=Path(__file__).resolve().parents[1]
destino=raiz.parents[1]/'03_entregables'
entorno=os.environ.copy()
entorno.update(PYTHONIOENCODING='utf-8',TEMP=str(raiz/'_temporales'),TMP=str(raiz/'_temporales'),MPLCONFIGDIR=str(raiz/'_temporales/matplotlib'))
gcc=Path(r'C:\Program Files (x86)\GFortran\13.2\x64\bin\gcc.exe')
cmake=Path(r'C:\Program Files\MATLAB\R2026a\bin\win64\cmake\bin\cmake.exe')
entorno['PATH']=str(gcc.parent)+os.pathsep+entorno['PATH']

def ejecutar(args,archivo,variables=None):
    print('Verificando:', ' '.join(map(str,args)),flush=True)
    proceso=subprocess.run(list(map(str,args)),cwd=raiz,env=variables or entorno,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
    with (destino/archivo).open('a',encoding='utf-8') as salida:
        salida.write('Comando: '+' '.join(map(str,args))+'\n'+proceso.stdout+'\n')
    print(proceso.stdout,flush=True)
    if proceso.returncode:
        raise SystemExit(proceso.returncode)

# Estos dos registros son resultados de la verificación actual del encargo.
for nombre in ['COMPILACION_PRUEBAS.txt','COMPILACION_CMAKE.txt']:
    (destino/nombre).write_text('',encoding='utf-8')
ejecutar([sys.executable,'-X','utf8','herramientas/compilar.py','--probar'],'COMPILACION_PRUEBAS.txt')
ejecutar([cmake,'-S','.', '-B','build_cmake','-G','MinGW Makefiles','-DCMAKE_BUILD_TYPE=Release',f'-DCMAKE_C_COMPILER={gcc.as_posix()}',f'-DCMAKE_MAKE_PROGRAM={(gcc.parent/"mingw32-make.exe").as_posix()}',f'-DPython3_EXECUTABLE={sys.executable}'],'COMPILACION_CMAKE.txt')
ejecutar([cmake,'--build','build_cmake','-j','2'],'COMPILACION_CMAKE.txt')
variables=entorno.copy()
variables.update(PYTHONPATH=str(raiz/'python'),KAPSIM_LIB=str(raiz/'build_cmake/libkapsim_core.dll'),KAPSIM_CLI=str(raiz/'build_cmake/kapsim.exe'))
ejecutar([raiz/'build_cmake/pruebas_c.exe'],'COMPILACION_CMAKE.txt',variables)
ejecutar([sys.executable,'-X','utf8','-m','pytest','tests','-q'],'COMPILACION_CMAKE.txt',variables)
ctest=cmake.parent/'ctest.exe'
estado={'compilacion_directa':0,'prueba_c_directa':0,'pytest_directo':0,'compilacion_cmake':0,'prueba_c_cmake':0,'pytest_cmake':0,'ctest_disponible':ctest.exists()}
(destino/'VERIFICACION_COMPILACION.json').write_text(json.dumps(estado,indent=2),encoding='utf-8')
ejecutar([sys.executable,'-X','utf8','examples/graficar.py'],'COMPILACION_PRUEBAS.txt',variables)
