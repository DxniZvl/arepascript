"""Corre todos los programas de ejemplo y compara su salida con la esperada.

Cada archivo de ejemplos/entradas/ es lo que "escribe el usuario"; la salida
correcta está en ejemplos/esperado/. Se revisa:
  * la máquina virtual (código intermedio optimizado y sin optimizar);
  * el programa en C compilado (si hay un compilador de C instalado).
Además, los ejemplos de ejemplos/errores/ deben fallar con el error correcto.
"""

import os
import subprocess
import sys
import tempfile
import unittest

from utilidades import RAIZ
from arepascript import compilador_c

EJEMPLOS = os.path.join(RAIZ, "ejemplos")
ARE = os.path.join(RAIZ, "arepa.py")
HAY_CC = compilador_c.buscar() is not None


def casos():
    for carpeta in (EJEMPLOS, os.path.join(EJEMPLOS, "errores")):
        entradas = os.path.join(carpeta, "entradas")
        for nombre in sorted(os.listdir(entradas)):
            base = nombre[:-4]
            programa = os.path.join(carpeta, base.split("__")[0] + ".arepa")
            yield base, programa, os.path.join(entradas, nombre), os.path.join(carpeta, "esperado", nombre)


def correr(programa, entrada, *opciones, salida_dir=None):
    with open(entrada, "rb") as f:
        datos = f.read()
    cmd = [sys.executable, ARE, programa, "-q", *opciones]
    if salida_dir:
        cmd += ["-o", salida_dir]
    p = subprocess.run(cmd, input=datos, capture_output=True)
    texto = p.stdout + (b"\n--- error ---\n" + p.stderr if p.stderr else b"")
    return texto.decode("utf-8").replace("\r\n", "\n"), p.returncode


class TestEjemplos(unittest.TestCase):
    def revisar(self, *opciones, salida_dir=None):
        vistos = 0
        for base, programa, entrada, esperado in casos():
            with self.subTest(ejemplo=base, modo=opciones or "C"):
                with open(esperado, encoding="utf-8") as f:
                    correcto = f.read()
                obtenido, _ = correr(programa, entrada, *opciones, salida_dir=salida_dir)
                self.assertEqual(obtenido, correcto)
                vistos += 1
        self.assertGreaterEqual(vistos, 10)

    def test_maquina_virtual(self):
        self.revisar("--vm")

    def test_maquina_virtual_sin_optimizar(self):
        self.revisar("--vm", "--sin-optimizar")

    @unittest.skipUnless(HAY_CC, "no hay compilador de C instalado")
    def test_programa_en_c(self):
        with tempfile.TemporaryDirectory() as d:
            self.revisar(salida_dir=d)

    def test_errores_de_compilacion(self):
        esperados = {"01_lexico.arepa": ("error léxico", 5),
                     "02_sintactico.arepa": ("error sintáctico", 5),
                     "03_semantico.arepa": ("error semántico", 11)}
        for archivo, (tipo, cantidad) in esperados.items():
            with self.subTest(archivo=archivo):
                p = subprocess.run([sys.executable, ARE, os.path.join(EJEMPLOS, "errores", archivo)],
                                   capture_output=True)
                err = p.stderr.decode("utf-8")
                self.assertEqual(p.returncode, 1)
                self.assertEqual(err.count(tipo), cantidad, err)
                self.assertIn(f"Compilación fallida: {cantidad} error(es).", err)


if __name__ == "__main__":
    unittest.main()
