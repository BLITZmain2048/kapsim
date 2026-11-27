"""Compilación C99 directa y reproducible, sin CMake ni instalaciones."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import hashlib
import json
from datetime import datetime, timezone

raiz = Path(__file__).resolve().parents[1]
os.chdir(raiz)
temporal = raiz / '_temporales'
temporal.mkdir(exist_ok=True)
os.environ.update(TMP=str(temporal), TEMP=str(temporal), MPLCONFIGDIR=str(temporal / 'matplotlib'))
gcc = os.environ.get('CC') or shutil.which('gcc')
if not gcc and os.name == 'nt':
    candidato = Path(r'C:\Program Files (x86)\GFortran\13.2\x64\bin\gcc.exe')
    if candidato.exists():
        gcc = str(candidato)
if not gcc:
    raise SystemExit('Falta GCC. No se instala ningún programa automáticamente.')
os.environ['PATH'] = str(Path(gcc).parent) + os.pathsep + os.environ['PATH']
salida = raiz / 'build'
salida.mkdir(exist_ok=True)
opciones = ['-std=c99', '-O2', '-Wall', '-Wextra', '-Wpedantic', '-Icore/include']
dll = salida / ('kapsim_core.dll' if os.name == 'nt' else 'libkapsim_core.so')
fuentes = [str(p.relative_to(raiz)) for p in sorted((raiz / 'core/src').glob('*.c'))]
def ejecutar(args):
    print('Ejecutando:', ' '.join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), check=True, cwd=raiz)
ejecutar([gcc, *opciones, '-DKS_COMPILAR_DLL', '-shared', *([] if os.name == 'nt' else ['-fPIC']), *fuentes, '-o', dll, '-lm'])
for nombre, fuente in [('kapsim', 'cli/principal.c'), ('pruebas_c', 'tests/pruebas_c.c')]:
    ejecutar([gcc, *opciones, fuente, '-Lbuild', '-lkapsim_core', *([] if os.name == 'nt' else ['-Wl,-rpath,$ORIGIN']), '-o', salida / (nombre + ('.exe' if os.name == 'nt' else '')), '-lm'])
pruebas_internas=['pruebas_lu','pruebas_jacobianos']
for nombre in pruebas_internas:
    adicionales=['core/src/lineal.c','core/src/rango.c'] if nombre=='pruebas_lu' else fuentes
    ejecutar([gcc,*opciones,'-Icore/src','-DKS_ESTATICO','tests/'+nombre+'.c',*adicionales,'-o',salida/(nombre+('.exe' if os.name=='nt' else '')),'-lm'])
if '--probar' in sys.argv:
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    os.environ.setdefault('PYTEST_QT_API','pyside6')
    os.environ['PYTHONPATH'] = str(raiz / 'python')
    os.environ['KAPSIM_LIB'] = str(dll)
    os.environ['KAPSIM_CLI'] = str(salida / ('kapsim.exe' if os.name == 'nt' else 'kapsim'))
    ejecutar([salida / ('pruebas_c.exe' if os.name == 'nt' else 'pruebas_c')])
    for nombre in pruebas_internas:ejecutar([salida/(nombre+('.exe' if os.name=='nt' else ''))])
    ejecutar([sys.executable, '-B', '-m', 'pytest', 'tests', '-q'])
    fuentes_verificadas={}
    for carpeta in ['core','cli','python','tests']:
        for archivo in sorted((raiz/carpeta).rglob('*')):
            if archivo.is_file() and archivo.suffix in ('.c','.h','.py'):
                fuentes_verificadas[archivo.relative_to(raiz).as_posix()]=hashlib.sha256(archivo.read_bytes()).hexdigest()
    evidencia={
        'fecha_utc':datetime.now(timezone.utc).isoformat(),
        'compilacion':'correcta', 'prueba_c':0, 'pruebas_c_ejecutadas':3, 'pytest':0,
        'compilador':subprocess.check_output([gcc,'--version'],text=True).splitlines()[0],
        'python':sys.version.split()[0], 'fuentes_sha256':fuentes_verificadas,
    }
    (salida/'verificacion.json').write_text(json.dumps(evidencia,ensure_ascii=False,indent=2),encoding='utf-8')
