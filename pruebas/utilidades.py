"""Funciones de ayuda para las pruebas."""

import io
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from arepascript import compilar                                  # noqa: E402
from arepascript.errores import ErroresDeCompilacion, ErrorEjecucion  # noqa: E402
from arepascript.maquina import ejecutar                          # noqa: E402


def errores_de(fuente):
    """Compila y devuelve la lista de errores (vacía si compila bien)."""
    try:
        compilar(fuente)
        return []
    except ErroresDeCompilacion as e:
        return e.errores


def correr_vm(fuente, entrada="", optimizado=True):
    """Compila y ejecuta en la máquina virtual. Devuelve lo que imprimió."""
    r = compilar(fuente, optimizado=optimizado)
    salida = io.StringIO()
    try:
        ejecutar(r.ir, io.StringIO(entrada), salida)
    except ErrorEjecucion as e:
        return salida.getvalue() + f"<<ERROR línea {e.linea}: {e.mensaje}>>"
    return salida.getvalue()
