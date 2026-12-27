"""Salidas: tabla, JSON, CSV, HTML y borradores de denuncia."""

from __future__ import annotations

import csv
import io
import json
import re
from html import escape
from pathlib import Path

from . import FIRMA

COLUMNAS = ("riesgo", "nivel", "descaro", "dominio", "unicode", "tecnica", "creado",
            "registrador", "abuso", "a", "mx", "ns", "motivos")


def _limpio(valor) -> str:
    """Quita caracteres de control: estos datos vienen de terceros."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", str(valor or ""))


def tabla(informe: dict) -> str:
    lineas = [f"{'RIESGO':<10}{'DOMINIO':<38}{'TÉCNICA':<19}{'CREADO':<12}MOTIVOS"]
    for h in informe["hallazgos"]:
        dominio = h["dominio"]
        if dominio != h["unicode"]:
            dominio += f" ({h['unicode']})"
        lineas.append(_limpio(
            f"{h['riesgo']:>3} {h['nivel']:<6}{dominio:<37} {h['tecnica']:<19}"
            f"{h.get('creado') or '-':<12}{'; '.join(h['motivos'])}"
        ))
    lineas.append(f"\nShivaToDomain · {FIRMA}")
    return "\n".join(lineas)


def a_json(informe: dict) -> str:
    return json.dumps(informe, ensure_ascii=False, indent=2)


def _celda(valor) -> str:
    if isinstance(valor, list):
        valor = " ".join(valor)
    texto = _limpio(valor)
    # Evita que Excel interprete como fórmula un dato ajeno.
    return "'" + texto if texto[:1] in ("=", "+", "-", "@") else texto


def a_csv(informe: dict) -> str:
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(COLUMNAS)
    for h in informe["hallazgos"]:
        escritor.writerow([_celda(h.get(c)) for c in COLUMNAS])
    return salida.getvalue()


def a_html(informe: dict) -> str:
    filas = "".join(
        "<tr class='{n}'><td>{r}<br><small>{x}</small></td><td><code>{d}</code><br><small>{u}</small></td>"
        "<td>{t}</td><td>{c}</td><td>{m}</td></tr>".format(
            n=escape(h["nivel"]), r=h["riesgo"], x=escape(h["descaro"]), d=escape(h["dominio"]),
            u=escape(h["unicode"] if h["unicode"] != h["dominio"] else ""),
            t=escape(h["tecnica"]), c=escape(h.get("creado") or "—"),
            m=escape("; ".join(h["motivos"])),
        )
        for h in informe["hallazgos"]
    )
    return f"""<!doctype html>
<html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ShivaToDomain: {escape(informe['dominio'])}</title>
<style>
body{{font:15px system-ui,sans-serif;margin:2rem;color:#17202a}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ddd;padding:.5rem;text-align:left}}
.alto td:first-child{{color:#b3261e;font-weight:700}}.medio td:first-child{{color:#9a5b00;font-weight:700}}
code{{word-break:break-all}}
</style>
<h1>Dominios parecidos a {escape(informe['dominio'])}</h1>
<p>{escape(informe['fecha'])} · {informe['variantes']} variantes revisadas ·
{len(informe['hallazgos'])} registradas · {len(informe['sin_respuesta'])} sin respuesta del DNS</p>
<table><tr><th>Riesgo</th><th>Dominio</th><th>Técnica</th><th>Creado</th><th>Motivos</th></tr>{filas}</table>
<p><small>El riesgo es una pista para priorizar, no una prueba de fraude. No visites estos dominios desde tu equipo.</small></p>
<footer>ShivaToDomain · {escape(FIRMA)}</footer>
"""


def denuncias(informe: dict, carpeta: Path) -> list[Path]:
    """Un borrador por cada hallazgo de riesgo alto. No se envía nada."""
    carpeta.mkdir(parents=True, exist_ok=True)
    creados = []
    for h in informe["hallazgos"]:
        if h["nivel"] != "alto" or h.get("propio"):
            continue
        evidencia = "\n".join(f"  - {_limpio(m)}" for m in h["motivos"])
        texto = f"""Para: {_limpio(h.get('abuso')) or '[busca el contacto de abuso del registrador]'}
Asunto: Reporte de abuso: {h['dominio']} suplanta a {informe['dominio']}

Hola:

Reporto el dominio {h['dominio']}, que imita a nuestro dominio legítimo {informe['dominio']}.

Registrador: {_limpio(h.get('registrador')) or 'desconocido'}
Fecha de registro: {h.get('creado') or 'desconocida'}
IP: {', '.join(h['a'] + h['aaaa']) or 'ninguna'}
Servidores de correo: {', '.join(h['mx']) or 'ninguno'}
Observado el: {informe['fecha']}

Indicios:
{evidencia}

Solicito que investiguen y, si confirman el abuso, suspendan el dominio.

[Tu nombre, cargo, organización y prueba de que la marca es tuya]
"""
        ruta = carpeta / f"denuncia-{h['dominio']}.txt"
        ruta.write_text(texto, "utf-8")
        creados.append(ruta)
    return creados
