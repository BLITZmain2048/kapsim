"""Entrega una copia verificable sin trasladar fuentes ni historial Git."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import zipfile

raiz=Path(__file__).resolve().parents[1]
proyecto=raiz.parents[1]
evidencia=json.loads((raiz/'build/verificacion.json').read_text(encoding='utf-8'))
if evidencia['prueba_c'] or evidencia['pytest']:
    raise SystemExit('La verificación anterior no terminó correctamente')
for nombre,sha in evidencia['fuentes_sha256'].items():
    if hashlib.sha256((raiz/nombre).read_bytes()).hexdigest()!=sha:
        raise SystemExit('Cambió una fuente desde la verificación: '+nombre)
destino=proyecto/'03_entregables/kapsim_fase1'
destino.mkdir(exist_ok=True,parents=True)
for carpeta in ['core','cli','python','tests','examples','docs','herramientas']:
    shutil.copytree(raiz/carpeta,destino/carpeta,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache'))
for nombre in ['README.md','CMakeLists.txt','build.bat','pytest.ini']:
    shutil.copy2(raiz/nombre,destino/nombre)
(destino/'bin').mkdir(exist_ok=True)
for nombre in ['kapsim_core.dll','kapsim.exe','pruebas_c.exe']:
    shutil.copy2(raiz/'build'/nombre,destino/'bin'/nombre)
shutil.copy2(raiz/'build/verificacion.json',destino/'VERIFICACION.json')
shutil.copy2(proyecto/'03_entregables/validacion_fase1.json',destino/'VALIDACION.json')
shutil.copy2(proyecto/'03_entregables/INFORME_FASE1.md',destino/'INFORME_FASE1.md')
for nombre in ['COMPILACION_PRUEBAS.txt','COMPILACION_CMAKE.txt','VERIFICACION_COMPILACION.json']:
    shutil.copy2(proyecto/'03_entregables'/nombre,destino/nombre)
(destino/'referencias').mkdir(exist_ok=True)
shutil.copy2(proyecto/'01_fuentes/Investigacion_simulador_tipo_PLECS_Cpp.md',destino/'referencias/Investigacion_simulador_tipo_PLECS_Cpp.md')
documento=destino/'docs/ARQUITECTURA.md'
documento.write_text(documento.read_text(encoding='utf-8').replace('../../../01_fuentes/','../referencias/'),encoding='utf-8')
documento=destino/'README.md'
documento.write_text(documento.read_text(encoding='utf-8').replace('../../03_entregables/INFORME_FASE1.md','INFORME_FASE1.md'),encoding='utf-8')
commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=raiz,text=True).strip()
archivos={p.relative_to(destino).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(destino.rglob('*')) if p.is_file() and p.name!='MANIFIESTO.json'}
manifiesto={'proyecto':'kapsim','fase':1,'abi':1,'commit':commit,'archivos_sha256':archivos}
(destino/'MANIFIESTO.json').write_text(json.dumps(manifiesto,ensure_ascii=False,indent=2),encoding='utf-8')
comprimido=destino.with_suffix('.zip')
with zipfile.ZipFile(comprimido,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(destino.rglob('*')):
        if p.is_file():z.write(p,Path('kapsim_fase1')/p.relative_to(destino))
print('Entrega:',destino)
print('Archivo:',comprimido)
print('Commit:',commit)
