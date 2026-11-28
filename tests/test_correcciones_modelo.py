"""Regresiones de los hallazgos 03, 04, 16, 31 y 32 de la auditoría 0.4.1."""
import math
from pathlib import Path

import pytest

from kapsim.modelo import Modelo, abrir
from kapsim.modelo.documento import Documento, MAX_BYTES_DOCUMENTO, serializar

RAIZ = Path(__file__).resolve().parents[1]


def carga(modelo):
    modelo.agregar('V', 'Bus', valor=12)
    modelo.agregar('R', 'Carga', R=2)
    modelo.conectar('Bus.p', 'Carga.p').conectar('Bus.n', 'Carga.n')
    modelo.etiqueta('g', 'Bus.n', referencia=True)


def enlace(alcance_goto, alcance_from, mismo_nivel):
    modelo = Modelo()
    carga(modelo)
    modelo.agregar('constante', 'Origen', valor=7)
    modelo.agregar('goto', 'Emisor', etiqueta='orden', alcance=alcance_goto)
    modelo.conectar('Origen.y', 'Emisor.u0')
    destino = modelo
    if not mismo_nivel:
        modelo.agregar('subsistema', 'Modulo')
        destino = modelo.subsistema('Modulo')
    destino.agregar('from', 'Lector', etiqueta='orden', alcance=alcance_from)
    destino.agregar('ganancia', 'G', K=2)
    destino.conectar('Lector.y', 'G.u0')
    return modelo


def test_from_global_no_ve_goto_local_de_raiz():
    modelo = enlace('local', 'global', mismo_nivel=False)
    for entrada in (modelo.validar, modelo.compilar):
        with pytest.raises(ValueError, match=r'Modulo/Lector.*From sin Goto global.*orden'):
            entrada()


@pytest.mark.parametrize('alcance,mismo_nivel', [('global', False), ('local', True)])
def test_enlaces_validos_conservan_la_senal(alcance, mismo_nivel):
    modelo = enlace(alcance, alcance, mismo_nivel)
    with modelo.compilar() as circuito:
        assert circuito.simular(tiempo_final=0)['y:G'][0] == 14


def test_niveles_locales_con_misma_ruta_punteada_no_comparten_goto():
    modelo = enlace('local', 'local', mismo_nivel=True)
    for n in (1, 2):
        nivel = modelo
        if n == 1:
            nivel.agregar('subsistema', 'A.B')
            hijo = nivel.subsistema('A.B')
        else:
            nivel.agregar('subsistema', 'A')
            nivel = nivel.subsistema('A')
            nivel.agregar('subsistema', 'B')
            hijo = nivel.subsistema('B')
        hijo.agregar('constante', f'Origen{n}', valor=n)
        hijo.agregar('goto', 'Envio', etiqueta='orden', alcance='local')
        hijo.agregar('from', 'Lectura', etiqueta='orden', alcance='local')
        hijo.agregar('ganancia', f'G{n}', K=2)
        hijo.conectar(f'Origen{n}.y', 'Envio.u0').conectar('Lectura.y', f'G{n}.u0')
    with modelo.compilar() as circuito:
        resultado = circuito.simular(tiempo_final=0)
        assert [resultado[f'y:G{n}'][0] for n in (1, 2)] == [2, 4]


@pytest.fixture(scope='module')
def registro_multicanal():
    modelo = Modelo()
    tt = [i*1e-5 for i in range(4096)]
    for k in range(32):
        modelo.agregar('constante', f'Canal{k}', onda='pwl', a=tt,
                       b=[math.sin(2*math.pi*50*t+.1*k) for t in tt])
    return modelo


def test_guardado_python_preserva_archivo_si_excede_limite(registro_multicanal, tmp_path):
    destino = tmp_path / 'registro_multicanal.kapsim'
    pequeno = Modelo()
    pequeno.agregar('constante', 'Guardado')
    pequeno.guardar(destino)
    previo = destino.read_bytes()
    with pytest.raises(ValueError, match=r'4 MiB.*Canal\d+.*bytes'):
        registro_multicanal.guardar(destino)
    assert destino.read_bytes() == previo
    assert abrir(destino).documento.a_dict() == pequeno.documento.a_dict()
    assert list(tmp_path.iterdir()) == [destino]


