# Demostración guiada de Arepascript (Windows / PowerShell)
#
# Uso:  powershell -ExecutionPolicy Bypass -File .\demo.ps1
#
# Corre cada paso de la demostración y espera un Enter antes de seguir.
# Para que se use el compilador de C de Visual Studio, ábrelo desde
# "Developer PowerShell for VS 2022". Si no hay compilador de C,
# los programas corren en la máquina virtual de Arepascript.

$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

function Paso($titulo) {
    Write-Host ""
    Write-Host ("=" * 78) -ForegroundColor DarkYellow
    Write-Host " $titulo" -ForegroundColor Yellow
    Write-Host ("=" * 78) -ForegroundColor DarkYellow
}

function Correr($comando) {
    Write-Host ""
    Write-Host "> $comando" -ForegroundColor Cyan
    Invoke-Expression $comando
}

function Pausa {
    Write-Host ""
    Read-Host "Enter para seguir" | Out-Null
}

Paso "0. Herramientas"
Correr "python --version"
if (Get-Command cl -ErrorAction SilentlyContinue) { Write-Host "Compilador de C: cl (Visual Studio)" }
elseif (Get-Command gcc -ErrorAction SilentlyContinue) { Write-Host "Compilador de C: gcc" }
else { Write-Host "No hay compilador de C: se usará la máquina virtual." -ForegroundColor Magenta }
Pausa

Paso "1. Pruebas automáticas (47)"
Correr "python -m unittest discover -s pruebas"
Pausa

Paso "2. Fase léxica: tokens"
Correr "python arepa.py ejemplos\02_mayor_menor.arepa --fase tokens"
Pausa

Paso "3. Fase sintáctica: árbol de sintaxis abstracta"
Correr "python arepa.py ejemplos\02_mayor_menor.arepa --fase ast"
Pausa

Paso "4. Fase semántica: tabla de símbolos"
Correr "python arepa.py ejemplos\07_cajero.arepa --fase simbolos"
Pausa

Paso "5. Código intermedio (tres direcciones) sin optimizar"
Correr "python arepa.py ejemplos\02_mayor_menor.arepa --fase intermedio"
Pausa

Paso "6. Código intermedio optimizado"
Correr "python arepa.py ejemplos\02_mayor_menor.arepa --fase optimizado"
Pausa

Paso "7. Código final en C"
Correr "python arepa.py ejemplos\02_mayor_menor.arepa --fase c"
Pausa

$programas = @(
    @("01_calificaciones", "Calculadora de calificaciones"),
    @("02_mayor_menor", "Buscador de número mayor y menor"),
    @("03_pares_impares", "Clasificador de pares e impares"),
    @("04_invertir", "Invertir el orden de un arreglo"),
    @("05_invitados", "Buscador de invitados"),
    @("06_punto_de_venta", "Mini punto de venta"),
    @("07_cajero", "Cajero automático (ATM)")
)
$n = 8
foreach ($p in $programas) {
    Paso "$n. Programa $($p[0].Substring(1,1)): $($p[1])  (escribe los datos)"
    Correr "python arepa.py ejemplos\$($p[0]).arepa"
    Pausa
    $n++
}

Paso "$n. Extra: chambas, recursión y arreglos (en la máquina virtual)"
Correr "python arepa.py ejemplos\08_chambas.arepa --vm"
Pausa
$n++

Paso "$n. Errores léxicos"
Correr "python arepa.py ejemplos\errores\01_lexico.arepa"
Pausa
$n++

Paso "$n. Errores sintácticos"
Correr "python arepa.py ejemplos\errores\02_sintactico.arepa"
Pausa
$n++

Paso "$n. Errores semánticos"
Correr "python arepa.py ejemplos\errores\03_semantico.arepa"
Pausa
$n++

Paso "$n. Error de ejecución: índice fuera del arreglo (escribe 9)"
Correr "python arepa.py ejemplos\errores\04_ejecucion_indice.arepa"
Pausa
$n++

Paso "$n. Error de ejecución: división entre cero (escribe 0)"
Correr "python arepa.py ejemplos\errores\05_ejecucion_division.arepa"

Write-Host ""
Write-Host "Fin de la demostración. ¡Chao, pana!" -ForegroundColor Green
