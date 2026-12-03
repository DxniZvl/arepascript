"""Nodos del árbol de sintaxis abstracta (AST).

El analizador sintáctico construye este árbol; el semántico lo revisa y le
agrega información (el tipo de cada expresión y el símbolo de cada vaina);
y los generadores de código lo recorren para producir el código intermedio
y el código C.

Cada nodo guarda la línea y la columna donde empieza, para poder reportar
errores en el lugar exacto.
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Nodo:
    linea: int
    columna: int


# ===================================================================== tipos
@dataclass
class TipoAST(Nodo):
    base: str
    arreglo: bool = False
    tamano: Optional["Expr"] = None     # expresión del tamaño: ta_completo[N]


# ============================================================== expresiones
@dataclass
class Expr(Nodo):
    def __post_init__(self):
        self.tipo = None        # lo llena el análisis semántico


@dataclass
class Literal(Expr):
    valor: object
    clase: str                  # ta_completo, quebrao, cuento, letra, si_o_no


@dataclass
class Variable(Expr):
    nombre: str

    def __post_init__(self):
        super().__post_init__()
        self.simbolo = None     # lo llena el análisis semántico


@dataclass
class Indice(Expr):             # arreglo[indice]
    arreglo: Variable
    indice: Expr


@dataclass
class Llamada(Expr):            # nombre(args)
    nombre: str
    args: List[Expr]

    def __post_init__(self):
        super().__post_init__()
        self.simbolo = None


@dataclass
class Binaria(Expr):
    op: str                     # + - * / % == != < > <= >= y o
    izq: Expr
    der: Expr


@dataclass
class Unaria(Expr):
    op: str                     # - no
    expr: Expr


@dataclass
class ArregloLit(Expr):         # [1, 2, 3]
    elementos: List[Expr]


@dataclass
class Convertir(Expr):
    """Conversión automática que agrega el semántico (coerción),
    por ejemplo de ta_completo a quebrao en `vaina x: quebrao = 5;`."""
    expr: Expr
    destino: str


# =============================================================== sentencias
@dataclass
class Sentencia(Nodo):
    pass


@dataclass
class Bloque(Sentencia):
    sentencias: List[Sentencia]


@dataclass
class DeclVar(Sentencia):
    constante: bool             # True = pichirre, False = vaina
    nombre: str
    tipo_ast: Optional[TipoAST]
    valor: Optional[Expr]

    def __post_init__(self):
        self.simbolo = None


@dataclass
class Asignar(Sentencia):
    objetivo: Expr              # Variable o Indice
    valor: Expr
    op: str = "="               # = += -= *= /= %=


@dataclass
class Si(Sentencia):
    ramas: List[tuple]          # [(condición, bloque), ...]  (si, sino si, ...)
    sino: Optional[Bloque]


@dataclass
class Mientras(Sentencia):
    condicion: Expr
    cuerpo: Bloque


@dataclass
class Pa(Sentencia):            # pa i desde a hasta b [paso k] { ... }
    variable: str
    desde: Expr
    hasta: Expr
    paso: int
    cuerpo: Bloque

    def __post_init__(self):
        self.simbolo = None


@dataclass
class YaTa(Sentencia):          # break
    pass


@dataclass
class Sigue(Sentencia):         # continue
    pass


@dataclass
class Chao(Sentencia):          # termina el programa
    pass


@dataclass
class Devuelve(Sentencia):
    valor: Optional[Expr]


@dataclass
class Suelta(Sentencia):        # suelta(...) o suelta_pegao(...)
    args: List[Expr]
    salto: bool


@dataclass
class Agarra(Sentencia):        # agarra(x)
    objetivo: Expr


@dataclass
class LlamadaSent(Sentencia):   # una chamba llamada como sentencia: f(x);
    llamada: Llamada


@dataclass
class Param(Nodo):
    nombre: str
    tipo_ast: TipoAST


@dataclass
class Chamba(Sentencia):        # definición de función
    nombre: str
    params: List[Param]
    tipo_ret: Optional[TipoAST]
    cuerpo: Bloque

    def __post_init__(self):
        self.simbolo = None


@dataclass
class Programa(Nodo):
    elementos: List[Sentencia] = field(default_factory=list)
