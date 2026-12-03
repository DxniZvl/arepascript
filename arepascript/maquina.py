"""Máquina virtual: ejecuta el código intermedio (código de tres direcciones).

Sirve para dos cosas:
  1. comprobar que el código intermedio generado es correcto (debe dar la
     misma salida que el programa en C);
  2. correr los programas aunque la computadora no tenga un compilador de C.

Funciona como un procesador sencillo: tiene un contador de instrucción (pc)
por chamba, una PILA DE MARCOS (un marco por cada llamada, con sus vainas
locales) y una memoria global para la sección .datos. La pila es una lista
de Python, así que la recursión no depende del límite de Python.
"""

import re
import sys

from . import operaciones as op
from .errores import ErrorEjecucion
from .intermedio import PRINCIPAL, Const, Var
from .tipos import valor_por_defecto

MAX_MARCOS = 10000

RE_ENTERO = re.compile(r"[+-]?[0-9]+\Z")
RE_QUEBRAO = re.compile(r"[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?\Z")
ESPACIOS = " \t\r\n\v\f"
VERDADEROS = {"chevere", "si", "sí", "s", "1"}
FALSOS = {"nada_que_ver", "no", "n", "0"}


class _Fin(Exception):
    pass


class Marco:
    __slots__ = ("funcion", "pc", "locales", "destino")

    def __init__(self, funcion, destino):
        self.funcion = funcion
        self.pc = 0
        self.locales = {}
        self.destino = destino


