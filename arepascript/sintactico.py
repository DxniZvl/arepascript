"""FASE 2: Análisis sintáctico.

Revisa que los tokens estén en un orden válido según la gramática y
construye el árbol de sintaxis abstracta (AST).

Es un analizador DESCENDENTE RECURSIVO con un token de anticipación (LL(1)):
cada regla de la gramática es un método. La precedencia de los operadores
sale de la forma de la gramática: cada nivel de precedencia es una regla que
llama a la del nivel siguiente (más fuerte).

    expresion   → o_logico
    o_logico    → y_logico  { 'o' y_logico }
    y_logico    → negacion  { 'y' negacion }
    negacion    → 'no' negacion | comparacion
    comparacion → suma [ ('=='|'!='|'<'|'>'|'<='|'>=') suma ]
    suma        → producto  { ('+'|'-') producto }
    producto    → unario    { ('*'|'/'|'%') unario }
    unario      → '-' unario | primario
    primario    → número | cuento | letra | chevere | nada_que_ver
                | ID | ID '[' expresion ']' | ID '(' argumentos ')'
                | '(' expresion ')' | '[' elementos ']'

Recuperación de errores ("modo pánico"): cuando una sentencia está mal, se
anota el error y se saltan tokens hasta un punto seguro (un ';', una '}' o el
inicio de otra sentencia). Así se reportan varios errores en una pasada.

La gramática completa está en docs/lenguaje.md.
"""

from . import arbol as A
from .errores import ErrorCompilacion, ErroresDeCompilacion
from .lexico import PALABRAS_RESERVADAS


class _Panico(Exception):
    """Señal interna para abandonar la sentencia actual y resincronizar."""


INICIO_SENTENCIA = {"VAINA", "PICHIRRE", "SI", "MIENTRAS", "PA", "YA_TA", "SIGUE", "CHAO",
                    "DEVUELVE", "SUELTA", "SUELTA_PEGAO", "AGARRA", "CHAMBA", "LLAVE_IZQ"}

OPS_COMPARACION = {"IGUAL": "==", "DISTINTO": "!=", "MENOR": "<", "MAYOR": ">",
                   "MENOR_IGUAL": "<=", "MAYOR_IGUAL": ">="}
OPS_ASIGNACION = {"ASIGNA": "=", "MAS_ASIG": "+=", "MENOS_ASIG": "-=", "POR_ASIG": "*=",
                  "ENTRE_ASIG": "/=", "MOD_ASIG": "%="}

DESCRIPCION = {
    "PUNTO_COMA": "';'", "PAR_IZQ": "'('", "PAR_DER": "')'", "LLAVE_IZQ": "'{'",
    "LLAVE_DER": "'}'", "COR_IZQ": "'['", "COR_DER": "']'", "DOS_PUNTOS": "':'",
    "ASIGNA": "'='", "COMA": "','", "ID": "un nombre", "TIPO": "un tipo de dato",
    "DESDE": "'desde'", "HASTA": "'hasta'", "ENTERO": "un número entero", "FIN": "el final del archivo",
}

MAX_ERRORES = 25


def describir(tok):
    if tok.tipo == "FIN":
        return "el final del archivo"
    return f"'{tok.lexema}'"


