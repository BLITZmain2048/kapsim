"""Pestañas de mediciones, armónicos y representación XY."""
import json
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QGridLayout, QHeaderView,
    QHBoxLayout, QLabel, QLineEdit, QMenu, QPlainTextEdit, QPushButton, QSpinBox,
    QSplitter, QToolButton, QVBoxLayout, QWidget,
)

from ..analisis import (
    PLANTILLAS, avisos_armonicos, comparar_ieee519, comparar_norma, medir,
    plantilla_armonica, thd,
)
from .osciloscopio_util import (
    crear_tabla, csv_filas, escribir_tabla, fijar_datos, fondo, indices_minmax,
    intervalo, numero, pluma, tema_plot, tema_tabla, unidad,
)


def selector(opciones):
    combo = QComboBox()
    for k, texto in opciones:
        combo.addItem(texto, k)
    return combo


def actualizar_selector(combo, entradas, predeterminado=0):
    clave = combo.currentData()
    previo = combo.blockSignals(True)
    combo.clear()
    for k, traza in entradas:
        combo.addItem(traza[0], k)
    i = buscar_clave(combo, clave)
    combo.setCurrentIndex(i if i >= 0 else min(predeterminado, combo.count()-1))
    combo.blockSignals(previo)


def buscar_clave(combo, clave):
    """Compara tuplas en Python. QVariant no las equipara en findData()."""
    return next((i for i in range(combo.count()) if combo.itemData(i)==clave),-1)


def elegir_csv(widget, ruta, archivo):
    if isinstance(ruta, (str, Path)):
        return ruta
    return QFileDialog.getSaveFileName(widget, 'Exportar tabla', archivo, 'CSV (*.csv)')[0]


MEDICIONES = (
    ('media', 'Media'), ('rms', 'RMS'), ('min', 'Mín.'), ('max', 'Máx.'),
    ('pico', 'Pico abs.'), ('pico_a_pico', 'Pico a pico'), ('cresta', 'Cresta'),
    ('rizado_pct', 'Rizado RMS [%]'), ('rizado_pp_pct', 'Rizado p-p [%]'),
    ('frecuencia', 'Cruces [Hz]'),
)


