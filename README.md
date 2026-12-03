# Arepascript

**Arepascript** es un lenguaje de programación con palabras venezolanas (`vaina`, `pichirre`, `chamba`, `suelta`, `agarra`...) y este repositorio es su **compilador completo**, escrito en Python sin librerías externas.

El compilador pasa cada programa por todas las fases que explica el libro de Aho, Lam, Sethi y Ullman (*Compiladores: principios, técnicas y herramientas*, 2008):

```
 programa.arepa
      │
      ▼
 1. Análisis léxico ......... lexico.py        texto  →  tokens
 2. Análisis sintáctico ..... sintactico.py    tokens →  árbol de sintaxis (AST)
 3. Análisis semántico ...... semantico.py     AST    →  AST con tipos + tabla de símbolos
      │
      ├──► 4a. Código intermedio ... intermedio.py   código de tres direcciones
      │         4b. Optimización ... optimizador.py  código de tres direcciones más corto
      │         └─► Máquina virtual  maquina.py      lo ejecuta (sin compilador de C)
      │
      └──► 4c. Código final ........ generador_c.py  programa en C  →  gcc / clang / cl  →  ejecutable
```

**Autor:** Daniel Alejandro Zavala Acosta · Compiladores e Intérpretes · Proyecto final

---

## Contenido

