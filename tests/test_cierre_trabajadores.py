"""Verifica recolección nativa de los trabajadores del editor y del servidor."""
from pathlib import Path
import os

import numpy as np
import pytest

from kapsim import Modelo
from kapsim.servicio import Gestor, _ProcesoRecolectado


@pytest.mark.parametrize('rest', [False, pytest.param(
    True, marks=pytest.mark.skipif(os.name != 'nt', reason='Lanzador del servidor Windows'))])
def test_ciclo_de_26_trabajadores_sin_handles_vivos(tmp_path, rest):
    modelo = Modelo()
    modelo.agregar('V', 'Fuente', valor=1)
    modelo.agregar('R', 'Carga', R=10)
    modelo.conectar('Fuente.p', 'Carga.p').conectar('Fuente.n', 'Carga.n')
    modelo.etiqueta('g', 'Fuente.n', referencia=True)
    modelo.agregar('constante', 'K', valor=3)
    modelo.documento.solver.update(tiempo_final=.0001, paso_max=.0001)
    opciones = {}
    if rest:
        from kapsim.servicio.trabajador_api import preparar_trabajador
        opciones.update(lanzador=preparar_trabajador, documento_en_disco=True)
    for _ in range(26):
        with Gestor(tmp_path, simultaneas=1, **opciones) as gestor:
            id_ = gestor.crear(modelo.documento)
            resultado = gestor.esperar(id_)
            assert resultado.t[-1] == .0001
            assert np.all(resultado['y:K'] == 3)
            trabajo = gestor.trabajos[id_]
            proceso = trabajo['proceso']
            assert isinstance(proceso, _ProcesoRecolectado)
            assert proceso.pid is not None and proceso.exitcode == 0
            assert not proceso.is_alive() and 'cola' not in trabajo
            # El supervisor puede leer el resultado sin conservar archivos del hijo abiertos.
            ruta = Path(trabajo['ruta']) / 'resultado.npz'
            ruta.replace(ruta.with_suffix('.verificado.npz'))
        gestor.cerrar()
        assert not gestor._hilo.is_alive()
