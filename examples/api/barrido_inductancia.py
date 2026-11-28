"""Barre la inductancia del buck y guarda un gráfico de las tres respuestas."""

import argparse
from pathlib import Path

from kapsim.cliente import Cliente


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--salida', type=Path, default=Path('barrido_buck.png'))
    args = parser.parse_args()
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    with Cliente() as api:
        resultados = api.barrido(api.ejemplo('buck'), {'L.L': [0.5e-3, 1e-3, 2e-3]},
                                senales=['v:out'], puntos=3000)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for resultado in resultados:
        inductancia = resultado.parametros_barrido['L.L']
        ax.plot(resultado.t, resultado['v:out'], label=f'{inductancia * 1000:g} mH')
    ax.set(xlabel='Tiempo [s]', ylabel='Tensión de salida [V]', title='Buck · barrido de inductancia')
    ax.legend(title='L')
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(args.salida, dpi=150)
    print(args.salida)


if __name__ == '__main__':
    main()
