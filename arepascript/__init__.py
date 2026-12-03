"""Arepascript: un lenguaje de programación con modismos venezolanos.

El compilador tiene estas fases, cada una en su propio archivo:

    lexico.py       1. análisis léxico      texto      → tokens
    sintactico.py   2. análisis sintáctico  tokens     → árbol (AST)
    semantico.py    3. análisis semántico   AST        → AST revisado + tabla de símbolos
    intermedio.py   4a. código intermedio   AST        → código de tres direcciones
    optimizador.py  4b. optimización        código de tres direcciones más corto
    generador_c.py  4c. código final        AST        → programa en C
    maquina.py      (extra) máquina virtual que ejecuta el código intermedio
"""

from dataclasses import dataclass

from .generador_c import generar_c
from .intermedio import generar_ir
from .lexico import tokenizar
from .optimizador import optimizar
from .semantico import analizar
from .sintactico import parsear

VERSION = "1.0"


@dataclass
class Resultado:
    tokens: list
    ast: object
    tabla: object
    advertencias: list
    ir: object              # código intermedio (optimizado si se pidió)
    ir_texto_original: str  # código intermedio antes de optimizar
    resumen_opt: str
    c: str


def compilar(fuente, nombre_archivo="<entrada>", optimizado=True):
    """Pasa el programa por todas las fases. Lanza ErroresDeCompilacion si algo falla."""
    tokens = tokenizar(fuente)
    ast = parsear(tokens)
    tabla, advertencias = analizar(ast)
    original = generar_ir(ast).texto(f"Código intermedio de {nombre_archivo} (sin optimizar)")
    ir = generar_ir(ast)
    resumen = ""
    if optimizado:
        ir, resumen = optimizar(ir)
    c = generar_c(ast, nombre_archivo)
    return Resultado(tokens, ast, tabla, advertencias, ir, original, resumen, c)
