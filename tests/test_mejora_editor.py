"""Regresiones de interacción para el editor de esquemas."""
import pytest
from PySide6.QtCore import Qt

from kapsim.gui.ventana import Ventana
from kapsim.modelo import Modelo
from kapsim.modelo.documento import Componente, Documento


@pytest.fixture
def editor(qtbot, tmp_path):
    w = Ventana(directorio=tmp_path, recuperar=False)
    qtbot.addWidget(w, before_close_func=lambda w: setattr(w, '_cerrar_sin_preguntar', True))
    w.show()
    return w


def test_error_real_en_tres_niveles(editor, qtbot):
    m = Modelo()
    fuente = m.agregar('V', 'V1', valor=1)
    capacitor = m.agregar('C', 'C1')
    m.agregar('tierra', 'G1')
    m.conectar('V1.p', 'C1.p').conectar('V1.n', 'C1.n').conectar('C1.n', 'G1.p')
    interior = m.documento
    for j in (3, 2, 1):
        interior = Documento(componentes=[
            Componente(str(j), 'subsistema', f'Bloque{j}', contenido=interior.a_dict())
        ])
    # Una fuente homónima en una hoja distinta fuerza el nombre jerárquico.
    otra = Modelo()
    otra.agregar('V', 'V1', valor=2)
    otra.agregar('R', 'R', R=2)
    otra.agregar('tierra', 'G2')
    otra.conectar('V1.p', 'R.p').conectar('V1.n', 'R.n').conectar('V1.n', 'G2.p')
    interior.componentes.append(Componente('otro', 'subsistema', 'Otra', contenido=otra.documento.a_dict()))
    editor.sesion.establecer(interior)
    editor.simulacion.iniciar()
    qtbot.waitUntil(lambda: editor.sesion.ruta == ['1', '2', '3'], timeout=30000)
    assert {fuente, capacitor} <= editor.lienzo.escena.errores
    assert 'Bloque1.Bloque2.Bloque3.V1' in editor._error_motor[0]
    editor.volver_nivel(0)
    editor.validar_en_vivo()
    item = next(editor.problemas.item(i) for i in range(editor.problemas.count())
                if editor.problemas.item(i).data(Qt.UserRole) == fuente)
    editor.seleccionar_problema(item)
    assert editor.sesion.ruta == ['1', '2', '3']
    assert editor.lienzo.seleccion() == {fuente}
    qtbot.waitUntil(lambda: all(j['proceso'] is None or not j['proceso'].is_alive()
                               for j in editor.simulacion.gestor.trabajos.values()), timeout=15000)


def test_duplicar_subsistema_diagnostica_globales(editor):
    from kapsim.modelo.documento import Etiqueta

    hoja = Documento(componentes=[
        Componente('goto', 'goto', 'Emisor', {'etiqueta': 'mando', 'alcance': 'global'}),
        Componente('from', 'from', 'Receptor', {'etiqueta': 'mando', 'alcance': 'global'}),
        Componente('r', 'R', 'R1'),
    ], etiquetas=[Etiqueta('alimentacion', {'componente': 'r', 'puerto': 'p'}, alcance='global')])
    editor.sesion.establecer(Documento(componentes=[
        Componente('s', 'subsistema', 'Bloque', contenido=hoja.a_dict())
    ]))
    editor.lienzo.seleccionar(['s'])
    editor.acciones['duplicar'].trigger()
    assert 'mando' in editor.statusBar().currentMessage()
    assert 'alimentacion' in editor.statusBar().currentMessage()
    editor.validar_en_vivo()
    textos = [editor.problemas.item(i).text() for i in range(editor.problemas.count())]
    assert any('tiene 2 emisores' in t for t in textos)
    assert any('conecta varias hojas' in t for t in textos)
    assert editor.sesion.doc.componentes[1].contenido['etiquetas'][0]['nombre'] == 'alimentacion'
    editor.sesion.pila.undo()
    assert len(editor.sesion.doc.componentes) == 1
    editor.sesion.pila.redo()
    assert len(editor.sesion.doc.componentes) == 2


