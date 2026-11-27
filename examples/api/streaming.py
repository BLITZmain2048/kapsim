"""Consume progreso y bloques originales por WebSocket."""

from kapsim.cliente import Cliente


def main():
    filas = 0

    def observar(mensaje):
        nonlocal filas
        if mensaje['tipo'] == 'progreso':
            print(f'{mensaje["estado"]} · {mensaje["progreso"]:.0%}')
        else:
            assert filas == mensaje['desde_fila']
            filas += len(mensaje['datos'])

    with Cliente() as api:
        id = api.simular(api.ejemplo('buck'), esperar=False)
        api.transmitir(id, observar, tiempo_espera=60)
        res = api.resultados(id)
    assert filas == len(res.t)
    print(f'{filas} filas originales recibidas.')


if __name__ == '__main__':
    main()
