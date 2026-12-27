"""Modo reto: ¿distingues el dominio real del falso?"""

from __future__ import annotations

import random

from .variants import generar, separar

# Las técnicas que engañan al ojo.
ENGANOSAS = ["homoglifo", "homoglifo-unicode", "fonetica", "omision",
             "transposicion", "repeticion", "guion"]

PISTAS = {
    "homoglifo": "cambiaron letras por otras que se ven casi iguales",
    "homoglifo-unicode": "usaron una letra de otro alfabeto",
    "fonetica": "suena igual, pero se escribe distinto",
    "omision": "le falta una letra",
    "transposicion": "dos letras cambiaron de lugar",
    "repeticion": "tiene una letra repetida",
    "guion": "le metieron un guion",
}


def rondas(dominio: str, cantidad: int = 5) -> list[dict]:
    nombre, sufijo = separar(dominio)
    real = f"{nombre}.{sufijo}"
    por_tecnica: dict[str, list] = {}
    for v in generar(real, tecnicas=ENGANOSAS):
        por_tecnica.setdefault(v["tecnica"], []).append(v)
    if not por_tecnica:
        raise ValueError("No hay variantes para jugar con ese dominio")
    resultado = []
    for _ in range(cantidad):
        falso = random.choice(por_tecnica[random.choice(list(por_tecnica))])
        opciones = [real, falso["unicode"]]
        random.shuffle(opciones)
        resultado.append({"opciones": opciones, "real": opciones.index(real),
                          "pista": PISTAS[falso["tecnica"]]})
    return resultado


def jugar(dominio: str) -> int:
    lista = rondas(dominio)
    puntos = 0
    print("¿Cuál es el dominio REAL? Responde 1 o 2.\n")
    for i, ronda in enumerate(lista, 1):
        for n, opcion in enumerate(ronda["opciones"], 1):
            print(f"  {n}) {opcion}")
        acierto = input(f"Ronda {i}/{len(lista)} > ").strip() == str(ronda["real"] + 1)
        puntos += acierto
        print(("¡Bien! " if acierto else "¡Te tumbaron! ") + f"El falso: {ronda['pista']}.\n")
    print(f"Resultado: {puntos}/{len(lista)}")
    return 0
