"""FASE 4b: Optimización del código intermedio.

Aplica varias optimizaciones clásicas (capítulos 8 y 9 del libro de Aho et
al.) una y otra vez hasta que ya no cambia nada:

  1. Plegado y propagación de constantes dentro de cada bloque básico:
        t1 = 4 * 2      →   (se calcula ya)    x = 8
        y = x + 1       →                       y = 9
  2. Simplificación algebraica:  x + 0 → x,   x * 1 → x,   x * 0 → 0.
  3. Saltos con condición conocida:  if 3 > 5 goto L  → se borra.
  4. Saltos a saltos:  goto L1 ... L1: goto L2   →   goto L2.
  5. Saltos al siguiente renglón:  goto L1 / L1:   →   se borra el goto.
  6. Código inalcanzable: lo que está después de un goto/return/halt y antes
     de una etiqueta nunca se ejecuta, así que se borra.
  7. Etiquetas que nadie usa: se borran.
  8. Temporales muertas: si una temporal se calcula y nunca se usa, se borra.
  9. Fusión de copias:  t5 = a + b / x = t5   →   x = a + b.
 10. Subexpresiones comunes: si a[i] (o a + b) ya se calculó y nada cambió
     desde entonces, se reusa el resultado en vez de calcularlo otra vez.

Un BLOQUE BÁSICO es una secuencia de instrucciones sin saltos hacia adentro
ni hacia afuera, salvo al principio y al final; dentro de él el orden de
ejecución es fijo, por eso ahí es seguro propagar constantes. Después de un
salto condicional, el código que sigue solo se alcanza desde ahí (si no tiene
etiqueta), así que lo que se sabía sigue siendo cierto.
"""

from . import operaciones as op
from .intermedio import NEGAR, SALTOS, TERMINALES, Const, Instr, Var

# Operaciones sin efectos secundarios: si su resultado no se usa, se pueden borrar.
PURAS = {"copia", "un", "largo"}


def _es_temp(x):
    return isinstance(x, Var) and x.temporal


