"""Biblioteca de apoyo (runtime) que se copia dentro del C generado.

Son funciones pequeñas en C para lo que C no trae listo: revisar que un
índice esté dentro del arreglo, dividir revisando el cero, leer del teclado
con reintentos, mostrar un quebrao, pegar textos, etc.

Solo se copian las funciones que el programa realmente usa (cada pieza dice
de cuáles otras depende). Todas empiezan con `ap_` para no chocar con los
nombres del programa.
"""

ENCABEZADO = r"""#define __USE_MINGW_ANSI_STDIO 1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <stdarg.h>
#include <errno.h>
#include <float.h>

#if defined(__GNUC__)
#define AP_FN static __attribute__((unused))
#else
#define AP_FN static
#endif
"""

PIEZAS = {}


def pieza(nombre, codigo, deps=()):
    PIEZAS[nombre] = (codigo.strip("\n"), tuple(deps))


pieza("ap_error", r"""
/* Error en tiempo de ejecución: muestra el mensaje y termina el programa. */
AP_FN void ap_error(long long linea, const char *fmt, ...) {
    va_list args;
    fflush(stdout);
    fprintf(stderr, "\nError de ejecución en la línea %lld: ", linea);
    va_start(args, fmt);
    vfprintf(stderr, fmt, args);
    va_end(args);
    fprintf(stderr, "\n");
    exit(1);
}""")

pieza("ap_iniciar", r"""
#ifdef _WIN32
__declspec(dllimport) int __stdcall SetConsoleOutputCP(unsigned int);
__declspec(dllimport) int __stdcall SetConsoleCP(unsigned int);
#endif
/* En Windows, pone la consola en UTF-8 para que se vean bien las tildes. */
AP_FN void ap_iniciar(void) {
#ifdef _WIN32
    SetConsoleOutputCP(65001);
    SetConsoleCP(65001);
#endif
}""")

pieza("ap_i", r"""
/* Revisa que la posición i exista en un arreglo de n elementos. */
AP_FN long long ap_i(long long i, long long n, const char *nombre, long long linea) {
    if (i < 0 || i >= n)
        ap_error(linea, "Epa, te saliste del arreglo '%s': la posición %lld no existe "
                        "(tiene %lld elementos, del 0 al %lld).", nombre, i, n, n - 1);
    return i;
}""", ["ap_error"])

pieza("ap_div", r"""
/* División entera que revisa el cero (corta hacia cero, como C). */
AP_FN long long ap_div(long long a, long long b, long long linea) {
    if (b == 0) ap_error(linea, "Epa, no se puede dividir entre cero.");
    return a / b;
}""", ["ap_error"])

pieza("ap_mod", r"""
/* Residuo que revisa el cero. */
AP_FN long long ap_mod(long long a, long long b, long long linea) {
    if (b == 0) ap_error(linea, "Epa, no se puede dividir entre cero.");
    return a % b;
}""", ["ap_error"])

pieza("ap_divq", r"""
/* División de quebraos que revisa el cero. */
AP_FN double ap_divq(double a, double b, long long linea) {
    if (b == 0.0) ap_error(linea, "Epa, no se puede dividir entre cero.");
    return a / b;
}""", ["ap_error"])

pieza("ap_a_completo", r"""
/* a_completo(x): le quita los decimales a un quebrao. */
AP_FN long long ap_a_completo(double x, long long linea) {
    if (!(x > -9223372036854775808.0 && x < 9223372036854775808.0))
        ap_error(linea, "No se puede convertir ese quebrao a ta_completo.");
    return (long long)x;
}""", ["ap_error"])

pieza("ap_buffer", r"""
/* Pequeños textos temporales (se reusan en rueda) para mostrar valores. */
AP_FN char *ap_buffer(void) {
    static char bufs[16][64];
    static int k = 0;
    k = (k + 1) % 16;
    return bufs[k];
}""")