def test_arrastre_rotulo_persistente(editor, qtbot, tmp_path):
    from PySide6.QtCore import QPoint

    id = editor.sesion.insertar('R', (0, 0))
    vista = editor.lienzo
    qtbot.wait(30)
    vista.centerOn(0, 0)
    item = vista.escena.componentes[id]
    rotulo = next(t for t in item.childItems() if t.data(3) == 'nombre')
    punto = vista.mapFromScene(rotulo.sceneBoundingRect().center())
    destino = punto + QPoint(50, -25)
    editor.lienzo.seleccionar([id])
    qtbot.mousePress(vista.viewport(), Qt.LeftButton, pos=punto)
    assert vista.arrastre_rotulo
    qtbot.mouseMove(vista.viewport(), destino, delay=20)
    qtbot.mouseRelease(vista.viewport(), Qt.LeftButton, pos=destino)
    qtbot.waitUntil(lambda: bool(editor.sesion.doc.componentes[0].rotulos))
    c = editor.sesion.doc.componentes[0]
    assert c.posicion == [0, 0]
    desplazamiento = c.rotulos['nombre']
    editor.sesion.pila.undo()
    assert editor.sesion.doc.componentes[0].rotulos == {}
    editor.sesion.pila.redo()
    archivo = tmp_path / 'rotulo.kapsim'
    assert editor.guardar_en(archivo)
    assert Documento.cargar(archivo).componentes[0].rotulos['nombre'] == desplazamiento


@pytest.mark.parametrize('tipo,campo,entrada,esperado', [
    ('C', 'C', '4.7u', 4.7e-6),
    ('C', 'C', '4.7 µF', 4.7e-6),
    ('C', 'C', '100n', 1e-7),
    ('R', 'R', '10k', 10000),
    ('R', 'R', '10kΩ', 10000),
    ('R', 'R', '2m2', .0022),
    ('R', 'R', '1meg', 1000000),
    ('R', 'R', '1M', 1000000),
    ('R', 'R', '1e3 / 2', '1e3 / 2'),
    ('R', 'R', '1e3k', None),
    ('R', 'R', '4.7 µF', None),
    ('R', 'R', '10K', None),
])
def test_inspector_si(editor, qtbot, tipo, campo, entrada, esperado):
    id = editor.sesion.insertar(tipo, (0, 0))
    editor.lienzo.seleccionar([id])
    linea = editor.campos[campo]
    linea.setText(entrada)
    qtbot.keyClick(linea, Qt.Key_Return)
    parametros = editor.sesion.doc.componentes[0].parametros
    if esperado is None:
        assert campo not in parametros
        assert linea.property('invalido')
    else:
        assert parametros[campo] == esperado
        editor.sesion.pila.undo()
        assert campo not in editor.sesion.doc.componentes[0].parametros
        editor.sesion.pila.redo()
        assert editor.sesion.doc.componentes[0].parametros[campo] == esperado


def elegir_busqueda(editor, qtbot, tecla, nombre, texto):
    from PySide6.QtWidgets import QDialog

    editor.activateWindow()
    editor.lienzo.setFocus()
    qtbot.keyClick(editor.lienzo, tecla, Qt.ControlModifier)
    dialogo = editor.findChild(QDialog, nombre)
    assert dialogo and dialogo.isVisible()
    qtbot.keyClicks(dialogo.consulta, texto)
    assert dialogo.resultados.count()
    qtbot.keyClick(dialogo.consulta, Qt.Key_Return)


def test_paleta_inserta_ejecuta_y_abre_ejemplo(editor, qtbot):
    elegir_busqueda(editor, qtbot, Qt.Key_K, 'paleta_comandos', 'resitencia')
    assert editor.sesion.doc.componentes[0].tipo == 'R'
    qtbot.wait(10)
    elegir_busqueda(editor, qtbot, Qt.Key_K, 'paleta_comandos', 'rotar')
    assert editor.sesion.doc.componentes[0].rotacion == 90
    editor.sesion.pila.setClean()
    qtbot.wait(10)
    elegir_busqueda(editor, qtbot, Qt.Key_K, 'paleta_comandos', 'abrir ejemplo buck')
    assert editor.sesion.archivo.name == 'buck.kapsim'


@pytest.mark.parametrize('consulta', ['SalidaReactor', 'inductor', 'L=0.002'])
def test_buscar_modelo_anidado(editor, qtbot, consulta):
    componente = Componente('l', 'L', 'SalidaReactor', {'L': .002})
    editor.sesion.establecer(Documento(componentes=[
        Componente('s', 'subsistema', 'Filtro',
                   contenido=Documento(componentes=[componente]).a_dict())
    ]))
    elegir_busqueda(editor, qtbot, Qt.Key_F, 'buscar_modelo', consulta)
    assert editor.sesion.ruta == ['s']
    assert editor.lienzo.seleccion() == {'l'}


