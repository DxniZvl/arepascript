"""Pruebas de la fase 2: análisis sintáctico."""

import unittest

from utilidades import RAIZ  # noqa: F401
from arepascript import arbol as A
from arepascript.errores import ErroresDeCompilacion
from arepascript.lexico import tokenizar
from arepascript.sintactico import parsear


def ast(fuente):
    return parsear(tokenizar(fuente))


def expr(texto):
    return ast(f"vaina x = {texto};").elementos[0].valor


class TestSintactico(unittest.TestCase):
    def test_precedencia_multiplicacion(self):
        e = expr("1 + 2 * 3")          # 1 + (2 * 3)
        self.assertEqual(e.op, "+")
        self.assertEqual(e.der.op, "*")

    def test_asociatividad_izquierda(self):
        e = expr("10 - 4 - 3")         # (10 - 4) - 3
        self.assertEqual(e.op, "-")
        self.assertIsInstance(e.izq, A.Binaria)
        self.assertIsInstance(e.der, A.Literal)

    def test_logicos(self):
        e = expr("a o b y no c")       # a o (b y (no c))
        self.assertEqual(e.op, "o")
        self.assertEqual(e.der.op, "y")
        self.assertIsInstance(e.der.der, A.Unaria)

    def test_parentesis(self):
        e = expr("(1 + 2) * 3")
        self.assertEqual(e.op, "*")
        self.assertEqual(e.izq.op, "+")

    def test_negativo_literal(self):
        e = expr("-5")
        self.assertIsInstance(e, A.Literal)
        self.assertEqual(e.valor, -5)

    def test_estructuras(self):
        p = ast("""
            chamba f(a: ta_completo[], n: quebrao): quebrao { devuelve n; }
            si (x > 1) { ya_ta; } sino si (x < 0) { sigue; } sino { chao; }
            mientras (chevere) { x += 1; }
            pa i desde 0 hasta 9 paso 2 { suelta(i); }
            agarra(notas[i]);
        """)
        ch, si, mi, pa, ag = p.elementos
        self.assertIsInstance(ch, A.Chamba)
        self.assertTrue(ch.params[0].tipo_ast.arreglo)
        self.assertEqual(len(si.ramas), 2)
        self.assertIsNotNone(si.sino)
        self.assertIsInstance(mi, A.Mientras)
        self.assertEqual(pa.paso, 2)
        self.assertIsInstance(ag.objetivo, A.Indice)

    def test_varios_errores_con_recuperacion(self):
        with self.assertRaises(ErroresDeCompilacion) as cm:
            ast("vaina a = 1\nsuelta(a;\nsi a > 1 { suelta(a); }\nvaina b = 2;\nb == 3;")
        errores = cm.exception.errores
        self.assertEqual([e.linea for e in errores], [1, 2, 3, 5])
        self.assertIn("Falta ';'", errores[0].mensaje)

    def test_comparaciones_encadenadas(self):
        with self.assertRaises(ErroresDeCompilacion) as cm:
            ast("vaina ok = 0 < x < 10;")
        self.assertIn("encadenar", cm.exception.errores[0].mensaje)

    def test_llave_sin_cerrar(self):
        with self.assertRaises(ErroresDeCompilacion) as cm:
            ast("si (chevere) {\n suelta(1);\n")
        self.assertIn("Falta la '}'", cm.exception.errores[-1].mensaje)


if __name__ == "__main__":
    unittest.main()