pieza("ap_q", r"""
/* Texto de un quebrao: 15 cifras y ".0" si parece entero (1000.0, 72.4). */
AP_FN const char *ap_q(double x) {
    char *s = ap_buffer();
    const char *p;
    snprintf(s, 60, "%.15g", x);
    for (p = s; *p; p++)
        if ((*p < '0' || *p > '9') && *p != '-') return s;
    strcat(s, ".0");
    return s;
}""", ["ap_buffer"])

pieza("ap_b", r"""
/* Texto de un si_o_no. */
AP_FN const char *ap_b(bool b) {
    return b ? "chevere" : "nada_que_ver";
}""")

pieza("ap_dup", r"""
/* Copia un texto en memoria nueva. */
AP_FN char *ap_dup(const char *s) {
    size_t n = strlen(s) + 1;
    char *r = (char *)malloc(n);
    if (!r) { fprintf(stderr, "Sin memoria\n"); exit(1); }
    memcpy(r, s, n);
    return r;
}""")

pieza("ap_concat", r"""
/* cuento + cuento: pega dos textos. */
AP_FN const char *ap_concat(const char *a, const char *b) {
    size_t na = strlen(a), nb = strlen(b);
    char *r = (char *)malloc(na + nb + 1);
    if (!r) { fprintf(stderr, "Sin memoria\n"); exit(1); }
    memcpy(r, a, na);
    memcpy(r + na, b, nb + 1);
    return r;
}""")

pieza("ap_cuento_entero", r"""
AP_FN const char *ap_cuento_entero(long long x) {
    char s[32];
    snprintf(s, sizeof s, "%lld", x);
    return ap_dup(s);
}""", ["ap_dup"])

pieza("ap_cuento_quebrao", r"""
AP_FN const char *ap_cuento_quebrao(double x) {
    return ap_dup(ap_q(x));
}""", ["ap_dup", "ap_q"])

pieza("ap_cuento_letra", r"""
AP_FN const char *ap_cuento_letra(char c) {
    char s[2];
    s[0] = c; s[1] = '\0';
    return ap_dup(s);
}""", ["ap_dup"])

pieza("ap_decimales", r"""
/* decimales(x, n): el quebrao como texto con n decimales fijos. */
AP_FN const char *ap_decimales(double x, long long n) {
    char s[400];
    if (n < 0) n = 0;
    if (n > 15) n = 15;
    snprintf(s, sizeof s, "%.*f", (int)n, x);
    return ap_dup(s);
}""", ["ap_dup"])

pieza("ap_plata", r"""
/* plata(x): dinero con separador de miles y 2 decimales: $1,234.50 */
AP_FN const char *ap_plata(double x) {
    char num[400], out[600];
    size_t largo, ent, i, j = 0;
    snprintf(num, sizeof num, "%.2f", x < 0 ? -x : x);
    largo = strlen(num);
    ent = largo - 3;                      /* dígitos antes del punto */
    if (x < 0 && strcmp(num, "0.00") != 0) out[j++] = '-';
    out[j++] = '$';
    for (i = 0; i < ent; i++) {
        if (i > 0 && (ent - i) % 3 == 0) out[j++] = ',';
        out[j++] = num[i];
    }
    for (i = ent; i < largo; i++) out[j++] = num[i];
    out[j] = '\0';
    return ap_dup(out);
}""", ["ap_dup"])

pieza("ap_minusculas", r"""
AP_FN const char *ap_minusculas(const char *s) {
    char *r = ap_dup(s), *p;
    for (p = r; *p; p++) if (*p >= 'A' && *p <= 'Z') *p = (char)(*p + 32);
    return r;
}""", ["ap_dup"])

pieza("ap_mayusculas", r"""
AP_FN const char *ap_mayusculas(const char *s) {
    char *r = ap_dup(s), *p;
    for (p = r; *p; p++) if (*p >= 'a' && *p <= 'z') *p = (char)(*p - 32);
    return r;
}""", ["ap_dup"])