def test_guardado_python_preserva_archivo_si_falla_el_reemplazo(tmp_path, monkeypatch):
    destino = tmp_path / 'esquema.kapsim'
    modelo = Modelo()
    modelo.guardar(destino)
    previo = destino.read_bytes()
    modelo.agregar('constante', 'Nueva')

    def fallo_reemplazo(*args):
        raise PermissionError('archivo ocupado')

    monkeypatch.setattr(Path, 'replace', fallo_reemplazo)
    with pytest.raises(PermissionError, match='archivo ocupado'):
        modelo.guardar(destino)
    assert destino.read_bytes() == previo
    assert list(tmp_path.iterdir()) == [destino]


def test_presupuesto_exacto_en_bytes_y_reapertura(tmp_path):
    destino = tmp_path / 'limite.kapsim'
    modelo = Modelo()
    modelo.documento.metadatos['texto'] = ''
    disponibles = MAX_BYTES_DOCUMENTO - len(serializar(modelo.documento))
    caracteres, resto = divmod(disponibles, 3)
    modelo.documento.metadatos['texto'] = '電'*caracteres + 'x'*resto
    modelo.guardar(destino)
    assert destino.stat().st_size == MAX_BYTES_DOCUMENTO
    assert abrir(destino).documento.metadatos == modelo.documento.metadatos
    modelo.documento.metadatos['texto'] += 'x'
    with pytest.raises(ValueError, match='4194305 bytes'):
        modelo.guardar(destino)
    assert destino.stat().st_size == MAX_BYTES_DOCUMENTO


@pytest.mark.parametrize('como', [False, True], ids=['Guardar', 'Guardar-como'])
def test_guardado_gui_preserva_archivo_si_excede_limite(
    como, registro_multicanal, tmp_path, qtbot, monkeypatch,
):
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    from kapsim.gui.ventana import Ventana

    ventana = Ventana(directorio=tmp_path / 'preferencias', recuperar=False)
    qtbot.addWidget(ventana, before_close_func=lambda w: setattr(w, '_cerrar_sin_preguntar', True))
    origen = tmp_path / 'origen.kapsim'
    destino = tmp_path / 'otro.kapsim' if como else origen
    Modelo().guardar(origen)
    Modelo().guardar(destino)
    previo = destino.read_bytes()
    # Se instala el modelo en la sesión sin reconstruir el lienzo para aislar
    # el flujo de guardado disparado por la acción real.
    ventana.sesion.establecer(Documento(), origen)
    ventana.sesion.raiz = registro_multicanal.documento
    ventana.sesion.pila.resetClean()
    errores = []
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *args, **kw: (str(destino), ''))
    monkeypatch.setattr(QMessageBox, 'critical', lambda padre, titulo, mensaje: errores.append(mensaje))

    accion = 'guardar_como' if como else 'guardar'
    ventana.acciones[accion].trigger()
    assert errores and '4 MiB' in errores[0] and 'Canal' in errores[0]
    assert destino.read_bytes() == previo
    assert ventana.sesion.archivo == origen
    assert not ventana.sesion.pila.isClean()
    assert ventana.abrir_archivo(destino, confirmar=False)
    assert ventana.sesion.pila.isClean()
    ventana.sesion.insertar('constante', (0, 0))
    ventana.acciones[accion].trigger()
    assert ventana.sesion.pila.isClean()
    assert len(abrir(destino).documento.componentes) == 1


@pytest.mark.parametrize('campo,valor,valido', [
    ('adaptativo', .5, False), ('adaptativo', 0, True), ('adaptativo', 1, True),
    ('adaptativo', 2, False), ('adaptativo', True, False),
    ('pasos_max', 0, False), ('pasos_max', 1, True), ('pasos_max', 2**31-1, True),
    ('pasos_max', 2**31, False), ('pasos_max', 1.0, False),
    ('cache_max', -1, False), ('cache_max', 0, True), ('cache_max', 64, True),
    ('cache_max', 65, False), ('cache_max', 1.5, False),
    ('metodo', 'euler', True), ('metodo', 'bogus', False),
    ('tiempo_final', 0, True), ('tiempo_final', -1, False),
    ('rtol', 1e-5, True), ('rtol', 0, False),
    ('paso_min', 1e-3, False),
    ('newton_sin_reuso', False, True), ('newton_sin_reuso', 1, True),
    ('newton_continuacion', 0, True), ('newton_paso', 0, False),
])
def test_mismo_contrato_solver_documento_y_abi(campo, valor, valido):
    from kapsim._motor import opciones

    modelo = Modelo()
    carga(modelo)
    modelo.documento.solver[campo] = valor
    for validar in (modelo.validar, lambda: opciones(**modelo.documento.solver)):
        if valido:
            validar()
        else:
            with pytest.raises(ValueError, match=campo) as exc:
                validar()
            assert repr(valor) in str(exc.value)


