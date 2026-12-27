"""Generación de variantes de un dominio. No hace ninguna conexión de red."""

from __future__ import annotations

import re

LETRAS = "abcdefghijklmnopqrstuvwxyz"
DIGITOS = "0123456789"

# Sufijos de dos niveles que se tratan como una sola terminación.
SUFIJOS_COMPUESTOS = frozenset(
    "com.do net.do org.do gob.do edu.do com.mx gob.mx org.mx com.co gov.co com.ar "
    "gob.ar com.pe gob.pe com.ve com.ec com.gt com.sv com.hn com.ni com.pa com.py "
    "com.uy com.bo com.br com.pr co.cr com.cu com.es org.es co.uk org.uk com.au "
    "co.jp co.in com.tr co.za".split()
)

TLDS = (
    "com net org info co io app online site shop store xyz top live click link "
    "do com.do net.do org.do mx com.mx com.co ar com.ar pe com.pe cl ec com.ec "
    "es us lat digital support help vip icu cc me biz"
).split()

PALABRAS = (
    "login seguro segura seguridad acceso verificar verificacion cuenta clientes "
    "cliente soporte ayuda enlinea online pagos pago premios promo bono portal "
    "app movil actualizar secure verify account support"
).split()

TECLADO = {
    "q": "wa", "w": "qase", "e": "wsdr", "r": "edft", "t": "rfgy", "y": "tghu",
    "u": "yhji", "i": "ujko", "o": "iklp", "p": "ol", "a": "qwsz", "s": "awedxz",
    "d": "serfcx", "f": "drtgvc", "g": "ftyhbv", "h": "gyujnb", "j": "huikmn",
    "k": "jiolm", "l": "kop", "z": "asx", "x": "zsdc", "c": "xdfv", "v": "cfgb",
    "b": "vghn", "n": "bhjm", "m": "njk", "1": "2q", "2": "13w", "3": "24e",
    "4": "35r", "5": "46t", "6": "57y", "7": "68u", "8": "79i", "9": "80o",
    "0": "9p",
}

# Parecidos visuales que se escriben con caracteres ASCII.
HOMOGLIFOS_ASCII = {
    "o": ["0"], "0": ["o"], "l": ["1", "i"], "i": ["1", "l"], "1": ["l", "i"],
    "m": ["rn", "nn"], "rn": ["m"], "w": ["vv"], "vv": ["w"], "d": ["cl"],
    "cl": ["d"], "s": ["5"], "g": ["q", "9"], "q": ["g"], "u": ["v"],
}

# Parecidos visuales de otros alfabetos (se registran en punycode, xn--...).
HOMOGLIFOS_UNICODE = {
    "a": "аàáâäạ", "c": "сçć", "e": "еèéêëẹ", "i": "іìíîï", "j": "ј",
    "n": "ñń", "o": "оòóôöọ", "p": "р", "s": "ѕ", "u": "ùúûüụ", "x": "х",
    "y": "уý", "h": "һ", "l": "ӏ", "d": "ԁ",
}

# Errores de escritura propios del español.
FONETICA_ES = [
    ("b", "v"), ("v", "b"), ("s", "z"), ("z", "s"), ("s", "c"), ("c", "s"),
    ("c", "k"), ("k", "c"), ("qu", "k"), ("k", "qu"), ("g", "j"), ("j", "g"),
    ("y", "ll"), ("ll", "y"), ("i", "y"), ("y", "i"), ("h", ""), ("x", "j"),
    ("ph", "f"), ("f", "ph"),
]

_ETIQUETA = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")


def separar(dominio: str) -> tuple[str, str]:
    """Devuelve (nombre, sufijo). Acepta URLs y subdominios."""
    texto = dominio.strip().lower()
    texto = re.sub(r"^[a-z][a-z0-9+.-]*://", "", texto)
    texto = re.split(r"[/?#]", texto)[0].split("@")[-1].split(":")[0].strip(".")
    try:
        texto = texto.encode("idna").decode("ascii")
    except UnicodeError as error:
        raise ValueError(f"Dominio no válido: {dominio!r}") from error
    partes = texto.split(".")
    if len(partes) < 2 or not all(_ETIQUETA.match(p) for p in partes):
        raise ValueError(f"Dominio no válido: {dominio!r}")
    n = 2 if len(partes) > 2 and ".".join(partes[-2:]) in SUFIJOS_COMPUESTOS else 1
    if ".".join(partes) in SUFIJOS_COMPUESTOS:
        raise ValueError(f"{dominio!r} es una terminación, no un dominio")
    return partes[-n - 1], ".".join(partes[-n:])


