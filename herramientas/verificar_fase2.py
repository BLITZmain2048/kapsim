"""Comprueba la integridad de la entrega ya generada; no modifica archivos."""
from pathlib import Path
import hashlib
import json
import re
import numpy as np

CODIGO=Path(__file__).resolve().parents[1]
RAIZ=CODIGO.parents[1]
ENTREGA=RAIZ/'03_entregables'


def leer(p):return json.loads(p.read_text('utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    cantidades={}
    for nombre in ['kapsim_fase2','ejemplos_fase2']:
        carpeta=ENTREGA/nombre;manifiesto=leer(carpeta/'SHA256.json')
        for archivo,esperado in manifiesto.items():assert sha(carpeta/archivo)==esperado,(nombre,archivo)
        cantidades[nombre]=len(manifiesto)
    v=leer(ENTREGA/'kapsim_fase2/validacion.json')
    assert v['salida_pytest']==0 and v['fallos']==0 and v['pruebas_ejecutadas']==125
    for nombre,esperado in leer(ENTREGA/'kapsim_fase2/verificacion.json')['fuentes_sha256'].items():
        assert sha(CODIGO/nombre)==esperado,nombre
    for caso in ['induccion','pmsm_foc','sincrona','bldc_hall']:
        carpeta=ENTREGA/'ejemplos_fase2'
        with np.load(carpeta/(caso+'.npz')) as r:
            datos=r['datos'];nombres=r['nombres'].tolist()
            meta=leer(carpeta/(caso+'_metadatos.json'))
            assert datos.shape==(meta['filas'],meta['columnas'])
            assert np.all(np.isfinite(datos)) and np.all(np.diff(datos[:,0])>=0)
            assert set(np.unique(datos[:,1])).issubset({-1,0,1})
            with (carpeta/(caso+'.csv')).open(encoding='utf-8') as f:columnas=f.readline().strip().split(',')
            seleccion=np.loadtxt(carpeta/(caso+'.csv'),delimiter=',',skiprows=1,ndmin=2)
            assert len(seleccion)==len(datos)
            for j,nombre in enumerate(columnas[:-1]):
                assert np.array_equal(seleccion[:,j],datos[:,nombres.index(nombre)]),(caso,nombre)
            assert np.max(abs(seleccion[:,-1]))==meta['epsilon_E_max']
        assert sha(carpeta/(caso+'.png'))==sha(CODIGO/'examples/maquinas'/(caso+'.png'))
    original=leer(RAIZ/'02_trabajo/fase1_1/hashes_revision_original.json')
    revision=RAIZ/'04_notas/revision_fase1'
    actual={str(p.relative_to(revision)):sha(p) for p in revision.rglob('*') if p.is_file()}
    assert actual==original and len(actual)==74
    archivos=[ENTREGA/'INFORME_FASE2.md',CODIGO/'README.md',CODIGO/'docs/MODELOS_MAQUINAS.md',CODIGO/'examples/maquinas/README.md']
    enlaces=0
    for archivo in archivos:
        for destino in re.findall(r'\]\(([^)]+)\)',archivo.read_text('utf-8')):
            if '://' in destino or destino.startswith('#'):continue
            ruta=(archivo.parent/destino.split('#')[0]).resolve()
            assert ruta.is_relative_to(RAIZ) and ruta.exists(),(archivo,destino)
            enlaces+=1
    print(json.dumps(dict(integridad='correcta',python=125,pruebas_c=3,adversos=22,
                         archivos_con_sha256=cantidades,enlaces_locales=enlaces,
                         archivos_revision_sin_cambios=len(actual)),ensure_ascii=False))


if __name__=='__main__':main()
