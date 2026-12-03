# Cómo está hecho el compilador

Este documento explica cada fase: qué recibe, qué entrega, qué algoritmo usa y qué estructuras de datos tiene. Entre paréntesis está el capítulo del libro de Aho, Lam, Sethi y Ullman (2008) donde se explica cada idea.

```
                 ┌────────────┐   tokens   ┌──────────────┐    AST     ┌─────────────┐
 programa.arepa ─►│  léxico    ├───────────►│  sintáctico  ├───────────►│  semántico  │
                 └────────────┘            └──────────────┘            └──────┬──────┘
                                                                AST con tipos │ + tabla de símbolos
                              ┌───────────────────────────────────────────────┴───────────┐
                              ▼                                                           ▼
                     ┌──────────────────┐   ┌──────────────┐                    ┌──────────────────┐
                     │ código intermedio├──►│  optimizador ├──► máquina virtual  │  generador de C  ├──► gcc/cl ──► .exe
                     │ (tres direcciones)│  └──────────────┘                    └──────────────────┘
                     └──────────────────┘
```

Las fases de análisis (léxico, sintáctico, semántico) forman el **front-end**; la generación de código y la optimización, el **back-end** (cap. 1). El front-end se hace una sola vez y alimenta a dos back-ends: la máquina virtual y el generador de C. Las pruebas revisan que los dos den exactamente la misma salida.

`arepascript/__init__.py` tiene la función `compilar()`, que llama las fases en orden.

---

## Fase 1 · Análisis léxico (`lexico.py`, cap. 3)

**Recibe:** el texto del programa. **Entrega:** una lista de `Token(tipo, lexema, valor, línea, columna)`.

- Es un **autómata finito hecho a mano**. El estado se decide por el carácter actual: una letra empieza un nombre, un dígito un número, `"` un cuento, `'` una letra, `/` puede ser división o comentario, etc.
- Usa la regla de la **coincidencia más larga** (*maximal munch*): por eso `<=` es un solo token, y `vainas` es un nombre y no la palabra `vaina` seguida de una `s`.
- Las **palabras reservadas** se reconocen como nombres y después se buscan en un diccionario (`PALABRAS_RESERVADAS`). Es más simple que tener un estado por cada palabra.
- Cada token guarda su **línea y columna**, que usan todas las fases siguientes para los mensajes de error.
- **Manejo de errores:** cuando encuentra algo inválido, lo anota, salta el carácter y sigue. Al final lanza todos los errores juntos. Reconoce errores típicos y da pistas: `ñ` en nombres, `12abc`, `5.`, `.5`, textos y comentarios sin cerrar, y símbolos de C como `&&`, `||`, `!` y `++`.

## Fase 2 · Análisis sintáctico (`sintactico.py`, cap. 4)

**Recibe:** los tokens. **Entrega:** el **árbol de sintaxis abstracta** (AST), hecho con las clases de `arbol.py`.

- Es un analizador **descendente recursivo predictivo** con un token de anticipación (**LL(1)**). Cada regla de la gramática (`docs/lenguaje.md`) es un método: `sentencia()`, `si()`, `pa()`, `expresion()`, etc.
- **Precedencia y asociatividad:** cada nivel de precedencia es una regla que llama a la del nivel más fuerte (`o_logico → y_logico → negacion → comparacion → suma → producto → unario → primario`). Los ciclos `while` dentro de cada método hacen que los operadores sean asociativos por la izquierda: `10 - 4 - 3` es `(10 - 4) - 3`.
- No hay recursión por la izquierda en la gramática, porque un analizador descendente entraría en un ciclo infinito (cap. 4.3).
- El AST no guarda tokens innecesarios (paréntesis, `;`): solo lo que tiene significado. El `-5` se guarda directamente como el número -5.
- **Recuperación de errores en modo pánico** (cap. 4.1): al encontrar un error se anota y se saltan tokens hasta un punto seguro: un `;`, una `}`, el inicio de otra sentencia, o el final de un bloque `{ ... }` completo. Así se reportan varios errores en una pasada sin una cascada de errores falsos.
- Los mensajes de "falta `;`" se señalan al **final del token anterior**, que es donde de verdad falta.

