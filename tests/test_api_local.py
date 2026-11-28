"""Contrato de la API local por TCP, con servidor y trabajador reales."""

from contextlib import contextmanager
import copy
import io
from pathlib import Path
import subprocess
import sys
import time

import httpx
import numpy as np
import pytest

from kapsim import Modelo, abrir, barrido
from kapsim.cliente import (
    Cliente, ErrorAutenticacion, ErrorEstado, ErrorPeticion, ErrorRecurso,
    ErrorSesion, SimulacionCancelada,
)
from kapsim.modelo.documento import Documento
from kapsim.resultado import Resultado
from kapsim.sesion_api import archivo_sesion, leer_sesion


RAIZ = Path(__file__).resolve().parents[1]


@contextmanager
def servidor(directorio):
    perfil = archivo_sesion(directorio)
    cmd = [sys.executable, '-B', '-X', 'utf8', '-m', 'kapsim.servicio.lanzar_api',
           '--directorio', str(directorio), '--puerto', '0']
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as proceso:
        try:
            fin = time.monotonic() + 30
            while not perfil.is_file():
                if proceso.poll() is not None or time.monotonic() >= fin:
                    pytest.fail('El servidor no publicó su sesión')
                time.sleep(.05)
            yield proceso
        finally:
            proceso.stdin.close()
            try:
                proceso.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proceso.kill()
                proceso.wait(timeout=5)
    assert proceso.returncode == 0
    assert not perfil.exists()


@pytest.fixture(scope='module')
def servicio(tmp_path_factory):
    raiz = tmp_path_factory.mktemp('servicio_api')
    with servidor(raiz):
        yield raiz


def test_descubrimiento_modelos_y_autenticacion(servicio, monkeypatch):
    import shutil

    destino = servicio / 'mis modelos'
    destino.mkdir()
    shutil.copyfile(RAIZ / 'examples/buck.kapsim', destino / 'buck.kapsim')
    shutil.copyfile(RAIZ / 'examples/boost.kapsim', destino / 'boost.kapsim')
    (servicio / 'simulaciones' / 'interno.kapsim').write_text('{}', encoding='utf-8')
    monkeypatch.delenv('KAPSIM_SESION', raising=False)
    monkeypatch.chdir(destino)
    with Cliente() as api:
        assert api.salud() == {'estado': 'ok'}
        assert api.info()['producto'] == 'KAPSIM'
        assert any(x['identificador'] == 'R' for x in api.catalogo())
        assert api.modelos(limite=1) == {'modelos': ['mis modelos/boost.kapsim'], 'siguiente': 1}
        assert api.modelos(offset=1) == {'modelos': ['mis modelos/buck.kapsim'], 'siguiente': None}
        assert api.modelo('mis modelos/buck.kapsim') == api.ejemplo('buck')
        assert api.validar(archivo='mis modelos/buck.kapsim')['valido']
        with pytest.raises(ErrorRecurso) as ausente:
            api.modelo('ausente.kapsim')
        assert ausente.value.campo == 'archivo'
        with pytest.raises(ErrorPeticion) as fuera:
            api.validar(archivo='../buck.kapsim')
        assert fuera.value.status == 400
    url, _ = leer_sesion(archivo_sesion(servicio))
    with Cliente(url, 'incorrecto') as api, pytest.raises(ErrorAutenticacion):
        api.info()
    with pytest.raises(ErrorSesion):
        Cliente('http://usuario@127.0.0.1:8000', 'privado')


def test_simulacion_formatos_streaming_y_barrido(servicio):
    with Cliente(directorio=servicio) as api:
        ruta = RAIZ / 'examples/buck.kapsim'
        id = api.simular(ruta, esperar=False)
        bloques = []
        estados = []

        def recibir(m):
            if m['tipo'] == 'muestras':
                assert m['desde_fila'] == sum(len(x) for x in bloques)
                assert m['unidades']['t'] == 's'
                bloques.append(m['datos'])
            else:
                estados.append(m['estado'])

        assert api.transmitir(id, recibir, tiempo_espera=60)['estado'] == 'completada'
        r = api.resultados(id)
        assert isinstance(r, Resultado)
        assert r.unidades['v:out'] == 'V'
        assert estados[-1] == 'completada'
        np.testing.assert_array_equal(np.vstack(bloques), r.datos)
        reduccion = api.resultados(id, senales=['v:out'], puntos=32)
        assert reduccion.nombres == ('t', 'v:out')
        assert reduccion.t[-1] == r.t[-1]
        assert len(reduccion.t) < len(r.t)
        assert reduccion.unidades == {'t': 's', 'v:out': 'V'}

        url, token = leer_sesion(archivo_sesion(servicio))
        with httpx.Client(base_url=url, headers={'Authorization': 'Bearer ' + token},
                          trust_env=False, timeout=30) as c:
            ruta = f'/v1/simulaciones/{id}/resultados'
            consulta = {'senales': 'v:out', 'puntos': 0}
            j = c.get(ruta, params=consulta)
            assert j.status_code == 200 and j.json()['senales'] == ['t', 'v:out']
            csv = c.get(ruta, params={**consulta, 'formato': 'csv'})
            assert csv.headers['content-type'].startswith('text/csv')
            np.testing.assert_array_equal(np.loadtxt(io.StringIO(csv.text), delimiter=',', skiprows=1),
                                          r.datos[:, [0, r.nombres.index('v:out')]])
            for campo, valor in [('senales', 'inexistente'), ('formato', 'invalido'), ('puntos', 1)]:
                error = c.get(ruta, params={campo: valor})
                assert error.status_code == 422 and error.json()['campo'] == campo

        doc = api.ejemplo('buck')
        barrido = api.barrido(doc, {'L.L': [0.0005, 0.002]}, senales=['v:out'])
        assert [r.parametros_barrido['L.L'] for r in barrido] == [0.0005, 0.002]
        assert not np.array_equal(barrido[0]['v:out'], barrido[1]['v:out'])


