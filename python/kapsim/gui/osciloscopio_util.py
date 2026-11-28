"""Dibujo reducido y estilo de gráficos del osciloscopio."""
import csv
from io import StringIO
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

# Variantes Okabe–Ito ajustadas al fondo. Las muestras de línea repiten el patrón de la curva.
CLAROS = ('#005C93', '#A64D00', '#007E63', '#934775', '#734CB3', '#746000')
OSCUROS = ('#58B9F5', '#FFAB52', '#51CDA8', '#E68DBD', '#BC9AFF', '#EED564')
PATRONES = (Qt.SolidLine, Qt.DashLine, Qt.DotLine, Qt.DashDotLine)


def pluma(indice, oscuro, fantasma=False):
    color = pg.mkColor((OSCUROS if oscuro else CLAROS)[indice % len(CLAROS)])
    if fantasma:
        color.setAlpha(140)
    estilo = Qt.DashLine if fantasma else PATRONES[(indice//len(CLAROS)) % len(PATRONES)]
    return pg.mkPen(color, width=1.4, style=estilo)


def tema_plot(plot, oscuro, titulo=None):
    texto = '#E5EDF7' if oscuro else '#24334A'
    eje = '#7689A3' if oscuro else '#657891'
    for nombre in ('left', 'bottom'):
        axis = plot.getAxis(nombre)
        axis.setTextPen(texto)
        axis.setPen(eje)
    if titulo:
        plot.setTitle(escape(titulo), color=texto, size='11pt')


def fondo(oscuro):
    return '#111827' if oscuro else '#FFFFFF'


def unidad(u):
    return 'N·m' if u == 'Nm' else u


def intervalo(t, a, b):
    """Incluye una vecina a cada lado para dibujar hasta el borde visible."""
    i = max(0, int(np.searchsorted(t, a, side='left'))-1)
    j = min(len(t), int(np.searchsorted(t, b, side='right'))+1)
    return slice(i, j)


def interpolar(t,y,instantes):
    """Interpola pocos puntos sin copiar las columnas completas del resultado."""
    k = np.searchsorted(t,instantes,side='right')
    i = (k-1).clip(0,len(t)-1)
    j = k.clip(0,len(t)-1)
    dt = t[j]-t[i]
    f = np.divide(instantes-t[i],dt,out=np.zeros_like(dt),where=dt!=0)
    return y[i]+f*(y[j]-y[i])


def indices_minmax(t, *canales, presupuesto=2400):
    """Min/max en cubetas consecutivas y unión ordenada de caras coincidentes."""
    n = len(t)
    if n <= presupuesto:
        return np.arange(n)
    cubetas = max(1, presupuesto // (2*len(canales)))
    bloque = (n + cubetas - 1) // cubetas
    completos = n // bloque
    corte = completos*bloque
    base = np.arange(completos)*bloque
    indices = [np.array([0, n-1])]
    for x in canales:
        a = x[:corte].reshape(completos, bloque)
        indices.extend((base+a.argmin(axis=1), base+a.argmax(axis=1)))
        if corte < n:
            indices.append(corte+np.array([x[corte:].argmin(), x[corte:].argmax()]))
    caras = np.flatnonzero(t[1:] == t[:-1])
    indices.extend((caras, caras+1))
    return np.unique(np.concatenate(indices))


def fijar_datos(curva,x,y):
    """Rasteriza los recorridos largos con segmentos contiguos de Qt."""
    # Trazos muy plegados encarecen el contorno de un QPainterPath con pluma
    # gruesa. drawLines conserva los mismos vértices y solapa sus extremos.
    denso = len(x)>=256 and any(np.sum(abs(np.diff(z)))>64*np.ptp(z) for z in (x,y))
    modo = 'on' if denso else 'off'
    if curva.curve.opts['segmentedLineMode'] != modo:
        curva.curve.setSegmentedLineMode(modo)
    curva.setData(x,y,connect='all',antialias=not denso)


def crear_tabla():
    tabla = QTableWidget()
    tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
    tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
    tabla.setAlternatingRowColors(True)
    tabla.verticalHeader().hide()
    return tabla


def tema_tabla(tabla, oscuro):
    base, alterna, borde, texto = (
        ('#172335','#1D2B40','#34445D','#E5EDF7') if oscuro else
        ('#FFFFFF','#F1F5FA','#D5DFED','#24334A')
    )
    tabla.setStyleSheet(f"""
        QTableWidget {{
            background: {base}; alternate-background-color: {alterna}; gridline-color: {borde};
            color: {texto}; selection-background-color: #167E87; selection-color: white;
        }}
        QHeaderView::section {{
            background: {alterna}; color: {texto}; border: 0; border-bottom: 1px solid {borde};
            border-right: 1px solid {borde}; padding: 4px 6px;
        }}
    """)


def escribir_tabla(tabla, columnas, filas):
    tabla.setUpdatesEnabled(False)
    try:
        tabla.clear()
        tabla.setColumnCount(len(columnas))
        tabla.setHorizontalHeaderLabels(columnas)
        tabla.setRowCount(len(filas))
        for i, fila in enumerate(filas):
            for j, valor in enumerate(fila):
                item = QTableWidgetItem(numero(valor))
                if isinstance(valor, (float, int, np.number)):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                tabla.setItem(i, j, item)
        cabecera = tabla.horizontalHeader()
        cabecera.setSectionResizeMode(QHeaderView.ResizeToContents)
        cabecera.setStretchLastSection(False)
    finally:
        tabla.setUpdatesEnabled(True)


def numero(x):
    if x is None:
        return '—'
    return f'{x:.7g}' if isinstance(x, (float, np.floating)) else str(x)


def csv_filas(ruta, columnas, filas):
    with Path(ruta).open('w', encoding='utf-8', newline='') as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(columnas)
        escritor.writerows(filas)


def eventos_conmutacion(bitacora):
    """Tipos C99 1 (modo) y 3 (salida de control confirmada)."""
    if isinstance(bitacora, str):
        bitacora = csv.DictReader(StringIO(bitacora))
    agrupados = {}
    for evento in bitacora or ():
        try:
            t = float(evento['t'])
            if str(evento['tipo']) not in ('1', '3') or not np.isfinite(t):
                continue
            texto = f"{evento['componente']}: {evento['anterior']} → {evento['confirmado']}"
        except (KeyError, TypeError, ValueError):
            continue
        agrupados.setdefault(t, []).append(texto)
    return agrupados
