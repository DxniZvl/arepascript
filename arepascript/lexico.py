"""FASE 1: Análisis léxico.

Convierte el texto del programa en una lista de tokens (las "palabras" del
lenguaje). Está hecho a mano como un autómata finito: en cada posición mira
el carácter actual, decide qué tipo de token empieza ahí y consume
caracteres mientras sigan siendo parte del mismo token.

Usa la regla de la "coincidencia más larga" (maximal munch): por eso `<=` es
un solo token y no `<` seguido de `=`.

Si encuentra un error, lo anota, se salta el carácter malo y sigue, para
reportar todos los errores léxicos de una sola vez.
"""

from dataclasses import dataclass

from .errores import ErrorCompilacion, ErroresDeCompilacion

# Palabras reservadas: palabra -> tipo de token
PALABRAS_RESERVADAS = {
    # declaración
    "vaina": "VAINA",            # variable que puede cambiar
    "pichirre": "PICHIRRE",      # constante (el pichirre no suelta el valor)
    # tipos de dato
    "ta_completo": "TIPO",       # entero
    "quebrao": "TIPO",           # decimal
    "cuento": "TIPO",            # texto
    "letra": "TIPO",             # un carácter
    "si_o_no": "TIPO",           # booleano
    # valores
    "chevere": "VERDADERO",
    "nada_que_ver": "FALSO",
    "nada": "NADA",
    # control de flujo
    "si": "SI",
    "sino": "SINO",
    "mientras": "MIENTRAS",
    "pa": "PA",
    "desde": "DESDE",
    "hasta": "HASTA",
    "paso": "PASO",
    "ya_ta": "YA_TA",            # break
    "sigue": "SIGUE",            # continue
    "chao": "CHAO",              # termina el programa
    # chambas (funciones)
    "chamba": "CHAMBA",
    "devuelve": "DEVUELVE",
    # entrada y salida
    "suelta": "SUELTA",          # imprime y salta de línea
    "suelta_pegao": "SUELTA_PEGAO",  # imprime sin saltar de línea
    "agarra": "AGARRA",          # lee del teclado
    # operadores lógicos
    "y": "Y",
    "o": "O",
    "no": "NO",
}

# Operadores y signos. Los de dos caracteres van primero (coincidencia más larga).
SIMBOLOS_DOBLES = {
    "==": "IGUAL", "!=": "DISTINTO", "<=": "MENOR_IGUAL", ">=": "MAYOR_IGUAL",
    "+=": "MAS_ASIG", "-=": "MENOS_ASIG", "*=": "POR_ASIG", "/=": "ENTRE_ASIG",
    "%=": "MOD_ASIG",
}
SIMBOLOS_SIMPLES = {
    "+": "MAS", "-": "MENOS", "*": "POR", "/": "ENTRE", "%": "MODULO",
    "<": "MENOR", ">": "MAYOR", "=": "ASIGNA",
    "(": "PAR_IZQ", ")": "PAR_DER", "{": "LLAVE_IZQ", "}": "LLAVE_DER",
    "[": "COR_IZQ", "]": "COR_DER", ",": "COMA", ";": "PUNTO_COMA",
    ":": "DOS_PUNTOS",
}

# Símbolos de otros lenguajes que la gente escribe por costumbre.
SIMBOLOS_DE_OTROS_LENGUAJES = {
    "&&": ("Arepascript no usa '&&'.", "usa la palabra 'y'"),
    "||": ("Arepascript no usa '||'.", "usa la palabra 'o'"),
    "++": ("Arepascript no tiene '++'.", "escribe x += 1"),
    "--": ("Arepascript no tiene '--'.", "escribe x -= 1"),
}

ESCAPES = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\", "0": "\0"}


@dataclass
class Token:
    tipo: str      # categoría: ID, ENTERO, DECIMAL, CUENTO, LETRA, VAINA, MAS...
    lexema: str    # texto tal como aparece en el código
    valor: object  # valor ya convertido (int, float, str) o None
    linea: int
    columna: int

    def __repr__(self):
        return f"Token({self.tipo}, {self.lexema!r}, {self.linea}:{self.columna})"


