"""Regresiones de interacción para el editor de esquemas."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from kapsim.gui.ventana import Ventana
from kapsim.modelo import Modelo
from kapsim.modelo.documento import Componente, Documento


RAIZ = Path(__file__).resolve().parents[1]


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
