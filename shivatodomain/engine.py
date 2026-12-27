"""Une generación, consultas y puntuación. Lo usan la CLI y la web."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from . import risk, scan
from .variants import generar, separar


LIMITE_RDAP = 60


def analizar(dominio, *, tecnicas=None, palabras=None, tlds=None, ignorar=(),
             rdap=True, web=False, certificados=False, hilos=40, dns_servidores=None, progreso=None) -> dict:
    nombre, sufijo = separar(dominio)
    base = f"{nombre}.{sufijo}"
    variantes = [v for v in generar(base, tecnicas, palabras, tlds)
                 if v["dominio"] not in set(ignorar)]
    avisar = progreso or (lambda *_: None)

    avisos = []
    if certificados:
        if len(nombre) < 4:
            avisos.append("Marca muy corta: no se buscó en certificados.")
        else:
            try:
                conocidos = {v["dominio"] for v in variantes} | set(ignorar) | {base}
                variantes += [
                    {"dominio": d, "unicode": d, "tecnica": "certificado"}
                    for d in scan.consultar_certificados(nombre, base)
                    if d not in conocidos
                ]
            except OSError as error:
                avisos.append(f"No se pudo consultar crt.sh: {error}")

    resolver = scan.crear_resolver(dns_servidores)
    original = {"dominio": base, **scan.resolver_dominio(resolver, base)}
    todos = scan.escanear(variantes, resolver, hilos,
                          lambda h, t: avisar("DNS", h, t))
    hallazgos = [r for r in todos if r["estado"] == "registrado"]

    if web and hallazgos:
        pagina_original = scan.leer_pagina(base)

        def revisar(r):
            pagina = scan.leer_pagina(r["dominio"]) if r["a"] or r["aaaa"] else None
            if pagina and pagina_original:
                pagina["parecido"] = scan.parecido(pagina_original["texto"], pagina["texto"])
            return pagina

        with ThreadPoolExecutor(max_workers=8) as grupo:
            for i, (r, pagina) in enumerate(zip(hallazgos, grupo.map(revisar, hallazgos)), 1):
                r["pagina"] = pagina
                avisar("Web", i, len(hallazgos))

    for r in hallazgos:
        r.update(risk.evaluar(r, original, nombre))

    if rdap:
        # RDAP es lento y limitado: primero los más sospechosos.
        cola = sorted(hallazgos, key=lambda r: -r["riesgo"])[:LIMITE_RDAP]
        if len(hallazgos) > len(cola):
            avisos.append(f"Fecha y registrador consultados solo en los {len(cola)} "
                          "hallazgos más sospechosos.")
        for i, r in enumerate(cola, 1):
            avisar("Fecha y registrador", i, len(cola))
            r.update(scan.consultar_rdap(r["dominio"]))
            r.update(risk.evaluar(r, original, nombre))

    for r in hallazgos:
        if r.get("pagina"):
            # El texto completo solo sirve para puntuar.
            r["pagina"] = {k: v for k, v in r["pagina"].items() if k != "texto"}

    hallazgos.sort(key=lambda r: (-r["riesgo"], r["dominio"]))
    return {
        "dominio": base,
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "variantes": len(variantes),
        "avisos": avisos,
        "sin_respuesta": sorted(r["dominio"] for r in todos if r["estado"] == "desconocido"),
        "hallazgos": hallazgos,
    }
