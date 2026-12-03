"""Cómo se calcula cada operación de Arepascript.

Este archivo es la "fuente de la verdad" de las operaciones. Lo usan:
  * el análisis semántico, para calcular expresiones constantes (5 * 2 → 10);
  * el optimizador, para el plegado de constantes del código intermedio;
  * la máquina virtual, para ejecutar el código intermedio.

Las reglas copian las de C, para que la máquina virtual y el programa en C
generado den exactamente los mismos resultados:
  * la división entera corta hacia cero (7 / 2 = 3, -7 / 2 = -3);
  * el residuo tiene el signo del dividendo (-7 % 2 = -1);
  * los ta_completo son de 64 bits (long long).
"""

from .tipos import formatear_quebrao

MIN_ENTERO = -2**63
MAX_ENTERO = 2**63 - 1


class DivisionEntreCero(Exception):
    pass


def ajustar_64(x):
    """Da la vuelta al llegar al límite de 64 bits, igual que un long long."""
    return ((x - MIN_ENTERO) % 2**64) + MIN_ENTERO


def div_entera(a, b):
    if b == 0:
        raise DivisionEntreCero()
    q = abs(a) // abs(b)
    return ajustar_64(q if (a >= 0) == (b >= 0) else -q)


def mod_entero(a, b):
    if b == 0:
        raise DivisionEntreCero()
    return ajustar_64(a - b * div_entera(a, b))


def aplicar_binaria(op, a, b, base):
    """`base` es el tipo de los operandos (ya convertidos al mismo tipo)."""
    entero = base == "ta_completo"
    if op == "+":
        r = a + b
        return ajustar_64(r) if entero else r
    if op == "-":
        r = a - b
        return ajustar_64(r) if entero else r
    if op == "*":
        r = a * b
        return ajustar_64(r) if entero else r
    if op == "/":
        if entero:
            return div_entera(a, b)
        if b == 0:
            raise DivisionEntreCero()
        return a / b
    if op == "%":
        return mod_entero(a, b)
    if op == "==":
        return a == b
    if op == "!=":
        return a != b
    if op == "<":
        return a < b
    if op == ">":
        return a > b
    if op == "<=":
        return a <= b
    if op == ">=":
        return a >= b
    if op == "y":
        return a and b
    if op == "o":
        return a or b
    raise ValueError(op)


def aplicar_unaria(op, a, base):
    if op == "-":
        return ajustar_64(-a) if base == "ta_completo" else -a
    if op == "no":
        return not a
    raise ValueError(op)


def convertir(valor, destino):
    if destino == "quebrao":
        return float(valor)
    if destino == "ta_completo":
        if valor != valor or valor in (float("inf"), float("-inf")):
            raise ValueError("no se puede convertir a ta_completo")
        return ajustar_64(int(valor))   # int() corta hacia cero, como C
    raise ValueError(destino)


# ------------------------------------------------------------ como texto
def a_texto(valor, base):
    """Cómo se ve un valor al imprimirlo con suelta()."""
    if base == "si_o_no":
        return "chevere" if valor else "nada_que_ver"
    if base == "quebrao":
        return formatear_quebrao(valor)
    if base == "letra":
        return valor
    return str(valor)


def arreglo_a_texto(lista, base):
    return "[" + ", ".join(a_texto(v, base) for v in lista) + "]"


# ------------------------------------------------------- chambas nativas
def _ascii_minus(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def _ascii_mayus(s):
    return "".join(chr(ord(c) - 32) if "a" <= c <= "z" else c for c in s)


def nativa_decimales(x, n):
    n = max(0, min(15, n))
    return "%.*f" % (n, x)


def nativa_plata(x):
    """1234.5 → "$1,234.50" (dinero con separador de miles y 2 decimales)."""
    s = "%.2f" % abs(x)
    entero, dec = s.split(".")
    grupos = []
    while len(entero) > 3:
        grupos.insert(0, entero[-3:])
        entero = entero[:-3]
    grupos.insert(0, entero)
    signo = "-" if x < 0 and s != "0.00" else ""
    return f"{signo}${','.join(grupos)}.{dec}"


NATIVAS_VM = {
    "decimales": nativa_decimales,
    "plata": nativa_plata,
    "minusculas": _ascii_minus,
    "mayusculas": _ascii_mayus,
}
