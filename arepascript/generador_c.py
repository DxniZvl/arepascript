"""FASE 4c: Generación de código final (C).

Recorre el AST ya revisado por el semántico y escribe un programa en C
equivalente. Ese C lo compila después gcc, clang o el compilador de Visual
Studio (cl) para obtener el ejecutable: así se aprovecha el optimizador y el
generador de código máquina de un compilador de C real, igual que hacían las
primeras versiones de C++.

Traducción de los tipos:
    ta_completo → long long     quebrao → double     cuento → const char *
    letra       → char          si_o_no → bool

Detalles importantes:
  * Las expresiones se escriben con los paréntesis justos, según la
    precedencia de C.
  * Los accesos a arreglos pasan por ap_i(...), que revisa el índice; si el
    índice es un número fijo, ya lo revisó el semántico y no hace falta.
  * Las divisiones pasan por ap_div(...) para avisar si se divide entre 0,
    salvo cuando el divisor es un número fijo distinto de 0.
  * Ningún nombre local tapa a otro de afuera: si se repite, se le agrega
    _2, _3... Así `vaina x = x + 1;` dentro de un bloque funciona igual que
    en Arepascript.
"""

from . import arbol as A
from .semantico import constante
from .runtime_c import ENCABEZADO, armar, escapar_no_ascii
from .tipos import CUENTO, LETRA, QUEBRAO, SI_O_NO, TA_COMPLETO, formatear_quebrao

TIPO_C = {TA_COMPLETO: "long long", QUEBRAO: "double", CUENTO: "const char *",
          LETRA: "char", SI_O_NO: "bool", "vacio": "void"}
DEFECTO_C = {TA_COMPLETO: "0", QUEBRAO: "0.0", CUENTO: '""', LETRA: "'\\0'", SI_O_NO: "false"}
SUFIJO_ARREGLO = {TA_COMPLETO: "enteros", QUEBRAO: "quebraos", CUENTO: "cuentos",
                  LETRA: "letras", SI_O_NO: "si_o_no"}
LEER = {TA_COMPLETO: "ap_leer_entero", QUEBRAO: "ap_leer_quebrao", CUENTO: "ap_leer_cuento",
        LETRA: "ap_leer_letra", SI_O_NO: "ap_leer_si_o_no"}

RESERVADAS_C = set("""
auto break case char const continue default do double else enum extern float for goto if inline
int long register restrict return short signed sizeof static struct switch typedef union unsigned
void volatile while bool true false main printf scanf puts putchar getchar fputs fprintf stdout
stderr stdin exit malloc free realloc memcpy memmove strlen strcmp strcat strchr strtoll strtod
snprintf errno NULL EOF va_list va_start va_end vfprintf fflush abs labs time rand srand sqrt pow
max min assert asm fortran
""".split())

# precedencia de C (más alto = se agrupa primero)
P_O, P_Y, P_IGUAL, P_REL, P_SUMA, P_MULT, P_UNARIO, P_POSTFIJO, P_ATOMO = range(1, 10)
PREC_OP = {"o": P_O, "y": P_Y, "==": P_IGUAL, "!=": P_IGUAL, "<": P_REL, ">": P_REL, "<=": P_REL,
           ">=": P_REL, "+": P_SUMA, "-": P_SUMA, "*": P_MULT, "/": P_MULT, "%": P_MULT}
OP_C = {"y": "&&", "o": "||"}


def mangle(nombre):
    if nombre in RESERVADAS_C or nombre.startswith("ap_") or nombre.startswith("__"):
        return nombre + "_"
    return nombre


def cadena_c(s):
    r = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") \
         .replace("\0", "\\0")
    return '"' + r + '"'


def letra_c(c):
    esc = {"\n": "\\n", "\t": "\\t", "'": "\\'", "\\": "\\\\", "\0": "\\0"}
    return "'" + esc.get(c, c) + "'"


def quebrao_c(x):
    s = repr(float(x))
    return s if any(ch in s for ch in ".en") else s + ".0"


