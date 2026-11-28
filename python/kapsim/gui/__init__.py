"""Editor nativo Qt de KAPSIM; no importa ni inicia el motor numérico."""
# --- mejora/identidad ---
def principal(archivo=None):
    """Abre el editor, opcionalmente con un documento, y ejecuta el bucle Qt."""
    from ..diagnostico_gui import ejecutar_gui
    return ejecutar_gui(archivo)
# --- mejora/identidad ---