class PanelMediciones(QWidget):
    def __init__(self, scope):
        super().__init__()
        self.scope = scope
        self.configuracion = {}
        layout = QVBoxLayout(self)
        barra = QHBoxLayout()
        layout.addLayout(barra)
        self.resumen = QLabel()
        layout.addWidget(self.resumen)
        vistas = QSplitter(Qt.Vertical)
        layout.addWidget(vistas, 1)
        self.grafica = pg.PlotWidget()
        self.plot = self.grafica.getPlotItem()
        self.plot.setLabel('bottom','Tiempo',units='s')
        self.plot.showGrid(x=True,y=True,alpha=.15)
        self.plot.getViewBox().setMouseEnabled(x=False,y=False)
        self.curva = self.plot.plot([],[],connect='all',antialias=True)
        self.curva.curve.setSegmentedLineMode('off')
        self.tabla = crear_tabla()
        vistas.addWidget(self.grafica)
        vistas.addWidget(self.tabla)
        vistas.setSizes([290,200])
        self.ventana = selector((('visible', 'Ventana visible'), ('cursores', 'Entre cursores')))
        self.traza = QComboBox()
        self.opciones = QToolButton()
        self.opciones.setText('Configurar traza')
        self.opciones.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.opciones)
        self.opciones.setMenu(menu)
        self.acciones = {}
        for clave, nombre in (('mostrar', 'Mostrar en tabla'), *MEDICIONES):
            accion = menu.addAction(nombre)
            accion.setCheckable(True)
            accion.toggled.connect(self._configurar)
            self.acciones[clave] = accion
        exportar = QPushButton('Exportar CSV')
        exportar.clicked.connect(self.exportar)
        barra.addWidget(self.ventana)
        barra.addWidget(self.traza, 1)
        barra.addWidget(self.opciones)
        barra.addWidget(exportar)
        self.traza.currentIndexChanged.connect(self._seleccionar)
        self.ventana.currentIndexChanged.connect(self.refrescar)

    def fuentes(self, entradas):
        actualizar_selector(self.traza, entradas)
        self._menu()

    def _claves(self, clave):
        return self.configuracion.setdefault(clave, {'mostrar', *(k for k, _ in MEDICIONES)})

    def _menu(self):
        clave = self.traza.currentData()
        self.opciones.setEnabled(clave is not None)
        for nombre, accion in self.acciones.items():
            previo = accion.blockSignals(True)
            accion.setChecked(clave is not None and nombre in self._claves(clave))
            accion.blockSignals(previo)

    def _seleccionar(self):
        self._menu()
        self._vista_previa(*self.scope.limites(self.ventana.currentData()))

    def _configurar(self):
        clave = self.traza.currentData()
        self.configuracion[clave] = {k for k, a in self.acciones.items() if a.isChecked()}
        self.refrescar()

    def _medir(self):
        a,b = self.scope.limites(self.ventana.currentData())
        entradas = [(traza, self._claves(k)) for k,traza in self.scope.entradas()
                    if 'mostrar' in self._claves(k)]
        metricas = [(k,n) for k,n in MEDICIONES if any(k in cfg for _,cfg in entradas)]
        columnas = ['Traza','Unidad','Inicio [s]','Fin [s]',*(n for _,n in metricas)]
        filas = []
        for (nombre,t,y,u), claves in entradas:
            inicio, fin = max(a,t[0]), min(b,t[-1])
            valores = {}
            if fin > inicio:
                s = intervalo(t, inicio, fin)
                valores = medir(t[s], y[s], inicio, fin, con_frecuencia='frecuencia' in claves)
            else:
                inicio = fin = None
            filas.append([nombre, unidad(u), inicio, fin,
                          *(valores.get(k) if k in claves else None for k,_ in metricas)])
        return columnas, filas

    def refrescar(self, *_):
        a,b = self.scope.limites(self.ventana.currentData())
        self.resumen.setText(f'{numero(a)} a {numero(b)} s · muestras originales')
        escribir_tabla(self.tabla, *self._medir())
        self._vista_previa(a,b)

    def _vista_previa(self,a,b):
        entrada = dict(self.scope.entradas()).get(self.traza.currentData())
        if entrada is None or b<=a:
            self.curva.setData([],[])
            self.plot.setTitle(None)
            return
        nombre,t,y,u = entrada
        if a>t[-1] or b<t[0]:
            self.curva.setData([],[])
            self.plot.setTitle(None)
            return
        s = intervalo(t,a,b)
        idx = indices_minmax(t[s],y[s])
        fijar_datos(self.curva,t[s][idx],y[s][idx])
        self.plot.setXRange(a,b,padding=0)
        self.plot.setLabel('left',units=unidad(u))
        tema_plot(self.plot,self.scope.oscuro,nombre.rsplit(' [',1)[0])

    def exportar(self, ruta=None):
        ruta = elegir_csv(self, ruta, 'mediciones.csv')
        if ruta:
            csv_filas(ruta, *self._medir())

    def tema(self, oscuro):
        self.grafica.setBackground(fondo(oscuro))
        self.curva.setPen(pluma(0,oscuro))
        tema_plot(self.plot,oscuro)
        tema_tabla(self.tabla,oscuro)


