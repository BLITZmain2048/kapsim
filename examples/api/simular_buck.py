"""Simula el buck incorporado y muestra su tensión al final de la corrida."""

from kapsim.cliente import Cliente


def main():
    with Cliente() as api:
        doc = api.ejemplo('buck')
        resultado = api.simular(doc, senales=['v:out'])
    print(f'{len(resultado.t)} filas · t={resultado.t[-1]:.4f} s')
    print(f'v:out={resultado["v:out"][-1]:.4f} {resultado.unidades["v:out"]}')


if __name__ == '__main__':
    main()