def test_inversion_de_pasos_solver():
    from kapsim._motor import opciones

    modelo = Modelo()
    modelo.documento.solver.update(paso_min=1e-3, paso_max=5e-4)
    for validar in (modelo.validar, lambda: opciones(**modelo.documento.solver)):
        with pytest.raises(ValueError, match=r'paso_min.*0\.001.*paso_max.*0\.0005'):
            validar()


@pytest.mark.parametrize('expandida', [False, True])
@pytest.mark.parametrize('caracter,n,valida', [('x', 40, True), ('x', 41, False),
                                              ('電', 13, True), ('電', 14, False)])
def test_limite_utf8_de_etiqueta(expandida, caracter, n, valida):
    modelo = Modelo()
    nivel = modelo
    prefijo = ''
    if expandida:
        subsistema = 'M' if caracter == 'x' else 'Mo'
        modelo.agregar('subsistema', subsistema)
        nivel = modelo.subsistema(subsistema)
        prefijo = subsistema + '.'
    carga(nivel)
    # El prefijo ASCII sustituye dos bytes en el caso ASCII. En CJK se
    # conserva un múltiplo de tres bytes y se usa un prefijo de tres bytes.
    etiqueta = caracter*(n-len(prefijo)) if caracter == 'x' else caracter*(n-bool(prefijo))
    nombre = prefijo + etiqueta
    nivel.etiqueta(etiqueta, 'Bus.p')
    longitud = len(nombre.encode('utf-8'))
    if valida:
        modelo.validar()
        with modelo.compilar() as circuito:
            assert 'v:' + nombre in circuito.simular(tiempo_final=0).nombres
    else:
        for entrada in (modelo.validar, modelo.compilar):
            with pytest.raises(ValueError, match=rf'{prefijo}.*{caracter}.*{longitud} bytes.*40'):
                entrada()


def test_etiqueta_cjk_del_auditor():
    modelo = Modelo()
    carga(modelo)
    etiqueta = '電'*24
    modelo.etiqueta(etiqueta, 'Bus.p')
    with pytest.raises(ValueError, match=rf'{etiqueta}.*72 bytes.*40'):
        modelo.validar()


@pytest.mark.parametrize('caracter,n', [('x', 41), ('電', 14)])
def test_nombre_local_de_componente_en_hijo_aunque_hoja_sea_unica(caracter, n):
    modelo = Modelo()
    modelo.agregar('subsistema', 'A')
    modelo.subsistema('A').agregar('constante', caracter*n)
    with pytest.raises(ValueError, match=rf'{caracter*n}.*{len((caracter*n).encode())} bytes.*40'):
        modelo.validar()


@pytest.mark.parametrize('nombre,limite', [('x'*38, True), ('x'*39, False),
                                           ('電'*12, True), ('電'*13, False)])
def test_nombre_expandido_de_componente(nombre, limite):
    modelo = Modelo()
    carga(modelo)
    modelo.agregar('constante', nombre)
    modelo.agregar('subsistema', 'A')
    modelo.subsistema('A').agregar('constante', nombre)
    expandido = 'A.' + nombre
    if limite:
        with modelo.compilar() as circuito:
            assert 'y:' + expandido in circuito.simular(tiempo_final=0).nombres
    else:
        longitud = len(expandido.encode('utf-8'))
        with pytest.raises(ValueError, match=rf'{expandido}.*{longitud} bytes.*40'):
            modelo.validar()


def test_colision_interna_del_inversor_del_auditor():
    modelo = abrir(RAIZ / 'tests/fixtures/inversor_auditoria.kapsim')
    with modelo.compilar() as circuito:
        resultado = circuito.simular(tiempo_final=0)
        assert 'i:Altoa.canal' in resultado.nombres
        assert 'i:Altoa.diodo' in resultado.nombres
    modelo.agregar('constante', 'Altoa.canal')
    for entrada in (modelo.validar, modelo.compilar):
        with pytest.raises(ValueError, match=r"Altoa\.canal.*'Altoa'"):
            entrada()
