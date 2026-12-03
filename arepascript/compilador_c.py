"""Busca un compilador de C en la computadora y lo usa para crear el ejecutable."""

import os
import shutil
import subprocess

CANDIDATOS = ("gcc", "clang", "cc", "cl")


def buscar(preferido=None):
    """Devuelve (nombre, ruta) del primer compilador de C que encuentre, o None."""
    nombres = [preferido] if preferido else []
    if os.environ.get("AREPA_CC"):
        nombres.insert(0, os.environ["AREPA_CC"])
    nombres += [n for n in CANDIDATOS if n not in nombres]
    for n in nombres:
        ruta = shutil.which(n)
        if ruta:
            base = os.path.splitext(os.path.basename(n))[0].lower()
            return base, ruta
    return None


def comando(compilador, archivo_c, ejecutable):
    nombre, ruta = compilador
    if nombre == "cl":
        carpeta = os.path.dirname(ejecutable) or "."
        return [ruta, "/nologo", "/TC", "/O2", "/utf-8", f"/Fe{ejecutable}", f"/Fo{carpeta}{os.sep}", archivo_c]
    return [ruta, "-std=c99", "-O2", "-o", ejecutable, archivo_c]


def compilar(compilador, archivo_c, ejecutable):
    """Compila el .c. Devuelve (exito, comando_como_texto, mensajes_del_compilador)."""
    cmd = comando(compilador, archivo_c, ejecutable)
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    salida = p.stdout.decode("utf-8", errors="replace")
    texto = " ".join([os.path.basename(cmd[0])] + cmd[1:])
    return p.returncode == 0, texto, salida
