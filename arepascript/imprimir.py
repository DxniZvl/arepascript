"""Muestra el resultado de cada fase de forma legible (para la demostración)."""

from . import arbol as A
from .intermedio import Const


# ------------------------------------------------------------------ tokens
def tokens(lista):
    filas = [("POSICIÓN", "TIPO", "LEXEMA", "VALOR")]
    for t in lista:
        valor = "" if t.valor is None or t.tipo == "TIPO" else repr(t.valor)
        if t.tipo == "CUENTO" and t.lexema[1:-1] == t.valor:
            valor = ""      # el valor es igual al texto: no hace falta repetirlo
        filas.append((f"{t.linea}:{t.columna}", t.tipo, t.lexema, valor))
    return _tabla(filas) + f"\n{len(lista)} tokens\n"


def _tabla(filas):
    anchos = [max(len(str(f[i])) for f in filas) for i in range(len(filas[0]))]
    out = []
    for k, f in enumerate(filas):
        out.append("  ".join(str(c).ljust(a) for c, a in zip(f, anchos)).rstrip())
        if k == 0:
            out.append("  ".join("-" * a for a in anchos))
    return "\n".join(out)


# --------------------------------------------------------------------- AST
def _tipo(e):
    t = getattr(e, "tipo", None)
    return f"  : {t}" if t is not None and not isinstance(e, A.TipoAST) else ""


def _tipo_ast(t):
    if t is None:
        return "?"
    if not t.arreglo:
        return t.base
    if t.tamano is None:
        return f"{t.base}[]"
    if isinstance(t.tamano, A.Literal):
        return f"{t.base}[{t.tamano.valor}]"
    if isinstance(t.tamano, A.Variable):
        return f"{t.base}[{t.tamano.nombre}]"
    return f"{t.base}[...]"


def _literal(v, clase):
    return str(Const(v, clase))


def _etiqueta_e_hijos(n):
    """Devuelve (texto del nodo, [(prefijo, hijo), ...])."""
    if isinstance(n, A.Programa):
        return "Programa", [("", x) for x in n.elementos]
    if isinstance(n, A.Bloque):
        return "Bloque", [("", x) for x in n.sentencias]
    if isinstance(n, A.DeclVar):
        palabra = "pichirre" if n.constante else "vaina"
        tipo = _tipo_ast(n.tipo_ast) if n.tipo_ast else (str(n.simbolo.tipo) + " (automático)" if n.simbolo else "automático")
        return f"Declaración {palabra} {n.nombre}: {tipo}", ([("valor: ", n.valor)] if n.valor else [])
    if isinstance(n, A.Asignar):
        return f"Asignación {n.op}", [("a: ", n.objetivo), ("valor: ", n.valor)]
    if isinstance(n, A.Si):
        hijos = []
        for k, (c, b) in enumerate(n.ramas):
            pre = "si " if k == 0 else "sino si "
            hijos += [(pre + "condición: ", c), ("entonces: ", b)]
        if n.sino:
            hijos.append(("sino: ", n.sino))
        return "Si", hijos
    if isinstance(n, A.Mientras):
        return "Mientras", [("condición: ", n.condicion), ("cuerpo: ", n.cuerpo)]
    if isinstance(n, A.Pa):
        return f"Pa {n.variable} (paso {n.paso})", [("desde: ", n.desde), ("hasta: ", n.hasta), ("cuerpo: ", n.cuerpo)]
    if isinstance(n, A.Chamba):
        ps = ", ".join(f"{p.nombre}: {_tipo_ast(p.tipo_ast)}" for p in n.params)
        ret = _tipo_ast(n.tipo_ret) if n.tipo_ret else "nada"
        return f"Chamba {n.nombre}({ps}) devuelve {ret}", [("cuerpo: ", n.cuerpo)]
    if isinstance(n, A.Devuelve):
        return "Devuelve", ([("", n.valor)] if n.valor else [])
    if isinstance(n, A.Suelta):
        return ("Suelta" if n.salto else "SueltaPegao"), [("", a) for a in n.args]
    if isinstance(n, A.Agarra):
        return "Agarra", [("", n.objetivo)]
    if isinstance(n, A.LlamadaSent):
        return "Llamada (sentencia)", [("", n.llamada)]
    if isinstance(n, A.YaTa):
        return "YaTa (break)", []
    if isinstance(n, A.Sigue):
        return "Sigue (continue)", []
    if isinstance(n, A.Chao):
        return "Chao (fin del programa)", []
    if isinstance(n, A.Literal):
        return f"Literal {_literal(n.valor, n.clase)}{_tipo(n)}", []
    if isinstance(n, A.Variable):
        return f"Variable {n.nombre}{_tipo(n)}", []
    if isinstance(n, A.Indice):
        return f"Índice{_tipo(n)}", [("arreglo: ", n.arreglo), ("posición: ", n.indice)]
    if isinstance(n, A.Llamada):
        return f"Llamada {n.nombre}(){_tipo(n)}", [("", a) for a in n.args]
    if isinstance(n, A.Binaria):
        return f"Operación '{n.op}'{_tipo(n)}", [("", n.izq), ("", n.der)]
    if isinstance(n, A.Unaria):
        return f"Operación '{n.op}' (unaria){_tipo(n)}", [("", n.expr)]
    if isinstance(n, A.ArregloLit):
        return f"Lista [{len(n.elementos)} elementos]{_tipo(n)}", [("", x) for x in n.elementos]
    if isinstance(n, A.Convertir):
        return f"Conversión automática a {n.destino}{_tipo(n)}", [("", n.expr)]
    return type(n).__name__, []


def arbol(raiz):
    lineas = []

    def visitar(nodo, prefijo, pre_hijo, es_ultimo, raiz=False):
        texto, hijos = _etiqueta_e_hijos(nodo)
        if raiz:
            lineas.append(texto)
            nuevo = ""
        else:
            lineas.append(prefijo + ("└── " if es_ultimo else "├── ") + pre_hijo + texto)
            nuevo = prefijo + ("    " if es_ultimo else "│   ")
        for k, (p, h) in enumerate(hijos):
            visitar(h, nuevo, p, k == len(hijos) - 1)

    visitar(raiz, "", "", True, raiz=True)
    return "\n".join(lineas) + "\n"


# -------------------------------------------------------- tabla de símbolos
CATEGORIAS = {"vaina": "vaina", "pichirre": "pichirre (constante)", "parametro": "parámetro",
              "contador": "contador de pa", "chamba": "chamba"}


def simbolos(tabla):
    filas = [("NOMBRE", "CATEGORÍA", "TIPO", "ÁMBITO", "LÍNEA", "DETALLE")]
    for s in tabla.registro:
        if s.categoria == "chamba":
            tipo = s.firma()
            detalle = ""
        else:
            tipo = str(s.tipo)
            detalle = []
            if s.valor_constante is not None:
                detalle.append(f"valor = {_literal(s.valor_constante, s.tipo.base)}")
            if s.es_global:
                detalle.append("global")
            if not s.usado and s.categoria in ("vaina", "pichirre"):
                detalle.append("sin usar")
            detalle = ", ".join(detalle)
        filas.append((s.nombre, CATEGORIAS.get(s.categoria, s.categoria), tipo, s.ambito,
                      str(s.linea), detalle))
    return _tabla(filas) + f"\n{len(tabla.registro)} símbolos\n"