class Maquina:
    def __init__(self, programa, entrada=None, salida=None):
        self.prog = programa
        self.entrada = entrada or sys.stdin
        self.salida = salida or sys.stdout
        self.globales = {}
        self.etiquetas = {}
        for nombre, f in programa.funciones.items():
            self.etiquetas[nombre] = {i.extra: k for k, i in enumerate(f.instrs) if i.op == "etiqueta"}
        for var, tipo, valor in programa.datos:
            self.globales[var.nombre] = list(valor) if isinstance(valor, list) else valor

    # --------------------------------------------------------------- memoria
    def valor(self, x, marco):
        if isinstance(x, Const):
            return x.valor
        if x.es_global:
            return self.globales[x.nombre]
        return marco.locales[x.nombre]

    def guardar(self, x, v, marco):
        if x.es_global:
            self.globales[x.nombre] = v
        else:
            marco.locales[x.nombre] = v

    # --------------------------------------------------------------- entrada
    def leer_linea(self, linea):
        self.salida.flush()
        s = self.entrada.readline()
        if s == "":
            raise ErrorEjecucion("Se acabó la entrada: el programa esperaba un dato.", linea)
        if s.endswith("\n"):
            s = s[:-1]
        return s.strip(ESPACIOS)

    def reintentar(self, mensaje):
        self.salida.write(mensaje)

    def leer(self, base, linea):
        while True:
            s = self.leer_linea(linea)
            if base == "cuento":
                return s
            if base == "ta_completo":
                if RE_ENTERO.match(s) and op.MIN_ENTERO <= int(s) <= op.MAX_ENTERO:
                    return int(s)
                self.reintentar("Epa, eso no es un número entero. Intenta otra vez: ")
            elif base == "quebrao":
                t = s.replace(",", ".")
                if RE_QUEBRAO.match(t) and abs(float(t)) != float("inf"):
                    return float(t)
                self.reintentar("Epa, eso no es un número. Intenta otra vez: ")
            elif base == "letra":
                if len(s) == 1 and s.isascii():
                    return s
                self.reintentar("Epa, escribe una sola letra. Intenta otra vez: ")
            elif base == "si_o_no":
                t = op._ascii_minus(s)
                if t in VERDADEROS:
                    return True
                if t in FALSOS:
                    return False
                self.reintentar("Epa, responde chevere o nada_que_ver (o si/no). Intenta otra vez: ")

    # ------------------------------------------------------------- ejecución
    def ejecutar(self):
        """Corre el programa. Devuelve el código de salida (0 = bien)."""
        try:
            self._correr()
        except _Fin:
            pass
        finally:
            self.salida.flush()
        return 0

    def _correr(self):
        pila = [Marco(self.prog.funciones[PRINCIPAL], None)]
        params = []
        while pila:
            m = pila[-1]
            instrs = m.funcion.instrs
            if m.pc >= len(instrs):
                # se acabó la chamba (o el programa) sin return
                pila.pop()
                continue
            ins = instrs[m.pc]
            m.pc += 1
            o = ins.op
            try:
                if o == "etiqueta":
                    continue
                if o == "copia":
                    self.guardar(ins.dest, self.valor(ins.a, m), m)
                elif o == "bin":
                    a, b = self.valor(ins.a, m), self.valor(ins.b, m)
                    self.guardar(ins.dest, op.aplicar_binaria(ins.extra, a, b, ins.tipo), m)
                elif o == "un":
                    self.guardar(ins.dest, op.aplicar_unaria(ins.extra, self.valor(ins.a, m), ins.tipo), m)
                elif o == "conv":
                    v = self.valor(ins.a, m)
                    if ins.extra == "cuento":
                        r = op.a_texto(v, ins.tipo)
                    else:
                        try:
                            r = op.convertir(v, ins.extra)
                        except (ValueError, OverflowError):
                            raise ErrorEjecucion("No se puede convertir ese quebrao a ta_completo.", ins.linea)
                    self.guardar(ins.dest, r, m)
                elif o == "leer":
                    arr = self.valor(ins.a, m)
                    i = self.valor(ins.b, m)
                    self.revisar_indice(ins.a, arr, i, ins.linea)
                    self.guardar(ins.dest, arr[i], m)
                elif o == "escribir":
                    arr = self.valor(ins.dest, m)
                    i = self.valor(ins.a, m)
                    self.revisar_indice(ins.dest, arr, i, ins.linea)
                    arr[i] = self.valor(ins.b, m)
                elif o == "nuevo_arr":
                    self.guardar(ins.dest, [valor_por_defecto(ins.tipo)] * self.valor(ins.a, m), m)
                elif o == "largo":
                    self.guardar(ins.dest, len(self.valor(ins.a, m)), m)
                elif o == "goto":
                    m.pc = self.etiquetas[m.funcion.nombre][ins.extra]
                elif o == "si":
                    if self.valor(ins.a, m):
                        m.pc = self.etiquetas[m.funcion.nombre][ins.extra]
                elif o == "sino":
                    if not self.valor(ins.a, m):
                        m.pc = self.etiquetas[m.funcion.nombre][ins.extra]
                elif o == "si_rel":
                    base, rel = ins.tipo
                    if op.aplicar_binaria(rel, self.valor(ins.a, m), self.valor(ins.b, m), base):
                        m.pc = self.etiquetas[m.funcion.nombre][ins.extra]
                elif o == "param":
                    params.append(self.valor(ins.a, m))
                elif o == "llamar":
                    n = ins.a
                    args = params[len(params) - n:] if n else []
                    del params[len(params) - n:]
                    if ins.extra.startswith("@"):
                        r = op.NATIVAS_VM[ins.extra[1:]](*args)
                        if ins.dest is not None:
                            self.guardar(ins.dest, r, m)
                        continue
                    if len(pila) >= MAX_MARCOS:
                        raise ErrorEjecucion("Demasiadas llamadas una dentro de otra "
                                             "(¿una chamba que se llama a sí misma sin parar?).", ins.linea)
                    f = self.prog.funciones[ins.extra]
                    nuevo = Marco(f, ins.dest)
                    for p, v in zip(f.params, args):
                        nuevo.locales[p.nombre] = v
                    pila.append(nuevo)
                elif o == "devolver":
                    v = self.valor(ins.a, m) if ins.a is not None else None
                    pila.pop()
                    if pila and m.destino is not None:
                        self.guardar(m.destino, v, pila[-1])
                elif o == "imprimir":
                    v = self.valor(ins.a, m)
                    t = ins.tipo
                    self.salida.write(op.arreglo_a_texto(v, t.base) if t.arreglo else op.a_texto(v, t.base))
                elif o == "salto":
                    self.salida.write("\n")
                elif o == "leer_teclado":
                    self.guardar(ins.dest, self.leer(ins.tipo, ins.linea), m)
                elif o == "fin":
                    raise _Fin()
                else:
                    raise RuntimeError(f"instrucción desconocida: {o}")
            except op.DivisionEntreCero:
                raise ErrorEjecucion("Epa, no se puede dividir entre cero.", ins.linea)

    def revisar_indice(self, var, arr, i, linea):
        if not (0 <= i < len(arr)):
            nombre = var.fuente or var.nombre
            raise ErrorEjecucion(f"Epa, te saliste del arreglo '{nombre}': la posición {i} no existe "
                                 f"(tiene {len(arr)} elementos, del 0 al {len(arr) - 1}).", linea)


def ejecutar(programa, entrada=None, salida=None):
    return Maquina(programa, entrada, salida).ejecutar()