def test_sobrescrituras_ruta_y_mascara(servicio):
    modelo = abrir(RAIZ / 'examples/buck.kapsim')
    id = modelo.agrupar(['R', 'C'], 'Carga')
    carga = next(c for c in modelo.documento.componentes if c.id == id)
    carga.parametros['mascara'] = {'resistencia': 10}
    interior = Documento.desde_dict(carga.contenido)
    next(c for c in interior.componentes if c.nombre == 'R').parametros['R'] = 'resistencia'
    carga.contenido = interior.a_dict()
    plano = modelo.documento.a_dict()
    with Cliente(directorio=servicio) as api:
        cambios = {'Carga.mascara.resistencia': 25, 'Carga/C.C': 0.0002}
        a = api.simular(modelo, parametros=cambios, senales=['v:out'])
        esperado = copy.deepcopy(plano)
        sub = next(c for c in esperado['componentes'] if c['id'] == id)
        sub['parametros']['mascara']['resistencia'] = 25
        next(c for c in sub['contenido']['componentes'] if c['nombre'] == 'C')['parametros']['C'] = 0.0002
        b = api.simular(esperado, senales=['v:out'])
        np.testing.assert_array_equal(a.datos, b.datos)
        assert modelo.documento.a_dict() == plano
        with pytest.raises(ErrorPeticion) as error:
            api.validar(modelo, parametros={'Carga.mascara.inexistente': 1})
        assert error.value.campo == 'parametros.Carga.mascara.inexistente'
        assert 'inexistente' in error.value.causa


def test_streaming_con_mas_de_cien_senales(servicio):
    with Cliente(directorio=servicio, timeout=30) as api:
        doc = api.ejemplo('pmsm_foc')
        doc['solver']['tiempo_final'] = 0.015
        id = api.simular(doc, esperar=False)
        completo = api.esperar(id, tiempo_espera=120)
        assert len(completo.nombres) > 100 and len(completo.t) > 2048
        bloques = []

        def recibir(mensaje):
            if mensaje['tipo'] == 'muestras':
                assert mensaje['desde_fila'] == sum(len(b) for b in bloques)
                bloques.append(mensaje['datos'])

        api.transmitir(id, recibir, tiempo_espera=120)
        np.testing.assert_array_equal(np.vstack(bloques), completo.datos)


