"""Pruebas de la fase 1: análisis léxico."""

import unittest

from utilidades import RAIZ  # noqa: F401  (agrega el proyecto al path)
from arepascript.errores import ErroresDeCompilacion
from arepascript.lexico import tokenizar


def tipos(fuente):
    return [t.tipo for t in tokenizar(fuente)][:-1]   # sin el FIN


class TestLexico(unittest.TestCase):
    def test_declaracion(self):
        toks = tokenizar("vaina edad: ta_completo = 20;")
        self.assertEqual([t.tipo for t in toks],
                         ["VAINA", "ID", "DOS_PUNTOS", "TIPO", "ASIGNA", "ENTERO", "PUNTO_COMA", "FIN"])
        self.assertEqual(toks[5].valor, 20)

    def test_posiciones(self):
        toks = tokenizar("vaina x = 1;\n  suelta(x);")
        suelta = toks[5]
        self.assertEqual((suelta.lexema, suelta.linea, suelta.columna), ("suelta", 2, 3))

    def test_coincidencia_mas_larga(self):
        self.assertEqual(tipos("<= >= == != += <"),
                         ["MENOR_IGUAL", "MAYOR_IGUAL", "IGUAL", "DISTINTO", "MAS_ASIG", "MENOR"])

    def test_literales(self):
        toks = tokenizar('3.75 "Epa\\n" \'A\' chevere nada_que_ver')
        self.assertEqual([t.tipo for t in toks][:-1], ["DECIMAL", "CUENTO", "LETRA", "VERDADERO", "FALSO"])
        self.assertEqual(toks[0].valor, 3.75)
        self.assertEqual(toks[1].valor, "Epa\n")
        self.assertEqual(toks[2].valor, "A")

    def test_palabras_reservadas(self):
        self.assertEqual(tipos("si sino mientras pa desde hasta paso ya_ta sigue chamba devuelve"),
                         ["SI", "SINO", "MIENTRAS", "PA", "DESDE", "HASTA", "PASO", "YA_TA", "SIGUE",
                          "CHAMBA", "DEVUELVE"])
        self.assertEqual(tipos("vainas Vaina"), ["ID", "ID"])

    def test_comentarios(self):
        self.assertEqual(tipos("// nada\nvaina /* tampoco */ x"), ["VAINA", "ID"])

    def test_errores_juntos(self):
        with self.assertRaises(ErroresDeCompilacion) as cm:
            tokenizar('vaina año = 12abc;\nvaina s = "hola;\nx = 5 @ 3 && 1;')
        errores = cm.exception.errores
        self.assertEqual(len(errores), 5)
        self.assertEqual([(e.linea, e.columna) for e in errores], [(1, 8), (1, 13), (2, 11), (3, 7), (3, 11)])
        self.assertTrue(all(e.fase == "léxico" for e in errores))

    def test_letra_mal_formada(self):
        with self.assertRaises(ErroresDeCompilacion) as cm:
            tokenizar("vaina c = 'ab';")
        self.assertIn("exactamente un carácter", cm.exception.errores[0].mensaje)

    def test_comentario_sin_cerrar(self):
        with self.assertRaises(ErroresDeCompilacion) as cm:
            tokenizar("vaina x = 1; /* sin cerrar")
        self.assertIn("nunca se cerró", cm.exception.errores[0].mensaje)


if __name__ == "__main__":
    unittest.main()
