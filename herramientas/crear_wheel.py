"""Construye un wheel local con la DLL sin descargar herramientas de empaquetado.

Formato wheel estándar (PEP 427); los metadatos provienen de pyproject.toml.
Uso: python herramientas/crear_wheel.py. Instalar el wheel resultante con pip.
"""
from pathlib import Path
import sys,zipfile,hashlib,base64,csv,io
try:import tomllib
except ImportError:import tomli as tomllib
r=Path(__file__).resolve().parents[1];p=tomllib.loads((r/'pyproject.toml').read_text('utf-8'))['project'];v=p['version'];tag='py3-none-win_amd64' if sys.platform=='win32' else 'py3-none-linux_x86_64'
dist=r/'dist';dist.mkdir(exist_ok=True);dest=dist/f'kapsim-{v}-{tag}.whl';info=f'kapsim-{v}.dist-info';archivos={}
for f in (r/'python/kapsim').rglob('*'):
    if f.is_file() and f.suffix in ('.py','.json','.svg','.ico'):archivos[f.relative_to(r/'python').as_posix()]=f.read_bytes()
# --- mejora/identidad ---
for f in (r/'python/kapsim/gui/recursos/marca').glob('*.png'):
    archivos[f.relative_to(r/'python').as_posix()]=f.read_bytes()
# --- mejora/identidad ---
for f in (r/'examples').rglob('*.kapsim'):archivos['kapsim/ejemplos/'+f.relative_to(r/'examples').as_posix()]=f.read_bytes()
for f in (r/'docs').rglob('*'):
    if f.is_file() and f.suffix in ('.md','.png'):archivos['kapsim/docs/'+f.relative_to(r/'docs').as_posix()]=f.read_bytes()

dll=next((r/'build').glob('*kapsim_core.*'));archivos['kapsim/bin/'+dll.name]=dll.read_bytes()
meta=f"Metadata-Version: 2.1\nName: kapsim\nVersion: {v}\nSummary: Simulador local de potencia, máquinas y control\nRequires-Python: >=3.10\n"
for d in p.get('dependencies',[]):meta+='Requires-Dist: '+d+'\n'
for extra,deps in p.get('optional-dependencies',{}).items():
    meta+='Provides-Extra: '+extra+'\n'
    for d in deps:meta+=f'Requires-Dist: {d}; extra == "{extra}"\n'
archivos[info+'/METADATA']=meta.encode();archivos[info+'/WHEEL']=f'Wheel-Version: 1.0\nGenerator: kapsim-local\nRoot-Is-Purelib: false\nTag: {tag}\n'.encode()
archivos[info+'/entry_points.txt']=('[console_scripts]\n'+'\n'.join(k+' = '+v for k,v in p['scripts'].items())+'\n').encode()
filas=[]
with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
    for nombre,data in archivos.items():z.writestr(nombre,data);filas.append((nombre,'sha256='+base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip('='),len(data)))
    filas.append((info+'/RECORD','',''));s=io.StringIO();csv.writer(s,lineterminator='\n').writerows(filas);z.writestr(info+'/RECORD',s.getvalue())
print(dest)
