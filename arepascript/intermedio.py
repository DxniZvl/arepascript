"""FASE 4a: Generación de código intermedio (código de tres direcciones).

Traduce el AST a una lista de instrucciones sencillas, cada una con a lo más
tres "direcciones" (operandos), como se explica en el capítulo 6 del libro de
Aho et al.:

    t1 = a + b          x = y           x = - y         x = (quebrao) y
    x = a[i]            a[i] = x        goto L          if x goto L
    ifFalse x goto L    if x < y goto L param x         t = call f, n
    return x            print x         read x          halt

Las expresiones grandes se parten usando variables temporales (t1, t2, ...).
Las condiciones con 'y', 'o' y 'no' se traducen con CÓDIGO DE SALTOS
(evaluación en cortocircuito): en `i < n y a[i] > 0`, si la primera parte es
falsa ya no se evalúa la segunda.

Las vainas globales con un valor fijo van en la sección `.datos` (como los
datos inicializados de un ejecutable real), no como instrucciones.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from . import arbol as A
from .tipos import Tipo, valor_por_defecto, formatear_quebrao


# ============================================================== operandos
@dataclass(frozen=True)
class Const:
    valor: object
    base: str

    def __str__(self):
        v, b = self.valor, self.base
        if b == "si_o_no":
            return "chevere" if v else "nada_que_ver"
        if b == "quebrao":
            return formatear_quebrao(v)
        if b == "cuento":
            return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'
        if b == "letra":
            return repr(v)
        return str(v)


@dataclass(frozen=True)
class Var:
    nombre: str
    es_global: bool = False
    temporal: bool = False
    fuente: str = ""            # nombre en el código fuente (para mensajes de error)

    def __str__(self):
        return self.nombre


@dataclass
class Instr:
    op: str
    dest: object = None
    a: object = None
    b: object = None
    extra: object = None        # operador, etiqueta, nombre de chamba, cantidad de params...
    tipo: object = None         # tipo de la operación (para / entera o decimal, print, read...)
    linea: int = 0

    def __str__(self):
        o = self.op
        if o == "copia":
            return f"{self.dest} = {self.a}"
        if o == "bin":
            return f"{self.dest} = {self.a} {self.extra} {self.b}"
        if o == "un":
            return f"{self.dest} = {self.extra} {self.a}"
        if o == "conv":
            return f"{self.dest} = ({self.extra}) {self.a}"
        if o == "leer":
            return f"{self.dest} = {self.a}[{self.b}]"
        if o == "escribir":
            return f"{self.dest}[{self.a}] = {self.b}"
        if o == "nuevo_arr":
            return f"{self.dest} = nuevo {self.tipo}[{self.a}]"
        if o == "largo":
            return f"{self.dest} = largo {self.a}"
        if o == "goto":
            return f"goto {self.extra}"
        if o == "si":
            return f"if {self.a} goto {self.extra}"
        if o == "sino":
            return f"ifFalse {self.a} goto {self.extra}"
        if o == "si_rel":
            return f"if {self.a} {self.tipo[1]} {self.b} goto {self.extra}"
        if o == "etiqueta":
            return f"{self.extra}:"
        if o == "param":
            return f"param {self.a}"
        if o == "llamar":
            pre = f"{self.dest} = " if self.dest is not None else ""
            return f"{pre}call {self.extra}, {self.a}"
        if o == "devolver":
            return "return" if self.a is None else f"return {self.a}"
        if o == "imprimir":
            return f"print {self.a}"
        if o == "salto":
            return "print \"\\n\""
        if o == "leer_teclado":
            return f"read {self.dest}  ({self.tipo})"
        if o == "fin":
            return "halt"
        return f"{o} {self.dest} {self.a} {self.b}"

    def usos(self):
        """Operandos que esta instrucción lee."""
        if self.op == "escribir":
            return [self.dest, self.a, self.b]
        if self.op in ("llamar", "nuevo_arr"):
            return []
        return [x for x in (self.a, self.b) if x is not None]

    def define(self):
        """La variable que esta instrucción escribe (o None)."""
        if self.op in ("copia", "bin", "un", "conv", "leer", "nuevo_arr", "largo", "leer_teclado"):
            return self.dest
        if self.op == "llamar":
            return self.dest
        return None


SALTOS = ("goto", "si", "sino", "si_rel")
TERMINALES = ("goto", "devolver", "fin")


@dataclass
class Funcion:
    nombre: str
    params: List[Var]
    instrs: List[Instr] = field(default_factory=list)
    tipo_ret: str = "vacio"
    params_arreglo: List[bool] = field(default_factory=list)


@dataclass
class ProgramaIR:
    datos: list                 # [(Var, Tipo, valor_inicial)]
    funciones: dict             # nombre -> Funcion ("principal" es el programa)

    def texto(self, encabezado=""):
        out = []
        if encabezado:
            out.append(f"; {encabezado}")
        out.append(".datos")
        if not self.datos:
            out.append("    (sin vainas globales)")
        for var, tipo, valor in self.datos:
            if isinstance(valor, list):
                vs = ", ".join(str(Const(v, tipo.base)) for v in valor)
                out.append(f"    {var}: {tipo} = [{vs}]")
            else:
                out.append(f"    {var}: {tipo} = {Const(valor, tipo.base)}")
        for f in self.funciones.values():
            out.append("")
            ps = ", ".join(f"{p}{'[]' if arr else ''}" for p, arr in zip(f.params, f.params_arreglo))
            if f.nombre == PRINCIPAL:
                out.append(".principal")
            else:
                out.append(f".chamba {f.nombre}({ps})")
            n = 0
            for ins in f.instrs:
                if ins.op == "etiqueta":
                    out.append(f"  {ins}")
                else:
                    n += 1
                    out.append(f"  {n:4}    {ins}")
            out.append(".fin")
        return "\n".join(out) + "\n"

    def cantidad(self):
        return sum(sum(1 for i in f.instrs if i.op != "etiqueta") for f in self.funciones.values())


PRINCIPAL = "<principal>"   # nombre interno del programa principal

NEGAR = {"==": "!=", "!=": "==", "<": ">=", ">=": "<", ">": "<=", "<=": ">"}
RELACIONALES = set(NEGAR)


class _Ciclo:
    def __init__(self, fin, continuar):
        self.fin = fin
        self.continuar = continuar


class GeneradorIR:
    def __init__(self):
        self.datos = []
        self.funciones = {}
        self.f = None
        self.n_temp = 0
        self.n_etiq = 0
        self.ciclos = []
        self.memo = {}
        self.linea = 0

    # ---------------------------------------------------------- utilidades
    def emitir(self, op, **kw):
        kw.setdefault("linea", self.linea)
        ins = Instr(op, **kw)
        self.f.instrs.append(ins)
        return ins

    def temp(self):
        self.n_temp += 1
        return Var(f"t{self.n_temp}", temporal=True)

    def etiqueta(self):
        self.n_etiq += 1
        return f"L{self.n_etiq}"

    def poner(self, etiqueta):
        self.emitir("etiqueta", extra=etiqueta)

    def var(self, sim):
        return Var(sim.nombre_ir, sim.es_global, fuente=sim.nombre)

    def nueva_funcion(self, nombre, params, tipo_ret="vacio", params_arreglo=None):
        self.f = Funcion(nombre, params, tipo_ret=tipo_ret, params_arreglo=params_arreglo or [])
        self.funciones[nombre] = self.f
        self.n_temp = 0

    # ============================================================= programa
    def generar(self, prog: A.Programa):
        self.nueva_funcion(PRINCIPAL, [])
        chambas = []
        for el in prog.elementos:
            if isinstance(el, A.Chamba):
                chambas.append(el)
            else:
                self.sentencia(el)
        principal = self.f
        for ch in chambas:
            self.chamba(ch)
        # el programa principal va primero
        self.funciones = {PRINCIPAL: principal, **{k: v for k, v in self.funciones.items() if k != PRINCIPAL}}
        return ProgramaIR(self.datos, self.funciones)

    def chamba(self, ch: A.Chamba):
        sim = ch.simbolo
        params = []
        for p in ch.params:
            params.append(Var(p.nombre, fuente=p.nombre))
        self.nueva_funcion(ch.nombre, params, str(sim.tipo), [t.arreglo for t in sim.params])
        for s in ch.cuerpo.sentencias:
            self.sentencia(s)
        if not self.f.instrs or self.f.instrs[-1].op != "devolver":
            self.linea = ch.cuerpo.linea
            self.emitir("devolver")

    # ============================================================ sentencias
    def sentencia(self, s):
        self.linea = s.linea
        getattr(self, "s_" + type(s).__name__)(s)

    def bloque(self, b):
        for s in b.sentencias:
            self.sentencia(s)

    def s_Bloque(self, s):
        self.bloque(s)

    def s_Chamba(self, s):
        pass

    def constante_simple(self, e):
        if isinstance(e, A.Literal):
            return e.valor
        return None

    def s_DeclVar(self, d: A.DeclVar):
        sim = d.simbolo
        tipo = sim.tipo
        v = self.var(sim)
        if sim.es_global:
            # ¿cabe en la sección .datos?
            if d.valor is None:
                inicial = [valor_por_defecto(tipo.base)] * tipo.tamano if tipo.arreglo else valor_por_defecto(tipo.base)
                self.datos.append((v, tipo, inicial))
                return
            if isinstance(d.valor, A.ArregloLit) and all(isinstance(e, A.Literal) for e in d.valor.elementos):
                self.datos.append((v, tipo, [e.valor for e in d.valor.elementos]))
                return
            if isinstance(d.valor, A.Literal):
                self.datos.append((v, tipo, d.valor.valor))
                return
            # valor calculado: se reserva con el valor vacío y se asigna aquí
            inicial = [valor_por_defecto(tipo.base)] * tipo.tamano if tipo.arreglo else valor_por_defecto(tipo.base)
            self.datos.append((v, tipo, inicial))
            if tipo.arreglo:
                self.llenar_arreglo(v, d.valor)
            else:
                self.asignar_en(v, d.valor)
            return
        # vaina local
        if tipo.arreglo:
            self.emitir("nuevo_arr", dest=v, a=Const(tipo.tamano, "ta_completo"), tipo=tipo.base)
            if d.valor is not None:
                self.llenar_arreglo(v, d.valor)
        elif d.valor is None:
            self.emitir("copia", dest=v, a=Const(valor_por_defecto(tipo.base), tipo.base))
        else:
            self.asignar_en(v, d.valor)

    def llenar_arreglo(self, v, lit: A.ArregloLit):
        for i, e in enumerate(lit.elementos):
            val = self.expr(e)
            self.emitir("escribir", dest=v, a=Const(i, "ta_completo"), b=val, tipo=e.tipo.base)

    def asignar_en(self, destino, e):
        """destino = e, sin una temporal de más cuando se puede."""
        val = self.expr(e)
        self.emitir("copia", dest=destino, a=val, tipo=e.tipo.base)

    def s_Asignar(self, a: A.Asignar):
        valor = getattr(a, "valor_total", None) if a.op != "=" else a.valor
        if isinstance(a.objetivo, A.Variable):
            self.asignar_en(self.var(a.objetivo.simbolo), valor)
            return
        arr = self.var(a.objetivo.arreglo.simbolo)
        idx = self.expr(a.objetivo.indice)
        if a.op != "=":
            # x[i] += v: se lee x[i] una sola vez con el índice ya calculado
            t = self.temp()
            self.emitir("leer", dest=t, a=arr, b=idx, tipo=a.objetivo.tipo.base)
            self.memo[id(a.objetivo)] = t
        val = self.expr(valor)
        self.memo.pop(id(a.objetivo), None)
        self.emitir("escribir", dest=arr, a=idx, b=val, tipo=a.objetivo.tipo.base)

    def s_Si(self, s: A.Si):
        fin = self.etiqueta()
        for k, (cond, bloque) in enumerate(s.ramas):
            siguiente = self.etiqueta()
            self.linea = cond.linea
            self.condicion(cond, None, siguiente)
            self.bloque(bloque)
            ultima = k == len(s.ramas) - 1 and s.sino is None
            if not ultima:
                self.emitir("goto", extra=fin)
            self.poner(siguiente)
        if s.sino is not None:
            self.bloque(s.sino)
        self.poner(fin)

    def s_Mientras(self, m: A.Mientras):
        inicio, fin = self.etiqueta(), self.etiqueta()
        self.poner(inicio)
        self.condicion(m.condicion, None, fin)
        self.ciclos.append(_Ciclo(fin, inicio))
        self.bloque(m.cuerpo)
        self.ciclos.pop()
        self.linea = m.linea
        self.emitir("goto", extra=inicio)
        self.poner(fin)

    def s_Pa(self, p: A.Pa):
        i = self.var(p.simbolo)
        self.asignar_en(i, p.desde)
        tope = self.expr(p.hasta)
        if isinstance(tope, Var) and not tope.temporal:
            t = self.temp()
            self.emitir("copia", dest=t, a=tope)
            tope = t
        cond, paso_l, fin = self.etiqueta(), self.etiqueta(), self.etiqueta()
        self.poner(cond)
        salir = ">" if p.paso > 0 else "<"
        self.emitir("si_rel", a=i, b=tope, extra=fin, tipo=("ta_completo", salir))
        self.ciclos.append(_Ciclo(fin, paso_l))
        self.bloque(p.cuerpo)
        self.ciclos.pop()
        self.linea = p.linea
        self.poner(paso_l)
        self.emitir("bin", dest=i, a=i, b=Const(p.paso, "ta_completo"), extra="+", tipo="ta_completo")
        self.emitir("goto", extra=cond)
        self.poner(fin)

    def s_YaTa(self, s):
        self.emitir("goto", extra=self.ciclos[-1].fin)

    def s_Sigue(self, s):
        self.emitir("goto", extra=self.ciclos[-1].continuar)

    def s_Chao(self, s):
        self.emitir("fin")

    def s_Devuelve(self, d: A.Devuelve):
        val = self.expr(d.valor) if d.valor is not None else None
        self.emitir("devolver", a=val)

    def s_Suelta(self, s: A.Suelta):
        # primero se calculan todos los valores (de izquierda a derecha) y después se imprimen
        valores = [(self.expr(e), e.tipo) for e in s.args]
        for v, t in valores:
            self.emitir("imprimir", a=v, tipo=t)
        if s.salto:
            self.emitir("salto")

    def s_Agarra(self, s: A.Agarra):
        tipo = s.objetivo.tipo.base
        if isinstance(s.objetivo, A.Variable):
            self.emitir("leer_teclado", dest=self.var(s.objetivo.simbolo), tipo=tipo)
            return
        arr = self.var(s.objetivo.arreglo.simbolo)
        idx = self.expr(s.objetivo.indice)
        t = self.temp()
        self.emitir("leer_teclado", dest=t, tipo=tipo)
        self.emitir("escribir", dest=arr, a=idx, b=t, tipo=tipo)

    def s_LlamadaSent(self, s: A.LlamadaSent):
        self.llamada(s.llamada, con_resultado=False)

    # ========================================================== condiciones
    def condicion(self, e, verdadero, falso):
        """Código de saltos: va a `verdadero` si e es chevere y a `falso` si no.
        None significa "sigue derecho" (no hace falta saltar)."""
        if isinstance(e, A.Binaria) and e.op == "y":
            f1 = falso if falso is not None else self.etiqueta()
            self.condicion(e.izq, None, f1)
            self.condicion(e.der, verdadero, falso)
            if falso is None:
                self.poner(f1)
            return
        if isinstance(e, A.Binaria) and e.op == "o":
            v1 = verdadero if verdadero is not None else self.etiqueta()
            self.condicion(e.izq, v1, None)
            self.condicion(e.der, verdadero, falso)
            if verdadero is None:
                self.poner(v1)
            return
        if isinstance(e, A.Unaria) and e.op == "no":
            self.condicion(e.expr, falso, verdadero)
            return
        if isinstance(e, A.Literal):
            destino = verdadero if e.valor else falso
            if destino is not None:
                self.emitir("goto", extra=destino)
            return
        if isinstance(e, A.Binaria) and e.op in RELACIONALES:
            a, b = self.expr(e.izq), self.expr(e.der)
            base = e.izq.tipo.base
            if verdadero is not None:
                self.emitir("si_rel", a=a, b=b, extra=verdadero, tipo=(base, e.op))
                if falso is not None:
                    self.emitir("goto", extra=falso)
            elif falso is not None:
                self.emitir("si_rel", a=a, b=b, extra=falso, tipo=(base, NEGAR[e.op]))
            return
        v = self.expr(e)
        if verdadero is not None:
            self.emitir("si", a=v, extra=verdadero)
            if falso is not None:
                self.emitir("goto", extra=falso)
        elif falso is not None:
            self.emitir("sino", a=v, extra=falso)

    # ========================================================== expresiones
    def expr(self, e):
        if id(e) in self.memo:
            return self.memo[id(e)]
        return getattr(self, "e_" + type(e).__name__)(e)

    def e_Literal(self, e):
        return Const(e.valor, e.clase)

    def e_Variable(self, e):
        sim = e.simbolo
        if sim.categoria == "pichirre" and sim.valor_constante is not None and not sim.tipo.arreglo:
            # un pichirre con valor conocido se reemplaza por su valor
            return Const(sim.valor_constante, sim.tipo.base)
        return self.var(sim)

    def e_Indice(self, e):
        arr = self.var(e.arreglo.simbolo)
        idx = self.expr(e.indice)
        t = self.temp()
        self.emitir("leer", dest=t, a=arr, b=idx, tipo=e.tipo.base, linea=e.linea)
        return t

    def e_Convertir(self, e):
        a = self.expr(e.expr)
        t = self.temp()
        self.emitir("conv", dest=t, a=a, extra=e.destino, tipo=e.expr.tipo.base)
        return t

    def e_Unaria(self, e):
        if e.op == "-":
            a = self.expr(e.expr)
            t = self.temp()
            self.emitir("un", dest=t, a=a, extra="-", tipo=e.tipo.base)
            return t
        a = self.expr(e.expr)
        t = self.temp()
        self.emitir("un", dest=t, a=a, extra="no", tipo="si_o_no")
        return t

    def e_Binaria(self, e):
        if e.op in ("y", "o"):
            # en una expresión de valor: t = chevere / nada_que_ver con saltos
            t = self.temp()
            falso, fin = self.etiqueta(), self.etiqueta()
            self.condicion(e, None, falso)
            self.emitir("copia", dest=t, a=Const(True, "si_o_no"))
            self.emitir("goto", extra=fin)
            self.poner(falso)
            self.emitir("copia", dest=t, a=Const(False, "si_o_no"))
            self.poner(fin)
            return t
        a, b = self.expr(e.izq), self.expr(e.der)
        t = self.temp()
        self.emitir("bin", dest=t, a=a, b=b, extra=e.op, tipo=e.izq.tipo.base, linea=e.linea)
        return t

    def e_Llamada(self, e):
        return self.llamada(e, con_resultado=True)

    def llamada(self, e, con_resultado):
        nombre = e.nombre
        sim = e.simbolo
        if sim.categoria == "nativa":
            if nombre == "largo":
                t_arr = e.args[0].tipo
                if t_arr.tamano is not None:
                    return Const(t_arr.tamano, "ta_completo")
                t = self.temp()
                self.emitir("largo", dest=t, a=self.expr(e.args[0]))
                return t
            if nombre in ("a_quebrao", "a_completo", "a_cuento"):
                a = self.expr(e.args[0])
                destino = {"a_quebrao": "quebrao", "a_completo": "ta_completo", "a_cuento": "cuento"}[nombre]
                t = self.temp()
                self.emitir("conv", dest=t, a=a, extra=destino, tipo=e.args[0].tipo.base, linea=e.linea)
                return t
        args = [self.expr(a) for a in e.args]   # primero se calculan todos los argumentos
        for a in args:
            self.emitir("param", a=a)
        destino = self.temp() if con_resultado and str(e.tipo) != "vacio" else None
        etiqueta = f"@{nombre}" if sim.categoria == "nativa" else nombre
        self.emitir("llamar", dest=destino, a=len(args), extra=etiqueta, linea=e.linea)
        return destino


def generar_ir(programa):
    return GeneradorIR().generar(programa)
