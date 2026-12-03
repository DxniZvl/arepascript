"""Representación de los tipos de dato de Arepascript."""

from dataclasses import dataclass

TA_COMPLETO = "ta_completo"   # entero (long long en C)
QUEBRAO = "quebrao"           # decimal (double en C)
CUENTO = "cuento"             # texto (const char* en C)
LETRA = "letra"               # un carácter (char en C)
SI_O_NO = "si_o_no"           # booleano (bool en C)
VACIO = "vacio"               # lo que "devuelve" una chamba que no devuelve nada
ERROR = "error"               # tipo comodín para no repetir errores en cascada

BASES = (TA_COMPLETO, QUEBRAO, CUENTO, LETRA, SI_O_NO)


@dataclass(frozen=True)
class Tipo:
    base: str
    arreglo: bool = False
    tamano: object = None   # int si se conoce; None en parámetros (ta_completo[])

    def __str__(self):
        if not self.arreglo:
            return self.base
        return f"{self.base}[{'' if self.tamano is None else self.tamano}]"

    @property
    def es_numero(self):
        return not self.arreglo and self.base in (TA_COMPLETO, QUEBRAO)

    @property
    def es_error(self):
        return self.base == ERROR

    def elemento(self):
        return Tipo(self.base)


T_ENTERO = Tipo(TA_COMPLETO)
T_DECIMAL = Tipo(QUEBRAO)
T_CUENTO = Tipo(CUENTO)
T_LETRA = Tipo(LETRA)
T_BOOL = Tipo(SI_O_NO)
T_VACIO = Tipo(VACIO)
T_ERROR = Tipo(ERROR)


def escalar(base):
    return Tipo(base)


def asignable(destino, origen):
    """¿Se puede guardar un valor de tipo `origen` en una vaina de tipo `destino`?

    Regla: mismo tipo, o un ta_completo dentro de un quebrao (se convierte solo,
    igual que en C). Al revés no: un quebrao no cabe en un ta_completo.
    """
    if destino.es_error or origen.es_error:
        return True
    if destino.arreglo or origen.arreglo:
        if destino.arreglo != origen.arreglo:
            return False
        # los arreglos se pasan por referencia: tienen que ser del mismo tipo exacto
        if destino.base != origen.base:
            return False
        return destino.tamano is None or origen.tamano is None or destino.tamano == origen.tamano
    if destino.base == origen.base:
        return True
    return destino.base == QUEBRAO and origen.base == TA_COMPLETO


def valor_por_defecto(base):
    """El valor de 'nada': lo que tiene una vaina declarada sin valor."""
    return {TA_COMPLETO: 0, QUEBRAO: 0.0, CUENTO: "", LETRA: "\0", SI_O_NO: False}[base]


def formatear_quebrao(x):
    """Cómo se muestra un quebrao (igual en la máquina virtual y en el C generado).

    Usa 15 cifras significativas (%.15g) y, si el resultado parece un entero,
    le agrega '.0' para que se note que es decimal: 1000.0, 72.4, 0.5.
    """
    s = "%.15g" % x
    if all(ch in "-0123456789" for ch in s):
        s += ".0"
    return s
