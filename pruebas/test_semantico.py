"""Pruebas de la fase 3: análisis semántico (tabla de símbolos y tipos)."""

import unittest

from utilidades import RAIZ, errores_de  # noqa: F401
from arepascript import arbol as A
from arepascript import compilar


def un_error(fuente):
    errores = errores_de(fuente)
    assert len(errores) == 1, [e.mensaje for e in errores]
    return errores[0]


class TestSemantico(unittest.TestCase):
    def test_no_declarada_con_sugerencia(self):
        e = un_error("vaina contador = 0;\nsuelta(contadr);")
        self.assertIn("¿Y esa vaina de dónde salió?", e.mensaje)
        self.assertIn("contador", e.pista)
        self.assertEqual((e.linea, e.columna), (2, 8))

    def test_tipo_incorrecto(self):
        e = un_error('vaina edad: ta_completo = "veinte";')
        self.assertIn("eso no es ta_completo", e.mensaje)

    def test_quebrao_no_cabe_en_ta_completo(self):
        e = un_error("vaina x: ta_completo = 2.5;")
        self.assertIn("a_completo", e.pista)

    def test_pichirre_no_suelta(self):
        e = un_error("pichirre PI = 3.14;\nPI = 3;")
        self.assertIn("Ese pichirre no suelta el valor", e.mensaje)

    def test_duplicada_y_sombra(self):
        e = un_error("vaina x = 1;\nvaina x = 2;")
        self.assertIn("Ya existe", e.mensaje)
        # en un bloque de adentro sí se puede repetir el nombre
        self.assertEqual(errores_de("vaina x = 1;\nsi (chevere) { vaina x = x + 1; suelta(x); }"), [])

    def test_condicion_si_o_no(self):
        e = un_error("vaina n = 3;\nsi (n) { suelta(n); }")
        self.assertIn("tiene que ser si_o_no", e.mensaje)

    def test_operaciones_invalidas(self):
        self.assertIn("no se puede sumar", un_error('suelta("a" + 5);').mensaje)
        self.assertIn("residuo", un_error("suelta(5.0 % 2);").mensaje)
        self.assertIn("dividir entre cero", un_error("suelta(5 / 0);").mensaje)

    def test_arreglos(self):
        self.assertIn("te saliste", un_error("vaina a = [1, 2, 3];\nsuelta(a[3]);").mensaje)
        self.assertIn("tamaño", un_error("vaina n = 3;\nvaina a: ta_completo[n];").mensaje)
        self.assertIn("tiene 2", un_error("vaina a: ta_completo[3] = [1, 2];").mensaje)
        self.assertIn("arreglo completo", un_error("vaina a = [1, 2];\na = 5;").mensaje)

    def test_chambas(self):
        base = "chamba doble(x: ta_completo): ta_completo { devuelve x * 2; }\n"
        self.assertEqual(errores_de(base + "suelta(doble(4));"), [])
        self.assertIn("recibe 1", un_error(base + "suelta(doble(1, 2));").mensaje)
        self.assertIn("tiene que ser ta_completo", un_error(base + 'suelta(doble("a"));').mensaje)
        self.assertIn("todos los caminos",
                      un_error("chamba f(x: ta_completo): ta_completo { si (x > 0) { devuelve 1; } }").mensaje)
        self.assertIn("no devuelve nada", un_error("chamba f() { }\nvaina x = f();").mensaje)

    def test_ciclos_y_devuelve(self):
        self.assertIn("ya_ta", un_error("ya_ta;").mensaje)
        self.assertIn("devuelve", un_error("devuelve 1;").mensaje)
        self.assertIn("contador", un_error("pa i desde 0 hasta 3 { i = 2; }").mensaje)

    def test_se_reportan_todos(self):
        errores = errores_de('vaina a: ta_completo = "x";\nb = 1;\npichirre C = 1;\nC = 2;')
        self.assertEqual([e.linea for e in errores], [1, 2, 4])

    def test_coercion_y_plegado(self):
        r = compilar("vaina x: quebrao = 2 * 3 + 1;\nsuelta(x);")
        decl = r.ast.elementos[0]
        self.assertIsInstance(decl.valor, A.Literal)     # 2 * 3 + 1 → 7 (plegado)
        self.assertEqual(decl.valor.valor, 7.0)          # y convertido a quebrao
        self.assertEqual(str(decl.valor.tipo), "quebrao")

    def test_tipo_automatico(self):
        r = compilar('vaina a = 5;\nvaina b = 2.5;\nvaina c = "hola";\nvaina d = [1, 2.5];\nsuelta(a, b, c, d);')
        tipos = [str(s.tipo) for s in r.tabla.registro]
        self.assertEqual(tipos, ["ta_completo", "quebrao", "cuento", "quebrao[2]"])

    def test_advertencia_sin_usar(self):
        r = compilar("vaina x = 1;")
        self.assertEqual(len(r.advertencias), 1)
        self.assertIn("nunca se usó", r.advertencias[0].mensaje)


if __name__ == "__main__":
    unittest.main()
