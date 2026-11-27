"""Regenera documentación y enum del esquema JSON desde el catálogo."""
from pathlib import Path
import sys
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'python'))
from kapsim.catalogo import generar_documentacion,actualizar_esquema
generar_documentacion(R/'docs/CATALOGO.md');actualizar_esquema(R/'python/kapsim/modelo/esquema_v2.json')
