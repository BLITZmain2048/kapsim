"""Ventanas rodantes de los trabajos que emiten filas confirmadas."""
from dataclasses import dataclass

import numpy as np

from ..resultado import Resultado


def etiquetas_unicas(etiquetas):
    """Conserva las etiquetas de usuario e identifica valores repetidos."""
    usadas = set()
    salida = []
    for base in etiquetas:
        etiqueta, ocurrencia = base, 1
        while etiqueta in usadas:
            ocurrencia += 1
            etiqueta = f'{base} ({ocurrencia})'
        usadas.add(etiqueta)
        salida.append(etiqueta)
    return salida


@dataclass
class _Serie:
    id: str
    etiqueta: str
    documento: object
    cursor: int = 0
    resultado: Resultado = None


class FlujoOsciloscopio:
    """Retiene hasta 100.000 filas por serie y 200.000 en todo el barrido."""

    def __init__(self, gestor, ids, etiquetas, documentos):
        self.gestor = gestor
        self.series = [_Serie(*x) for x in zip(ids,etiquetas,documentos)]
        self.max_filas = min(100000,200000//len(self.series))

    def actualizar(self, estados):
        """Devuelve todas las series visibles si alguna incorporó muestras."""
        cambio = False
        for serie,estado in zip(self.series,estados):
            hasta = estado.get('filas_disponibles',0)
            if hasta <= serie.cursor:
                continue
            desde = max(serie.cursor, hasta-self.max_filas)
            previo = serie.resultado
            # Si el productor dejó atrás toda la ventana retomamos su cola.
            if previo is not None and desde == serie.cursor:
                sobrantes = max(0,self.max_filas-(hasta-desde))
                bloques = [previo.datos[-sobrantes:]] if sobrantes else []
            else:
                bloques = []
            ultimo = None
            while desde < hasta:
                parcial, siguiente = self.gestor.parcial(serie.id,desde,min(8192,hasta-desde))
                if parcial is None:
                    break
                bloques.append(parcial.datos)
                ultimo = parcial
                desde = siguiente
            if ultimo is not None:
                serie.cursor = desde
                serie.resultado = (Resultado(datos=np.concatenate(bloques),nombres=ultimo.nombres,unidades=ultimo.unidades)
                                   if len(bloques)>1 else ultimo)
                serie.resultado.documento = serie.documento
                cambio = True
        if cambio:
            return [(s.etiqueta,s.resultado) for s in self.series if s.resultado is not None]
        return None

    @property
    def recortado(self):
        return any(s.cursor>self.max_filas for s in self.series)
