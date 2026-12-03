# Manual de Arepascript

Arepascript es un lenguaje imperativo, con tipos fijos (cada vaina tiene un tipo que no cambia) y con palabras sacadas del habla venezolana. Se parece a C en su forma (llaves, punto y coma), pero es más fácil de leer.

## 1. Reglas generales

- Todas las palabras del lenguaje van **en minúscula y sin tildes**: `vaina`, no `Vaina`.
- Cada instrucción termina con **`;`**. Los bloques van entre **`{ }`**.
- Las palabras del lenguaje de varias palabras se unen con `_`: `ta_completo`, `nada_que_ver`.
- Los **nombres** (de vainas y chambas) llevan letras sin tilde, números y `_`, y no pueden empezar con un número. Importan las mayúsculas: `Edad` y `edad` son distintas.
- Comentarios: `// hasta el final de la línea` y `/* de varias líneas */`.
- Los archivos se guardan en **UTF-8** (los textos entre comillas sí pueden llevar tildes y ñ).

## 2. Tipos de dato

| Tipo | Qué guarda | Cómo se escribe el valor | Ejemplo | Valor vacío ("nada") | En C |
|---|---|---|---|---|---|
| `ta_completo` | número entero (64 bits) | dígitos sin punto | `42`, `-7` | `0` | `long long` |
| `quebrao` | número con decimales | dígitos con punto | `3.14`, `-0.5` | `0.0` | `double` |
| `cuento` | texto | entre comillas dobles | `"Epa, chamo"` | `""` | `const char *` |
| `letra` | un solo carácter | entre comillas simples | `'A'` | carácter nulo | `char` |
| `si_o_no` | verdadero o falso | `chevere` / `nada_que_ver` | `chevere` | `nada_que_ver` | `bool` |

Dentro de un `cuento` o una `letra` se pueden usar: `\n` (salto de línea), `\t` (tabulador), `\"`, `\'`, `\\` y `\0`.

**Arreglos:** cualquier tipo seguido de `[tamaño]`. El tamaño es fijo: un número o un `pichirre`.

## 3. Declarar vainas

```arepa
vaina edad: ta_completo;            // sin valor: arranca en "nada" (0)
vaina nombre: cuento = "Wilian";    // con tipo y valor
vaina promedio = 8.5;               // tipo automático: quebrao
pichirre PI = 3.1416;               // constante: hay que darle el valor ya
pichirre N = 5;
vaina notas: quebrao[N];            // arreglo de 5 quebraos en 0.0
vaina dias = ["lun", "mar", "mié"]; // arreglo con lista: cuento[3]
```

Reglas:
- Se declara **antes** de usar. No se puede declarar dos veces el mismo nombre en el mismo bloque, pero sí en un bloque de adentro (el de adentro tapa al de afuera, como en C).
- Un `pichirre` no se puede cambiar nunca: *"Ese pichirre no suelta el valor"*.
- Si no se escribe el tipo, se deduce del valor (**tipo automático**). En una lista con enteros y decimales, el arreglo queda de `quebrao`.

## 4. Asignar

```arepa
edad = 20;
edad = edad + 1;
edad += 1;        // también: -=  *=  /=  %=
notas[0] = 9.5;
```

El valor tiene que ser del mismo tipo. La única conversión automática es de `ta_completo` a `quebrao` (un entero cabe en un decimal). Al revés no: para quitarle los decimales a un número se usa `a_completo(x)`.

## 5. Operadores

De **menor a mayor** precedencia (los de abajo se calculan primero):

| Nivel | Operadores | Qué hacen | Tipos |
|---|---|---|---|
| 1 | `o` | o lógico (si la izquierda es `chevere`, no se evalúa la derecha) | `si_o_no` |
| 2 | `y` | y lógico (si la izquierda es `nada_que_ver`, no se evalúa la derecha) | `si_o_no` |
| 3 | `no` | negación | `si_o_no` |
| 4 | `==` `!=` `<` `>` `<=` `>=` | comparación (no se pueden encadenar) | números, cuentos, letras; `si_o_no` solo con `==` y `!=` |
| 5 | `+` `-` | suma y resta; `+` también pega dos cuentos | números, `cuento + cuento` |
| 6 | `*` `/` `%` | multiplicación, división y residuo | números; `%` solo `ta_completo` |
| 7 | `-` (unario) | negativo | números |

