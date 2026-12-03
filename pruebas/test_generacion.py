"""Pruebas de la fase 4: código intermedio, optimización, máquina virtual y C."""

import os
import subprocess
import tempfile
import unittest

from utilidades import RAIZ, correr_vm  # noqa: F401
from arepascript import compilar
from arepascript import compilador_c


def codigo_ir(fuente, optimizado=False):
    r = compilar(fuente, optimizado=optimizado)
    f = r.ir.funciones["<principal>"]
    return [str(i) for i in f.instrs]


class TestIntermedio(unittest.TestCase):
    def test_tres_direcciones(self):
        ir = codigo_ir("vaina a = 2;\nvaina b = 3;\nvaina c = 0;\nc = a + b * 4;\nsuelta(c);")
        self.assertIn("t1 = b * 4", ir)
        self.assertIn("t2 = a + t1", ir)
        self.assertIn("c = t2", ir)

    def test_cortocircuito(self):
        # si la primera parte del 'y' es falsa, no se evalúa a[i]
        ir = codigo_ir("vaina a = [1, 2];\nvaina i = 5;\nsi (i < 2 y a[i] > 0) { suelta(1); }")
        k_salto = next(k for k, x in enumerate(ir) if x.startswith("if i >= 2 goto"))
        k_lectura = next(k for k, x in enumerate(ir) if "= a[i]" in x)
        self.assertLess(k_salto, k_lectura)
        self.assertEqual(correr_vm("vaina a = [1, 2];\nvaina i = 5;\nsi (i < 2 y a[i] > 0) { suelta(1); }"), "")

    def test_optimizador_reduce_y_conserva(self):
        fuente = """
            vaina x = 0;
            x = 4 * 2 + 1;
            vaina z = x * 1 + 0;
            si (3 > 5) { suelta("nunca"); }
            mientras (x < 12) { x += 1; }
            suelta(x, " ", z);
        """
        sin = compilar(fuente, optimizado=False).ir.cantidad()
        con = compilar(fuente, optimizado=True).ir.cantidad()
        self.assertLess(con, sin)
        self.assertEqual(correr_vm(fuente, optimizado=False), correr_vm(fuente, optimizado=True))
        self.assertEqual(correr_vm(fuente), "12 9\n")
        self.assertFalse(any("nunca" in x for x in codigo_ir(fuente, optimizado=True)))


class TestMaquinaVirtual(unittest.TestCase):
    def test_aritmetica_como_c(self):
        self.assertEqual(correr_vm("suelta(7 / 2, \" \", -7 / 2, \" \", -7 % 2, \" \", 7.0 / 2);"),
                         "3 -3 -1 3.5\n")

    def test_recursion(self):
        f = "chamba fact(n: ta_completo): ta_completo { si (n <= 1) { devuelve 1; } devuelve n * fact(n - 1); }\n"
        self.assertEqual(correr_vm(f + "suelta(fact(20));"), "2432902008176640000\n")

    def test_arreglo_por_referencia(self):
        f = "chamba poner(a: ta_completo[]) { a[0] = 99; }\nvaina v = [1, 2];\nponer(v);\nsuelta(v);"
        self.assertEqual(correr_vm(f), "[99, 2]\n")

    def test_entrada_con_reintento(self):
        salida = correr_vm("vaina n: ta_completo;\nagarra(n);\nsuelta(n * 2);", "hola\n21\n")
        self.assertIn("Intenta otra vez", salida)
        self.assertTrue(salida.endswith("42\n"))

    def test_errores_de_ejecucion(self):
        self.assertIn("te saliste del arreglo 'a'",
                      correr_vm("vaina a = [1, 2];\nvaina i: ta_completo;\nagarra(i);\nsuelta(a[i]);", "7\n"))
        self.assertIn("línea 3", correr_vm("vaina d: ta_completo;\nagarra(d);\nsuelta(1 / d);", "0\n"))


@unittest.skipIf(compilador_c.buscar() is None, "no hay compilador de C instalado")
class TestCodigoC(unittest.TestCase):
    def compilar_y_correr(self, fuente, entrada=""):
        r = compilar(fuente, "prueba.arepa")
        with tempfile.TemporaryDirectory() as d:
            c = os.path.join(d, "p.c")
            exe = os.path.join(d, "p.exe" if os.name == "nt" else "p")
            with open(c, "w", encoding="utf-8") as f:
                f.write(r.c)
            ok, _, mensajes = compilador_c.compilar(compilador_c.buscar(), c, exe)
            self.assertTrue(ok, mensajes)
            p = subprocess.run([exe], input=entrada.encode(), capture_output=True)
            # en Windows, el programa en C escribe los saltos de línea como \r\n
            return p.stdout.decode("utf-8").replace("\r\n", "\n"), p.returncode

    def test_c_igual_que_vm(self):
        fuente = """
            vaina nombres = ["Ana", "Luis"];
            vaina total = 0.0;
            pa i desde 0 hasta 9 { total += i / 2.0; }
            suelta(nombres, " ", total, " ", plata(1234.5), " ", 10 % 3, " ", chevere y no nada_que_ver);
        """
        salida, codigo = self.compilar_y_correr(fuente)
        self.assertEqual(codigo, 0)
        self.assertEqual(salida, correr_vm(fuente))

    def test_c_error_de_ejecucion(self):
        salida, codigo = self.compilar_y_correr("vaina a = [1];\nvaina i: ta_completo;\nagarra(i);\nsuelta(a[i]);", "4\n")
        self.assertEqual(codigo, 1)

    def test_c_sin_sombras(self):
        # vaina x = x + 1 dentro de un bloque usa la x de afuera, también en C
        fuente = "vaina x = 1;\nsi (chevere) { vaina x = x + 1; suelta(x); }\nsuelta(x);"
        self.assertEqual(self.compilar_y_correr(fuente)[0], "2\n1\n")


if __name__ == "__main__":
    unittest.main()