class PanelEspectro(QWidget):
    def __init__(self, scope):
        super().__init__()
        self.scope = scope
        self.resultado = None
        self.limites = ([], None, None, None)
        self.norma = None
        self.pulsos = 6
        layout = QVBoxLayout(self)
        campos = QGridLayout()
        layout.addLayout(campos)
        self.traza = QComboBox()
        self.ventana_t = selector((('visible','Ventana visible'),('cursores','Entre cursores')))
        self.f0 = QLineEdit('50')
        self.f0.setMaximumWidth(75)
        self.il = QLineEdit()
        self.il.setPlaceholderText('Opcional')
        self.il.setMaximumWidth(95)
        self.orden = QSpinBox()
        self.orden.setRange(2,50)
        self.orden.setValue(50)
        self.sincronizar = QCheckBox('Sincronizar')
        self.sincronizar.setChecked(True)
        self.ciclos = QSpinBox()
        self.ciclos.setRange(0,1000000)
        self.ciclos.setSpecialValueText('Auto')
        self.ventana = selector((('rectangular','Rectangular'),('hann','Hann'),('flat-top','Flat-top')))
        self.grupo = selector((('bin','Bin armónico'),('subgrupo','Subgrupo IEC'),('grupo','Grupo IEC')))
        self.unidad = selector((('rms','RMS'),('pico','Pico'),('pct','% de fundamental'),
                                ('intergrupo_rms','Interarmónicos IEC'),
                                ('intersubgrupo_rms','Subgrupos interarmónicos IEC')))
        self.unidad.currentIndexChanged.connect(self._presentar)
        calcular = QPushButton('Calcular')
        calcular.clicked.connect(self.calcular)
        ieee = QPushButton('Límites armónicos…')
        ieee.clicked.connect(self.editar_limites)
        exportar = QPushButton('Exportar CSV')
        exportar.clicked.connect(self.exportar)
        campos.addWidget(QLabel('Traza'),0,0)
        campos.addWidget(self.traza,0,1,1,5)
        campos.addWidget(self.ventana_t,0,6,1,2)
        campos.addWidget(calcular,0,8,1,2)
        for col,(texto, widget) in enumerate((('f₀ [Hz]',self.f0),('Orden máximo',self.orden),
                                             ('I_L [A RMS]',self.il),('Ventana FFT',self.ventana),
                                             ('Agrupación',self.grupo))):
            campos.addWidget(QLabel(texto),1,2*col)
            campos.addWidget(widget,1,2*col+1)
        campos.addWidget(self.sincronizar,2,0,1,2)
        campos.addWidget(QLabel('Ciclos'),2,2)
        campos.addWidget(self.ciclos,2,3)
        campos.addWidget(self.unidad,2,4,1,2)
        campos.addWidget(ieee,2,6,1,2)
        campos.addWidget(exportar,2,8,1,2)
        self.grupo.currentIndexChanged.connect(self._configurar_iec)
        self.sincronizar.toggled.connect(self.ciclos.setEnabled)
        self.resumen = QLabel('Elija una traza y pulse Calcular.')
        self.resumen.setWordWrap(True)
        layout.addWidget(self.resumen)
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        self.aviso.hide()
        layout.addWidget(self.aviso)
        separador = QSplitter(Qt.Vertical)
        self.grafica = pg.PlotWidget()
        self.plot = self.grafica.getPlotItem()
        self.plot.showGrid(x=False,y=True,alpha=.16)
        self.tabla = crear_tabla()
        separador.addWidget(self.grafica)
        separador.addWidget(self.tabla)
        separador.setSizes([275,210])
        layout.addWidget(separador,1)

    def fuentes(self, entradas):
        actualizar_selector(self.traza, entradas)

    def _configurar_iec(self):
        iec = self.grupo.currentData() != 'bin'
        if iec:
            self.sincronizar.setChecked(True)
            self.ventana.setCurrentIndex(0)
            self.ciclos.setValue(0)
        self.sincronizar.setEnabled(not iec)
        self.ventana.setEnabled(not iec)
        self.ciclos.setEnabled(not iec and self.sincronizar.isChecked())

    def calcular(self):
        try:
            nombre,t,y,u = dict(self.scope.entradas())[self.traza.currentData()]
            a,b = self.scope.limites(self.ventana_t.currentData())
            s = intervalo(t,a,b)
            il = float(self.il.text().replace(',','.')) if self.il.text().strip() else None
            if il is not None and u != 'A':
                raise ValueError('I_L se usa con trazas de corriente en A.')
            self.resultado = thd(t[s],y[s], f0=float(self.f0.text().replace(',','.')), orden=self.orden.value(),
                                 inicio=a, fin=b, ventana=self.ventana.currentData(),
                                 sincronizar=self.sincronizar.isChecked(),
                                 ciclos=self.ciclos.value() or None, il=il,
                                 agrupacion=self.grupo.currentData())
            self.fuente = (nombre, u)
        except (KeyError, ValueError, OverflowError) as error:
            self.resultado = None
            self.plot.clear()
            self.plot.setTitle(None)
            escribir_tabla(self.tabla, [], [])
            self.resumen.setText('Seleccione una traza disponible.' if isinstance(error, KeyError) else str(error))
            self.aviso.hide()
            return
        self._presentar()

    def editar_limites(self):
        dialogo = QDialog(self)
        dialogo.setWindowTitle('Límites armónicos')
        dialogo.resize(810, 600)
        layout = QVBoxLayout(dialogo)
        norma = selector([(None, 'Personalizada'), *PLANTILLAS.items()])
        norma.setCurrentIndex(norma.findData(self.norma))
        layout.addWidget(norma)
        filas, kv, relacion, v_ref = self.limites
        nivel = QLineEdit('' if kv is None else str(kv))
        ratio = QLineEdit('' if relacion is None else str(relacion))
        referencia = QLineEdit('' if v_ref is None else str(v_ref))
        pulsos = QSpinBox()
        pulsos.setRange(1, 10000)
        pulsos.setValue(self.pulsos)
        pulsos.setToolTip('Factor para corriente NTSyCS cuando q supera 6.')
        entradas = QHBoxLayout()
        for texto, campo in [('PCC [kV]', nivel), ('V_ref [V RMS]', referencia),
                             ('I_SC/I_L', ratio), ('Pulsos q', pulsos)]:
            entradas.addWidget(QLabel(texto))
            entradas.addWidget(campo)
        layout.addLayout(entradas)
        nota = QLabel()
        nota.setWordWrap(True)
        layout.addWidget(nota)
        editor = QPlainTextEdit(json.dumps(filas, ensure_ascii=False, indent=2))
        layout.addWidget(editor, 1)
        vista = crear_tabla()
        layout.addWidget(vista, 1)
        tema_tabla(vista, self.scope.oscuro)
        vista.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        cargar = QPushButton('Cargar JSON…')
        layout.addWidget(cargar)
        error = QLabel()
        error.setWordWrap(True)
        layout.addWidget(error)
        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        layout.addWidget(botones)

        def valor(campo):
            return float(campo.text().replace(',', '.')) if campo.text().strip() else None

        def actualizar():
            id_norma = norma.currentData()
            personalizada = id_norma is None
            editor.setVisible(personalizada)
            cargar.setVisible(personalizada)
            vista.setVisible(not personalizada)
            pulsos.setEnabled(id_norma == 'NTSyCS-CL-2020')
            referencia.setEnabled(id_norma != 'IEEE519-2022' and not ratio.text().strip())
            error.clear()
            if personalizada:
                nota.setText('Edite las filas de la tabla. Deje I_SC/I_L vacío para tensión.')
                return
            avisos = avisos_armonicos(id_norma)
            nota.setText('Verificar · ' + ' '.join(avisos))
            cols = ['Orden', 'Límite [%]', 'Observación']
            try:
                p = plantilla_armonica(id_norma, nivel_kv=valor(nivel),
                                       relacion_isc_il=valor(ratio), pulsos=pulsos.value())
                datos = [[h, c['limite_pct'], c['motivo']] for h, c in p['ordenes'].items()]
                datos.append([p['indicador'], p['total_pct'], p['motivo_total']])
            except ValueError as exc:
                datos = []
                error.setText(str(exc))
            escribir_tabla(vista, cols, datos)

        def leer():
            ruta = QFileDialog.getOpenFileName(dialogo, 'Cargar tabla personalizada', '', 'JSON (*.json)')[0]
            if ruta:
                try:
                    editor.setPlainText(Path(ruta).read_text(encoding='utf-8-sig'))
                except OSError as exc:
                    error.setText(str(exc))

        def aceptar():
            try:
                tabla = json.loads(editor.toPlainText())
                if not isinstance(tabla, list) or any(not isinstance(f, dict) for f in tabla):
                    raise ValueError('Use una lista JSON de filas para Personalizada.')
                tension, razon, v_nominal = valor(nivel), valor(ratio), valor(referencia)
                id_norma = norma.currentData()
                if id_norma:
                    plantilla_armonica(id_norma, nivel_kv=tension, relacion_isc_il=razon,
                                      pulsos=pulsos.value())
                elif tabla and (tension is None or not np.isfinite(tension) or tension <= 0):
                    raise ValueError('Indique el nivel positivo del PCC.')
                if razon is not None and (not np.isfinite(razon) or razon <= 0):
                    raise ValueError('I_SC/I_L debe ser positiva.')
                if (tabla or id_norma) and razon is None and id_norma != 'IEEE519-2022':
                    if v_nominal is None or not np.isfinite(v_nominal) or v_nominal <= 0:
                        raise ValueError('Para tensión indique V_ref positiva en V RMS.')
            except (ValueError, TypeError, OverflowError) as exc:
                error.setText(str(exc))
                return
            self.limites = tabla, tension, razon, v_nominal
            self.norma = id_norma
            self.pulsos = pulsos.value()
            dialogo.accept()
            self._presentar()

        norma.currentIndexChanged.connect(actualizar)
        for campo in (nivel, ratio):
            campo.textChanged.connect(actualizar)
        pulsos.valueChanged.connect(actualizar)
        cargar.clicked.connect(leer)
        botones.accepted.connect(aceptar)
        botones.rejected.connect(dialogo.reject)
        actualizar()
        dialogo.exec()

    def _filas(self):
        r = self.resultado
        tabla,kv,relacion,v_ref = self.limites
        activa = bool(tabla) or self.norma is not None
        u = self.fuente[1]
        modo = self.unidad.currentData()
        if modo in ('intergrupo_rms', 'intersubgrupo_rms') and r['iec'] is not None:
            encabezado = ['Intervalo','Desde [Hz]','Hasta [Hz]',f'RMS [{unidad(u)}]']
            filas = [[f'{h-1}–{h}', f-r['espectro']['f0'], f, x]
                     for h,f,x in zip(r['orden'], r['hz'],r['iec'][modo])]
            return encabezado, filas, None
        evaluacion, error = {}, None
        if activa and kv is not None:
            try:
                if (relacion is None and u != 'V') or (relacion is not None and u != 'A'):
                    raise ValueError('La tabla requiere una traza en V para tensión o en A para corriente.')
                if self.norma is None:
                    valores = comparar_ieee519(r, tabla, nivel_kv=kv, relacion_isc_il=relacion, v_ref=v_ref)
                else:
                    resultado = comparar_norma(r, self.norma, nivel_kv=kv, relacion_isc_il=relacion,
                                              v_ref=v_ref, pulsos=self.pulsos)
                    valores = resultado['evaluacion']
                    total = resultado['total']
                    error = (f"{resultado['nombre']} · {resultado['indicador']} en esta ventana: "
                             f"{numero(total['valor_pct'])} % / {numero(total['limite_pct'])} % · "
                             f"{total['estado']}. {total['motivo']} "
                             f"Evaluación estadística: {resultado['evaluacion_estadistica']['motivo']}")
                    if self.norma == 'NTSyCS-CL-2020':
                        error += ' ' + resultado['estadistica']
                evaluacion = {x['orden']:x for x in valores}
            except (KeyError, ValueError, TypeError) as exc:
                error = f'Límites armónicos: {exc}'
        columnas = ['Orden','Frecuencia [Hz]',f'RMS [{unidad(u)}]',f'Pico [{unidad(u)}]','% fundamental']
        if activa:
            columnas += ['% I_L' if relacion is not None else '% V₁' if self.norma == 'IEEE519-2022' else '% V_ref',
                         'Límite [%]', 'Evaluación de ventana']
        filas = []
        for j,(h,hz,rms) in enumerate(zip(r['orden'],r['hz'],r['rms'])):
            pct = r['pct_fundamental']
            pico = r['pico']
            fila = [h,hz,rms,None if pico is None else pico[j],None if pct is None else pct[j]]
            if activa:
                estado = evaluacion.get(h,{})
                detalle = estado.get('estado', '—')
                if estado.get('motivo'):
                    detalle += ' · ' + estado['motivo']
                fila += [estado.get('valor_pct'), estado.get('limite_pct'), detalle]
            filas.append(fila)
        return columnas, filas, error

    def _presentar(self, *_):
        r = self.resultado
        if r is None:
            return
        e = r['espectro']
        opciones = self.unidad.model()
        opciones.item(1).setEnabled(r['pico'] is not None)
        opciones.item(2).setEnabled(r['pct_fundamental'] is not None)
        for j in (3,4):
            opciones.item(j).setEnabled(r['iec'] is not None)
        if not opciones.item(self.unidad.currentIndex()).isEnabled():
            anterior = self.unidad.blockSignals(True)
            self.unidad.setCurrentIndex(0)
            self.unidad.blockSignals(anterior)
        modo = self.unidad.currentData()
        u = unidad(self.fuente[1])
        self.plot.clear()
        x = r['orden']
        agrupado = modo in ('intergrupo_rms','intersubgrupo_rms')
        if agrupado:
            x = x-.5
            y = r['iec'][modo]
        else:
            y = r['pct_fundamental'] if modo == 'pct' else r[modo]
        color = pluma(0,self.scope.oscuro).color()
        self.plot.addItem(pg.BarGraphItem(x=x, height=y, width=.72, pen=None, brush=color))
        self.plot.setLabel('bottom','Intervalo entre armónicos' if agrupado else 'Orden armónico')
        self.plot.setLabel('left', {'pico':'Pico','pct':'Fundamental [%]'}.get(modo,'RMS'),
                           units='' if modo == 'pct' else u)
        self.plot.setXRange(0,len(x)+.75,padding=0)
        self.plot.setYRange(0,max(np.max(y)*1.12,1e-12),padding=0)
        tema_plot(self.plot, self.scope.oscuro, self.fuente[0])
        self.resumen.setText(f"THD_F {numero(r['thd_f'])} %   "
                            f"THD_R {numero(r['thd_r'])} %   TDD {numero(r['tdd'])} %\n"
                            f"{numero(e['inicio'])} a {numero(e['fin'])} s · f₀ {numero(e['f0'])} Hz · "
                            f"Δf {numero(e['resolucion_hz'])} Hz · {e['ventana']} · {r['agrupacion']}")
        columnas, filas, error = self._filas()
        escribir_tabla(self.tabla, columnas, filas)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        avisos = [*e['advertencias']]
        if self.norma:
            avisos += ['Verificar · ' + x for x in avisos_armonicos(self.norma)]
        if error:
            avisos.append(error)
        elif self.limites[0]:
            avisos.append(f"Evaluación por {r['agrupacion_ieee']} en esta ventana. "
                          'Compare con la estadística del PCC para una evaluación formal.')
        self.aviso.setText(' '.join(avisos))
        self.aviso.setVisible(bool(avisos))

    def exportar(self, ruta=None):
        if self.resultado is not None:
            ruta = elegir_csv(self,ruta,'armonicos.csv')
            if ruta:
                r = self.resultado
                e = r['espectro']
                cols,filas,_ = self._filas()
                _,kv,relacion,v_ref = self.limites
                meta = [self.fuente[0],e['inicio'],e['fin'],e['f0'],e['ventana'],r['agrupacion'],
                        r['thd_f'],r['thd_r'],r['tdd'],r['il'],kv,v_ref,relacion]
                csv_filas(ruta,['Traza','Inicio [s]','Fin [s]','f0 [Hz]','Ventana','Agrupación',
                              'THD_F [%]','THD_R [%]','TDD [%]','I_L [A RMS]',
                              'PCC [kV]','V_ref [V RMS]','I_SC/I_L',*cols],
                          ([*meta,*fila] for fila in filas))

    def tema(self, oscuro):
        self.grafica.setBackground(fondo(oscuro))
        tema_plot(self.plot, oscuro)
        tema_tabla(self.tabla,oscuro)
        self._presentar()