class Sintactico:
    def __init__(self, tokens):
        self.tokens = tokens
        self.i = 0
        self.errores = []

    # ----------------------------------------------------------- utilidades
    @property
    def tok(self):
        return self.tokens[self.i]

    def mira(self, k=1):
        j = min(self.i + k, len(self.tokens) - 1)
        return self.tokens[j]

    def anterior(self):
        return self.tokens[self.i - 1] if self.i > 0 else self.tokens[0]

    def es(self, *tipos):
        return self.tok.tipo in tipos

    def avanzar(self):
        t = self.tok
        if t.tipo != "FIN":
            self.i += 1
        return t

    def acepta(self, tipo):
        if self.tok.tipo == tipo:
            return self.avanzar()
        return None

    def error(self, mensaje, tok=None, pista=None, al_final_del_anterior=False):
        if al_final_del_anterior and self.i > 0:
            p = self.anterior()
            lin, col, largo = p.linea, p.columna + len(p.lexema), 1
        else:
            tok = tok or self.tok
            lin, col, largo = tok.linea, tok.columna, max(1, len(tok.lexema))
        # no repetir dos errores en el mismo lugar
        if not any(e.linea == lin and e.columna == col for e in self.errores):
            self.errores.append(ErrorCompilacion("sintáctico", mensaje, lin, col, largo, pista))
        if len(self.errores) >= MAX_ERRORES:
            raise ErroresDeCompilacion(self.errores)
        raise _Panico()

    def espera(self, tipo, contexto="", pista=None):
        if self.tok.tipo == tipo:
            return self.avanzar()
        que = DESCRIPCION.get(tipo, tipo)
        donde = f" {contexto}" if contexto else ""
        if tipo == "PUNTO_COMA":
            self.error(f"Falta {que}{donde}.", pista=pista or "cada instrucción termina con ;",
                       al_final_del_anterior=True)
        self.error(f"Se esperaba {que}{donde}, pero llegó {describir(self.tok)}.", pista=pista)

    def sincronizar(self):
        """Salta tokens hasta un lugar seguro para seguir analizando."""
        while not self.es("FIN"):
            if self.acepta("PUNTO_COMA"):
                return
            if self.es("LLAVE_IZQ"):
                # la sentencia rota tenía un bloque { ... }: se salta completo
                self.saltar_bloque()
                return
            if self.es("LLAVE_DER") or self.tok.tipo in INICIO_SENTENCIA - {"LLAVE_IZQ"}:
                return
            self.avanzar()

    def saltar_bloque(self):
        profundidad = 0
        while not self.es("FIN"):
            t = self.avanzar()
            if t.tipo == "LLAVE_IZQ":
                profundidad += 1
            elif t.tipo == "LLAVE_DER":
                profundidad -= 1
                if profundidad == 0:
                    return

    # ------------------------------------------------------------- programa
    def programa(self):
        elementos = []
        while not self.es("FIN"):
            if self.es("LLAVE_DER"):
                t = self.avanzar()
                self.errores.append(ErrorCompilacion(
                    "sintáctico", "Sobra esta '}': no hay ningún bloque abierto.", t.linea, t.columna))
                continue
            s = self.sentencia_segura()
            if s is not None:
                elementos.append(s)
        if self.errores:
            raise ErroresDeCompilacion(self.errores)
        return A.Programa(1, 1, elementos)

    def sentencia_segura(self):
        inicio = self.i
        try:
            return self.sentencia()
        except _Panico:
            if self.i == inicio:
                self.avanzar()
            self.sincronizar()
            return None

    # ----------------------------------------------------------- sentencias
    def sentencia(self):
        t = self.tok
        tipo = t.tipo
        if tipo in ("VAINA", "PICHIRRE"):
            d = self.declaracion()
            self.espera("PUNTO_COMA", "al final de la declaración")
            return d
        if tipo == "SI":
            return self.si()
        if tipo == "MIENTRAS":
            return self.mientras()
        if tipo == "PA":
            return self.pa()
        if tipo == "CHAMBA":
            return self.chamba()
        if tipo == "LLAVE_IZQ":
            return self.bloque()
        if tipo in ("YA_TA", "SIGUE", "CHAO"):
            self.avanzar()
            self.espera("PUNTO_COMA", f"después de '{t.lexema}'")
            clase = {"YA_TA": A.YaTa, "SIGUE": A.Sigue, "CHAO": A.Chao}[tipo]
            return clase(t.linea, t.columna)
        if tipo == "DEVUELVE":
            self.avanzar()
            valor = None if self.es("PUNTO_COMA") else self.expresion()
            self.espera("PUNTO_COMA", "después de devuelve")
            return A.Devuelve(t.linea, t.columna, valor)
        if tipo in ("SUELTA", "SUELTA_PEGAO"):
            return self.suelta()
        if tipo == "AGARRA":
            self.avanzar()
            self.espera("PAR_IZQ", "después de agarra", "se escribe agarra(variable);")
            obj = self.objetivo("agarra")
            self.espera("PAR_DER", "para cerrar agarra(...)")
            self.espera("PUNTO_COMA", "después de agarra(...)")
            return A.Agarra(t.linea, t.columna, obj)
        if tipo == "ID":
            return self.asignacion_o_llamada()
        if tipo == "NADA":
            self.error("'nada' no es una instrucción.",
                       pista="'nada' es el valor vacío que tienen las vainas sin valor")
        if tipo == "SINO":
            self.error("Este 'sino' no tiene un 'si' antes.",
                       pista="sino va justo después de la '}' de un si")
        if tipo == "TIPO":
            self.error(f"Para declarar se empieza con 'vaina': vaina x: {t.lexema};",
                       pista="Arepascript no escribe el tipo primero como C")
        self.error(f"Se esperaba una instrucción, pero llegó {describir(t)}.")

    def declaracion(self):
        t = self.avanzar()  # vaina / pichirre
        constante = t.tipo == "PICHIRRE"
        nombre = self.nombre_nuevo("después de '%s'" % t.lexema)
        tipo_ast = None
        if self.acepta("DOS_PUNTOS"):
            tipo_ast = self.tipo(permite_vacio=False)
        valor = None
        if self.acepta("ASIGNA"):
            valor = self.expresion()
        elif self.es(*OPS_ASIGNACION.keys()) or self.es("IGUAL"):
            self.error(f"Al declarar se usa '=', no '{self.tok.lexema}'.")
        if tipo_ast is None and valor is None:
            self.error(f"No se sabe qué tipo tiene '{nombre.lexema}'.", tok=nombre,
                       pista=f"escribe el tipo ({t.lexema} {nombre.lexema}: ta_completo;) o dale un valor")
        return A.DeclVar(t.linea, t.columna, constante, nombre.lexema, tipo_ast, valor)

    def nombre_nuevo(self, contexto):
        if self.es("ID"):
            return self.avanzar()
        if self.tok.tipo in set(PALABRAS_RESERVADAS.values()):
            self.error(f"'{self.tok.lexema}' es una palabra del lenguaje y no se puede usar como nombre.")
        self.espera("ID", contexto)

    def tipo(self, permite_vacio):
        t = self.espera("TIPO", "", "los tipos son ta_completo, quebrao, cuento, letra y si_o_no")
        if self.acepta("COR_IZQ"):
            if self.es("COR_DER"):
                if not permite_vacio:
                    self.error("Falta el tamaño del arreglo.", pista=f"por ejemplo {t.lexema}[5]")
                self.avanzar()
                return A.TipoAST(t.linea, t.columna, t.lexema, True, None)
            tam = self.expresion()
            self.espera("COR_DER", "para cerrar el tamaño del arreglo")
            if permite_vacio:
                self.error("En una chamba el arreglo se recibe sin tamaño.",
                           tok=self.anterior(), pista=f"escribe {t.lexema}[] y usa largo(...)")
            return A.TipoAST(t.linea, t.columna, t.lexema, True, tam)
        return A.TipoAST(t.linea, t.columna, t.lexema)

    def bloque(self):
        abre = self.espera("LLAVE_IZQ", "para abrir el bloque")
        sentencias = []
        while not self.es("LLAVE_DER"):
            if self.es("FIN"):
                self.errores.append(ErrorCompilacion(
                    "sintáctico", f"Falta la '}}' que cierra el bloque que abre en la línea {abre.linea}.",
                    abre.linea, abre.columna, 1, "revisa que cada { tenga su }"))
                raise ErroresDeCompilacion(self.errores)
            s = self.sentencia_segura()
            if s is not None:
                sentencias.append(s)
        self.avanzar()
        return A.Bloque(abre.linea, abre.columna, sentencias)

    def condicion_entre_parentesis(self, palabra):
        self.espera("PAR_IZQ", f"después de '{palabra}'",
                    f"la condición va entre paréntesis: {palabra} (x > 0) {{ ... }}")
        cond = self.expresion()
        if self.es("ASIGNA"):
            self.error("En una condición no va '=' (eso sirve para guardar un valor).",
                       pista="para comparar se usa '==' (dos signos de igual)")
        self.espera("PAR_DER", "para cerrar la condición")
        return cond

    def si(self):
        t = self.avanzar()
        ramas = [(self.condicion_entre_parentesis("si"), self.bloque())]
        sino = None
        while self.es("SINO"):
            self.avanzar()
            if self.acepta("SI"):
                ramas.append((self.condicion_entre_parentesis("sino si"), self.bloque()))
            else:
                sino = self.bloque()
                break
        return A.Si(t.linea, t.columna, ramas, sino)

    def mientras(self):
        t = self.avanzar()
        cond = self.condicion_entre_parentesis("mientras")
        return A.Mientras(t.linea, t.columna, cond, self.bloque())

    def pa(self):
        t = self.avanzar()
        var = self.nombre_nuevo("después de 'pa'")
        self.espera("DESDE", "en el ciclo pa", "se escribe: pa i desde 0 hasta 9 { ... }")
        desde = self.expresion()
        self.espera("HASTA", "en el ciclo pa", "se escribe: pa i desde 0 hasta 9 { ... }")
        hasta = self.expresion()
        paso = 1
        if self.acepta("PASO"):
            negativo = bool(self.acepta("MENOS"))
            n = self.espera("ENTERO", "después de 'paso'", "el paso es un número fijo, por ejemplo paso 2 o paso -1")
            paso = -n.valor if negativo else n.valor
            if paso == 0:
                self.error("El paso no puede ser 0 (el ciclo no terminaría nunca).", tok=n)
        return A.Pa(t.linea, t.columna, var.lexema, desde, hasta, paso, self.bloque())

    def chamba(self):
        t = self.avanzar()
        nombre = self.nombre_nuevo("después de 'chamba'")
        self.espera("PAR_IZQ", "después del nombre de la chamba")
        params = []
        if not self.es("PAR_DER"):
            while True:
                p = self.nombre_nuevo("como parámetro")
                self.espera("DOS_PUNTOS", f"después del parámetro '{p.lexema}'",
                            f"cada parámetro lleva su tipo: {p.lexema}: ta_completo")
                params.append(A.Param(p.linea, p.columna, p.lexema, self.tipo(permite_vacio=True)))
                if not self.acepta("COMA"):
                    break
        self.espera("PAR_DER", "para cerrar los parámetros")
        tipo_ret = None
        if self.acepta("DOS_PUNTOS"):
            tipo_ret = self.tipo(permite_vacio=True)
        cuerpo = self.bloque()
        return A.Chamba(t.linea, t.columna, nombre.lexema, params, tipo_ret, cuerpo)

    def suelta(self):
        t = self.avanzar()
        self.espera("PAR_IZQ", f"después de '{t.lexema}'", f'se escribe {t.lexema}("hola", x);')
        args = [] if self.es("PAR_DER") else self.argumentos()
        self.espera("PAR_DER", f"para cerrar {t.lexema}(...)")
        self.espera("PUNTO_COMA", f"después de {t.lexema}(...)")
        return A.Suelta(t.linea, t.columna, args, t.tipo == "SUELTA")

    def objetivo(self, contexto):
        """Lo que puede ir a la izquierda de '=' o dentro de agarra(): x o x[i]."""
        if not self.es("ID"):
            self.error(f"Se esperaba una vaina en {contexto}, pero llegó {describir(self.tok)}.")
        t = self.avanzar()
        var = A.Variable(t.linea, t.columna, t.lexema)
        if self.acepta("COR_IZQ"):
            idx = self.expresion()
            self.espera("COR_DER", "para cerrar el índice")
            return A.Indice(t.linea, t.columna, var, idx)
        return var

    def asignacion_o_llamada(self):
        t = self.tok
        if self.mira().tipo == "PAR_IZQ":
            llamada = self.primario()
            self.espera("PUNTO_COMA", "después de la llamada")
            return A.LlamadaSent(t.linea, t.columna, llamada)
        if t.lexema.lower() in PALABRAS_RESERVADAS and self.mira().tipo in ("ID", "PAR_IZQ"):
            self.error(f"No conozco '{t.lexema}'.",
                       pista=f"las palabras del lenguaje van en minúscula: '{t.lexema.lower()}'")
        obj = self.objetivo("la asignación")
        if self.tok.tipo not in OPS_ASIGNACION:
            if self.es("IGUAL"):
                self.error("'==' sirve para comparar; para guardar un valor se usa '='.")
            if self.es("ID") or self.es("TIPO"):
                self.error(f"No sé qué hacer con '{t.lexema}'.",
                           tok=t, pista=f"para declarar una variable escribe: vaina {self.tok.lexema}: ...")
            self.error(f"Se esperaba '=' después de '{t.lexema}', pero llegó {describir(self.tok)}.")
        op = OPS_ASIGNACION[self.avanzar().tipo]
        valor = self.expresion()
        self.espera("PUNTO_COMA", "al final de la asignación")
        return A.Asignar(t.linea, t.columna, obj, valor, op)

    # ---------------------------------------------------------- expresiones
    def argumentos(self):
        args = [self.expresion()]
        while self.acepta("COMA"):
            args.append(self.expresion())
        return args

    def expresion(self):
        return self.o_logico()

    def o_logico(self):
        izq = self.y_logico()
        while self.es("O"):
            t = self.avanzar()
            izq = A.Binaria(t.linea, t.columna, "o", izq, self.y_logico())
        return izq

    def y_logico(self):
        izq = self.negacion()
        while self.es("Y"):
            t = self.avanzar()
            izq = A.Binaria(t.linea, t.columna, "y", izq, self.negacion())
        return izq

    def negacion(self):
        if self.es("NO"):
            t = self.avanzar()
            return A.Unaria(t.linea, t.columna, "no", self.negacion())
        return self.comparacion()

    def comparacion(self):
        izq = self.suma()
        if self.tok.tipo in OPS_COMPARACION:
            t = self.avanzar()
            izq = A.Binaria(t.linea, t.columna, OPS_COMPARACION[t.tipo], izq, self.suma())
            if self.tok.tipo in OPS_COMPARACION:
                self.error("No se pueden encadenar comparaciones.",
                           pista="en vez de 0 < x < 10 escribe 0 < x y x < 10")
        return izq

    def suma(self):
        izq = self.producto()
        while self.es("MAS", "MENOS"):
            t = self.avanzar()
            izq = A.Binaria(t.linea, t.columna, t.lexema, izq, self.producto())
        return izq

    def producto(self):
        izq = self.unario()
        while self.es("POR", "ENTRE", "MODULO"):
            t = self.avanzar()
            izq = A.Binaria(t.linea, t.columna, t.lexema, izq, self.unario())
        return izq

    def unario(self):
        if self.es("MENOS"):
            t = self.avanzar()
            e = self.unario()
            if isinstance(e, A.Literal) and e.clase in ("ta_completo", "quebrao"):
                e.valor = -e.valor          # -5 se guarda directamente como literal
                e.linea, e.columna = t.linea, t.columna
                return e
            return A.Unaria(t.linea, t.columna, "-", e)
        if self.es("MAS"):
            self.error("No hace falta el '+' delante de un número.")
        return self.primario()

    def primario(self):
        t = self.tok
        tipo = t.tipo
        if tipo == "ENTERO":
            self.avanzar(); return A.Literal(t.linea, t.columna, t.valor, "ta_completo")
        if tipo == "DECIMAL":
            self.avanzar(); return A.Literal(t.linea, t.columna, t.valor, "quebrao")
        if tipo == "CUENTO":
            self.avanzar(); return A.Literal(t.linea, t.columna, t.valor, "cuento")
        if tipo == "LETRA":
            self.avanzar(); return A.Literal(t.linea, t.columna, t.valor, "letra")
        if tipo in ("VERDADERO", "FALSO"):
            self.avanzar(); return A.Literal(t.linea, t.columna, tipo == "VERDADERO", "si_o_no")
        if tipo == "ID":
            self.avanzar()
            if self.acepta("PAR_IZQ"):
                args = [] if self.es("PAR_DER") else self.argumentos()
                self.espera("PAR_DER", f"para cerrar la llamada a {t.lexema}(...)")
                return A.Llamada(t.linea, t.columna, t.lexema, args)
            var = A.Variable(t.linea, t.columna, t.lexema)
            if self.acepta("COR_IZQ"):
                idx = self.expresion()
                self.espera("COR_DER", "para cerrar el índice")
                return A.Indice(t.linea, t.columna, var, idx)
            return var
        if tipo == "PAR_IZQ":
            self.avanzar()
            e = self.expresion()
            self.espera("PAR_DER", "para cerrar el paréntesis")
            return e
        if tipo == "COR_IZQ":
            self.avanzar()
            elementos = [] if self.es("COR_DER") else self.argumentos()
            self.espera("COR_DER", "para cerrar la lista")
            return A.ArregloLit(t.linea, t.columna, elementos)
        if tipo == "NADA":
            self.error("'nada' no se puede usar como valor.",
                       pista="una vaina sin valor ya empieza en nada (0, 0.0, \"\" o nada_que_ver)")
        if tipo in ("SUELTA", "SUELTA_PEGAO", "AGARRA"):
            self.error(f"'{t.lexema}' es una instrucción, no devuelve un valor.")
        if tipo == "PUNTO_COMA" or tipo == "FIN":
            self.error("Falta un valor o una expresión.", al_final_del_anterior=True)
        self.error(f"Se esperaba un valor, pero llegó {describir(t)}.")


def parsear(tokens):
    """Devuelve el AST (Programa) o lanza ErroresDeCompilacion."""
    return Sintactico(tokens).programa()