def test_pestanas_historial_guardado_y_cierre(editor, qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from kapsim.gui.documento import guardar_borrador

    primera = tmp_path / 'primera.kapsim'
    segunda = tmp_path / 'segunda.kapsim'
    guardar_borrador(Documento(componentes=[Componente('a', 'R', 'Uno')]), primera)
    guardar_borrador(Documento(componentes=[Componente('b', 'R', 'Dos')]), segunda)
    assert editor.abrir_archivo(primera)
    editor.sesion.propiedad('a', 'R', 3)
    editor.lienzo.seleccionar(['a'])
    assert editor.abrir_archivo(segunda)
    barra = editor.pestanas.barra
    assert barra.count() == 2 and barra.tabText(0).endswith('*')
    editor.sesion.propiedad('b', 'R', 10)
    editor.autoguardar()
    assert len(list(editor.recuperacion.glob('*.kapsim'))) == 2
    editor.acciones['deshacer'].trigger()
    assert editor.sesion.doc.componentes[0].parametros == {}
    barra.setCurrentIndex(0)
    assert editor.sesion.doc.componentes[0].parametros == {'R': 3}
    assert editor.lienzo.seleccion() == {'a'}
    assert editor.guardar()
    assert not barra.tabText(0).endswith('*')
    assert editor.abrir_archivo(segunda) and barra.count() == 2
    editor.acciones['rehacer'].trigger()
    assert editor.sesion.doc.componentes[0].parametros == {'R': 10}
    monkeypatch.setattr(QMessageBox, 'question', lambda *a: QMessageBox.Cancel)
    editor.acciones['cerrar_documento'].trigger()
    assert barra.count() == 2
    monkeypatch.setattr(QMessageBox, 'question', lambda *a: QMessageBox.Discard)
    editor.acciones['cerrar_documento'].trigger()
    assert barra.count() == 1
    assert editor.sesion.archivo == primera


def test_imprimir_hoja_con_qt(editor, tmp_path):
    pytest.importorskip('PySide6.QtPrintSupport')
    from PySide6.QtGui import QGuiApplication, QPdfWriter
    from kapsim.gui.exportar_esquema import dialogo_imprimir

    ruta = tmp_path / 'impresion.pdf'
    class Impresora(QPdfWriter):
        HighResolution = 300

        def __init__(self, resolucion):
            super().__init__(str(ruta))
            self.setResolution(resolucion)

        def setDocName(self, nombre):
            self.setTitle(nombre)

    class Dialogo:
        def __init__(self, impresora, ventana):
            assert impresora.title() == 'Esquema'
            assert ventana is editor

        def exec(self):
            return True

    editor.sesion.insertar('R', (0, 0))
    assert 'imprimir_hoja' in editor.acciones
    if QGuiApplication.platformName() == 'offscreen':
        editor.acciones['imprimir_hoja'].trigger()
        assert 'sesión gráfica' in editor.statusBar().currentMessage()
    dialogo_imprimir(editor, Impresora, Dialogo)
    assert ruta.read_bytes().startswith(b'%PDF-')


def test_alinear_distribuir_y_zoom(editor):
    ids = [editor.sesion.insertar('R', xy) for xy in ((0, 20), (110, 70), (300, 130))]
    editor.lienzo.seleccionar(ids)
    editor.acciones['arriba'].trigger()
    assert [c.posicion[1] for c in editor.sesion.doc.componentes] == [20, 20, 20]
    editor.acciones['distribuir_x'].trigger()
    assert [c.posicion[0] for c in editor.sesion.doc.componentes] == [0, 150, 300]
    editor.acciones['deshacer'].trigger()
    assert editor.sesion.doc.componentes[1].posicion == [110, 20]
    editor.acciones['rehacer'].trigger()
    assert editor.sesion.doc.componentes[1].posicion == [150, 20]
    editor.lienzo.seleccionar([ids[0]])
    editor.lienzo.scale(.25, .25)
    antiguo = editor.lienzo.transform().m11()
    editor.acciones['zoom_seleccion'].trigger()
    assert editor.lienzo.transform().m11() > antiguo


def test_guias_durante_arrastre(editor, qtbot):
    from PySide6.QtCore import QPointF

    id = editor.sesion.insertar('R', (0, 0))
    editor.sesion.insertar('R', (160, 100))
    vista = editor.lienzo
    qtbot.wait(30)
    vista.centerOn(0, 0)
    inicio = vista.mapFromScene(QPointF(0, 0))
    destino = vista.mapFromScene(QPointF(50, 100))
    qtbot.mousePress(vista.viewport(), Qt.LeftButton, pos=inicio)
    qtbot.mouseMove(vista.viewport(), destino, delay=25)
    assert vista.guias
    qtbot.mouseRelease(vista.viewport(), Qt.LeftButton, pos=destino)
    assert not vista.guias
    qtbot.waitUntil(lambda: editor.lienzo.escena.componentes[id].c.posicion == [50, 100])


def test_anotar_editar_y_guardar_en_hoja(editor, qtbot, tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog, QDialogButtonBox, QPlainTextEdit, QSpinBox

    id = editor.sesion.insertar('subsistema', (0, 0))
    editor.entrar_subsistema(id)
    def rellenar(texto, ancho):
        dialogo = editor.findChild(QDialog, 'editar_anotacion')
        dialogo.findChild(QPlainTextEdit, 'texto').setPlainText(texto)
        dialogo.findChild(QSpinBox, 'ancho').setValue(ancho)
        qtbot.mouseClick(dialogo.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok), Qt.LeftButton)

    QTimer.singleShot(30, lambda: rellenar('Control de corriente', 360))
    editor.acciones['anotacion_area'].trigger()
    QTimer.singleShot(30, lambda: rellenar('Corriente de referencia\nAjustar ganancia', 240))
    editor.acciones['anotacion_texto'].trigger()
    notas = editor.sesion.doc.metadatos['anotaciones']
    assert [a['tipo'] for a in notas] == ['area', 'texto']
    texto = notas[1]['id']
    QTimer.singleShot(30, lambda: rellenar('Consigna de corriente', 200))
    editor.lienzo.anotacionSolicitada.emit(notas[1])
    assert editor.sesion.doc.metadatos['anotaciones'][1]['tamano'][0] == 200
    editor.acciones['deshacer'].trigger()
    assert editor.sesion.doc.metadatos['anotaciones'][1]['tamano'][0] == 240
    editor.acciones['rehacer'].trigger()
    editor.lienzo.seleccionar([texto])
    editor.acciones['duplicar'].trigger()
    assert len(editor.lienzo.escena.anotaciones) == 3
    editor.acciones['borrar'].trigger()
    assert len(editor.lienzo.escena.anotaciones) == 2
    archivo = tmp_path / 'anotado.kapsim'
    assert editor.guardar_en(archivo)
    interior = Documento.cargar(archivo).componentes[0].contenido
    assert interior['metadatos']['anotaciones'][1]['texto'] == 'Consigna de corriente'


@pytest.mark.parametrize('extension', ['png', 'svg', 'pdf'])
def test_exportacion_hoja_actual(editor, tmp_path, monkeypatch, extension):
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QFileDialog

    s = editor.sesion.insertar('subsistema', (0, 0))
    editor.sesion.propiedad(s, 'nombre', 'Externo')
    editor.entrar_subsistema(s)
    r = editor.sesion.insertar('R', (0, 0))
    editor.sesion.propiedad(r, 'nombre', 'Interior')
    editor.lienzo.seleccionar([r])
    ruta = tmp_path / f'hoja.{extension}'
    foto = editor.sesion.raiz.a_dict()
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a, **k: (str(ruta), ''))
    editor.acciones['exportar_hoja'].trigger()
    datos = ruta.read_bytes()
    if extension == 'png':
        img = QImage(str(ruta))
        assert max(img.width(), img.height()) == 4096
    elif extension == 'svg':
        assert b'<svg' in datos and b'>Interior<' in datos and b'>Externo<' not in datos
        assert b'<image' not in datos
    else:
        assert datos.startswith(b'%PDF-') and b'/Count 1' in datos
    assert editor.sesion.raiz.a_dict() == foto
    assert editor.lienzo.seleccion() == {r}