class PanelXY(QWidget):
    def __init__(self, scope):
        super().__init__()
        self.scope = scope
        self.x,self.y = QComboBox(),QComboBox()
        self.ventana = selector((('visible','Ventana visible'),('cursores','Entre cursores'),('todo','Registro completo')))
        self.ayuda = QLabel('Seleccione dos señales de la misma corrida.')
        layout = QVBoxLayout(self)
        barra = QHBoxLayout()
        layout.addLayout(barra)
        for texto,widget in [('X',self.x),('Y',self.y)]:
            barra.addWidget(QLabel(texto))
            barra.addWidget(widget,1)
        barra.addWidget(self.ventana)
        layout.addWidget(self.ayuda)
        self.grafica = pg.PlotWidget()
        self.plot = self.grafica.getPlotItem()
        self.plot.showGrid(x=True,y=True,alpha=.16)
        self.curva = self.plot.plot([],[],connect='all',antialias=True)
        self.curva.curve.setSegmentedLineMode('off')
        layout.addWidget(self.grafica,1)
        for combo in (self.x,self.y,self.ventana):
            combo.currentIndexChanged.connect(self.refrescar)

    def fuentes(self, entradas):
        actualizar_selector(self.x,entradas)
        actualizar_selector(self.y,entradas,1)

    def refrescar(self, *_):
        entradas = dict(self.scope.entradas())
        kx,ky = self.x.currentData(),self.y.currentData()
        if kx not in entradas or ky not in entradas or kx[0] != ky[0]:
            self.curva.setData([],[])
            self.ayuda.setText('Seleccione dos señales de la misma corrida.')
            return
        nx,t,x,ux = entradas[kx]
        ny,_,y,uy = entradas[ky]
        a,b = (t[0],t[-1]) if self.ventana.currentData() == 'todo' else self.scope.limites(self.ventana.currentData())
        s = slice(np.searchsorted(t,a,'left'),np.searchsorted(t,b,'right'))
        idx = indices_minmax(t[s],x[s],y[s],presupuesto=4000)
        fijar_datos(self.curva,x[s][idx],y[s][idx])
        self.plot.setLabel('bottom', nx.rsplit(' [',1)[0], units=unidad(ux))
        self.plot.setLabel('left', ny.rsplit(' [',1)[0], units=unidad(uy))
        self.ayuda.setText(f'{numero(a)} a {numero(b)} s · trayectoria en orden temporal')

    def tema(self, oscuro):
        self.grafica.setBackground(fondo(oscuro))
        self.curva.setPen(pluma(0,oscuro))
        tema_plot(self.plot,oscuro)
