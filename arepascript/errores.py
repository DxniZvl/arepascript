"""Manejo de errores del compilador.

Todas las fases (léxica, sintáctica y semántica) reportan sus errores con la
misma clase `ErrorCompilacion`, que guarda la posición exacta (línea y
columna). El `Reportador` junta los errores y los muestra con la línea del
código fuente y una flechita (^) debajo del lugar del problema.
"""

import os
import sys


class ErrorCompilacion(Exception):
    """Un error encontrado al compilar, con su posición en el código fuente."""

    def __init__(self, fase, mensaje, linea, columna, largo=1, pista=None):
        super().__init__(mensaje)
        self.fase = fase          # "léxico", "sintáctico" o "semántico"
        self.mensaje = mensaje
        self.linea = linea
        self.columna = columna
        self.largo = max(1, largo)  # cuántos caracteres subrayar
        self.pista = pista        # sugerencia opcional para arreglarlo


class Advertencia(ErrorCompilacion):
    """Algo raro que no impide compilar (por ejemplo, una vaina sin usar)."""


class ErrorEjecucion(Exception):
    """Error que ocurre mientras el programa corre (en la máquina virtual)."""

    def __init__(self, mensaje, linea):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.linea = linea


class ErroresDeCompilacion(Exception):
    """Se lanza al final de una fase si encontró uno o más errores."""

    def __init__(self, errores):
        super().__init__(f"{len(errores)} error(es)")
        self.errores = errores


# ---------------------------------------------------------------- colores
def _usar_colores():
    if os.environ.get("NO_COLOR") or not hasattr(sys.stderr, "isatty"):
        return False
    if not sys.stderr.isatty():
        return False
    if os.name == "nt":
        os.system("")  # activa los colores ANSI en la consola de Windows
    return True


_COLOR = None


def _c(codigo, texto):
    global _COLOR
    if _COLOR is None:
        _COLOR = _usar_colores()
    return f"\033[{codigo}m{texto}\033[0m" if _COLOR else texto


class Reportador:
    """Formatea los errores mostrando la línea del código donde ocurrieron."""

    def __init__(self, fuente, nombre_archivo="<entrada>"):
        self.lineas = fuente.split("\n")
        self.nombre = nombre_archivo

    def formatear(self, e):
        es_adv = isinstance(e, Advertencia)
        tipo = "advertencia" if es_adv else f"error {e.fase}"
        color = "33;1" if es_adv else "31;1"
        cabecera = (f"{_c('1', f'{self.nombre}:{e.linea}:{e.columna}:')} "
                    f"{_c(color, tipo + ':')} {e.mensaje}")
        partes = [cabecera]
        if 1 <= e.linea <= len(self.lineas):
            texto = self.lineas[e.linea - 1].replace("\t", " ")
            num = str(e.linea)
            partes.append(f" {num:>4} | {texto}")
            largo = min(e.largo, max(1, len(texto) - e.columna + 1))
            subrayado = " " * (e.columna - 1) + "^" + "~" * (largo - 1)
            partes.append(f" {'':>4} | {_c('32;1', subrayado)}")
        if e.pista:
            partes.append(f" {'':>4} = {_c('36', 'pista:')} {e.pista}")
        return "\n".join(partes)

    def mostrar(self, errores, salida=None):
        salida = salida or sys.stderr
        for e in errores:
            print(self.formatear(e), file=salida)
            print(file=salida)
        n_err = sum(1 for e in errores if not isinstance(e, Advertencia))
        if n_err:
            print(_c("31;1", f"Compilación fallida: {n_err} error(es)."), file=salida)
