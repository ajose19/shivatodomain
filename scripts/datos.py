"""Genera docs/datos.json desde Python, para que la web use las mismas listas."""

import json
from pathlib import Path

from shivatodomain import game, risk, variants


def datos() -> dict:
    return {
        "letras": variants.LETRAS, "digitos": variants.DIGITOS,
        "compuestos": sorted(variants.SUFIJOS_COMPUESTOS),
        "tlds": variants.TLDS, "palabras": variants.PALABRAS,
        "teclado": variants.TECLADO, "ascii": variants.HOMOGLIFOS_ASCII,
        "unicode": variants.HOMOGLIFOS_UNICODE, "fonetica": variants.FONETICA_ES,
        "tecnicas": variants.TECNICAS, "pesos": risk.PESO_TECNICA,
        "enganosas": game.ENGANOSAS, "pistas": game.PISTAS,
    }


def texto() -> str:
    return json.dumps(datos(), ensure_ascii=False, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    Path(__file__).parent.parent.joinpath("docs", "datos.json").write_text(texto(), "utf-8")
