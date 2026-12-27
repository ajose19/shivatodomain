"""Compara un análisis con el anterior para avisar solo de lo que cambió."""

from __future__ import annotations

import json
import os
from pathlib import Path

CAMPOS = ("a", "ns", "mx")


def comparar(anterior: dict | None, actual: dict) -> dict:
    previos = {h["dominio"]: h for h in (anterior or {}).get("hallazgos", [])}
    nuevos, cambiados = [], []
    for h in actual["hallazgos"]:
        viejo = previos.pop(h["dominio"], None)
        if viejo is None:
            nuevos.append(h["dominio"])
            continue
        # Las IP rotan en las CDN: solo cuenta que aparezca o desaparezca la web.
        distintos = [c for c in ("ns", "mx") if viejo.get(c) != h.get(c)]
        if bool(viejo.get("a")) != bool(h.get("a")):
            distintos.insert(0, "a")
        if distintos:
            cambiados.append({"dominio": h["dominio"], "campos": distintos})
    sin_respuesta = set(actual["sin_respuesta"])
    desaparecidos = sorted(d for d in previos if d not in sin_respuesta)
    return {"nuevos": nuevos, "cambiados": cambiados, "desaparecidos": desaparecidos}


def guardar(ruta: Path, actual: dict, anterior: dict | None) -> None:
    """Los dominios sin respuesta conservan su último dato conocido."""
    vistos = {h["dominio"] for h in actual["hallazgos"]}
    pendientes = set(actual["sin_respuesta"]) - vistos
    conservados = [h for h in (anterior or {}).get("hallazgos", [])
                   if h["dominio"] in pendientes]
    estado = {**actual, "hallazgos": actual["hallazgos"] + conservados}
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    temporal.write_text(json.dumps(estado, ensure_ascii=False, indent=2), "utf-8")
    os.replace(temporal, ruta)


def cargar(ruta: Path, dominio: str) -> dict | None:
    if not ruta.exists():
        return None
    estado = json.loads(ruta.read_text("utf-8"))
    if estado.get("dominio") != dominio:
        raise ValueError(f"{ruta} es el estado de {estado.get('dominio')!r}, no de {dominio!r}")
    return estado