- `ta_completo / ta_completo` es **división entera** que corta hacia cero, igual que en C: `7 / 2 = 3`, `-7 / 2 = -3`. Si uno de los dos es `quebrao`, el resultado es decimal: `7.0 / 2 = 3.5`.
- El residuo lleva el signo del primero: `-7 % 2 = -1`.
- Dividir entre cero es un error (al compilar si el divisor es un número fijo, o al ejecutar si no).
- Los paréntesis cambian el orden: `(1 + 2) * 3`.

## 6. Entrada y salida

```arepa
suelta("Hola, ", nombre, ". Tienes ", edad, " años.");   // imprime y salta de línea
suelta_pegao("Escribe tu edad: ");                      // imprime sin saltar de línea
agarra(edad);                                           // lee del teclado
agarra(notas[i]);                                       // también en un arreglo
suelta();                                               // línea en blanco
suelta(notas);                                          // arreglo completo: [9.5, 7.0, ...]
```

- `suelta` acepta cualquier cantidad de valores de cualquier tipo, separados por coma, y los imprime pegados.
- Los `quebrao` se muestran con hasta 15 cifras y siempre con punto: `1000.0`, `72.4`. Para un número fijo de decimales se usa `decimales(x, 2)`; para dinero, `plata(x)`.
- `agarra` lee una línea y le quita los espacios de las orillas. Si el dato no sirve (por ejemplo, letras cuando se espera un número), avisa y vuelve a preguntar:
  - `ta_completo`: `42`, `-7`
  - `quebrao`: `3`, `3.5` o `3,5`
  - `letra`: un solo carácter
  - `si_o_no`: `chevere`, `si`, `s`, `1` o `nada_que_ver`, `no`, `n`, `0`
  - `cuento`: la línea completa

## 7. Decisiones y ciclos

```arepa
si (nota >= 90) {
    suelta("Excelente");
} sino si (nota >= 60) {
    suelta("Aprobado");
} sino {
    suelta("Reprobado");
}

mientras (intentos < 3) {          // while
    intentos += 1;
}

pa i desde 1 hasta 10 {            // for: i vale 1, 2, ..., 10 (incluye el 10)
    suelta(i);
}
pa i desde 10 hasta 0 paso -2 {    // 10, 8, 6, 4, 2, 0
    suelta(i);
}
```

- Las condiciones van **entre paréntesis** y tienen que ser `si_o_no`. `si (x)` con un número es un error: hay que comparar, `si (x != 0)`.
- En `pa`, el contador (`i`) se crea solo, es `ta_completo`, existe solo dentro del ciclo y **no se puede cambiar** a mano. `desde` y `hasta` se calculan una sola vez, al empezar. El `paso` es un número fijo distinto de 0 (por defecto 1).
- `ya_ta;` sale del ciclo (break) y `sigue;` salta a la siguiente vuelta (continue).
- `chao;` termina el programa en cualquier lugar.

## 8. Chambas (funciones)

```arepa
chamba saludar(nombre: cuento) {                  // no devuelve nada
    suelta("Epa, ", nombre);
}

chamba factorial(n: ta_completo): ta_completo {    // devuelve un ta_completo
    si (n <= 1) {
        devuelve 1;
    }
    devuelve n * factorial(n - 1);                 // puede llamarse a sí misma
}

chamba ordenar(a: ta_completo[]) {                 // recibe un arreglo de cualquier tamaño
    pa i desde 0 hasta largo(a) - 1 { ... }
}

saludar("Ana");
suelta(factorial(5));
```

- Se definen afuera de todo bloque y se pueden llamar antes o después de definirlas.
- Si una chamba dice qué tipo devuelve, **todos los caminos** tienen que terminar en `devuelve valor;`.
- Los datos simples se pasan por valor (la chamba recibe una copia). Los **arreglos se pasan por referencia**: si la chamba los cambia, cambia el original. Por eso un arreglo `pichirre` no se puede pasar a una chamba.
- Una chamba ve sus parámetros, sus vainas y las vainas globales declaradas **antes** que ella.

## 9. Chambas que ya trae el lenguaje

| Chamba | Devuelve | Ejemplo |
|---|---|---|
| `largo(arreglo)` | `ta_completo`: cantidad de elementos | `largo(notas)` → `5` |
| `decimales(x, n)` | `cuento` con `n` decimales | `decimales(3.14159, 2)` → `"3.14"` |
| `plata(x)` | `cuento` con formato de dinero | `plata(1234.5)` → `"$1,234.50"` |
| `a_quebrao(x)` | `quebrao` | `a_quebrao(7) / 2` → `3.5` |
| `a_completo(x)` | `ta_completo` sin decimales (corta) | `a_completo(3.99)` → `3` |
| `a_cuento(x)` | `cuento` | `"Total: " + a_cuento(5)` |
| `minusculas(c)` / `mayusculas(c)` | `cuento` (solo cambia las letras sin tilde) | `mayusculas("arepa")` → `"AREPA"` |

