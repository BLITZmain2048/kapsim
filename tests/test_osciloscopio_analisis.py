"""Recorridos Qt y actualización multiserie del osciloscopio."""
import csv
import os

import numpy as np
import pytest

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from kapsim import Modelo, Resultado, abrir
from kapsim.analisis import medir
from kapsim.gui.osciloscopio import Osciloscopio, paneles_documento
from kapsim.gui.osciloscopio_flujo import FlujoOsciloscopio, etiquetas_unicas
from kapsim.servicio import Gestor


def escenario(amplitud=1., *, eventos=()):
    t = np.linspace(0,.22,4401)
    angulo = 2*np.pi*50*t
    i = amplitud*(np.sin(angulo)+.25*np.sin(3*angulo))
    return Resultado(datos=np.column_stack((t,i,np.cos(angulo))),
                     nombres=['t','i:alfa','i:beta'],eventos=eventos)


@pytest.fixture
def scope(qtbot):
    eventos = [dict(t='.04', componente='Q1', tipo='1', anterior='0', confirmado='1'),
               dict(t='.04', componente='PWM', tipo='3', anterior='0', confirmado='1'),
               dict(t='.05', componente='solver', tipo='6', anterior='0', confirmado='0')]
    paneles = [{'nombre':'Corrientes αβ', 'senales':['i:alfa','i:beta']}]
    osc = Osciloscopio(escenario(eventos=eventos),Modelo().documento,paneles,
                       anterior=[('Simulación',escenario(.65))])
    qtbot.addWidget(osc)
    osc.show()
    qtbot.waitExposed(osc)
    return osc


def test_leyenda_fuera_del_trazado_eventos_y_fantasma(qtbot,scope):
    osc = scope
    qtbot.waitUntil(lambda:osc._leyendas[0].sceneBoundingRect().left() >= osc.plots[0].sceneBoundingRect().right())
    qtbot.mouseClick(osc.comparar,Qt.LeftButton)
    assert len(osc._fantasmas)==2
    assert osc._fantasmas[0][0].opts['pen'].style()==Qt.DashLine
    assert 'Corrida anterior' in osc._leyendas[0].text
    qtbot.mouseClick(osc.eventos,Qt.LeftButton)
    assert len(osc._lineas_eventos)==1
    tip = osc._lineas_eventos[0][1].toolTip()
    assert 'Q1: 0 → 1' in tip and 'PWM: 0 → 1' in tip
    qtbot.mouseClick(osc.comparar,Qt.LeftButton)
    assert not osc._fantasmas
    t = np.linspace(0,1,40_001)
    y = np.sin(2*np.pi*400*t)
    y[1351],y[9871] = 4.,-3.
    denso = Resultado(datos=np.column_stack((t,y,y)),nombres=['t','i:alfa','i:beta'])
    osc.actualizar_resultados([('Simulación',denso)])
    curva = osc.curvas[0][0]
    assert curva.curve.opts['segmentedLineMode']=='on'
    assert curva.opts['connect']=='all'
    assert (curva.getData()[1].min(),curva.getData()[1].max())==(-3.,4.)
    osc.plots[0].setXRange(.1,.105,padding=0)
    osc._actualizar_vista()
    assert curva.curve.opts['segmentedLineMode']=='off'


def test_mediciones_por_traza_con_cursores_y_csv(scope,tmp_path):
    scope.mover_cursor(0,.02)
    scope.mover_cursor(1,.22)
    scope.tabs.setCurrentIndex(1)
    m = scope.panel_mediciones
    m.ventana.setCurrentIndex(1)
    assert m.tabla.rowCount()==2
    m.acciones['rms'].setChecked(False)
    columna = next(j for j in range(m.tabla.columnCount()) if m.tabla.horizontalHeaderItem(j).text()=='RMS')
    assert m.tabla.item(0,columna).text()=='—'
    assert float(m.tabla.item(1,columna).text())==pytest.approx(1/np.sqrt(2),rel=1e-4)
    m.traza.setCurrentIndex(1)
    m.acciones['mostrar'].setChecked(False)
    assert m.tabla.rowCount()==1
    path=tmp_path/'mediciones.csv'
    scope.exportar_mediciones(path)
    with path.open(encoding='utf-8') as f:
        filas=list(csv.DictReader(f))
    assert len(filas)==1 and filas[0]['Traza']=='Corriente alfa [A]'
    assert float(filas[0]['Inicio [s]'])==.02