def test_tooltip_y_menu_contextual(editor, qtbot):
    from PySide6.QtCore import QPointF

    id = editor.sesion.insertar('R', (0, 0))
    item = editor.lienzo.escena.componentes[id]
    tooltip = item.toolTip()
    assert all(t in tooltip for t in ('Resistencia', 'Pasivos', 'Puertos', 'bidireccional', 'Parámetros', 'ohm'))
    qtbot.wait(25)
    vista = editor.lienzo
    vista.centerOn(0, 0)
    punto = vista.mapFromScene(QPointF(0, 0))
    menu = vista.menu_contextual(punto, None)
    acciones = {a.text(): a for a in menu.actions()}
    assert 'Agrupar en subsistema' in acciones
    assert any(t.startswith('Medir tensión') for t in acciones)
    acciones['Rotar 90°'].trigger()
    assert editor.sesion.doc.componentes[0].rotacion == 90
    # El menú se reconstruye sobre el símbolo actualizado.
    menu.deleteLater()
    menu = vista.menu_contextual(punto, None)
    acciones = {a.text(): a for a in menu.actions()}
    acciones['Espejar'].trigger()
    assert editor.sesion.doc.componentes[0].espejo
    acciones['Propiedades'].trigger()
    assert id in vista.seleccion()
    acciones['Buscar en biblioteca'].trigger()
    assert editor.biblioteca.currentItem().data(0, Qt.UserRole) == 'R'
    editor.acciones['deshacer'].trigger()
    assert not editor.sesion.doc.componentes[0].espejo
    menu.deleteLater()