- [Requisitos](#requisitos)
- [Cómo usarlo](#cómo-usarlo)
- [Los programas del proyecto](#los-programas-del-proyecto)
- [El lenguaje en 2 minutos](#el-lenguaje-en-2-minutos)
- [Mensajes de error](#mensajes-de-error)
- [Pruebas automáticas](#pruebas-automáticas)
- [Organización del repositorio](#organización-del-repositorio)
- [Documentación](#documentación)

---

## Requisitos

- **Python 3.8 o más nuevo.** No hace falta instalar nada con `pip`.
- **Un compilador de C (opcional):** `gcc`, `clang` o el de Visual Studio (`cl`).
  - En Windows con Visual Studio, abre **"Developer PowerShell for VS 2022"** para que `cl` esté disponible.
  - Si no hay compilador de C, Arepascript ejecuta el programa en su **máquina virtual**, así que igual funciona.

## Cómo usarlo

El programa base es `arepa.py`. Recibe un archivo `.arepa`, lo compila y lo ejecuta:

```bash
python arepa.py ejemplos/01_calificaciones.arepa
```

```
[arepa] 01_calificaciones.arepa: léxico ✓  sintáctico ✓  semántico ✓  intermedio ✓ (59 → 52 instrucciones)  C ✓
[arepa] Archivos generados: salida/01_calificaciones.ir  salida/01_calificaciones.c
[arepa] gcc -std=c99 -O2 -o salida/01_calificaciones salida/01_calificaciones.c
[arepa] Ejecutando...

=== Calculadora de calificaciones ===
Ingrese las notas de 5 estudiantes (de 0 a 100).
Nota del estudiante 1: ...
```

### Opciones

| Opción | Qué hace |
|---|---|
| *(ninguna)* | Compila a C, crea el ejecutable con gcc/clang/cl y lo ejecuta. |
| `--vm` | Ejecuta el código intermedio en la máquina virtual de Arepascript. |
| `--fase tokens` | Muestra los tokens (fase léxica). |
| `--fase ast` | Muestra el árbol de sintaxis, con el tipo de cada expresión. |
| `--fase simbolos` | Muestra la tabla de símbolos. |
| `--fase intermedio` | Muestra el código de tres direcciones **sin** optimizar. |
| `--fase optimizado` | Muestra el código de tres direcciones optimizado. |
| `--fase c` | Muestra el programa en C que se genera. |
| `--fase todas` | Muestra todas las fases, una tras otra. |
| `--sin-optimizar` | No optimiza el código intermedio. |
| `--solo-compilar` | Genera los archivos (`.ir`, `.c` y el ejecutable) sin ejecutar. |
| `-o CARPETA` | Carpeta para los archivos generados (por defecto `salida/`). |
| `--cc gcc` | Elige el compilador de C (`gcc`, `clang` o `cl`). |
| `-q` | No muestra los mensajes `[arepa]`. |

Para probar un programa sin escribir los datos a mano, se le puede pasar un archivo de entrada:

```bash
python arepa.py ejemplos/07_cajero.arepa < ejemplos/entradas/07_cajero.txt          # Linux / macOS / cmd
Get-Content ejemplos/entradas/07_cajero.txt | python arepa.py ejemplos/07_cajero.arepa   # PowerShell
```

### Demostración guiada (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File .\demo.ps1
```

Recorre las pruebas, las fases del compilador, los 7 programas y los errores, con una pausa entre cada paso.

---

## Los programas del proyecto

Los 7 programas que pide el documento *"Pruebas para el compilador"* están en `ejemplos/`:

| # | Archivo | Qué hace | Lo que usa del lenguaje |
|---|---|---|---|
| 1 | `01_calificaciones.arepa` | Pide 5 notas, saca el promedio y cuenta aprobados (≥ 60) y reprobados. | arreglo, `pa`, `si/sino`, validación con `mientras` |
| 2 | `02_mayor_menor.arepa` | Busca el mayor y el menor de 10 números y su índice, sin `max()` ni `min()`. | lista `[...]`, `largo()`, `pa` |
| 3 | `03_pares_impares.arepa` | Pide 8 números, cuenta pares e impares y suma los pares. | `%` (residuo), contadores |
| 4 | `04_invertir.arepa` | Pide 6 palabras o números y crea un segundo arreglo al revés. | arreglos de `cuento`, `pa ... paso -1` |
| 5 | `05_invitados.arepa` | Busca un nombre en una lista de 7 invitados (búsqueda lineal). | comparar textos, `minusculas()`, `ya_ta` (break) |
| 6 | `06_punto_de_venta.arepa` | Catálogo de 5 productos con precios; el usuario compra y se calcula el total. | arreglos paralelos, `chamba`, `plata()` |
| 7 | `07_cajero.arepa` | Cajero automático: PIN con 3 intentos, menú, consultar, depositar y retirar. | chambas, `si_o_no`, `devuelve`, `chao`, validaciones |

Extras:

| Archivo | Qué muestra |
|---|---|
| `00_hola.arepa` | Hola mundo. |
| `08_chambas.arepa` | Recursión (factorial, Fibonacci), primos, ordenamiento burbuja con un arreglo pasado por referencia, todos los tipos. |
| `errores/01_lexico.arepa` | 5 errores léxicos reportados juntos. |
| `errores/02_sintactico.arepa` | 5 errores sintácticos (con recuperación en modo pánico). |
| `errores/03_semantico.arepa` | 11 errores semánticos: tipos, no declaradas, pichirre, chambas, arreglos... |
| `errores/04_ejecucion_indice.arepa` | Error de ejecución: índice fuera del arreglo. |
| `errores/05_ejecucion_division.arepa` | Error de ejecución: división entre cero. |

Cada programa tiene datos de prueba en `ejemplos/entradas/` y su salida correcta en `ejemplos/esperado/`.

---

## El lenguaje en 2 minutos

```arepa
// Comentario de una línea      /* comentario de varias líneas */

pichirre N = 5;                    // constante (el pichirre no suelta el valor)
vaina notas: quebrao[N];           // arreglo de 5 decimales
vaina nombre: cuento = "Ana";      // variable con tipo
vaina edad = 20;                   // tipo automático: ta_completo

chamba promedio(a: quebrao[]): quebrao {       // función
    vaina suma = 0.0;
    pa i desde 0 hasta largo(a) - 1 {          // for
        suma += a[i];
    }
    devuelve suma / largo(a);
}

pa i desde 0 hasta N - 1 {
    suelta_pegao("Nota ", i + 1, ": ");        // imprime sin saltar de línea
    agarra(notas[i]);                          // lee del teclado
}

si (promedio(notas) >= 60) {
    suelta("Aprobó con ", decimales(promedio(notas), 2));   // imprime y salta de línea
} sino {
    suelta("Reprobó");
}
```

| Arepascript | Significa | En C |
|---|---|---|
| `vaina` / `pichirre` | variable / constante | — / `const` |
| `ta_completo` · `quebrao` · `cuento` · `letra` · `si_o_no` | entero · decimal · texto · carácter · booleano | `long long` · `double` · `const char*` · `char` · `bool` |
| `chevere` / `nada_que_ver` | verdadero / falso | `true` / `false` |
| `si` / `sino si` / `sino` | if / else if / else | `if` / `else if` / `else` |
| `mientras` | while | `while` |
| `pa i desde 0 hasta 9 paso 2` | for (incluye el 9) | `for (i = 0; i <= 9; i += 2)` |
| `ya_ta` / `sigue` | break / continue | `break` / `continue` |
| `chamba` / `devuelve` | función / return | — / `return` |
| `suelta(...)` / `suelta_pegao(...)` | imprimir con / sin salto de línea | `printf` |
| `agarra(x)` | leer del teclado | `scanf` |
| `y` / `o` / `no` | and / or / not | `&&` / `\|\|` / `!` |
| `chao` | terminar el programa | `exit(0)` |

El manual completo, con la gramática formal, está en [`docs/lenguaje.md`](docs/lenguaje.md).

---

## Mensajes de error

El compilador encuentra **todos** los errores de una fase de una sola vez y muestra la línea, la columna, una flechita en el lugar exacto y una pista:

```
ejemplos/errores/03_semantico.arepa:8:8: error semántico: ¿Y esa vaina de dónde salió? No existe ninguna vaina llamada 'contadr'.
    8 | suelta(contadr);                        // no existe (¿quisiste decir contador?)
      |        ^~~~~~~
      = pista: ¿quisiste decir 'contador'?
```

| Tipo | Ejemplos de lo que detecta |
|---|---|
| **Léxico** | caracteres que no existen (`@`), `ñ` o tildes en nombres, números mal escritos (`12abc`), textos sin cerrar, `&&`, `\|\|`, `!`, `++` |
| **Sintáctico** | falta `;`, `)` o `}`, condición sin paréntesis, `=` en vez de `==`, palabras en mayúscula (`Vaina`), comparaciones encadenadas (`0 < x < 10`) |
| **Semántico** | vainas no declaradas o repetidas, tipos que no coinciden, cambiar un pichirre, condición que no es `si_o_no`, índice fijo fuera del arreglo, chambas con datos de más o de menos, chamba que no devuelve nada, `ya_ta` fuera de un ciclo, división entre cero fija |
| **Ejecución** | índice fuera del arreglo, división entre cero, datos mal escritos al leer (vuelve a preguntar) |

Además da **advertencias** (no detienen la compilación): vainas que nunca se usan y código que nunca se ejecuta.

---

## Pruebas automáticas

```bash
python -m unittest discover -s pruebas -v
```

Son 47 pruebas. Revisan cada fase por separado y corren todos los ejemplos de tres formas: en la máquina virtual con optimización, sin optimización y compilados a C. Las tres tienen que dar exactamente la salida de `ejemplos/esperado/`.

---

## Organización del repositorio

```
arepa.py                  programa base: compila y ejecuta un .arepa
arepascript/
    lexico.py             fase 1: análisis léxico (autómata hecho a mano)
    sintactico.py         fase 2: análisis sintáctico descendente recursivo
    arbol.py              nodos del árbol de sintaxis abstracta (AST)
    semantico.py          fase 3: tipos, alcances, coerciones y plegado de constantes
    simbolos.py           tabla de símbolos (pila de ámbitos)
    tipos.py              tipos de dato y reglas de compatibilidad
    intermedio.py         fase 4a: código de tres direcciones
    optimizador.py        fase 4b: optimizaciones del código intermedio
    maquina.py            máquina virtual que ejecuta el código intermedio
    generador_c.py        fase 4c: generación de C
    runtime_c.py          funciones de apoyo que se copian dentro del C
    compilador_c.py       busca gcc / clang / cl y crea el ejecutable
    operaciones.py        cómo se calcula cada operación (igual que en C)
    errores.py            errores y advertencias con línea y columna
    imprimir.py           muestra tokens, AST y tabla de símbolos
ejemplos/                 los 7 programas del proyecto y los extras
    entradas/             datos de prueba para cada programa
    esperado/             salida correcta de cada programa
    errores/              programas con errores a propósito
pruebas/                  pruebas automáticas (unittest)
docs/
    lenguaje.md           manual del lenguaje y gramática
    arquitectura.md       cómo está hecho cada fase (algoritmos y estructuras)
demo.ps1                  demostración guiada para Windows
```

## Documentación

- [`docs/lenguaje.md`](docs/lenguaje.md): manual del lenguaje y gramática formal (EBNF).
- [`docs/arquitectura.md`](docs/arquitectura.md): diseño de cada fase del compilador.