class Optimizador:
    def __init__(self, programa):
        self.prog = programa
        self.antes = programa.cantidad()

    def optimizar(self):
        for f in self.prog.funciones.values():
            for _ in range(20):
                cambios = 0
                cambios += self.constantes(f)
                cambios += self.subexpresiones(f)
                cambios += self.saltos(f)
                cambios += self.inalcanzable(f)
                cambios += self.etiquetas(f)
                cambios += self.fusionar_copias(f)
                cambios += self.temporales_muertas(f)
                if not cambios:
                    break
        return self.prog

    def resumen(self):
        despues = self.prog.cantidad()
        ahorro = self.antes - despues
        pct = (100 * ahorro / self.antes) if self.antes else 0
        return f"Optimización: {self.antes} → {despues} instrucciones ({ahorro} menos, {pct:.0f}%)"

    # ------------------------------------------- 1, 2, 3: constantes
    def constantes(self, f):
        cambios = 0
        # Una temporal que se asigna UNA sola vez con un valor fijo vale eso en toda la chamba.
        defs = {}
        for ins in f.instrs:
            d = ins.define()
            if _es_temp(d):
                defs.setdefault(d, []).append(ins)
        fijas = {t: ds[0].a for t, ds in defs.items()
                 if len(ds) == 1 and ds[0].op == "copia" and isinstance(ds[0].a, Const)}
        conocidas = dict(fijas)   # variable -> Const dentro del bloque básico actual
        nuevas = []
        for ins in f.instrs:
            if ins.op == "etiqueta":
                conocidas.clear()
                conocidas.update(fijas)
                nuevas.append(ins)
                continue
            # sustituir operandos conocidos
            for campo in ("a", "b"):
                v = getattr(ins, campo)
                if isinstance(v, Var) and v in conocidas and ins.op not in ("llamar", "nuevo_arr"):
                    if ins.op in ("leer",) and campo == "a":
                        continue
                    setattr(ins, campo, conocidas[v])
                    cambios += 1
            reemplazo = self.plegar(ins)
            if reemplazo is not ins:
                cambios += 1
                ins = reemplazo
            if ins is None:          # salto que nunca se toma
                continue
            nuevas.append(ins)
            # actualizar lo que se sabe
            d = ins.define()
            if d is not None:
                if ins.op == "copia" and isinstance(ins.a, Const):
                    conocidas[d] = ins.a
                else:
                    conocidas.pop(d, None)
            if ins.op == "llamar":
                # una chamba puede cambiar las vainas globales
                for k in [k for k in conocidas if k.es_global]:
                    del conocidas[k]
            if ins.op in TERMINALES:
                conocidas.clear()
                conocidas.update(fijas)
        f.instrs = nuevas
        return cambios

    def plegar(self, ins):
        o = ins.op
        a, b = ins.a, ins.b
        ca, cb = isinstance(a, Const), isinstance(b, Const)
        try:
            if o == "bin" and ca and cb:
                v = op.aplicar_binaria(ins.extra, a.valor, b.valor, ins.tipo)
                return self.copia(ins, Const(v, _base_resultado(ins.extra, ins.tipo)))
            if o == "un" and ca:
                return self.copia(ins, Const(op.aplicar_unaria(ins.extra, a.valor, ins.tipo), ins.tipo))
            if o == "conv" and ca:
                if ins.extra == "cuento":
                    return self.copia(ins, Const(op.a_texto(a.valor, ins.tipo), "cuento"))
                return self.copia(ins, Const(op.convertir(a.valor, ins.extra), ins.extra))
        except (op.DivisionEntreCero, ValueError, OverflowError):
            return ins          # se deja para que falle al ejecutarse
        if o == "bin" and ins.tipo == "ta_completo":
            # simplificación algebraica (solo enteros: con decimales -0.0 + 0.0 cambia el signo)
            x = ins.extra
            if x in ("+", "-") and cb and b.valor == 0:
                return self.copia(ins, a)
            if x == "+" and ca and a.valor == 0:
                return self.copia(ins, b)
            if x in ("*", "/") and cb and b.valor == 1:
                return self.copia(ins, a)
            if x == "*" and ca and a.valor == 1:
                return self.copia(ins, b)
            if x == "*" and ((ca and a.valor == 0) or (cb and b.valor == 0)):
                return self.copia(ins, Const(0, "ta_completo"))
        if o == "si_rel" and ca and cb:
            base, rel = ins.tipo
            tomado = op.aplicar_binaria(rel, a.valor, b.valor, base)
            return Instr("goto", extra=ins.extra, linea=ins.linea) if tomado else None
        if o in ("si", "sino") and ca:
            tomado = bool(a.valor) == (o == "si")
            return Instr("goto", extra=ins.extra, linea=ins.linea) if tomado else None
        return ins

    # ------------------------------------- 10: subexpresiones comunes
    def subexpresiones(self, f):
        cambios = 0
        disponibles = {}        # (op, a, b, extra, tipo) -> variable que ya tiene el resultado
        for k, ins in enumerate(f.instrs):
            if ins.op == "etiqueta" or ins.op in TERMINALES:
                disponibles.clear()
                continue
            clave = None
            if ins.op in ("bin", "un", "conv", "leer"):
                tipo = ins.tipo if not isinstance(ins.tipo, list) else tuple(ins.tipo)
                clave = (ins.op, ins.a, ins.b, ins.extra, tipo)
                previo = disponibles.get(clave)
                if previo is not None and previo != ins.dest:
                    f.instrs[k] = ins = Instr("copia", dest=ins.dest, a=previo, linea=ins.linea)
                    cambios += 1
                    clave = None
            d = ins.define()
            if d is not None:
                for c in [c for c, v in disponibles.items() if v == d or d in (c[1], c[2])]:
                    del disponibles[c]
            if ins.op in ("escribir", "llamar"):
                # un arreglo pudo cambiar (y una chamba puede cambiar las globales)
                for c in [c for c, v in disponibles.items() if c[0] == "leer" or
                          (ins.op == "llamar" and any(isinstance(x, Var) and x.es_global for x in (v, c[1], c[2])))]:
                    del disponibles[c]
            if clave is not None and d is not None and d not in (ins.a, ins.b):
                disponibles[clave] = d
        return cambios

    @staticmethod
    def copia(ins, valor):
        return Instr("copia", dest=ins.dest, a=valor, linea=ins.linea)

    # ------------------------------------------------- 4, 5: saltos
    def saltos(self, f):
        cambios = 0
        instrs = f.instrs
        pos = {i.extra: k for k, i in enumerate(instrs) if i.op == "etiqueta"}

        def destino_final(etq, visto=None):
            visto = visto or set()
            k = pos.get(etq)
            while k is not None and k < len(instrs) and instrs[k].op == "etiqueta":
                k += 1
            if k is not None and k < len(instrs) and instrs[k].op == "goto" and instrs[k].extra not in visto:
                visto.add(etq)
                return destino_final(instrs[k].extra, visto)
            return etq

        for ins in instrs:
            if ins.op in SALTOS:
                nuevo = destino_final(ins.extra)
                if nuevo != ins.extra:
                    ins.extra = nuevo
                    cambios += 1

        # if c goto L1 / goto L2 / L1:   →   ifFalse c goto L2 / L1:
        nuevas = []
        k = 0
        while k < len(instrs):
            ins = instrs[k]
            if ins.op in ("si", "si_rel") and k + 2 < len(instrs) and instrs[k + 1].op == "goto" \
                    and instrs[k + 2].op == "etiqueta" and instrs[k + 2].extra == ins.extra:
                otro = instrs[k + 1].extra
                if ins.op == "si":
                    nuevas.append(Instr("sino", a=ins.a, extra=otro, linea=ins.linea))
                else:
                    base, rel = ins.tipo
                    nuevas.append(Instr("si_rel", a=ins.a, b=ins.b, extra=otro, tipo=(base, NEGAR[rel]),
                                        linea=ins.linea))
                k += 2
                cambios += 1
                continue
            nuevas.append(ins)
            k += 1
        instrs = nuevas

        # goto L justo antes de L:
        nuevas = []
        for k, ins in enumerate(instrs):
            if ins.op in SALTOS:
                j = k + 1
                siguientes = set()
                while j < len(instrs) and instrs[j].op == "etiqueta":
                    siguientes.add(instrs[j].extra)
                    j += 1
                if ins.extra in siguientes and ins.op == "goto":
                    cambios += 1
                    continue
            nuevas.append(ins)
        f.instrs = nuevas
        return cambios

    # ----------------------------------------- 6: código inalcanzable
    def inalcanzable(self, f):
        cambios = 0
        nuevas = []
        muerto = False
        for ins in f.instrs:
            if ins.op == "etiqueta":
                muerto = False
            if muerto:
                cambios += 1
                continue
            nuevas.append(ins)
            if ins.op in TERMINALES:
                muerto = True
        f.instrs = nuevas
        return cambios

    # ------------------------------------------ 7: etiquetas sin uso
    def etiquetas(self, f):
        usadas = {i.extra for i in f.instrs if i.op in SALTOS}
        antes = len(f.instrs)
        f.instrs = [i for i in f.instrs if i.op != "etiqueta" or i.extra in usadas]
        return antes - len(f.instrs)

    # ------------------------------------------- 8: temporales muertas
    def usos(self, f):
        cuenta = {}
        for ins in f.instrs:
            for u in ins.usos():
                if isinstance(u, Var):
                    cuenta[u] = cuenta.get(u, 0) + 1
        return cuenta

    def temporales_muertas(self, f):
        cuenta = self.usos(f)
        antes = len(f.instrs)

        def borrable(ins):
            d = ins.define()
            if not _es_temp(d) or cuenta.get(d, 0) > 0:
                return False
            if ins.op in PURAS:
                return True
            if ins.op == "conv" and ins.extra != "ta_completo":
                return True
            if ins.op == "bin":
                # una división puede fallar (entre cero), así que solo se borra si el divisor es fijo y no es 0
                if ins.extra in ("/", "%"):
                    return isinstance(ins.b, Const) and ins.b.valor != 0
                return True
            return False

        f.instrs = [i for i in f.instrs if not borrable(i)]
        return antes - len(f.instrs)

    # ----------------------------------------------- 9: fusión de copias
    def fusionar_copias(self, f):
        cuenta = self.usos(f)
        cambios = 0
        nuevas = []
        k = 0
        instrs = f.instrs
        while k < len(instrs):
            ins = instrs[k]
            sig = instrs[k + 1] if k + 1 < len(instrs) else None
            d = ins.define()
            if (sig is not None and _es_temp(d) and cuenta.get(d) == 1 and sig.op == "copia"
                    and sig.a == d and ins.op in ("bin", "un", "conv", "leer", "llamar", "copia", "largo")
                    and isinstance(sig.dest, Var)):
                ins.dest = sig.dest
                nuevas.append(ins)
                k += 2
                cambios += 1
                continue
            nuevas.append(ins)
            k += 1
        f.instrs = nuevas
        return cambios


def _base_resultado(o, base):
    if o in ("==", "!=", "<", ">", "<=", ">=", "y", "o"):
        return "si_o_no"
    return base


def optimizar(programa):
    opt = Optimizador(programa)
    opt.optimizar()
    return programa, opt.resumen()