def renombrar_desde_inspector(editor, qtbot, id, nombre):
    editor.lienzo.seleccionar([id])
    campo = editor.campos['nombre']
    campo.setText(nombre)
    qtbot.keyClick(campo, Qt.Key_Return)


def test_auditoria_09_conserva_sonda_de_nombre_punteado(editor, qtbot):
    # Reproductor de auditoria_mejoras/evidencia/contratos.py, caso «renombre».
    m = Modelo()
    objetivo = m.agregar('constante', 'M')
    m.agregar('constante', 'M.par', valor=9)
    m.documento.osciloscopios = [{'nombre': 'Medida', 'senales': ['y:M.par', 'y:M']}]
    editor.sesion.establecer(m.documento)
    renombrar_desde_inspector(editor, qtbot, objetivo, 'X')
    assert editor.sesion.doc.osciloscopios[0]['senales'] == ['y:M.par', 'y:X']
    editor.acciones['deshacer'].trigger()
    assert editor.sesion.doc.osciloscopios[0]['senales'] == ['y:M.par', 'y:M']
    editor.acciones['rehacer'].trigger()
    assert editor.sesion.doc.osciloscopios[0]['senales'] == ['y:M.par', 'y:X']


def test_auditoria_09_canal_real_de_maquina_sigue_su_id(editor, qtbot):
    m = Modelo()
    objetivo = m.agregar('pmsm', 'M')
    m.agregar('constante', 'M.ref', valor=9)
    originales = ['y:M.par', 'y:M.velocidad', 'y:M.ref', 'x:M:0', 'v:M', 'T@M']
    renombradas = ['y:X.par', 'y:X.velocidad', 'y:M.ref', 'x:X:0', 'v:M', 'T@X']
    m.documento.osciloscopios = [{'nombre': 'Canales', 'senales': originales}]
    editor.sesion.establecer(m.documento)
    renombrar_desde_inspector(editor, qtbot, objetivo, 'X')
    assert editor.sesion.doc.osciloscopios[0]['senales'] == renombradas
    editor.acciones['deshacer'].trigger()
    assert editor.sesion.doc.osciloscopios[0]['senales'] == originales
    editor.acciones['rehacer'].trigger()
    assert editor.sesion.doc.osciloscopios[0]['senales'] == renombradas


def test_auditoria_09_renombre_actualiza_panel_raiz_con_nombre_del_motor(editor, qtbot):
    m = Modelo()
    a = m.agregar('subsistema', 'A')
    b = m.agregar('subsistema', 'B')
    hoja = m.subsistema('A')
    objetivo = hoja.agregar('constante', 'K')
    m.subsistema('B').agregar('constante', 'K')
    hoja.documento.osciloscopios = [{'nombre': 'Hoja', 'senales': ['y:K']}]
    m.documento.osciloscopios = [{'nombre': 'Raíz', 'senales': ['y:A.K', 'y:B.K']}]
    editor.sesion.establecer(m.documento)
    editor.entrar_subsistema(a)
    renombrar_desde_inspector(editor, qtbot, objetivo, 'X')
    assert editor.sesion.doc.osciloscopios[0]['senales'] == ['y:X']
    assert editor.sesion.raiz.osciloscopios[0]['senales'] == ['y:X', 'y:K']
    editor.acciones['deshacer'].trigger()
    assert editor.sesion.doc.osciloscopios[0]['senales'] == ['y:K']
    assert editor.sesion.raiz.osciloscopios[0]['senales'] == ['y:A.K', 'y:B.K']
    editor.acciones['rehacer'].trigger()
    editor.volver_nivel(0)
    editor.entrar_subsistema(b)
    assert editor.sesion.raiz.osciloscopios[0]['senales'] == ['y:X', 'y:K']
