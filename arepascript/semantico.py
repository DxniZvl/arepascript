"""FASE 3: Análisis semántico.

Recorre el AST y revisa que el programa tenga sentido, aunque esté bien
escrito. Por ejemplo:
  * que cada vaina exista antes de usarse y no se declare dos veces;
  * que los tipos coincidan (no guardar un cuento en un ta_completo);
  * que un pichirre no cambie su valor;
  * que las chambas se llamen con la cantidad y el tipo de datos correctos;
  * que ya_ta / sigue estén dentro de un ciclo y devuelve dentro de una chamba.

Mientras revisa, también:
  * anota en cada expresión su tipo (atributo `tipo`);
  * enlaza cada uso de un nombre con su símbolo de la tabla de símbolos;
  * agrega conversiones automáticas (coerciones) de ta_completo a quebrao;
  * calcula las expresiones constantes (plegado de constantes): 2 * 3 → 6.

No se detiene en el primer error: los junta todos y los reporta al final.
"""

import difflib

from . import arbol as A
from . import operaciones as op
from .errores import Advertencia, ErrorCompilacion, ErroresDeCompilacion
from .simbolos import Simbolo, TablaSimbolos
from .tipos import (CUENTO, LETRA, QUEBRAO, SI_O_NO, TA_COMPLETO, T_BOOL, T_CUENTO,
                    T_DECIMAL, T_ENTERO, T_ERROR, T_VACIO, Tipo, asignable)

# Chambas que ya vienen con el lenguaje: nombre -> (parámetros, tipo que devuelve)
# "arreglo" acepta cualquier arreglo; "escalar" cualquier valor que no sea arreglo.
NATIVAS = {
    "largo": (["arreglo"], T_ENTERO),
    "decimales": ([T_DECIMAL, T_ENTERO], T_CUENTO),
    "plata": ([T_DECIMAL], T_CUENTO),
    "a_quebrao": ([T_DECIMAL], T_DECIMAL),
    "a_completo": ([T_DECIMAL], T_ENTERO),
    "a_cuento": (["escalar"], T_CUENTO),
    "minusculas": ([T_CUENTO], T_CUENTO),
    "mayusculas": ([T_CUENTO], T_CUENTO),
}


def constante(e):
    """Si la expresión vale siempre lo mismo (números, pichirres y cuentas entre
    ellos), devuelve su valor; si no, None."""
    if isinstance(e, A.Literal):
        return e.valor
    if isinstance(e, A.Variable) and e.simbolo is not None and e.simbolo.categoria == "pichirre":
        return e.simbolo.valor_constante
    if isinstance(e, A.Convertir):
        v = constante(e.expr)
        return None if v is None else op.convertir(v, e.destino)
    if isinstance(e, A.Binaria) and e.op not in ("y", "o"):
        a, b = constante(e.izq), constante(e.der)
        if a is None or b is None or e.izq.tipo is None or e.izq.tipo.es_error:
            return None
        try:
            return op.aplicar_binaria(e.op, a, b, e.izq.tipo.base)
        except (op.DivisionEntreCero, TypeError):
            return None
    if isinstance(e, A.Unaria):
        a = constante(e.expr)
        return None if a is None or e.expr.tipo is None else op.aplicar_unaria(e.op, a, e.expr.tipo.base)
    return None


class Contexto:
    def __init__(self, chamba=None):
        self.chamba = chamba        # símbolo de la chamba actual (None = programa principal)
        self.ciclos = 0             # cuántos ciclos hay abiertos alrededor