def test_parametro_ambiguo_del_auditor_en_python_rest_y_barridos(servicio):
    # Ítem 01 de contratos.py, con la carga de su auxiliar para poder simular.
    modelo = Modelo()
    modelo.documento.solver.update(tiempo_final=0)
    modelo.agregar('V', 'Bus', valor=12)
    modelo.agregar('R', 'Carga', R=2)
    modelo.conectar('Bus.p', 'Carga.p').conectar('Bus.n', 'Carga.n')
    modelo.etiqueta('g', 'Bus.n', referencia=True)
    hojas = []
    for rama in ('A', 'B'):
        modelo.agregar('subsistema', rama)
        padre = modelo.subsistema(rama)
        if rama == 'A':
            for nombre in ('A1', 'A2'):
                padre.agregar('subsistema', nombre)
                hojas.append(padre.subsistema(nombre))
        else:
            hojas.append(padre)
    for hoja in hojas:
        hoja.agregar('ganancia', 'K', K=1)
        hoja.agregar('constante', 'Entrada', valor=1)
        hoja.conectar('Entrada.y', 'K.u0')

    anterior = modelo.documento.a_dict()
    rutas = ('A/A1/K.K', 'A/A2/K.K', 'B/K.K')
    with pytest.raises(ValueError) as ambigua:
        modelo.parametro('K.K', 9)
    assert all(r in str(ambigua.value) for r in rutas)
    assert modelo.documento.a_dict() == anterior
    with pytest.raises(ValueError, match='Componente inexistente'):
        modelo.parametro('A/K.K', 9)
    with pytest.raises(ValueError, match='Referencia ambigua'):
        barrido(modelo, {'K.K': [9]})
    assert modelo.documento.a_dict() == anterior
    modelo.parametro('B/K.K', 9)
    assert [x.documento.componentes[0].parametros['K'] for x in hojas] == [1, 1, 9]
    modelo.parametro('B/K.K', 1)

    modelo.agregar('ganancia', 'K', K=1)
    with pytest.raises(ValueError, match=r'\./K\.K'):
        modelo.parametro('K.K', 9)
    modelo.parametro('./K.K', 8)
    raiz = next(c for c in modelo.documento.componentes if c.nombre == 'K')
    assert raiz.parametros['K'] == 8
    modelo.documento.componentes.remove(raiz)

    def comprobar(resultado):
        assert [resultado[n][0] for n in ('y:A.A1.K', 'y:A.A2.K', 'y:B.K')] == [1, 1, 9]

    [resultado] = barrido(modelo, {'B/K.K': [9]})
    comprobar(resultado)
    assert modelo.documento.a_dict() == anterior

    with Cliente(directorio=servicio, timeout=30) as api:
        carpeta = servicio / 'simulaciones'
        antes = set(carpeta.iterdir())
        for enviar, campo in [
            (lambda: api.simular(modelo, parametros={'K.K': 9}), 'parametros.K.K'),
            (lambda: api.barrido(modelo, {'K.K': [9]}), 'barrido.K.K'),
        ]:
            with pytest.raises(ErrorPeticion) as error:
                enviar()
            assert error.value.status == 422
            assert error.value.campo == campo
            assert error.value.candidatas == rutas
            assert all(r in error.value.causa for r in rutas)
        assert set(carpeta.iterdir()) == antes
        comprobar(api.simular(modelo, parametros={'B/K.K': 9}))
        [resultado] = api.barrido(modelo, {'B/K.K': [9]})
        comprobar(resultado)
    assert modelo.documento.a_dict() == anterior


def test_progreso_cancelacion_y_errores(servicio):
    with Cliente(directorio=servicio) as api:
        doc = api.ejemplo('buck')
        doc['solver'].update(tiempo_final=100, paso_max=1e-7)
        id = api.simular(doc, esperar=False)
        assert api.progreso(id)['estado'] in ('pendiente', 'ejecutando')
        with pytest.raises(ErrorEstado):
            api.resultados(id)
        assert api.cancelar(id)['estado'] == 'cancelada'
        with pytest.raises(SimulacionCancelada):
            api.esperar(id)
        url, token = leer_sesion(archivo_sesion(servicio))
        with httpx.Client(base_url=url, headers={'Authorization': 'Bearer ' + token},
                          trust_env=False, timeout=30) as c:
            r = c.delete(f'/v1/simulaciones/{id}')
            assert r.status_code == 200 and r.json()['estado'] == 'cancelada'
            fallos = [
                (c.get('/v1/faltante'), 404, 'ruta'),
                (c.post('/v1/validar', content=b'{', headers={'Content-Type': 'application/json'}), 400, 'cuerpo'),
                (c.get('/v1/modelos?limite=0'), 422, 'limite'),
                (c.post('/v1/validar', content=b' ' * (1024 * 1024 + 1)), 413, 'cuerpo'),
            ]
            for res, status, campo in fallos:
                assert res.headers['content-type'] == 'application/problem+json'
                assert res.status_code == status
                p = res.json()
                assert p['campo'] == campo and p['status'] == status
                assert p['type'] == 'about:blank' and p['causa'] == p['detail']


def test_openapi_y_acceso_a_documentacion(servicio):
    url, token = leer_sesion(archivo_sesion(servicio))
    with httpx.Client(base_url=url, trust_env=False) as c:
        assert c.get('/openapi.json').status_code == 401
        assert c.get('/docs').status_code == 401
        pagina = c.get('/ayuda-api')
        assert pagina.status_code == 200
        assert 'Token Bearer' in pagina.text
        assert token not in pagina.text
        assert c.get('/ayuda-api', headers={'Origin': 'http://otro.example'}).status_code == 403
        assert c.get('/ayuda-api/interfaz.js').status_code == 200
        headers = {'Authorization': 'Bearer ' + token}
        assert c.get('/docs', headers=headers).status_code == 200
        spec = c.get('/openapi.json', headers=headers).json()
        assert spec['components']['securitySchemes']['BearerLocal']['scheme'] == 'bearer'
        assert spec['x-websocket']['ejemplos'][1]['tipo'] == 'muestras'
        for rutas in spec['paths'].values():
            for op in rutas.values():
                codigos = op['responses']
                ok = codigos.get('200') or codigos['202']
                assert 'example' in ok['content']['application/json']
                assert 'application/problem+json' in codigos['401']['content']
                if 'requestBody' in op:
                    assert op['requestBody']['content']['application/json']['schema']['examples']