class GeneradorC:
    def __init__(self, nombre_fuente):
        self.fuente = nombre_fuente
        self.usadas = {"ap_iniciar"}
        self.globales = []          # líneas de las vainas globales
        self.protos = []
        self.funciones = []         # bloques de texto de cada chamba
        self.lineas = None          # destino actual
        self.nivel = 0
        self.nombres = {}           # id de símbolo -> nombre en C
        self.ambitos = []           # pila de conjuntos de nombres locales visibles
        self.nombres_globales = set()
        self.n_fin = 0
        self.memo = {}
        self.rangos = {}            # contador de un pa -> (mínimo, máximo) si se conocen

    # ----------------------------------------------------------- utilidades
    def w(self, texto):
        self.lineas.append("    " * self.nivel + texto)

    def usar(self, pieza):
        self.usadas.add(pieza)

    def nombre(self, sim):
        return self.nombres[sim.id]

    def nombre_local(self, sim):
        base = mangle(sim.nombre)
        nombre, k = base, 2
        ocupados = self.nombres_globales.union(*self.ambitos) if self.ambitos else self.nombres_globales
        while nombre in ocupados:
            nombre = f"{base}_{k}"
            k += 1
        self.ambitos[-1].add(nombre)
        self.nombres[sim.id] = nombre
        return nombre

    def abrir(self):
        self.ambitos.append(set())

    def cerrar(self):
        self.ambitos.pop()

    def largo_de(self, var: A.Variable):
        t = var.simbolo.tipo
        if t.tamano is not None:
            return str(t.tamano)
        return self.nombre(var.simbolo) + "_largo"

    # ============================================================== programa
    def generar(self, prog: A.Programa):
        # nombres globales primero (vainas globales y chambas)
        for el in prog.elementos:
            if isinstance(el, A.DeclVar) and el.simbolo.es_global:
                self.nombres[el.simbolo.id] = mangle(el.nombre)
                self.nombres_globales.add(mangle(el.nombre))
            elif isinstance(el, A.Chamba) and el.simbolo is not None:
                self.nombres[el.simbolo.id] = mangle(el.nombre)
                self.nombres_globales.add(mangle(el.nombre))

        chambas = [el for el in prog.elementos if isinstance(el, A.Chamba)]
        for ch in chambas:
            self.chamba(ch)

        principal = []
        self.lineas = principal
        self.nivel = 1
        self.abrir()
        self.w("ap_iniciar();")
        for el in prog.elementos:
            if not isinstance(el, A.Chamba):
                self.sentencia(el)
        self.w("return 0;")
        self.cerrar()

        partes = [
            "/*",
            f" * Código C generado por Arepascript a partir de: {self.fuente}",
            " * No lo edites a mano: cambia el archivo .arepa y vuelve a compilar.",
            " */",
            ENCABEZADO.rstrip(),
            "",
            "/* ===================== Biblioteca de apoyo de Arepascript ===================== */",
            "",
            armar(self.usadas),
            "",
        ]
        if self.globales:
            partes += ["/* ============================== Vainas globales ============================== */", ""]
            partes += self.globales + [""]
        if self.protos:
            partes += ["/* ================================== Chambas ================================== */", ""]
            partes += self.protos + [""]
            for f in self.funciones:
                partes += f + [""]
        partes += ["/* ============================ Programa principal ============================ */", "",
                   "int main(void) {"] + principal + ["}", ""]
        return escapar_no_ascii("\n".join(partes))

    def chamba(self, ch: A.Chamba):
        sim = ch.simbolo
        lineas = []
        self.lineas = lineas
        self.nivel = 0
        self.abrir()
        params = []
        for p, t in zip(ch.params, sim.params):
            n = self.nombre_local(p.simbolo)
            if t.arreglo:
                tc = TIPO_C[t.base]
                params.append(f"{tc}{'' if tc.endswith('*') else ' '}*{n}")
                params.append(f"long long {n}_largo")
                self.ambitos[-1].add(f"{n}_largo")
            else:
                params.append(f"{self._decl(t.base)}{n}")
        firma = f"static {self._decl(sim.tipo.base)}{self.nombre(sim)}({', '.join(params) or 'void'})"
        self.protos.append(firma + ";")
        self.w(firma + " {")
        self.nivel = 1
        for s in ch.cuerpo.sentencias:
            self.sentencia(s)
        self.nivel = 0
        self.w("}")
        self.cerrar()
        self.funciones.append(lineas)

    @staticmethod
    def _decl(base):
        """'long long ' o 'const char *' (sin espacio extra después del *)."""
        t = TIPO_C[base]
        return t if t.endswith("*") else t + " "

    # ============================================================ sentencias
    def sentencia(self, s):
        getattr(self, "s_" + type(s).__name__)(s)

    def cuerpo(self, b: A.Bloque):
        self.nivel += 1
        self.abrir()
        for s in b.sentencias:
            self.sentencia(s)
        self.cerrar()
        self.nivel -= 1

    def s_Bloque(self, b):
        self.w("{")
        self.cuerpo(b)
        self.w("}")

    def s_Chamba(self, s):
        pass

    def s_DeclVar(self, d: A.DeclVar):
        sim = d.simbolo
        t = sim.tipo
        if sim.es_global:
            self.global_(d)
            return
        n = self.nombre_local(sim)
        const = "const " if d.constante else ""
        if t.arreglo:
            if d.valor is not None:
                elems = ", ".join(self.ex(e) for e in d.valor.elementos)
                self.w(f"{const}{self._decl(t.base)}{n}[{t.tamano}] = {{{elems}}};")
            elif t.base == CUENTO:
                self.usar("ap_llenar_cuentos")
                self.w(f"const char *{n}[{t.tamano}];")
                self.w(f"ap_llenar_cuentos({n}, {t.tamano});")
            else:
                self.w(f"{self._decl(t.base)}{n}[{t.tamano}] = {{0}};")
            return
        valor = self.ex(d.valor) if d.valor is not None else DEFECTO_C[t.base]
        self.w(f"{const}{self._decl(t.base)}{n} = {valor};")

    def global_(self, d: A.DeclVar):
        sim = d.simbolo
        t = sim.tipo
        n = self.nombre(sim)
        es_fijo = (d.valor is None or isinstance(d.valor, A.Literal) or
                   (isinstance(d.valor, A.ArregloLit) and all(isinstance(e, A.Literal) for e in d.valor.elementos)))
        const = "const " if d.constante and es_fijo else ""
        decl = f"static {const}{self._decl(t.base)}{n}"
        if t.arreglo:
            if d.valor is not None and es_fijo:
                elems = ", ".join(self.ex(e) for e in d.valor.elementos)
                self.globales.append(f"{decl}[{t.tamano}] = {{{elems}}};")
            elif t.base == CUENTO:
                vacios = ", ".join(['""'] * t.tamano)
                self.globales.append(f"{decl}[{t.tamano}] = {{{vacios}}};"
                                     if t.tamano <= 256 else f"{decl}[{t.tamano}];")
                if t.tamano > 256:
                    self.usar("ap_llenar_cuentos")
                    self.w(f"ap_llenar_cuentos({n}, {t.tamano});")
            else:
                self.globales.append(f"{decl}[{t.tamano}] = {{0}};")
            if d.valor is not None and not es_fijo:
                for i, e in enumerate(d.valor.elementos):
                    self.w(f"{n}[{i}] = {self.ex(e)};")
            return
        if es_fijo:
            valor = self.ex(d.valor) if d.valor is not None else DEFECTO_C[t.base]
            self.globales.append(f"{decl} = {valor};")
        else:
            self.globales.append(f"{decl} = {DEFECTO_C[t.base]};")
            self.w(f"{n} = {self.ex(d.valor)};")

    def lugar(self, obj):
        """El texto C de x o x[i] (para asignar o leer)."""
        if isinstance(obj, A.Variable):
            return self.nombre(obj.simbolo)
        return self.ex(obj)

    def s_Asignar(self, a: A.Asignar):
        obj = a.objetivo
        if a.op == "=":
            self.w(f"{self.lugar(obj)} = {self.ex(a.valor)};")
            return
        numerico = obj.tipo.base in (TA_COMPLETO, QUEBRAO)
        if numerico and a.op in ("+=", "-=", "*="):
            self.w(f"{self.lugar(obj)} {a.op} {self.ex(a.valor)};")
            return
        # /=, %= o cuento += : x = x / v (con el índice calculado una sola vez)
        if isinstance(obj, A.Indice):
            tc = TIPO_C[obj.tipo.base]
            self.w("{")
            self.nivel += 1
            self.w(f"{tc}{'' if tc.endswith('*') else ' '}*ap_p = &{self.lugar(obj)};")
            self.memo[id(obj)] = "(*ap_p)"
            self.w(f"*ap_p = {self.ex(a.valor_total)};")
            del self.memo[id(obj)]
            self.nivel -= 1
            self.w("}")
            return
        self.w(f"{self.lugar(obj)} = {self.ex(a.valor_total)};")

    def s_Si(self, s: A.Si):
        for k, (cond, bloque) in enumerate(s.ramas):
            palabra = "if" if k == 0 else "} else if"
            self.w(f"{palabra} ({self.ex(cond)}) {{")
            self.cuerpo(bloque)
        if s.sino is not None:
            self.w("} else {")
            self.cuerpo(s.sino)
        self.w("}")

    def s_Mientras(self, m: A.Mientras):
        self.w(f"while ({self.ex(m.condicion)}) {{")
        self.cuerpo(m.cuerpo)
        self.w("}")

    def s_Pa(self, p: A.Pa):
        self.abrir()
        desde = self.ex(p.desde)
        hasta_fijo = constante(p.hasta) is not None
        hasta = self.ex(p.hasta)
        i = self.nombre_local(p.simbolo)
        a, b = constante(p.desde), constante(p.hasta)
        if a is not None and b is not None:
            # se sabe entre qué valores se mueve el contador: sirve para no revisar índices
            self.rangos[p.simbolo.id] = (min(a, b), max(a, b))
        comp = "<=" if p.paso > 0 else ">="
        paso = {1: f"{i}++", -1: f"{i}--"}.get(p.paso, f"{i} += {p.paso}" if p.paso > 0 else f"{i} -= {-p.paso}")
        if hasta_fijo:
            self.w(f"for (long long {i} = {desde}; {i} {comp} {hasta}; {paso}) {{")
        else:
            self.n_fin += 1
            fin = f"ap_fin{self.n_fin}"
            self.w(f"for (long long {i} = {desde}, {fin} = {hasta}; {i} {comp} {fin}; {paso}) {{")
        self.nivel += 1
        for s in p.cuerpo.sentencias:
            self.sentencia(s)
        self.nivel -= 1
        self.w("}")
        self.cerrar()

    def s_YaTa(self, s):
        self.w("break;")

    def s_Sigue(self, s):
        self.w("continue;")

    def s_Chao(self, s):
        self.w("exit(0);")

    def s_Devuelve(self, d):
        self.w("return;" if d.valor is None else f"return {self.ex(d.valor)};")

    def s_Suelta(self, s: A.Suelta):
        # En Arepascript primero se calculan todos los valores (de izquierda a
        # derecha) y después se imprimen. En C el orden en que se calculan los
        # argumentos de printf no está definido, así que si hay chambas o arreglos
        # de por medio, los valores se calculan antes en variables temporales.
        variables = [e for e in s.args if not e.tipo.arreglo and self._valor_fijo(e) is None]
        hay_arreglo = any(e.tipo.arreglo for e in s.args)
        temporales = variables if (variables and hay_arreglo) or \
            (len(variables) >= 2 and any(_llama_chamba(e) for e in variables)) else []
        if temporales:
            self.w("{")
            self.nivel += 1
            for e in temporales:
                self.n_fin += 1
                nombre = f"ap_v{self.n_fin}"
                self.w(f"{self._decl(e.tipo.base)}{nombre} = {self.ex(e)};")
                self.memo[id(e)] = nombre

        fmt, args = [], []

        def soltar():
            if not fmt and not args:
                return
            texto = "".join(fmt)
            if not args and texto == "\\n":
                self.w("putchar('\\n');")
            elif not args:
                self.w(f'fputs("{texto}", stdout);')
            else:
                self.w(f'printf("{texto}", {", ".join(args)});')
            fmt.clear()
            args.clear()

        for e in s.args:
            t = e.tipo
            if t.arreglo:
                soltar()
                pieza = f"ap_mostrar_{SUFIJO_ARREGLO[t.base]}"
                self.usar(pieza)
                self.w(f"{pieza}({self.ex(e)}, {self.largo_de(e)});")
                continue
            fijo = self._valor_fijo(e)
            if fijo is not None:
                # un valor que se conoce al compilar se escribe directo en el texto del printf
                fmt.append(cadena_c(_como_texto(fijo, t.base))[1:-1].replace("%", "%%"))
                continue
            codigo = self.ex(e)
            if t.base == TA_COMPLETO:
                fmt.append("%lld"); args.append(codigo)
            elif t.base == QUEBRAO:
                self.usar("ap_q"); fmt.append("%s"); args.append(f"ap_q({codigo})")
            elif t.base == CUENTO:
                fmt.append("%s"); args.append(codigo)
            elif t.base == LETRA:
                fmt.append("%c"); args.append(codigo)
            else:
                self.usar("ap_b"); fmt.append("%s"); args.append(f"ap_b({codigo})")
        if s.salto:
            fmt.append("\\n")
        soltar()
        if temporales:
            for e in temporales:
                del self.memo[id(e)]
            self.nivel -= 1
            self.w("}")

    @staticmethod
    def _valor_fijo(e):
        """Valor de la expresión si se conoce al compilar (y se puede escribir en un printf)."""
        v = constante(e)
        if isinstance(e, A.Llamada) and e.nombre == "largo" and e.args[0].tipo.tamano is not None:
            v = e.args[0].tipo.tamano
        if v is None or (e.tipo.base == LETRA and v == "\0"):
            return None
        if e.tipo.base == CUENTO and "\0" in v:
            return None
        return v

    def s_Agarra(self, s: A.Agarra):
        f = LEER[s.objetivo.tipo.base]
        self.usar(f)
        self.w(f"{self.lugar(s.objetivo)} = {f}({s.linea});")

    def s_LlamadaSent(self, s):
        self.w(f"{self.ex(s.llamada)};")

    # =========================================================== expresiones
    def ex(self, e, minimo=0):
        """Texto C de la expresión, con paréntesis si su precedencia es menor que `minimo`."""
        codigo, prec = self.expr(e)
        return f"({codigo})" if prec < minimo else codigo

    def expr(self, e):
        if id(e) in self.memo:
            return self.memo[id(e)], P_ATOMO
        return getattr(self, "e_" + type(e).__name__)(e)

    def e_Literal(self, e):
        v, c = e.valor, e.clase
        if c == TA_COMPLETO:
            s = str(v) + ("LL" if abs(v) > 2**31 - 1 else "")
            return s, (P_UNARIO if v < 0 else P_ATOMO)
        if c == QUEBRAO:
            s = quebrao_c(v)
            return s, (P_UNARIO if s.startswith("-") else P_ATOMO)
        if c == CUENTO:
            return cadena_c(v), P_ATOMO
        if c == LETRA:
            return letra_c(v), P_ATOMO
        return ("true" if v else "false"), P_ATOMO

    def e_Variable(self, e):
        return self.nombre(e.simbolo), P_ATOMO

    def e_Indice(self, e):
        arr = self.nombre(e.arreglo.simbolo)
        t = e.arreglo.simbolo.tipo
        idx = e.indice
        if isinstance(idx, A.Literal) and t.tamano is not None:
            return f"{arr}[{idx.valor}]", P_POSTFIJO
        if isinstance(idx, A.Variable) and t.tamano is not None and idx.simbolo.id in self.rangos:
            minimo, maximo = self.rangos[idx.simbolo.id]
            if 0 <= minimo and maximo < t.tamano:
                # el contador del pa nunca se sale del arreglo: no hace falta revisarlo
                return f"{arr}[{self.ex(idx)}]", P_POSTFIJO
        self.usar("ap_i")
        return f"{arr}[ap_i({self.ex(idx)}, {self.largo_de(e.arreglo)}, \"{e.arreglo.nombre}\", {e.linea})]", P_POSTFIJO

    def e_Convertir(self, e):
        return f"(double){self.ex(e.expr, P_UNARIO)}", P_UNARIO

    def e_Unaria(self, e):
        if e.op == "-":
            dentro = self.ex(e.expr, P_UNARIO)
            if dentro.startswith("-"):
                dentro = f"({dentro})"
            return f"-{dentro}", P_UNARIO
        return f"!{self.ex(e.expr, P_UNARIO)}", P_UNARIO

    @staticmethod
    def _divisor_seguro(e):
        return isinstance(e, A.Literal) and e.valor != 0

    def e_Binaria(self, e):
        o = e.op
        base = e.izq.tipo.base
        if o == "+" and base == CUENTO:
            self.usar("ap_concat")
            return f"ap_concat({self.ex(e.izq)}, {self.ex(e.der)})", P_POSTFIJO
        if o in ("/", "%") and not self._divisor_seguro(e.der):
            f = {"/": "ap_div" if base == TA_COMPLETO else "ap_divq", "%": "ap_mod"}[o]
            self.usar(f)
            return f"{f}({self.ex(e.izq)}, {self.ex(e.der)}, {e.linea})", P_POSTFIJO
        if base == CUENTO and o in ("==", "!=", "<", ">", "<=", ">="):
            prec = PREC_OP[o]
            return f"strcmp({self.ex(e.izq)}, {self.ex(e.der)}) {o} 0", prec
        prec = PREC_OP[o]
        izq = self.ex(e.izq, prec)
        der = self.ex(e.der, prec + 1)    # el de la derecha se agrupa: a - (b - c)
        if o == "o":
            # gcc avisa si se mezclan && y || sin paréntesis
            if isinstance(e.izq, A.Binaria) and e.izq.op == "y":
                izq = f"({izq})"
            if isinstance(e.der, A.Binaria) and e.der.op == "y" and not der.startswith("("):
                der = f"({der})"
        return f"{izq} {OP_C.get(o, o)} {der}", prec

    def e_Llamada(self, e):
        sim = e.simbolo
        n = e.nombre
        if sim.categoria == "nativa":
            arg = e.args[0]
            if n == "largo":
                return self.largo_de(arg), P_ATOMO
            if n == "a_quebrao":
                return self.expr(arg)
            if n == "a_completo":
                self.usar("ap_a_completo")
                return f"ap_a_completo({self.ex(arg)}, {e.linea})", P_POSTFIJO
            if n == "a_cuento":
                b = arg.tipo.base
                if b == CUENTO:
                    return self.expr(arg)
                if b == SI_O_NO:
                    self.usar("ap_b")
                    return f"ap_b({self.ex(arg)})", P_POSTFIJO
                f = {TA_COMPLETO: "ap_cuento_entero", QUEBRAO: "ap_cuento_quebrao", LETRA: "ap_cuento_letra"}[b]
                self.usar(f)
                return f"{f}({self.ex(arg)})", P_POSTFIJO
            f = f"ap_{n}"
            self.usar(f)
            return f"{f}({', '.join(self.ex(a) for a in e.args)})", P_POSTFIJO
        partes = []
        for a, t in zip(e.args, sim.params):
            if t.arreglo:
                partes.append(self.nombre(a.simbolo))
                partes.append(self.largo_de(a))
            else:
                partes.append(self.ex(a))
        return f"{self.nombre(sim)}({', '.join(partes)})", P_POSTFIJO


def _como_texto(v, base):
    if base == QUEBRAO:
        return formatear_quebrao(v)
    if base == SI_O_NO:
        return "chevere" if v else "nada_que_ver"
    return str(v)


def _llama_chamba(e):
    """¿La expresión llama a alguna chamba del usuario?"""
    if isinstance(e, A.Llamada) and e.simbolo is not None and e.simbolo.categoria == "chamba":
        return True
    for hijo in vars(e).values():
        if isinstance(hijo, A.Expr) and _llama_chamba(hijo):
            return True
        if isinstance(hijo, list) and any(isinstance(h, A.Expr) and _llama_chamba(h) for h in hijo):
            return True
    return False


def generar_c(programa, nombre_fuente):
    return GeneradorC(nombre_fuente).generar(programa)