## Fase 3 · Análisis semántico (`semantico.py`, `simbolos.py`, `tipos.py`, cap. 5 y 6)

**Recibe:** el AST. **Entrega:** el mismo AST **decorado** (cada expresión tiene su `tipo` y cada nombre su `simbolo`), la tabla de símbolos y las advertencias.

### Tabla de símbolos

- Es una **pila de ámbitos**. Cada ámbito es un diccionario (tabla hash) `nombre → Simbolo`. Cada bloque `{ }`, cada `pa` y cada chamba abre un ámbito nuevo encima de la pila y lo cierra al terminar.
- **Buscar** un nombre revisa desde el ámbito de arriba hacia el global; así un nombre de adentro tapa a uno igual de afuera. **Declarar** solo mira el ámbito de arriba: eso detecta las declaraciones repetidas en el mismo bloque.
- Cada `Simbolo` guarda: nombre, categoría (`vaina`, `pichirre`, `parametro`, `contador`, `chamba`, `nativa`), tipo, línea, ámbito, si es global, si se usó, el valor si es un pichirre constante y, para las chambas, los tipos de los parámetros.
- Se ve con `python arepa.py programa.arepa --fase simbolos`.

### Recorrido en dos pasadas

1. Primero se registran **todas las chambas**, para poder llamarlas antes de definirlas (incluida la recursión).
2. Después se recorre todo el programa en orden. Las vainas se declaran **después** de revisar su valor, por eso `vaina x = x + 1;` usa la `x` de afuera.

### Comprobación de tipos (cap. 6.5)

- Cada operador tiene su regla: `+ - * /` necesitan números (o `cuento + cuento`), `%` solo enteros, las comparaciones dos valores del mismo tipo, `y o no` valores `si_o_no`, las condiciones de `si` y `mientras` tienen que ser `si_o_no`, etc.
- **Coerción (conversión automática):** cuando se mezcla un `ta_completo` con un `quebrao`, el semántico agrega al AST un nodo `Convertir` que convierte el entero a decimal. Los generadores de código solo tienen que traducir ese nodo.
- Se usa un tipo especial **`error`** cuando algo ya falló, para no repetir el mismo error en cascada.

### Otras revisiones

Pichirres que se intentan cambiar, contador del `pa` que no se toca, tamaño de arreglo fijo y positivo, índice fijo dentro del arreglo, cantidad y tipo de los datos de cada chamba, chambas que no devuelven en todos los caminos, `ya_ta`/`sigue` fuera de un ciclo, `devuelve` fuera de una chamba, chambas dentro de bloques y arreglos `pichirre` pasados a chambas.

**Sugerencias:** para un nombre que no existe, busca el más parecido entre los visibles (`difflib`) y lo propone: *¿quisiste decir 'contador'?*

**Advertencias:** vainas que nunca se usan y código después de `devuelve`, `ya_ta`, `sigue` o `chao`.

### Plegado de constantes

Si los dos lados de una operación son números fijos, el semántico calcula el resultado de una vez: `2 * 3 + 1` queda como `7` en el AST. También detecta divisiones entre cero fijas. Los cálculos usan `operaciones.py`, que copia las reglas de C (división entera que corta hacia cero, enteros de 64 bits).

## Fase 4a · Código intermedio (`intermedio.py`, cap. 6)

**Recibe:** el AST decorado. **Entrega:** un `ProgramaIR` con la sección `.datos` y una lista de instrucciones por chamba.

Es **código de tres direcciones**: cada instrucción tiene a lo más un operador y tres operandos. Las expresiones grandes se parten con temporales (`t1`, `t2`...). Se guardan como **cuádruplas** (objeto `Instr` con `op`, `dest`, `a`, `b`) (cap. 6.2).

| Instrucción | Ejemplo |
|---|---|
| copia | `x = y` |
| operación binaria / unaria | `t1 = a + b` · `t2 = - x` |
| conversión | `t3 = (quebrao) n` |
| arreglos | `t4 = a[i]` · `a[i] = x` · `a = nuevo ta_completo[5]` · `t5 = largo a` |
| saltos | `goto L1` · `if x goto L1` · `ifFalse x goto L1` · `if i > n goto L1` |
| llamadas | `param x` · `t6 = call f, 1` · `return x` |
| entrada y salida | `read x` · `print x` |
| fin | `halt` |

