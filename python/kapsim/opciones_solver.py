"""Contrato de opciones compartido por el documento y la ABI, sin cargar la DLL."""
from .validacion import INT_MAX, entero_abi, real_abi


CONTRATO_SOLVER = {
    'metodo': ('metodo', 0, 1),
    'adaptativo': ('entero', 0, 1),
    'rtol': ('positivo',),
    'atol_potencial': ('positivo',),
    'atol_flujo': ('positivo',),
    'atol_estado': ('positivo',),
    'paso_max': ('positivo',),
    'paso_min': ('positivo',),
    'tiempo_final': ('no negativo',),
    'tolerancia_evento': ('positivo',),
    'cache_max': ('entero', 0, 64),
    'pasos_max': ('entero', 1, INT_MAX),
    'newton_sin_reuso': ('booleano',),
    'newton_paso': ('entero', 1, 1_000_000),
    'newton_algebraico': ('entero', 1, 1_000_000),
    'newton_consistencia': ('entero', 1, 1_000_000),
    'newton_continuacion': ('entero', 0, 1_000_000),
}
NEWTON_POR_DEFECTO = {
    'newton_paso': 100,
    'newton_algebraico': 30,
    'newton_consistencia': 100,
    'newton_continuacion': 150,
}
METODOS = {'trapezoidal': 0, 'euler': 1}
# Los pasos omitidos usan los valores de ks_opciones_defecto.
PASO_MIN_DEFECTO, PASO_MAX_DEFECTO = 1e-13, 1e-4


def validar_opciones_solver(valores):
    """Comprueba las opciones suministradas y devuelve escalares normalizados."""
    normalizadas = {}
    for nombre, valor in valores.items():
        contrato = CONTRATO_SOLVER.get(nombre)
        if contrato is None:
            raise ValueError(f'Opción de solver desconocida: {nombre!r}')
        tipo, *rango = contrato
        campo = 'solver.' + nombre
        try:
            if tipo == 'metodo' and isinstance(valor, str):
                if valor not in METODOS:
                    raise ValueError('requiere trapezoidal o euler')
                normalizado = METODOS[valor]
            elif tipo in ('entero', 'metodo'):
                normalizado = entero_abi(valor, nombre, *rango)
            elif tipo == 'booleano':
                if type(valor) is not bool and (type(valor) is not int or valor not in (0, 1)):
                    raise ValueError('requiere bool o 0/1')
                normalizado = bool(valor)
            else:
                normalizado = real_abi(valor, campo)
                if normalizado < 0 or (tipo == 'positivo' and normalizado == 0):
                    raise ValueError(f'requiere un real {tipo}')
        except ValueError as exc:
            try:
                texto = repr(valor)
            except ValueError:
                texto = '<valor demasiado grande>'
            raise ValueError(f'{campo}={texto}: {exc}') from None
        normalizadas[nombre] = normalizado

    minimo = normalizadas.get('paso_min', PASO_MIN_DEFECTO)
    maximo = normalizadas.get('paso_max', PASO_MAX_DEFECTO)
    if minimo > maximo:
        raise ValueError(f'solver.paso_min={minimo!r} supera solver.paso_max={maximo!r}')
    return normalizadas