def test_espectro_ieee_interarmonic_export_and_xy(qapp,scope,tmp_path):
    scope.tabs.setCurrentIndex(2)
    e = scope.panel_espectro
    e.grupo.setCurrentIndex(1)
    e.il.setText('2')
    e.limites = ([dict(magnitud='corriente',kv_max=69,isc_il_max=20,
                      orden_min=2,orden_max=50,limite_pct=5)],.4,15,None)
    e.calcular()
    assert e.resultado is not None, e.resumen.text()
    assert e.resultado['thd_f']==pytest.approx(25,abs=1e-8)
    assert e.resultado['tdd']==pytest.approx(100*.25/(np.sqrt(2)*2),abs=1e-8)
    assert e.tabla.rowCount()==50
    assert e.tabla.item(2,e.tabla.columnCount()-1).text()=='no cumple'
    e.unidad.setCurrentIndex(4)
    assert e.tabla.item(1,0).text()=='1–2'
    e.exportar(tmp_path/'armonicos.csv')
    assert 'TDD [%]' in (tmp_path/'armonicos.csv').read_text('utf-8')
    scope.exportar_png(tmp_path/'espectro.png')
    assert QImage(str(tmp_path/'espectro.png')).width()==3200

    scope.tabs.setCurrentIndex(3)
    xy = scope.panel_xy
    xy.x.setCurrentIndex(1)
    xy.y.setCurrentIndex(0)
    scope.pintar_paneles(conservar=True)
    assert xy.x.currentData()==('Simulación','i:beta')
    assert xy.y.currentData()==('Simulación','i:alfa')
    xy.x.setCurrentIndex(0)
    xy.y.setCurrentIndex(1)
    a,b = xy.curva.getData()
    np.testing.assert_allclose(a[0],0,atol=1e-12)
    np.testing.assert_allclose(b[0],1,atol=1e-12)
    assert max(a)>0.8 and min(b)<-.99
    scope.exportar_svg(tmp_path/'xy.svg')
    svg=(tmp_path/'xy.svg').read_text('utf-8')
    assert '<svg' in svg and ('<polyline' in svg or '<path' in svg)
    assert 'Corriente alfa' in svg and 'Corriente beta' in svg
    scope.copiar_imagen()
    assert qapp.clipboard().image().width()==3200
    qapp.clipboard().clear()


def test_flujo_barrido_ventana_rodante_y_curvas_qt(scope):
    class GestorFilas:
        @staticmethod
        def parcial(id, desde, max_filas):
            t = np.arange(desde,desde+max_filas)*1e-5
            datos = np.column_stack((t,np.ones_like(t)*int(id),t))
            return Resultado(datos=datos,nombres=['t','i:alfa','i:beta']),desde+max_filas

    ids = ('1','2')
    etiquetas = etiquetas_unicas(('R=20','R=20'))
    flujo = FlujoOsciloscopio(GestorFilas(),ids,etiquetas,[scope.doc,scope.doc])
    a=flujo.actualizar([{'filas_disponibles':2000}, {}])
    scope.actualizar_resultados(a)
    assert len(scope.trazas)==2
    scope.mover_cursor(0,.004)
    scope.mover_cursor(1,.012)
    scope.guardar_config()
    b=flujo.actualizar([{'filas_disponibles':103333},{'filas_disponibles':8000}])
    scope.actualizar_resultados(b)
    assert len(scope.trazas)==4 and scope.limites('cursores')==[.004,.012]
    assert len(b[0][1].t)==100000 and len(b[1][1].t)==8000
    assert b[0][1].t[0]==pytest.approx(.03333)
    assert scope.trazas[2][2][0]==2.
    assert etiquetas==['R=20','R=20 (2)']


def test_cierre_trabajador_que_sale_durante_terminate():
    class Proceso:
        def __init__(self, sale):
            self.sale, self.vivo = sale, True
            self.forzado = False

        def is_alive(self):
            return self.vivo

        def terminate(self):
            self.forzado = True
            permiso = PermissionError('Acceso denegado')
            permiso.winerror = 5
            raise permiso

        def join(self, timeout):
            self.vivo = not self.sale

        kill = terminate

    gestor = object.__new__(Gestor)
    gestor._terminar({'proceso':Proceso(sale=True)})
    with pytest.raises(PermissionError,match='Acceso denegado'):
        gestor._terminar({'proceso':Proceso(sale=False)})
    completo=Proceso(sale=True)
    gestor._terminar({'proceso':completo,'estado':'completada'})
    assert not completo.vivo and not completo.forzado


def test_auditoria_02_caras_de_salto_en_analisis_y_scope(scope):
    # Caso bordes.py y su escalón inverso, con las dos caras en t=1.
    t = [0.,1.,1.,2.]
    scope.paneles = [dict(nombre='Escalón',senales=['v:salto'])]
    for y,anterior,posterior in [([0,0,10,10],0,10),([10,10,0,0],10,0)]:
        res = Resultado(datos=np.column_stack((t,y)),nombres=['t','v:salto'])
        scope.actualizar_resultados([('Simulación',res)])
        intervalos = [(0,1,anterior,anterior),(1,2,posterior,posterior),(0,2,5,np.sqrt(50))]
        for a,b,media,rms in intervalos:
            m = medir(t,y,a,b)
            assert (m['media'],m['rms']) == pytest.approx((media,rms),abs=1e-14)
            scope.plots[0].setXRange(a,b,padding=0)
            scope.actualizar_medidas()
            m = scope.ultima_medida
            assert (m['media'],m['rms']) == pytest.approx((media,rms),abs=1e-14)
            scope.panel_mediciones.refrescar()
            tabla = scope.panel_mediciones.tabla
            assert tabla.item(0,1).text()=='V'
            assert float(tabla.item(0,4).text()) == pytest.approx(media)
            assert float(tabla.item(0,5).text()) == pytest.approx(rms,rel=1e-6)