## 10. Palabras reservadas

```
vaina pichirre ta_completo quebrao cuento letra si_o_no chevere nada_que_ver nada
si sino mientras pa desde hasta paso ya_ta sigue chao chamba devuelve
suelta suelta_pegao agarra y o no
```

Ojo: `y`, `o` y `no` son palabras del lenguaje, así que **no se pueden usar como nombres** de vainas.

## 11. Mensajes de error del lenguaje

| Mensaje | Qué significa |
|---|---|
| *Epa, chamo, eso no es ta_completo.* | El tipo del valor no coincide con el de la vaina. |
| *Ese pichirre no suelta el valor.* | Se quiso cambiar una constante. |
| *¿Y esa vaina de dónde salió?* | Se usó una vaina que no existe (y sugiere la más parecida). |
| *Epa, se te quedó abierto el cuento.* | Un texto sin la comilla de cierre. |
| *Epa, te saliste del arreglo.* | Un índice que no existe en el arreglo. |
| *Epa, no se puede dividir entre cero.* | División o residuo entre 0. |

---

## 12. Gramática formal (EBNF)

Notación: `{ x }` = cero o más veces, `[ x ]` = opcional, `|` = o. Los textos entre comillas son tokens.

```ebnf
programa      = { chamba | sentencia } FIN ;

chamba        = "chamba" ID "(" [ parametro { "," parametro } ] ")" [ ":" tipo_param ] bloque ;
parametro     = ID ":" tipo_param ;
tipo_param    = TIPO [ "[" "]" ] ;
tipo          = TIPO [ "[" expresion "]" ] ;
bloque        = "{" { sentencia } "}" ;

sentencia     = declaracion ";"
              | asignacion ";"
              | llamada ";"
              | si | mientras | pa | bloque
              | "suelta" "(" [ argumentos ] ")" ";"
              | "suelta_pegao" "(" argumentos ")" ";"
              | "agarra" "(" objetivo ")" ";"
              | "devuelve" [ expresion ] ";"
              | "ya_ta" ";" | "sigue" ";" | "chao" ";" ;

declaracion   = ( "vaina" | "pichirre" ) ID [ ":" tipo ] [ "=" expresion ] ;
asignacion    = objetivo ( "=" | "+=" | "-=" | "*=" | "/=" | "%=" ) expresion ;
objetivo      = ID [ "[" expresion "]" ] ;
si            = "si" "(" expresion ")" bloque
                { "sino" "si" "(" expresion ")" bloque }
                [ "sino" bloque ] ;
mientras      = "mientras" "(" expresion ")" bloque ;
pa            = "pa" ID "desde" expresion "hasta" expresion [ "paso" [ "-" ] ENTERO ] bloque ;

expresion     = o_logico ;
o_logico      = y_logico { "o" y_logico } ;
y_logico      = negacion { "y" negacion } ;
negacion      = "no" negacion | comparacion ;
comparacion   = suma [ ( "==" | "!=" | "<" | ">" | "<=" | ">=" ) suma ] ;
suma          = producto { ( "+" | "-" ) producto } ;
producto      = unario { ( "*" | "/" | "%" ) unario } ;
unario        = "-" unario | primario ;
primario      = ENTERO | DECIMAL | CUENTO | LETRA | "chevere" | "nada_que_ver"
              | ID | ID "[" expresion "]" | llamada
              | "(" expresion ")" | "[" argumentos "]" ;
llamada       = ID "(" [ argumentos ] ")" ;
argumentos    = expresion { "," expresion } ;
```

Tokens (expresiones regulares):

```
ID       = [A-Za-z_][A-Za-z0-9_]*          (que no sea palabra reservada)
TIPO     = ta_completo | quebrao | cuento | letra | si_o_no
ENTERO   = [0-9]+
DECIMAL  = [0-9]+ "." [0-9]+
CUENTO   = '"' ( cualquier carácter menos " \ y salto de línea | \n \t \" \' \\ \0 )* '"'
LETRA    = "'" un carácter ASCII (o escape) "'"
```

La gramática es **LL(1)**: en cada punto basta mirar el token siguiente para saber qué regla usar. El único caso que necesita mirar dos tokens es una sentencia que empieza con un nombre: si después viene `(` es una llamada, y si no, es una asignación.