def _es_letra(c):
    return ("a" <= c <= "z") or ("A" <= c <= "Z") or c == "_"


def _es_digito(c):
    return "0" <= c <= "9"


class Lexico:
    def __init__(self, fuente):
        self.fuente = fuente
        self.pos = 0
        self.linea = 1
        self.columna = 1
        self.tokens = []
        self.errores = []

    # ----------------------------------------------------------- utilidades
    def actual(self, k=0):
        i = self.pos + k
        return self.fuente[i] if i < len(self.fuente) else ""

    def avanzar(self):
        c = self.fuente[self.pos]
        self.pos += 1
        if c == "\n":
            self.linea += 1
            self.columna = 1
        else:
            self.columna += 1
        return c

    def error(self, mensaje, linea, columna, largo=1, pista=None):
        self.errores.append(ErrorCompilacion("léxico", mensaje, linea, columna, largo, pista))

    def agregar(self, tipo, lexema, valor, linea, columna):
        self.tokens.append(Token(tipo, lexema, valor, linea, columna))

    # ------------------------------------------------------- bucle principal
    def tokenizar(self):
        while self.pos < len(self.fuente):
            c = self.actual()
            lin, col = self.linea, self.columna

            if c in " \t\r\n":
                self.avanzar()
            elif c == "/" and self.actual(1) == "/":
                while self.pos < len(self.fuente) and self.actual() != "\n":
                    self.avanzar()
            elif c == "/" and self.actual(1) == "*":
                self.comentario_bloque(lin, col)
            elif _es_letra(c):
                self.identificador(lin, col)
            elif _es_digito(c):
                self.numero(lin, col)
            elif c == '"':
                self.cuento(lin, col)
            elif c == "'":
                self.letra(lin, col)
            else:
                self.simbolo(lin, col)

        self.agregar("FIN", "", None, self.linea, self.columna)
        if self.errores:
            raise ErroresDeCompilacion(self.errores)
        return self.tokens

    # --------------------------------------------------------------- partes
    def comentario_bloque(self, lin, col):
        self.avanzar(); self.avanzar()
        while self.pos < len(self.fuente):
            if self.actual() == "*" and self.actual(1) == "/":
                self.avanzar(); self.avanzar()
                return
            self.avanzar()
        self.error("El comentario /* nunca se cerró.", lin, col, 2,
                   "cierra el comentario con */")

    def identificador(self, lin, col):
        inicio = self.pos
        while _es_letra(self.actual()) or _es_digito(self.actual()):
            self.avanzar()
        # letras con tilde o ñ pegadas al nombre
        if self.actual() and not self.actual().isascii() and self.actual().isalpha():
            malo = self.actual()
            mlin, mcol = self.linea, self.columna
            while self.actual() and (self.actual().isalnum() or self.actual() == "_"):
                self.avanzar()
            self.error(f"El carácter '{malo}' no se puede usar en un nombre.", mlin, mcol, 1,
                       "los nombres solo llevan letras sin tilde, números y _ (por ejemplo 'anio' en vez de 'año')")
            return
        lexema = self.fuente[inicio:self.pos]
        tipo = PALABRAS_RESERVADAS.get(lexema, "ID")
        self.agregar(tipo, lexema, lexema if tipo == "TIPO" else None, lin, col)

    def numero(self, lin, col):
        inicio = self.pos
        while _es_digito(self.actual()):
            self.avanzar()
        es_decimal = False
        if self.actual() == "." and _es_digito(self.actual(1)):
            es_decimal = True
            self.avanzar()
            while _es_digito(self.actual()):
                self.avanzar()
        elif self.actual() == ".":
            self.avanzar()
            self.error("Número decimal mal escrito: falta la parte después del punto.", lin, col,
                       self.pos - inicio, "escribe por ejemplo 5.0 en vez de 5.")
            return
        # algo como 12abc o 3.5x
        if _es_letra(self.actual()):
            while _es_letra(self.actual()) or _es_digito(self.actual()):
                self.avanzar()
            self.error(f"Número mal formado: '{self.fuente[inicio:self.pos]}'.", lin, col,
                       self.pos - inicio, "un nombre no puede empezar con un número")
            return
        lexema = self.fuente[inicio:self.pos]
        if es_decimal:
            self.agregar("DECIMAL", lexema, float(lexema), lin, col)
        else:
            valor = int(lexema)
            if valor > 2**63 - 1:
                self.error("Número entero demasiado grande.", lin, col, len(lexema),
                           "el máximo de un ta_completo es 9223372036854775807")
                return
            self.agregar("ENTERO", lexema, valor, lin, col)

    def leer_escape(self, lin, col):
        """Se llama justo después de una barra invertida."""
        c = self.actual()
        if c in ESCAPES:
            self.avanzar()
            return ESCAPES[c]
        self.error(f"Secuencia de escape desconocida: '\\{c}'.", self.linea, self.columna - 1, 2,
                   "las válidas son \\n \\t \\\" \\' \\\\ \\0")
        if c and c != "\n":
            self.avanzar()
        return ""

    def cuento(self, lin, col):
        inicio = self.pos
        self.avanzar()  # comilla de apertura
        texto = []
        while True:
            c = self.actual()
            if c == "" or c == "\n":
                self.error("Epa, se te quedó abierto el cuento (falta la comilla de cierre).",
                           lin, col, 1, 'cierra el texto con comillas dobles (")')
                return
            self.avanzar()
            if c == '"':
                break
            if c == "\\":
                texto.append(self.leer_escape(lin, col))
            else:
                texto.append(c)
        lexema = self.fuente[inicio:self.pos]
        self.agregar("CUENTO", lexema, "".join(texto), lin, col)

    def letra(self, lin, col):
        inicio = self.pos
        self.avanzar()
        chars = []
        while self.actual() not in ("'", "", "\n"):
            c = self.avanzar()
            chars.append(self.leer_escape(lin, col) if c == "\\" else c)
        if self.actual() != "'":
            self.error("La letra quedó abierta (falta la comilla simple de cierre).", lin, col, 1,
                       "una letra se escribe así: 'A'")
            return
        self.avanzar()
        lexema = self.fuente[inicio:self.pos]
        if len(chars) != 1:
            self.error("Una letra tiene que tener exactamente un carácter.", lin, col, len(lexema),
                       'para texto de varios caracteres usa comillas dobles: "hola"')
            return
        if not chars[0].isascii():
            self.error(f"La letra '{chars[0]}' no es un carácter simple (ASCII).", lin, col,
                       len(lexema), "las letras con tilde o ñ guárdalas en un cuento")
            return
        self.agregar("LETRA", lexema, chars[0], lin, col)

    def simbolo(self, lin, col):
        dos = self.actual() + self.actual(1)
        if dos in SIMBOLOS_DE_OTROS_LENGUAJES:
            msg, pista = SIMBOLOS_DE_OTROS_LENGUAJES[dos]
            self.avanzar(); self.avanzar()
            self.error(msg, lin, col, 2, pista)
            return
        if dos in SIMBOLOS_DOBLES:
            self.avanzar(); self.avanzar()
            self.agregar(SIMBOLOS_DOBLES[dos], dos, None, lin, col)
            return
        c = self.avanzar()
        if c in SIMBOLOS_SIMPLES:
            self.agregar(SIMBOLOS_SIMPLES[c], c, None, lin, col)
        elif c == "!":
            self.error("Arepascript no usa '!' para negar.", lin, col, 1, "usa la palabra 'no'")
        elif c == ".":
            self.error("Punto suelto: los decimales llevan un número antes del punto.", lin, col, 1,
                       "escribe 0.5 en vez de .5")
        else:
            self.error(f"Carácter no válido: '{c}'.", lin, col, 1)


def tokenizar(fuente):
    """Devuelve la lista de tokens o lanza ErroresDeCompilacion."""
    return Lexico(fuente).tokenizar()