pieza("ap_leer_linea", r"""
/* Lee una línea del teclado y le quita los espacios de las orillas. */
AP_FN char *ap_leer_linea(long long linea) {
    size_t cap = 64, n = 0, ini = 0;
    char *s = (char *)malloc(cap);
    int c = 0;
    if (!s) { fprintf(stderr, "Sin memoria\n"); exit(1); }
    fflush(stdout);
    while ((c = getchar()) != EOF && c != '\n') {
        if (n + 1 >= cap) {
            cap *= 2;
            s = (char *)realloc(s, cap);
            if (!s) { fprintf(stderr, "Sin memoria\n"); exit(1); }
        }
        s[n++] = (char)c;
    }
    if (c == EOF && n == 0) ap_error(linea, "Se acabó la entrada: el programa esperaba un dato.");
    s[n] = '\0';
    while (n > 0 && strchr(" \t\r\n\v\f", s[n - 1])) s[--n] = '\0';
    while (s[ini] && strchr(" \t\r\n\v\f", s[ini])) ini++;
    if (ini > 0) memmove(s, s + ini, n - ini + 1);
    return s;
}""", ["ap_error"])

pieza("ap_leer_entero", r"""
/* agarra() para un ta_completo: insiste hasta que escriban un entero válido. */
AP_FN long long ap_leer_entero(long long linea) {
    for (;;) {
        char *s = ap_leer_linea(linea);
        const char *p = s;
        bool ok = true;
        if (*p == '+' || *p == '-') p++;
        if (*p == '\0') ok = false;
        for (; *p; p++) if (*p < '0' || *p > '9') ok = false;
        if (ok) {
            long long v;
            errno = 0;
            v = strtoll(s, NULL, 10);
            if (errno != ERANGE) { free(s); return v; }
        }
        free(s);
        fputs("Epa, eso no es un número entero. Intenta otra vez: ", stdout);
    }
}""", ["ap_leer_linea"])

pieza("ap_leer_quebrao", r"""
/* agarra() para un quebrao: acepta 3, 3.5 o 3,5. */
AP_FN double ap_leer_quebrao(long long linea) {
    for (;;) {
        char *s = ap_leer_linea(linea), *q;
        const char *p;
        bool ok = true, digitos = false;
        for (q = s; *q; q++) if (*q == ',') *q = '.';
        p = s;
        if (*p == '+' || *p == '-') p++;
        while (*p >= '0' && *p <= '9') { p++; digitos = true; }
        if (*p == '.') { p++; while (*p >= '0' && *p <= '9') { p++; digitos = true; } }
        if (!digitos) ok = false;
        if (ok && (*p == 'e' || *p == 'E')) {
            p++;
            if (*p == '+' || *p == '-') p++;
            if (!(*p >= '0' && *p <= '9')) ok = false;
            while (*p >= '0' && *p <= '9') p++;
        }
        if (*p != '\0') ok = false;
        if (ok) {
            double v = strtod(s, NULL);
            if (v <= DBL_MAX && v >= -DBL_MAX) { free(s); return v; }
        }
        free(s);
        fputs("Epa, eso no es un número. Intenta otra vez: ", stdout);
    }
}""", ["ap_leer_linea"])

pieza("ap_leer_cuento", r"""
/* agarra() para un cuento: la línea completa. */
AP_FN const char *ap_leer_cuento(long long linea) {
    return ap_leer_linea(linea);
}""", ["ap_leer_linea"])

pieza("ap_leer_letra", r"""
/* agarra() para una letra: exactamente un carácter. */
AP_FN char ap_leer_letra(long long linea) {
    for (;;) {
        char *s = ap_leer_linea(linea);
        if (s[0] != '\0' && s[1] == '\0' && (unsigned char)s[0] < 128) {
            char c = s[0];
            free(s);
            return c;
        }
        free(s);
        fputs("Epa, escribe una sola letra. Intenta otra vez: ", stdout);
    }
}""", ["ap_leer_linea"])