Decisiones importantes:

- **Código de saltos para condiciones** (cap. 6.6): `si`, `mientras` y `pa` no calculan un `si_o_no` y después preguntan; saltan directo. `y` y `o` se traducen en **cortocircuito**: en `i < n y a[i] > 0`, si `i < n` es falso, nunca se lee `a[i]`. Se usa la técnica de "seguir derecho" (*fall-through*) para no generar saltos de más.
- `ya_ta` salta a la etiqueta de salida del ciclo y `sigue` a la de continuación (en un `pa`, la que suma el paso).
- Las **vainas globales con valor fijo** van en la sección `.datos`, como los datos inicializados de un ejecutable real; no gastan instrucciones.
- Los **pichirres con valor conocido** se reemplazan por su valor.
- En `suelta(...)` primero se calculan todos los valores y después se imprimen.

## Fase 4b · Optimización (`optimizador.py`, cap. 8 y 9)

Trabaja sobre el código intermedio y repite estas pasadas hasta que ya no cambie nada:

| Optimización | Antes | Después |
|---|---|---|
| Plegado y propagación de constantes | `t1 = 4 * 2` / `x = t1 + 1` | `x = 9` |
| Simplificación algebraica (enteros) | `x = y * 1` · `x = y + 0` | `x = y` |
| Saltos con condición conocida | `if 3 > 5 goto L1` | *(se borra)* |
| Salto a salto | `goto L1` … `L1: goto L2` | `goto L2` |
| Salto al renglón siguiente | `goto L1` / `L1:` | `L1:` |
| Invertir condición | `if c goto L1` / `goto L2` / `L1:` | `ifFalse c goto L2` / `L1:` |
| Código inalcanzable | instrucciones después de `goto` o `return` | *(se borran)* |
| Etiquetas sin uso | `L7:` que nadie usa | *(se borra)* |
| Temporales muertas | `t5 = a + b` que nunca se usa | *(se borra)* |
| Fusión de copias | `t5 = a + b` / `x = t5` | `x = a + b` |
| Subexpresiones comunes | `t4 = a[i]` … `t5 = a[i]` | `t5 = t4` |

- Las optimizaciones con constantes y subexpresiones trabajan dentro de un **bloque básico** (cap. 8.4): un tramo de código que siempre se ejecuta completo, de principio a fin. Se cortan en cada etiqueta, porque a una etiqueta se puede llegar desde varios lugares.
- Las de saltos son de **mirilla** (*peephole*, cap. 8.7): miran unas pocas instrucciones seguidas.
- No se borra nada que pueda fallar al ejecutarse (una división entre una variable, una lectura de arreglo), para no esconder un error.
- La simplificación `x + 0 → x` solo se hace con enteros: con decimales, `-0.0 + 0.0` da `0.0` y cambiaría el resultado.
- Con `--fase intermedio` y `--fase optimizado` se ven el antes y el después, y el resumen de cuántas instrucciones se ahorraron.

## Máquina virtual (`maquina.py`, cap. 7)

Ejecuta el código intermedio optimizado. Sirve para comprobar que es correcto y para correr programas sin un compilador de C.

- Tiene una **pila de marcos de activación**: cada llamada a una chamba crea un `Marco` con sus vainas locales, su contador de instrucción (`pc`) y dónde guardar el resultado. `return` saca el marco de la pila.
- La pila es una lista de Python (no usa la recursión de Python), así que la recursión de Arepascript no depende del límite de Python; se corta en 10 000 llamadas con un mensaje claro.
- Las globales viven en una memoria aparte, que se llena con la sección `.datos` al empezar.
- Las etiquetas se convierten en posiciones al cargar el programa, para que un `goto` sea inmediato.
- Revisa los índices de los arreglos y las divisiones entre cero, y reporta la línea del código fuente donde pasó.

## Fase 4c · Generación de C (`generador_c.py`, `runtime_c.py`)

**Recibe:** el AST decorado. **Entrega:** un archivo `.c` completo, que luego compila gcc, clang o cl (Visual Studio).