def _sustituciones(nombre: str, origen: str, destino: str):
    inicio = nombre.find(origen)
    while inicio != -1:
        yield nombre[:inicio] + destino + nombre[inicio + len(origen):]
        inicio = nombre.find(origen, inicio + 1)


def _nombres(nombre: str, palabras: list[str]):
    """Produce pares (técnica, nombre alterado)."""
    largo = len(nombre)
    for i, c in enumerate(nombre):
        antes, despues = nombre[:i], nombre[i + 1:]
        yield "omision", antes + despues
        yield "repeticion", antes + c + c + despues
        for k in TECLADO.get(c, ""):
            yield "reemplazo", antes + k + despues
            yield "insercion", antes + k + c + despues
            yield "insercion", antes + c + k + despues
        for bit in range(8):
            otro = chr(ord(c) ^ (1 << bit))
            if otro in LETRAS + DIGITOS + "-":
                yield "bitsquatting", antes + otro + despues
        if c in "aeiou":
            for vocal in "aeiou":
                yield "vocal", antes + vocal + despues
        for u in HOMOGLIFOS_UNICODE.get(c, ""):
            yield "homoglifo-unicode", antes + u + despues

    for i in range(largo - 1):
        yield "transposicion", nombre[:i] + nombre[i + 1] + nombre[i] + nombre[i + 2:]

    for i in range(1, largo):
        yield "guion", nombre[:i] + "-" + nombre[i:]
        yield "punto", nombre[:i] + "." + nombre[i:]

    for origen, destinos in HOMOGLIFOS_ASCII.items():
        for destino in destinos:
            for nuevo in _sustituciones(nombre, origen, destino):
                yield "homoglifo", nuevo

    for origen, destino in FONETICA_ES:
        for nuevo in _sustituciones(nombre, origen, destino):
            yield "fonetica", nuevo
    yield "fonetica", "h" + nombre

    for c in LETRAS + DIGITOS:
        yield "adicion", nombre + c
    yield "plural", nombre + "es"

    for palabra in palabras:
        for nuevo in (nombre + palabra, f"{nombre}-{palabra}", palabra + nombre,
                      f"{palabra}-{nombre}"):
            yield "palabra", nuevo

    yield "sin-punto", "www" + nombre
    yield "sin-punto", "www-" + nombre


# Orden de prioridad: si dos técnicas dan el mismo dominio, gana la primera.
TECNICAS = (
    "certificado tld homoglifo homoglifo-unicode fonetica palabra omision transposicion "
    "repeticion reemplazo guion plural vocal insercion adicion bitsquatting "
    "punto sin-punto"
).split()


def generar(dominio: str, tecnicas=None, palabras=None, tlds=None) -> list[dict]:
    """Lista de variantes: {dominio, unicode, tecnica}."""
    nombre, sufijo = separar(dominio)
    original = f"{nombre}.{sufijo}"
    elegidas = set(tecnicas or TECNICAS)
    desconocidas = elegidas - set(TECNICAS)
    if desconocidas:
        raise ValueError(f"Técnica desconocida: {', '.join(sorted(desconocidas))}")

    visible = nombre
    if nombre.startswith("xn--"):
        visible = nombre.encode("ascii").decode("idna")

    candidatos = [("tld", visible, t) for t in (tlds or TLDS)]
    candidatos += [
        ("sin-punto", visible + sufijo.replace(".", ""), "com"),
    ]
    candidatos += [
        (tecnica, nuevo, sufijo)
        for tecnica, nuevo in _nombres(visible, list(palabras or PALABRAS))
    ]
    candidatos.sort(key=lambda x: TECNICAS.index(x[0]))

    vistos = {original}
    resultado = []
    for tecnica, nuevo, terminacion in candidatos:
        if tecnica not in elegidas or not nuevo:
            continue
        unicode_ = f"{nuevo}.{terminacion}"
        try:
            ascii_ = unicode_.encode("idna").decode("ascii")
        except UnicodeError:
            continue
        if ascii_ in vistos or len(ascii_) > 253:
            continue
        if not all(_ETIQUETA.match(p) for p in ascii_.split(".")):
            continue
        # "--" en la posición 3-4 está reservado para punycode.
        if any(p[2:4] == "--" and not p.startswith("xn--") for p in ascii_.split(".")):
            continue
        vistos.add(ascii_)
        resultado.append({"dominio": ascii_, "unicode": unicode_, "tecnica": tecnica})
    return resultado
