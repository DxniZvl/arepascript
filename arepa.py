#!/usr/bin/env python3
"""Programa base de Arepascript: compila y ejecuta programas .arepa

Uso:
    python arepa.py ejemplos/01_calificaciones.arepa            compila a C y lo ejecuta
    python arepa.py ejemplos/01_calificaciones.arepa --vm       ejecuta en la máquina virtual
    python arepa.py ejemplos/01_calificaciones.arepa --fase ast muestra una fase y se detiene

Fases que se pueden mostrar con --fase:
    tokens      resultado del análisis léxico
    ast         árbol de sintaxis (ya revisado por el semántico, con los tipos)
    simbolos    tabla de símbolos
    intermedio  código de tres direcciones, antes de optimizar
    optimizado  código de tres direcciones optimizado
    c           el programa en C que se genera
    todas       todo lo anterior, en orden
"""

import argparse
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

from arepascript import VERSION, compilar                       # noqa: E402
from arepascript import compilador_c, imprimir                  # noqa: E402
from arepascript.errores import ErrorEjecucion, ErroresDeCompilacion, Reportador  # noqa: E402
from arepascript.maquina import ejecutar                        # noqa: E402

def relativa(ruta):
    """Ruta corta para mostrar (relativa a la carpeta actual si se puede)."""
    try:
        return os.path.relpath(ruta)
    except ValueError:          # en Windows, si está en otra unidad
        return ruta


FASES = ("tokens", "ast", "simbolos", "intermedio", "optimizado", "c", "todas")


def preparar_consola():
    """Usa UTF-8 para que las tildes se vean bien también al redirigir la salida."""
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    try:
        if not sys.stdin.isatty():
            sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def main(argv=None):
    preparar_consola()
    ap = argparse.ArgumentParser(
        prog="arepa",
        description="Compilador de Arepascript (léxico → sintáctico → semántico → "
                    "código intermedio → optimización → C).")
    ap.add_argument("archivo", help="programa .arepa")
    ap.add_argument("--fase", choices=FASES, help="mostrar el resultado de una fase y terminar")
    ap.add_argument("--vm", action="store_true", help="ejecutar el código intermedio en la máquina virtual")
    ap.add_argument("--sin-optimizar", action="store_true", help="no optimizar el código intermedio")
    ap.add_argument("--solo-compilar", action="store_true", help="generar los archivos sin ejecutar")
    ap.add_argument("-o", "--salida", default=os.path.join(AQUI, "salida"),
                    help="carpeta para los archivos generados (por defecto: salida/)")
    ap.add_argument("--cc", help="compilador de C a usar: gcc, clang o cl")
    ap.add_argument("-q", "--silencioso", action="store_true", help="no mostrar mensajes del compilador")
    ap.add_argument("--version", action="version", version=f"Arepascript {VERSION}")
    args = ap.parse_args(argv)

    def info(msg):
        if not args.silencioso:
            print(f"[arepa] {msg}", file=sys.stderr)

    try:
        with open(args.archivo, encoding="utf-8-sig") as f:
            fuente = f.read()
    except FileNotFoundError:
        print(f"[arepa] No encontré el archivo '{args.archivo}'.", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(f"[arepa] El archivo '{args.archivo}' no está guardado en UTF-8.", file=sys.stderr)
        return 2

    nombre = os.path.basename(args.archivo)
    base = os.path.splitext(nombre)[0]
    reportador = Reportador(fuente, args.archivo)

    # ---------------------------------------------------------- compilar
    try:
        r = compilar(fuente, nombre, optimizado=not args.sin_optimizar)
    except ErroresDeCompilacion as e:
        reportador.mostrar(e.errores)
        return 1

    if r.advertencias and not args.silencioso:
        reportador.mostrar(r.advertencias)

    if args.fase:
        mostrar_fases(args.fase, r)
        return 0

    os.makedirs(args.salida, exist_ok=True)
    ruta_c = os.path.join(args.salida, base + ".c")
    ruta_ir = os.path.join(args.salida, base + ".ir")
    with open(ruta_c, "w", encoding="utf-8", newline="\n") as f:
        f.write(r.c)
    with open(ruta_ir, "w", encoding="utf-8", newline="\n") as f:
        f.write(r.ir.texto(f"Código intermedio de {nombre}" + ("" if args.sin_optimizar else " (optimizado)")))
    resumen = f" ({r.resumen_opt.split(': ', 1)[1].split(' (')[0]})" if r.resumen_opt else ""
    info(f"{nombre}: léxico ✓  sintáctico ✓  semántico ✓  intermedio ✓{resumen}  C ✓")
    info(f"Archivos generados: {relativa(ruta_ir)}  {relativa(ruta_c)}")

    # ----------------------------------------------------------- ejecutar
    usar_vm = args.vm
    exe = None
    if not usar_vm:
        cc = compilador_c.buscar(args.cc)
        if cc is None:
            info("No encontré un compilador de C (gcc, clang o cl). "
                 "Uso la máquina virtual de Arepascript.")
            usar_vm = True
        else:
            exe = os.path.join(args.salida, base + (".exe" if os.name == "nt" else ""))
            ok, cmd, mensajes = compilador_c.compilar(cc, relativa(ruta_c), relativa(exe))
            info(cmd)
            if mensajes.strip() and (not ok or cc[0] != "cl"):
                print(mensajes.rstrip(), file=sys.stderr)
            if not ok:
                print("[arepa] El compilador de C falló (esto no debería pasar; avísale al autor).",
                      file=sys.stderr)
                return 1
            info(f"Ejecutable: {relativa(exe)}")

    if args.solo_compilar:
        return 0

    if usar_vm:
        info("Ejecutando en la máquina virtual...\n")
        try:
            return ejecutar(r.ir)
        except ErrorEjecucion as e:
            sys.stdout.flush()
            print(f"\nError de ejecución en la línea {e.linea}: {e.mensaje}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            return 130

    info("Ejecutando...\n")
    try:
        return subprocess.call([os.path.abspath(exe)])
    except KeyboardInterrupt:
        return 130


def mostrar_fases(fase, r):
    def titulo(t):
        print(f"\n{'=' * 78}\n {t}\n{'=' * 78}")

    todas = fase == "todas"
    if fase == "tokens" or todas:
        if todas:
            titulo("FASE 1 · ANÁLISIS LÉXICO: tokens")
        print(imprimir.tokens(r.tokens))
    if fase == "ast" or todas:
        if todas:
            titulo("FASE 2 · ANÁLISIS SINTÁCTICO: árbol de sintaxis abstracta (con tipos del semántico)")
        print(imprimir.arbol(r.ast))
    if fase == "simbolos" or todas:
        if todas:
            titulo("FASE 3 · ANÁLISIS SEMÁNTICO: tabla de símbolos")
        print(imprimir.simbolos(r.tabla))
    if fase == "intermedio" or todas:
        if todas:
            titulo("FASE 4a · CÓDIGO INTERMEDIO (tres direcciones), sin optimizar")
        print(r.ir_texto_original)
    if fase == "optimizado" or todas:
        if todas:
            titulo("FASE 4b · CÓDIGO INTERMEDIO OPTIMIZADO")
        print(r.ir.texto("Código intermedio optimizado"))
        if r.resumen_opt:
            print(r.resumen_opt)
    if fase == "c" or todas:
        if todas:
            titulo("FASE 4c · CÓDIGO FINAL EN C")
        print(r.c)


if __name__ == "__main__":
    sys.exit(main())
