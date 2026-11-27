"""Sólo adapta rutas del arnés independiente; conserva casos y semilla."""
from pathlib import Path
import os,sys,json,uuid,shutil
R=Path(__file__).resolve().parents[2]
B=Path(os.environ.get('KAPSIM_REVISION4',str(R/'build/revision_fase4')))/uuid.uuid4().hex[:12]
B.mkdir(parents=True);(B/'kapsim').mkdir();shutil.copytree(R/'examples',B/'kapsim/examples')
os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',QT_QPA_PLATFORM='offscreen',PYTEST_QT_API='pyside6',KAPSIM_LIB=os.environ.get('KAPSIM_DLL') or os.environ.get('KAPSIM_LIB') or str(R/'build/kapsim_core.dll'),PYTHONPATH=str(R/'python'))
sys.path.insert(0,str(R/'python'))
# JSON compacto: mismos datos/casos; evita volver a indentar todo el historial en cada variante.
def save(n,x):
 p=B/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,default=str,separators=(',',':')),encoding='utf8')