| Arepascript | C generado |
|---|---|
| `vaina x = 5;` | `long long x = 5;` |
| `pichirre N = 5;` (global) | `static const long long N = 5;` |
| `vaina a: quebrao[3];` | `double a[3] = {0};` |
| `si (...) {...} sino {...}` | `if (...) {...} else {...}` |
| `pa i desde 0 hasta N - 1 {...}` | `for (long long i = 0; i <= N - 1; i++) {...}` |
| `suelta("Total: ", n);` | `printf("Total: %lld\n", n);` |
| `agarra(x);` | `x = ap_leer_entero(12);` |
| `chamba f(a: ta_completo[]): quebrao` | `static double f(long long *a, long long a_largo)` |
| `a / b` (enteros) | `ap_div(a, b, 12)` (revisa el cero) |
| `cuento + cuento` | `ap_concat(a, b)` |

Detalles:

- Las expresiones se escriben con **los paréntesis justos** según la precedencia de C.
- Los índices pasan por `ap_i(...)`, que revisa los límites, **salvo** cuando se sabe que no hace falta: un índice fijo (ya lo revisó el semántico) o el contador de un `pa` con límites fijos que caben en el arreglo (eliminación de revisiones de límites).
- Las divisiones pasan por `ap_div(...)` salvo que el divisor sea un número fijo distinto de 0.
- En `suelta`, los valores que se conocen al compilar se escriben directo en el texto del `printf`.
- **Ningún nombre tapa a otro:** si una vaina de un bloque se llama igual que una de afuera, en C se le agrega `_2`. Si un nombre choca con una palabra de C (`int`, `printf`...), se le agrega `_`.
- La **biblioteca de apoyo** (`runtime_c.py`) solo copia las funciones que el programa usa, con sus dependencias. Todas empiezan con `ap_`.
- Las tildes dentro de los textos se escriben como secuencias octales (`\303\251`), así el `.c` llega igual a cualquier compilador. En Windows, el programa pone la consola en UTF-8 al arrancar.
- Todos los ejemplos generan C que compila sin una sola advertencia con `gcc` y `clang` usando `-std=c99 -Wall -Wextra -pedantic`.

## Errores (`errores.py`)

Todas las fases usan la misma clase `ErrorCompilacion(fase, mensaje, línea, columna, largo, pista)`. El `Reportador` muestra la línea del código, una flecha `^~~~` debajo del lugar exacto y la pista. Cada fase junta sus errores y los entrega todos al terminar; si una fase falla, las siguientes no corren (no tendría sentido revisar tipos de un programa mal escrito).

Los errores de ejecución (en la máquina virtual y en el C) tienen el mismo formato: `Error de ejecución en la línea N: ...`, y el programa termina con código 1.

## Pruebas (`pruebas/`)

| Archivo | Qué prueba |
|---|---|
| `test_lexico.py` | tokens, posiciones, coincidencia más larga, errores léxicos juntos |
| `test_sintactico.py` | precedencia, asociatividad, estructuras, recuperación de errores |
| `test_semantico.py` | cada tipo de error semántico, coerción, plegado, tipo automático, advertencias |
| `test_generacion.py` | código de tres direcciones, cortocircuito, optimizador, máquina virtual y C |
| `test_ejemplos.py` | todos los ejemplos en la máquina virtual (con y sin optimizar) y en C, contra `ejemplos/esperado/` |

## ¿Por qué estas decisiones?

- **Analizador hecho a mano en vez de un generador** (Lex/Yacc, ANTLR, Lark, que aparecen en catalog.compilertools.net): así se ve y se puede explicar cada paso del algoritmo, los mensajes de error son más claros y el proyecto no depende de nada externo. La gramática es LL(1), así que un descendente recursivo basta.
- **Python para el compilador y C como salida:** Python hace que cada fase sea corta y legible; C da programas rápidos y aprovecha un compilador industrial para el código máquina. Muchos compiladores reales trabajan así (las primeras versiones de C++ generaban C).
- **Dos back-ends:** la máquina virtual comprueba el código intermedio y el optimizador; el C produce el ejecutable. Que los dos den lo mismo en todas las pruebas es una buena señal de que el compilador está bien.
