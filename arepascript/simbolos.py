"""Tabla de símbolos.

Guarda la información de cada nombre del programa: si es una vaina, un
pichirre, una chamba o un parámetro; su tipo; dónde se declaró; y en qué
ámbito (bloque) vive.

Se implementa como una PILA DE ÁMBITOS: cada bloque { } abre un ámbito nuevo
encima de la pila y lo cierra al terminar. Para buscar un nombre se revisa
desde el ámbito de arriba hacia el de abajo; así un nombre de adentro
"tapa" a uno igual de afuera (como en C). Cada ámbito es un diccionario
(tabla hash), así que buscar en él es inmediato.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from .tipos import Tipo


@dataclass
class Simbolo:
    nombre: str
    categoria: str              # vaina, pichirre, parametro, contador, chamba, nativa
    tipo: Tipo                  # para chambas: el tipo que devuelve
    linea: int = 0
    columna: int = 0
    ambito: str = ""            # descripción del ámbito donde vive
    nivel: int = 0              # 0 = global
    es_global: bool = False
    usado: bool = False
    valor_constante: object = None   # si es un pichirre con valor conocido
    params: List[Tipo] = field(default_factory=list)   # solo chambas
    nombres_params: List[str] = field(default_factory=list)
    nombre_ir: str = ""         # nombre único dentro de su chamba (código intermedio)
    id: int = 0

    @property
    def es_arreglo(self):
        return self.tipo.arreglo and self.categoria not in ("chamba", "nativa")

    def firma(self):
        ps = ", ".join(f"{n}: {t}" for n, t in zip(self.nombres_params, self.params))
        return f"({ps}): {self.tipo}"


class Ambito:
    def __init__(self, nombre, padre, nivel):
        self.nombre = nombre
        self.padre = padre
        self.nivel = nivel
        self.simbolos = {}


class TablaSimbolos:
    def __init__(self):
        self.actual = Ambito("global", None, 0)
        self.global_ = self.actual
        self.registro = []      # todos los símbolos declarados, en orden (para mostrarlos)
        self._siguiente_id = 1

    def abrir(self, nombre):
        self.actual = Ambito(nombre, self.actual, self.actual.nivel + 1)

    def cerrar(self):
        """Cierra el ámbito actual y devuelve sus símbolos (para revisar los no usados)."""
        cerrado = self.actual
        self.actual = cerrado.padre
        return list(cerrado.simbolos.values())

    def declarar(self, sim) -> Optional[Simbolo]:
        """Agrega un símbolo al ámbito actual. Si ya existía ahí, devuelve el anterior."""
        previo = self.actual.simbolos.get(sim.nombre)
        if previo is not None:
            return previo
        sim.ambito = self.actual.nombre
        sim.nivel = self.actual.nivel
        sim.id = self._siguiente_id
        self._siguiente_id += 1
        self.actual.simbolos[sim.nombre] = sim
        if sim.categoria != "nativa":
            self.registro.append(sim)
        return None

    def buscar(self, nombre) -> Optional[Simbolo]:
        a = self.actual
        while a is not None:
            if nombre in a.simbolos:
                return a.simbolos[nombre]
            a = a.padre
        return None

    def nombres_visibles(self):
        nombres, a = set(), self.actual
        while a is not None:
            nombres.update(a.simbolos)
            a = a.padre
        return nombres
