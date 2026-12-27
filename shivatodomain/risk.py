"""Puntuación de riesgo de 0 a 100, siempre con sus motivos."""

from __future__ import annotations

from datetime import date

PESO_TECNICA = {
    "homoglifo": 15, "homoglifo-unicode": 15, "palabra": 15, "fonetica": 10,
    "certificado": 15, "tld": 5, "omision": 5, "transposicion": 5, "sin-punto": 10,
}

SENALES_APARCADO = ("parked", "for sale", "en venta", "domain is available",
                    "buy this domain", "comprar este dominio")


def descaro(puntos: int) -> str:
    if puntos >= 80:
        return "Descarado nivel Dios"
    if puntos >= 60:
        return "Tremendo descaro"
    if puntos >= 30:
        return "Sospechosito"
    return "Tranqui… por ahora"


def evaluar(r: dict, original: dict, marca: str, hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    puntos, motivos = 0, []

    def sumar(valor, motivo):
        nonlocal puntos
        puntos += valor
        motivos.append(motivo)

    if r.get("mx"):
        sumar(20, "puede enviar o recibir correo (MX)")
    if r.get("a") or r.get("aaaa"):
        sumar(15, "tiene un servidor activo")
    if r["tecnica"] in PESO_TECNICA:
        sumar(PESO_TECNICA[r["tecnica"]], f"imitación por {r['tecnica']}")

    if r.get("creado"):
        try:
            dias = (hoy - date.fromisoformat(r["creado"])).days
        except ValueError:
            dias = None
        if dias is not None and dias <= 30:
            sumar(30, f"registrado hace {max(dias, 0)} días")
        elif dias is not None and dias <= 180:
            sumar(15, f"registrado hace {dias} días")

    pagina = r.get("pagina")
    if pagina:
        if pagina["clave"]:
            sumar(20, "la página pide contraseña")
        if pagina.get("parecido", 0) >= 0.6:
            sumar(30, f"contenido {pagina['parecido']:.0%} parecido al original")
        if marca in pagina["titulo"].lower().replace(" ", ""):
            sumar(15, "usa tu marca en el título")
        if any(s in (pagina["titulo"] + " " + pagina["texto"]).lower() for s in SENALES_APARCADO):
            sumar(-10, "parece aparcado o en venta")

    propio = bool(r.get("ns")) and r["ns"] == original.get("ns")
    if pagina and pagina.get("destino"):
        dominio = original.get("dominio", "")
        destino = pagina["destino"]
        if destino == dominio or destino.endswith("." + dominio):
            propio = True
    if propio:
        # No se descarta: compartir proveedor de DNS no prueba que sea tuyo.
        puntos = min(puntos, 20)
        motivos.insert(0, "posiblemente tuyo (mismos NS o redirige a tu dominio): confírmalo")

    puntos = max(0, min(100, puntos))
    nivel = "alto" if puntos >= 60 else "medio" if puntos >= 30 else "bajo"
    return {"riesgo": puntos, "nivel": nivel, "descaro": descaro(puntos), "motivos": motivos, "propio": propio}