def test_auditoria_05_paneles_locales_duplicados_guardan_y_reabren(qtbot,tmp_path):
    from kapsim.gui.ventana import Ventana

    m = Modelo()
    m.agregar('V','Bus',valor=12)
    m.agregar('R','Carga',R=2)
    m.conectar('Bus.p','Carga.p').conectar('Bus.n','Carga.n')
    m.etiqueta('g','Bus.n',referencia=True)
    id_uno = m.agregar('subsistema','Celda1')
    h = m.subsistema('Celda1')
    h.agregar('constante','Salida',valor=1)
    h.documento.osciloscopios = [dict(nombre='Medida',senales=['y:Salida'])]
    m.documento.solver.update(tiempo_final=.02,paso_max=.001,adaptativo=0)
    assert paneles_documento(m.documento)[0]['senales']==['y:Salida']

    def ventana(n):
        w=Ventana(directorio=tmp_path/n,recuperar=False)
        w._cerrar_sin_preguntar=True
        qtbot.addWidget(w)
        return w

    def simular(w):
        doc=w.sesion.raiz
        with Modelo(doc).compilar() as motor:
            res=motor.simular(**doc.solver)
        w.simulacion.documento=doc
        w.simulacion.resultados=[('Simulación',res)]
        w.simulacion.mostrar()
        scope=w.simulacion.ventanas[-1]
        assert not scope.faltantes
        assert len(scope.trazas)==2
        assert [float(y[-1]) for _,_,y,_ in scope.trazas]==[1,2]
        return scope

    w=ventana('primera')
    w.sesion.establecer(m.documento)
    id_dos,=w.sesion.pegar(w.sesion.copiar([id_uno]))
    assert [p['senales'] for p in paneles_documento(w.sesion.raiz)]==[['y:Celda1.Salida'],['y:Celda2.Salida']]
    w.sesion.propiedad(id_dos,'nombre','CeldaCopia')
    w.sesion.navegar([id_dos])
    w.sesion.editar('Ajustar copia',lambda d:d.componentes[0].parametros.update(valor=2))
    w.sesion.navegar([])
    o=simular(w)
    o.mover_cursor(0,.003)
    o.mover_cursor(1,.017)
    o.guardar_config()
    ruta=tmp_path/'celdas.kapsim'
    assert w.guardar_en(ruta)
    w.close()

    guardado=abrir(ruta)
    assert not guardado.documento.osciloscopios
    for celda in ('Celda1','CeldaCopia'):
        p,=guardado.subsistema(celda).documento.osciloscopios
        assert p['senales']==['y:Salida'] and p['cursores']==[.003,.017]
        assert '_origen_panel' not in p
    w=ventana('reabierta')
    assert w.abrir_archivo(ruta,confirmar=False)
    o=simular(w)
    assert [p['senales'] for p in o.paneles]==[['y:Celda1.Salida'],['y:CeldaCopia.Salida']]
    w.close()


def test_auditoria_15_unidades_pll_en_resultados_flujo_npz_y_medidas(qtbot,tmp_path):
    m=Modelo()
    m.agregar('V','Bus',valor=1)
    m.agregar('R','Carga')
    m.conectar('Bus.p','Carga.p').conectar('Bus.n','Carga.n')
    m.etiqueta('g','Bus.n',referencia=True)
    m.variables['salida_omega']=1
    for fase,nombre in enumerate(('A','B','C')):
        m.agregar('constante',nombre,onda='seno_pico',valor=230,frecuencia=50,fase=-fase*2*np.pi/3)
    for nombre,indice in [('Angulo',0),('Omega','salida_omega')]:
        m.agregar('pll',nombre,indice=indice)
        for i,origen in enumerate(('A','B','C')):
            m.conectar(origen+'.y',f'{nombre}.u{i}')
    m.documento.solver.update(tiempo_final=.002,paso_max=.0001,adaptativo=0)
    esperadas={'y:Angulo':'rad','y:Omega':'rad/s'}
    with m.compilar() as motor:
        directa=motor.simular(**m.documento.solver)
        motor.iniciar(**m.documento.solver)
        incremental=motor.avanzar(.001)
    with Gestor(tmp_path/'flujo') as g:
        id=g.crear(m.documento)
        final=g.esperar(id)
        parcial,_=g.parcial(id)
    ruta=tmp_path/'pll.npz'
    final.exportar(ruta)
    reabierto=Resultado.cargar(ruta)
    for res in (directa,incremental,parcial,final,reabierto):
        assert {n:res.unidades[n] for n in esperadas}==esperadas
    paneles=[dict(nombre='PLL',senales=list(esperadas))]
    o=Osciloscopio(reabierto,m.documento,paneles)
    qtbot.addWidget(o)
    o.show()
    o.tabs.setCurrentIndex(1)
    assert [o.panel_mediciones.tabla.item(i,1).text() for i in range(2)]==['rad','rad/s']