class Semantico:
    def __init__(self):
        self.tabla = TablaSimbolos()
        self.errores = []
        self.advertencias = []
        self.ctx = Contexto()
        self.nombres_ir = {}        # por chamba: nombre -> cuántas veces se ha usado
        self.chambas = []           # nodos Chamba en orden
        for nombre, (ps, ret) in NATIVAS.items():
            s = Simbolo(nombre, "nativa", ret, params=[p if isinstance(p, Tipo) else p for p in ps])
            self.tabla.declarar(s)

    # ---------------------------------------------------------- utilidades
    def error(self, nodo, mensaje, pista=None, largo=1):
        self.errores.append(ErrorCompilacion("semántico", mensaje, nodo.linea, nodo.columna, largo, pista))

    def advertir(self, nodo, mensaje, pista=None, largo=1):
        self.advertencias.append(Advertencia("semántico", mensaje, nodo.linea, nodo.columna, largo, pista))

    def sugerir(self, nombre):
        cand = difflib.get_close_matches(nombre, [n for n in self.tabla.nombres_visibles()], n=1, cutoff=0.6)
        return f"¿quisiste decir '{cand[0]}'?" if cand else None

    def nombre_ir(self, nombre):
        """Nombre único dentro de la chamba actual (para el código intermedio)."""
        clave = self.ctx.chamba.nombre if self.ctx.chamba else "<principal>"
        usados = self.nombres_ir.setdefault(clave, {})
        n = usados.get(nombre, 0) + 1
        usados[nombre] = n
        return nombre if n == 1 else f"{nombre}_{n}"

    def declarar(self, nodo, nombre, categoria, tipo):
        es_global = self.ctx.chamba is None and self.tabla.actual.nivel == 0
        s = Simbolo(nombre, categoria, tipo, nodo.linea, nodo.columna, es_global=es_global)
        previo = self.tabla.declarar(s)
        if previo is not None:
            if previo.categoria == "nativa":
                self.error(nodo, f"'{nombre}' es una chamba que ya trae el lenguaje; usa otro nombre.")
            else:
                que = "una chamba" if previo.categoria == "chamba" else f"un {previo.categoria}" \
                    if previo.categoria == "pichirre" else "una vaina"
                self.error(nodo, f"Ya existe {que} llamada '{nombre}' en este bloque "
                                 f"(declarada en la línea {previo.linea}).",
                           pista="cada nombre se declara una sola vez por bloque")
            return s
        if categoria != "chamba":
            s.nombre_ir = self.nombre_ir(nombre)
        return s

    def cerrar_ambito(self):
        for s in self.tabla.cerrar():
            if not s.usado and s.categoria in ("vaina", "pichirre"):
                nodo = A.Nodo(s.linea, s.columna)
                self.advertir(nodo, f"La {('vaina' if s.categoria == 'vaina' else 'constante')} "
                                    f"'{s.nombre}' se declaró pero nunca se usó.")

    def resolver_tipo(self, t: A.TipoAST, permite_sin_tamano=False):
        if not t.arreglo:
            return Tipo(t.base)
        if t.tamano is None:
            return Tipo(t.base, True, None)
        tam_expr = self.expr(t.tamano)
        t.tamano = tam_expr
        if tam_expr.tipo.es_error:
            return Tipo(t.base, True, 1)
        valor = self.constante(tam_expr)
        if tam_expr.tipo != T_ENTERO or valor is None:
            self.error(tam_expr, "El tamaño de un arreglo tiene que ser un ta_completo fijo "
                                 "(un número o un pichirre).",
                       pista="por ejemplo: vaina notas: quebrao[5]; o pichirre N = 5; ... quebrao[N]")
            return Tipo(t.base, True, 1)
        if valor <= 0:
            self.error(tam_expr, f"El tamaño de un arreglo tiene que ser mayor que 0 (es {valor}).")
            return Tipo(t.base, True, 1)
        return Tipo(t.base, True, valor)

    def constante(self, e):
        return constante(e)

    def coercion(self, e, destino: Tipo):
        """Convierte e a `destino` si hace falta (solo ta_completo → quebrao)."""
        if destino.base == QUEBRAO and not destino.arreglo and e.tipo == T_ENTERO:
            if isinstance(e, A.Literal):
                nuevo = A.Literal(e.linea, e.columna, float(e.valor), QUEBRAO)
            else:
                nuevo = A.Convertir(e.linea, e.columna, e, QUEBRAO)
            nuevo.tipo = T_DECIMAL
            return nuevo
        return e

    # ================================================================ programa
    def analizar(self, prog: A.Programa):
        # Pasada 1: registrar todas las chambas, para poder llamarlas antes de definirlas.
        for el in prog.elementos:
            if isinstance(el, A.Chamba):
                self.registrar_chamba(el)
        # Pasada 2: revisar todo en orden.
        self.lista(prog.elementos)
        for s in self.tabla.global_.simbolos.values():
            if not s.usado and s.categoria in ("vaina", "pichirre"):
                self.advertir(A.Nodo(s.linea, s.columna), f"'{s.nombre}' se declaró pero nunca se usó.")
        if self.errores:
            raise ErroresDeCompilacion(sorted(self.errores, key=lambda e: (e.linea, e.columna)))
        return self.tabla

    def registrar_chamba(self, ch: A.Chamba):
        ret = T_VACIO
        if ch.tipo_ret is not None:
            ret = self.resolver_tipo(ch.tipo_ret)
            if ret.arreglo:
                self.error(ch.tipo_ret, "Una chamba no puede devolver un arreglo.",
                           pista="recibe el arreglo como parámetro y modifícalo ahí")
                ret = T_ERROR
        params, nombres = [], []
        for p in ch.params:
            params.append(self.resolver_tipo(p.tipo_ast))
            nombres.append(p.nombre)
        s = self.declarar(ch, ch.nombre, "chamba", ret)
        s.params, s.nombres_params = params, nombres
        s.usado = True
        ch.simbolo = s

    def lista(self, sentencias):
        termino, avisado = None, False
        for s in sentencias:
            if termino is not None and not avisado:
                self.advertir(s, f"Este código nunca se ejecuta (está después de '{termino}').")
                avisado = True   # avisar una sola vez por bloque
            self.sentencia(s)
            if termino is None:
                if isinstance(s, A.Devuelve):
                    termino = "devuelve"
                elif isinstance(s, (A.YaTa, A.Sigue, A.Chao)):
                    termino = {A.YaTa: "ya_ta", A.Sigue: "sigue", A.Chao: "chao"}[type(s)]

    def bloque(self, b: A.Bloque, nombre="bloque"):
        self.tabla.abrir(f"{nombre} (línea {b.linea})")
        self.lista(b.sentencias)
        self.cerrar_ambito()

    # ============================================================== sentencias
    def sentencia(self, s):
        metodo = getattr(self, "s_" + type(s).__name__)
        metodo(s)

    def s_Bloque(self, s):
        self.bloque(s)

    def s_Chamba(self, ch: A.Chamba):
        if self.ctx.chamba is not None or self.tabla.actual.nivel != 0:
            self.error(ch, "Las chambas se definen afuera, no dentro de otro bloque.")
            return
        sim = ch.simbolo
        if sim is None:
            return
        previo_ctx = self.ctx
        self.ctx = Contexto(sim)
        self.tabla.abrir(f"chamba {ch.nombre}")
        for p, t in zip(ch.params, sim.params):
            ps = self.declarar(p, p.nombre, "parametro", t)
            ps.usado = True
            p.simbolo = ps
        self.lista(ch.cuerpo.sentencias)
        if sim.tipo != T_VACIO and not sim.tipo.es_error and not self.siempre_termina(ch.cuerpo):
            self.error(ch, f"La chamba '{ch.nombre}' tiene que devolver un {sim.tipo} en todos los caminos.",
                       pista="agrega 'devuelve ...;' al final", largo=len("chamba"))
        self.cerrar_ambito()
        self.ctx = previo_ctx

    def siempre_termina(self, s):
        if isinstance(s, (A.Devuelve, A.Chao)):
            return True
        if isinstance(s, A.Bloque):
            return any(self.siempre_termina(x) for x in s.sentencias)
        if isinstance(s, A.Si):
            return s.sino is not None and all(self.siempre_termina(b) for _, b in s.ramas) \
                and self.siempre_termina(s.sino)
        return False

    def s_DeclVar(self, d: A.DeclVar):
        tipo = None
        if d.tipo_ast is not None:
            tipo = self.resolver_tipo(d.tipo_ast)
        if d.valor is not None:
            if isinstance(d.valor, A.ArregloLit):
                d.valor, tipo = self.arreglo_literal(d.valor, tipo)
            else:
                d.valor = self.expr(d.valor)
                vt = d.valor.tipo
                if vt == T_VACIO:
                    self.error(d.valor, "Esa chamba no devuelve nada, así que no se puede guardar.")
                    vt = T_ERROR
                if vt.arreglo:
                    self.error(d.valor, "Un arreglo no se puede copiar entero a otro.",
                               pista="crea el arreglo nuevo y copia elemento por elemento con un pa")
                    vt = T_ERROR
                if tipo is None:
                    tipo = vt
                elif tipo.arreglo:
                    self.error(d.valor, "Un arreglo se inicializa con una lista entre corchetes: [1, 2, 3].")
                elif not asignable(tipo, vt):
                    self.error(d.valor, f"Epa, chamo, eso no es {tipo}: '{d.nombre}' es {tipo} "
                                        f"y le estás dando un {vt}.", pista=self.pista_conversion(tipo, vt))
                else:
                    d.valor = self.coercion(d.valor, tipo)
        elif d.constante:
            self.error(d, f"El pichirre '{d.nombre}' necesita su valor desde el principio.",
                       pista=f"pichirre {d.nombre} = ...;", largo=len("pichirre"))
        tipo = tipo or T_ERROR
        sim = self.declarar(d, d.nombre, "pichirre" if d.constante else "vaina", tipo)
        if d.constante and d.valor is not None and not tipo.arreglo:
            sim.valor_constante = self.constante(d.valor)
        d.simbolo = sim

    def pista_conversion(self, destino, origen):
        if destino == T_ENTERO and origen == T_DECIMAL:
            return "un quebrao no cabe en un ta_completo; usa a_completo(x) para quitarle los decimales"
        if destino == T_CUENTO and not origen.arreglo:
            return "para convertir a texto usa a_cuento(x)"
        return None

    def arreglo_literal(self, lit: A.ArregloLit, tipo_declarado):
        elementos = [self.expr(e) for e in lit.elementos]
        if not elementos:
            self.error(lit, "La lista está vacía.", pista="si quieres un arreglo vacío declara su tamaño: ta_completo[5]")
            return lit, T_ERROR
        tipos = [e.tipo for e in elementos if not e.tipo.es_error]
        if tipo_declarado is not None and not tipo_declarado.arreglo:
            self.error(lit, f"Una lista [..] solo se puede guardar en un arreglo, no en un {tipo_declarado}.")
            return lit, T_ERROR
        if tipo_declarado is not None:
            base = Tipo(tipo_declarado.base)
        elif tipos and all(t.es_numero for t in tipos):
            base = T_DECIMAL if any(t == T_DECIMAL for t in tipos) else T_ENTERO
        elif tipos:
            base = tipos[0]
        else:
            return lit, T_ERROR
        for i, e in enumerate(elementos):
            if e.tipo.es_error:
                continue
            if e.tipo.arreglo or not asignable(base, e.tipo):
                self.error(e, f"Todos los elementos de la lista tienen que ser {base}, y este es {e.tipo}.")
            else:
                elementos[i] = self.coercion(e, base)
        lit.elementos = elementos
        tipo = Tipo(base.base, True, len(elementos))
        if tipo_declarado is not None and tipo_declarado.tamano is not None \
                and tipo_declarado.tamano != len(elementos):
            self.error(lit, f"El arreglo es de {tipo_declarado.tamano} elementos, pero la lista tiene {len(elementos)}.")
        lit.tipo = tipo
        return lit, tipo

    def objetivo(self, obj, accion):
        """Revisa lo que está a la izquierda de '=' o dentro de agarra()."""
        if isinstance(obj, A.Variable):
            obj = self.expr(obj, como_objetivo=True)
            s = obj.simbolo
            if s is None:
                return obj
            if s.categoria == "pichirre":
                self.error(obj, f"Ese pichirre no suelta el valor: '{s.nombre}' es una constante "
                                f"y no se puede {accion}.", largo=len(s.nombre))
            elif s.categoria == "contador":
                self.error(obj, f"No cambies el contador '{s.nombre}' del ciclo pa; el ciclo lo maneja solo.",
                           largo=len(s.nombre))
            elif s.tipo.arreglo:
                self.error(obj, f"'{s.nombre}' es un arreglo completo; hay que {accion} un elemento a la vez.",
                           pista=f"por ejemplo {s.nombre}[0]", largo=len(s.nombre))
                obj.tipo = T_ERROR
            return obj
        obj = self.expr(obj, como_objetivo=True)
        s = obj.arreglo.simbolo
        if s is not None and s.categoria == "pichirre":
            self.error(obj, f"Ese pichirre no suelta el valor: el arreglo '{s.nombre}' es constante.",
                       largo=len(s.nombre))
        return obj

    def s_Asignar(self, a: A.Asignar):
        a.objetivo = self.objetivo(a.objetivo, "cambiar")
        a.valor = self.expr(a.valor)
        t_obj, t_val = a.objetivo.tipo, a.valor.tipo
        if t_obj.es_error or t_val.es_error:
            return
        if t_val == T_VACIO:
            self.error(a.valor, "Esa chamba no devuelve nada, así que no se puede guardar.")
            return
        if a.op != "=":
            # x += v se revisa como x = x + v
            simple = a.op[0]
            combinado = A.Binaria(a.linea, a.columna, simple, a.objetivo, a.valor)
            combinado = self.e_Binaria(combinado, ya_revisados=True)
            a.valor_total = combinado
            t_val = combinado.tipo
            if t_val.es_error:
                return
            if not asignable(t_obj, t_val):
                self.error(a.valor, f"Epa, chamo, eso no es {t_obj}: el resultado de '{a.op}' es {t_val}.",
                           pista=self.pista_conversion(t_obj, t_val))
            else:
                a.valor_total = self.coercion(combinado, t_obj)
                a.valor = self.coercion(a.valor, t_obj) if simple in "+-*" else a.valor
            return
        if not asignable(t_obj, t_val):
            nombre = a.objetivo.nombre if isinstance(a.objetivo, A.Variable) else a.objetivo.arreglo.nombre
            self.error(a.valor, f"Epa, chamo, eso no es {t_obj}: '{nombre}' guarda {t_obj} "
                                f"y le estás dando un {t_val}.", pista=self.pista_conversion(t_obj, t_val))
            return
        a.valor = self.coercion(a.valor, t_obj)

    def condicion(self, e, palabra):
        e = self.expr(e)
        if not e.tipo.es_error and e.tipo != T_BOOL:
            self.error(e, f"Epa, chamo, la condición del {palabra} tiene que ser si_o_no, pero es {e.tipo}.",
                       pista="compara con algo, por ejemplo (x != 0) o (nombre == \"Ana\")")
        return e

    def s_Si(self, s: A.Si):
        s.ramas = [(self.condicion(c, "si"), b) for c, b in s.ramas]
        for _, b in s.ramas:
            self.bloque(b, "si")
        if s.sino is not None:
            self.bloque(s.sino, "sino")

    def s_Mientras(self, m: A.Mientras):
        m.condicion = self.condicion(m.condicion, "mientras")
        self.ctx.ciclos += 1
        self.bloque(m.cuerpo, "mientras")
        self.ctx.ciclos -= 1

    def s_Pa(self, p: A.Pa):
        p.desde = self.expr(p.desde)
        p.hasta = self.expr(p.hasta)
        for e, que in ((p.desde, "desde"), (p.hasta, "hasta")):
            if not e.tipo.es_error and e.tipo != T_ENTERO:
                self.error(e, f"El valor de '{que}' en un ciclo pa tiene que ser ta_completo, y es {e.tipo}.",
                           pista="usa a_completo(x) si es un quebrao")
        self.tabla.abrir(f"pa {p.variable} (línea {p.linea})")
        p.simbolo = self.declarar(p, p.variable, "contador", T_ENTERO)
        p.simbolo.usado = True
        self.ctx.ciclos += 1
        self.lista(p.cuerpo.sentencias)
        self.ctx.ciclos -= 1
        self.cerrar_ambito()

    def s_YaTa(self, s):
        if self.ctx.ciclos == 0:
            self.error(s, "'ya_ta' solo se usa dentro de un ciclo (mientras o pa).", largo=5)

    def s_Sigue(self, s):
        if self.ctx.ciclos == 0:
            self.error(s, "'sigue' solo se usa dentro de un ciclo (mientras o pa).", largo=5)

    def s_Chao(self, s):
        pass

    def s_Devuelve(self, d: A.Devuelve):
        ch = self.ctx.chamba
        if ch is None:
            self.error(d, "'devuelve' solo se usa dentro de una chamba.",
                       pista="para terminar el programa usa chao;", largo=8)
            if d.valor is not None:
                d.valor = self.expr(d.valor)
            return
        if d.valor is None:
            if ch.tipo != T_VACIO and not ch.tipo.es_error:
                self.error(d, f"La chamba '{ch.nombre}' tiene que devolver un {ch.tipo}.", largo=8)
            return
        d.valor = self.expr(d.valor)
        if ch.tipo == T_VACIO:
            self.error(d.valor, f"La chamba '{ch.nombre}' no devuelve nada, así que aquí no va un valor.",
                       pista=f"si quieres que devuelva algo: chamba {ch.nombre}(...): {d.valor.tipo} {{")
        elif not asignable(ch.tipo, d.valor.tipo) or d.valor.tipo == T_VACIO:
            self.error(d.valor, f"Epa, chamo, la chamba '{ch.nombre}' devuelve {ch.tipo} y esto es {d.valor.tipo}.",
                       pista=self.pista_conversion(ch.tipo, d.valor.tipo))
        else:
            d.valor = self.coercion(d.valor, ch.tipo)

    def s_Suelta(self, s: A.Suelta):
        s.args = [self.expr(a) for a in s.args]
        for a in s.args:
            if a.tipo == T_VACIO:
                self.error(a, "Esa chamba no devuelve nada, así que no hay nada que mostrar.")
        if not s.salto and not s.args:
            self.error(s, "suelta_pegao necesita al menos un valor.", largo=len("suelta_pegao"))

    def s_Agarra(self, s: A.Agarra):
        s.objetivo = self.objetivo(s.objetivo, "leer")

    def s_LlamadaSent(self, s: A.LlamadaSent):
        s.llamada = self.expr(s.llamada, permite_vacio=True)

    # ============================================================= expresiones
    def expr(self, e, como_objetivo=False, permite_vacio=False):
        metodo = getattr(self, "e_" + type(e).__name__)
        if isinstance(e, A.Variable):
            r = metodo(e, como_objetivo)
        elif isinstance(e, A.Llamada):
            r = metodo(e, permite_vacio)
        else:
            r = metodo(e)
        assert r.tipo is not None, type(e)
        return r

    def e_Literal(self, e):
        e.tipo = Tipo(e.clase)
        return e

    def e_Variable(self, e: A.Variable, como_objetivo=False):
        s = self.tabla.buscar(e.nombre)
        if s is None:
            self.error(e, f"¿Y esa vaina de dónde salió? No existe ninguna vaina llamada '{e.nombre}'.",
                       pista=self.sugerir(e.nombre) or "declárala antes de usarla: vaina "
                       f"{e.nombre}: ta_completo;", largo=len(e.nombre))
            e.tipo = T_ERROR
            return e
        if s.categoria in ("chamba", "nativa"):
            self.error(e, f"'{e.nombre}' es una chamba; para usarla escribe {e.nombre}(...).", largo=len(e.nombre))
            e.tipo = T_ERROR
            return e
        if not como_objetivo:
            s.usado = True
        e.simbolo = s
        e.tipo = s.tipo
        return e

    def e_Indice(self, e: A.Indice):
        e.arreglo = self.e_Variable(e.arreglo)
        e.arreglo.simbolo and setattr(e.arreglo.simbolo, "usado", True)
        e.indice = self.expr(e.indice)
        ta = e.arreglo.tipo
        e.tipo = T_ERROR
        if ta.es_error:
            return e
        if not ta.arreglo:
            self.error(e, f"'{e.arreglo.nombre}' no es un arreglo, así que no se le puede poner [ ].",
                       largo=len(e.arreglo.nombre))
            return e
        e.tipo = ta.elemento()
        if e.indice.tipo.es_error:
            return e
        if e.indice.tipo != T_ENTERO:
            self.error(e.indice, f"La posición en un arreglo tiene que ser un ta_completo, y es {e.indice.tipo}.")
            return e
        k = self.constante(e.indice)
        if k is not None and ta.tamano is not None and not (0 <= k < ta.tamano):
            self.error(e.indice, f"Epa, te saliste del arreglo: la posición {k} no existe en "
                                 f"'{e.arreglo.nombre}', que tiene {ta.tamano} elementos (del 0 al {ta.tamano - 1}).")
        return e

    def e_ArregloLit(self, e):
        self.error(e, "Una lista [...] solo se puede usar al declarar un arreglo.",
                   pista="vaina numeros = [1, 2, 3];")
        for x in e.elementos:
            self.expr(x)
        e.tipo = T_ERROR
        return e

    def e_Convertir(self, e):
        return e

    def e_Unaria(self, e: A.Unaria):
        e.expr = self.expr(e.expr)
        t = e.expr.tipo
        e.tipo = T_ERROR
        if t.es_error:
            return e
        if e.op == "-":
            if not t.es_numero:
                self.error(e, f"Solo los números pueden ser negativos, y esto es {t}.")
                return e
            e.tipo = t
        else:
            if t != T_BOOL:
                self.error(e, f"'no' solo funciona con si_o_no, y esto es {t}.")
                return e
            e.tipo = T_BOOL
        return self.plegar(e)

    def e_Binaria(self, e: A.Binaria, ya_revisados=False):
        if not ya_revisados:
            e.izq = self.expr(e.izq)
            e.der = self.expr(e.der)
        a, b = e.izq.tipo, e.der.tipo
        e.tipo = T_ERROR
        if a.es_error or b.es_error:
            return e
        if a == T_VACIO or b == T_VACIO:
            self.error(e.izq if a == T_VACIO else e.der, "Esa chamba no devuelve nada, no se puede usar en una cuenta.")
            return e
        o = e.op
        nombre_op = {"+": "sumar", "-": "restar", "*": "multiplicar", "/": "dividir", "%": "sacar el residuo de"}
        if a.arreglo or b.arreglo:
            self.error(e, f"No se puede usar '{o}' con un arreglo completo; usa sus elementos, como x[0].")
            return e
        if o in ("+", "-", "*", "/"):
            if o == "+" and a == T_CUENTO and b == T_CUENTO:
                e.tipo = T_CUENTO
                return self.plegar(e)
            if a.es_numero and b.es_numero:
                e.tipo = T_DECIMAL if T_DECIMAL in (a, b) else T_ENTERO
                e.izq, e.der = self.coercion(e.izq, e.tipo), self.coercion(e.der, e.tipo)
                return self.plegar(e)
            pista = None
            if o == "+" and CUENTO in (a.base, b.base):
                pista = "para pegar un número a un texto usa a_cuento(x), o sepáralos con comas en suelta(...)"
            self.error(e, f"Epa, chamo, no se puede {nombre_op[o]} un {a} con un {b}.", pista=pista)
            return e
        if o == "%":
            if a == T_ENTERO and b == T_ENTERO:
                e.tipo = T_ENTERO
                return self.plegar(e)
            self.error(e, f"El residuo (%) solo funciona con ta_completo, y aquí hay {a} y {b}.")
            return e
        if o in ("==", "!=", "<", ">", "<=", ">="):
            if a.es_numero and b.es_numero:
                comun = T_DECIMAL if T_DECIMAL in (a, b) else T_ENTERO
                e.izq, e.der = self.coercion(e.izq, comun), self.coercion(e.der, comun)
            elif a != b:
                self.error(e, f"No se puede comparar un {a} con un {b}.")
                return e
            elif o not in ("==", "!=") and a == T_BOOL:
                self.error(e, f"Los si_o_no solo se comparan con == o !=, no con '{o}'.")
                return e
            e.tipo = T_BOOL
            return self.plegar(e)
        # y / o
        if a != T_BOOL or b != T_BOOL:
            malo = e.izq if a != T_BOOL else e.der
            self.error(malo, f"'{o}' une condiciones si_o_no, y esto es {malo.tipo}.",
                       pista="por ejemplo: (x > 0) y (x < 10)")
            return e
        e.tipo = T_BOOL
        return self.plegar(e)

    def plegar(self, e):
        """Plegado de constantes: si los operandos son literales, calcula el resultado ya."""
        try:
            if isinstance(e, A.Binaria) and isinstance(e.izq, A.Literal) and isinstance(e.der, A.Literal):
                v = op.aplicar_binaria(e.op, e.izq.valor, e.der.valor, e.izq.tipo.base)
            elif isinstance(e, A.Unaria) and isinstance(e.expr, A.Literal):
                v = op.aplicar_unaria(e.op, e.expr.valor, e.expr.tipo.base)
            else:
                return e
        except op.DivisionEntreCero:
            self.error(e, "No se puede dividir entre cero.")
            e.tipo = T_ERROR
            return e
        lit = A.Literal(e.linea, e.columna, v, e.tipo.base)
        lit.tipo = e.tipo
        return lit

    def e_Llamada(self, e: A.Llamada, permite_vacio=False):
        s = self.tabla.buscar(e.nombre)
        e.args = [self.expr(a) for a in e.args]
        e.tipo = T_ERROR
        if s is None:
            self.error(e, f"No existe ninguna chamba llamada '{e.nombre}'.",
                       pista=self.sugerir(e.nombre), largo=len(e.nombre))
            return e
        if s.categoria not in ("chamba", "nativa"):
            self.error(e, f"'{e.nombre}' es una vaina, no una chamba; no se puede llamar con ( ).",
                       largo=len(e.nombre))
            return e
        e.simbolo = s
        s.usado = True
        if len(e.args) != len(s.params):
            self.error(e, f"La chamba '{e.nombre}' recibe {len(s.params)} dato(s), pero le estás "
                          f"pasando {len(e.args)}.", pista=f"{e.nombre}{s.firma()}" if s.categoria == "chamba" else None,
                       largo=len(e.nombre))
            e.tipo = s.tipo
            return e
        for i, (arg, esperado) in enumerate(zip(e.args, s.params)):
            if arg.tipo.es_error:
                continue
            if esperado == "arreglo":
                if not arg.tipo.arreglo:
                    self.error(arg, f"'{e.nombre}' necesita un arreglo, y esto es {arg.tipo}.")
                continue
            if esperado == "escalar":
                if arg.tipo.arreglo or arg.tipo == T_VACIO:
                    self.error(arg, f"'{e.nombre}' necesita un valor simple, no {arg.tipo}.")
                continue
            if esperado.arreglo and isinstance(arg, A.Variable) and arg.simbolo is not None \
                    and arg.simbolo.categoria == "pichirre":
                self.error(arg, f"Ese pichirre no suelta el valor: el arreglo constante '{arg.nombre}' "
                                f"no se puede pasar a una chamba (la chamba podría cambiarlo).")
                continue
            if arg.tipo == T_VACIO or not asignable(esperado, arg.tipo):
                nombre_p = s.nombres_params[i] if i < len(s.nombres_params) else f"#{i + 1}"
                self.error(arg, f"Epa, chamo, el dato '{nombre_p}' de '{e.nombre}' tiene que ser {esperado}, "
                                f"y esto es {arg.tipo}.", pista=self.pista_conversion(esperado, arg.tipo))
                continue
            e.args[i] = self.coercion(arg, esperado)
        e.tipo = s.tipo
        if s.categoria == "nativa" and e.nombre == "largo" and e.args[0].tipo.arreglo \
                and e.args[0].tipo.tamano is not None:
            # el tamaño de un arreglo fijo se conoce al compilar: largo(a) → 5
            lit = A.Literal(e.linea, e.columna, e.args[0].tipo.tamano, TA_COMPLETO)
            lit.tipo = T_ENTERO
            return lit
        return e


def analizar(programa):
    """Revisa el programa. Devuelve (tabla_de_símbolos, advertencias) o lanza ErroresDeCompilacion."""
    sem = Semantico()
    tabla = sem.analizar(programa)
    return tabla, sorted(sem.advertencias, key=lambda e: (e.linea, e.columna))