pieza("ap_leer_si_o_no", r"""
/* agarra() para un si_o_no: chevere/si/s/1 o nada_que_ver/no/n/0. */
AP_FN bool ap_leer_si_o_no(long long linea) {
    static const char *si[] = {"chevere", "si", "sí", "s", "1"};
    static const char *no[] = {"nada_que_ver", "no", "n", "0"};
    for (;;) {
        char *s = ap_leer_linea(linea), *p;
        size_t k;
        for (p = s; *p; p++) if (*p >= 'A' && *p <= 'Z') *p = (char)(*p + 32);
        for (k = 0; k < sizeof si / sizeof si[0]; k++)
            if (strcmp(s, si[k]) == 0) { free(s); return true; }
        for (k = 0; k < sizeof no / sizeof no[0]; k++)
            if (strcmp(s, no[k]) == 0) { free(s); return false; }
        free(s);
        fputs("Epa, responde chevere o nada_que_ver (o si/no). Intenta otra vez: ", stdout);
    }
}""", ["ap_leer_linea"])

pieza("ap_llenar_cuentos", r"""
/* Un arreglo de cuentos empieza con textos vacíos ("nada"). */
AP_FN void ap_llenar_cuentos(const char **a, long long n) {
    long long i;
    for (i = 0; i < n; i++) a[i] = "";
}""")

# Mostrar arreglos completos: suelta(numeros) → [34, 12, 89]
for _suf, _tipo, _fmt in (
        ("enteros", "long long", 'printf("%lld", a[i])'),
        ("quebraos", "double", "fputs(ap_q(a[i]), stdout)"),
        ("cuentos", "const char *", "fputs(a[i], stdout)"),
        ("letras", "char", "putchar(a[i])"),
        ("si_o_no", "bool", "fputs(ap_b(a[i]), stdout)")):
    _deps = ["ap_q"] if _suf == "quebraos" else ["ap_b"] if _suf == "si_o_no" else []
    _const = "const char *const *a" if _suf == "cuentos" else f"const {_tipo} *a"
    pieza(f"ap_mostrar_{_suf}", f"""
AP_FN void ap_mostrar_{_suf}({_const}, long long n) {{
    long long i;
    putchar('[');
    for (i = 0; i < n; i++) {{
        if (i > 0) fputs(", ", stdout);
        {_fmt};
    }}
    putchar(']');
}}""", _deps)


def escapar_no_ascii(texto):
    """Pasa las letras con tilde que están dentro de comillas a secuencias
    octales (é → \\303\\251). Así los textos llegan iguales a gcc, clang o MSVC,
    sin importar cómo lea cada uno el archivo."""
    out = []
    i, n = 0, len(texto)
    en_cadena = None
    while i < n:
        ch = texto[i]
        if en_cadena is None:
            if texto.startswith("/*", i):
                j = texto.find("*/", i + 2)
                j = n if j < 0 else j + 2
                out.append(texto[i:j]); i = j; continue
            if texto.startswith("//", i):
                j = texto.find("\n", i)
                j = n if j < 0 else j
                out.append(texto[i:j]); i = j; continue
            if ch in "\"'":
                en_cadena = ch
            out.append(ch)
        else:
            if ch == "\\":
                out.append(texto[i:i + 2]); i += 2; continue
            if ch == en_cadena:
                en_cadena = None
            if ord(ch) < 128:
                out.append(ch)
            else:
                out.extend(f"\\{b:03o}" for b in ch.encode("utf-8"))
        i += 1
    return "".join(out)


def armar(usadas):
    """Devuelve el código C de las piezas usadas (con sus dependencias), en orden."""
    necesarias = set()

    def agregar(n):
        if n in necesarias:
            return
        necesarias.add(n)
        for d in PIEZAS[n][1]:
            agregar(d)

    for n in usadas:
        agregar(n)
    partes = [PIEZAS[n][0] for n in PIEZAS if n in necesarias]
    return escapar_no_ascii("\n\n".join(partes))
