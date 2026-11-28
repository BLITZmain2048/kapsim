"""Análisis NumPy sobre muestras originales de KAPSIM, independiente de Qt."""
from .espectro import agrupar_iec, comparar_ieee519, fft, thd
from .limites import (
    PLANTILLAS, avisos_armonicos, comparar_norma, evaluar_semana_nts,
    fuentes_armonicas, plantilla_armonica,
)
from .mediciones import escalon, frecuencia, medir
from .potencias import potencia

__all__ = [
    'agrupar_iec', 'comparar_ieee519', 'escalon', 'fft', 'frecuencia', 'medir',
    'potencia', 'thd', 'PLANTILLAS', 'avisos_armonicos', 'comparar_norma',
    'evaluar_semana_nts', 'fuentes_armonicas', 'plantilla_armonica',
]
