"""Resultados independientes de la DLL, utilizables por API y futura GUI."""
from pathlib import Path
import csv,json
import numpy as np

# --- mejora/osciloscopio ---
def unidad_pll(indice):
    """Unidad del canal seleccionado en la ABI del PLL SRF."""
    return 'rad' if indice == 0 else 'rad/s'
# --- fin mejora/osciloscopio ---

class Resultado:
    """Arreglo de resultados con caras de evento, unidades y bitácora CSV.

    Acepta el puntero de la API antigua o datos independientes mediante argumentos
    nombrados. Los arreglos siempre son copias y sobreviven al cierre del motor.
    """
    def __init__(self,puntero=None,*,datos=None,nombres=None,unidades=None,eventos=''):
        if puntero is not None:
            import ctypes as ct
            from ._motor import _lib
            filas,columnas=_lib.ks_filas(puntero),_lib.ks_columnas(puntero)
            nombres=tuple(_lib.ks_nombre_columna(puntero,j).decode('utf-8') for j in range(columnas))
            datos=np.ctypeslib.as_array(_lib.ks_datos(puntero),shape=(filas*columnas,)).reshape(filas,columnas)
        self.datos=np.array(datos,dtype=float,copy=True)
        self.nombres=tuple(() if nombres is None else nombres)
        if self.datos.ndim!=2 or self.datos.shape[1]!=len(self.nombres):raise ValueError('Resultados de dimensiones incompatibles')
        self.unidades=dict(unidades or {n:('s' if n=='t' else 'V' if n.startswith('v:') else 'A' if n.startswith(('i:','i2:')) else 'rad/s' if n.startswith('w:') else 'SI' if n.startswith(('x:','z:')) else '1') for n in self.nombres})
        self.eventos=eventos
    def __getitem__(self,nombre):return self.datos[:,self.nombres.index(nombre)]
    @property
    def t(self):
        """Vector temporal original, sin remuestreo ni eliminación de caras."""
        return self['t']
    def exportar(self,ruta):
        """Guarda CSV o NPZ (sin objetos ni pickle), según la extensión."""
        p=Path(ruta)
        if p.suffix.lower()=='.npz':
            with p.open('wb') as f:np.savez_compressed(f,datos=self.datos,nombres=np.asarray(self.nombres),unidades=json.dumps(self.unidades),eventos=json.dumps(self.eventos,ensure_ascii=False))
        elif p.suffix.lower()=='.csv':
            with p.open('w',encoding='utf-8',newline='') as f:
                w=csv.writer(f);w.writerow(self.nombres);w.writerows(self.datos)
        else:raise ValueError('Use extensión .csv o .npz')
        return p
    @classmethod
    def cargar(cls,ruta):
        """Lee un NPZ propio sin permitir deserialización de objetos."""
        with np.load(ruta,allow_pickle=False) as d:return cls(datos=d['datos'],nombres=d['nombres'].tolist(),unidades=json.loads(str(d['unidades'])),eventos=json.loads(str(d['eventos'])))
    def graficar(self,senales=None,ruta=None,titulo='KAPSIM',ventanas=None,etiquetas=None):
        """Grafica señales y devuelve Figure; conserva la firma de la API anterior."""
        import os
        os.environ.setdefault('MPLCONFIGDIR',str(Path(__file__).resolve().parents[2]/'_temporales/matplotlib'))
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        senales=list(senales or [n for n in self.nombres if n not in ('t','lado')][:4])
        if not senales:raise ValueError('No hay señales para graficar')
        fig,axs=plt.subplots(len(senales),1,figsize=(10,2.8*len(senales)),squeeze=False)
        for j,n in enumerate(senales):
            ax=axs[j,0];ax.plot(self.t,self[n],linewidth=1);ax.set_ylabel((etiquetas or {}).get(n,n+' ['+self.unidades.get(n,'SI')+']'));ax.set_xlabel('Tiempo [s]');ax.grid(alpha=.25)
            if ventanas and ventanas[j] is not None:ax.set_xlim(*ventanas[j])
        fig.suptitle(titulo);fig.tight_layout()
        if ruta:fig.savefig(ruta,dpi=150);plt.close(fig)
        return fig

    # --- mejora/osciloscopio ---
    def thd(self, nombre, *, f0, **opciones):
        """Calcula armónicos y THD de una columna; il habilita TDD en A RMS."""
        from .analisis import thd
        if opciones.get('il') is not None and self.unidades.get(nombre) != 'A':
            raise ValueError('TDD requiere una señal de corriente en A.')
        return thd(self.t, self[nombre], f0=f0, **opciones)

    def potencia(self, *pares, f0, **opciones):
        """Calcula potencia de pares de nombres (tensión, corriente), en SI."""
        from .analisis import potencia
        return potencia(self.t, *((self[v], self[i]) for v, i in pares), f0=f0, **opciones)
    # --- fin mejora/osciloscopio ---
