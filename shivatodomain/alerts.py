"""Avisos por Telegram o correo. Las claves salen de variables de entorno."""

from __future__ import annotations

import json
import os
import smtplib
import ssl
import urllib.request
from email.message import EmailMessage


def mensaje(informe: dict, cambios: dict) -> str:
    por_dominio = {h["dominio"]: h for h in informe["hallazgos"]}
    lineas = [f"ShivaToDomain: novedades para {informe['dominio']}"]
    for d in cambios["nuevos"]:
        h = por_dominio[d]
        lineas.append(f"NUEVO {d.replace('.', '[.]')} · {h['riesgo']}/100 · {h['descaro']}")
    for c in cambios["cambiados"]:
        lineas.append(f"CAMBIÓ {c['dominio'].replace('.', '[.]')} ({', '.join(c['campos'])})")
    return "\n".join(lineas)


def _telegram(texto: str) -> None:
    token, chat = os.environ["SHIVA_TELEGRAM_TOKEN"], os.environ["SHIVA_TELEGRAM_CHAT"]
    cuerpo = json.dumps({"chat_id": chat, "text": texto[:4000]}).encode()
    peticion = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage", data=cuerpo,
        headers={"Content-Type": "application/json"})
    urllib.request.urlopen(peticion, timeout=15).close()


def _correo(texto: str) -> None:
    m = EmailMessage()
    m["Subject"] = texto.splitlines()[0]
    m["From"] = os.environ["SHIVA_SMTP_USUARIO"]
    m["To"] = os.environ["SHIVA_CORREO_PARA"]
    m.set_content(texto)
    with smtplib.SMTP_SSL(os.environ["SHIVA_SMTP_SERVIDOR"], 465, timeout=20,
                          context=ssl.create_default_context()) as smtp:
        smtp.login(os.environ["SHIVA_SMTP_USUARIO"], os.environ["SHIVA_SMTP_CLAVE"])
        smtp.send_message(m)


def enviar(texto: str) -> list[str]:
    """Usa los canales configurados. Devuelve un resultado por canal."""
    canales = []
    if os.environ.get("SHIVA_TELEGRAM_TOKEN"):
        canales.append(("Telegram", _telegram))
    if os.environ.get("SHIVA_SMTP_SERVIDOR"):
        canales.append(("Correo", _correo))
    if not canales:
        return ["No hay canal de aviso configurado (mira el README)."]
    resultados = []
    for nombre, funcion in canales:
        try:
            funcion(texto)
            resultados.append(f"{nombre}: aviso enviado.")
        except KeyError as falta:
            resultados.append(f"{nombre}: falta la variable {falta}.")
        except (OSError, smtplib.SMTPException) as error:
            # No se imprime la URL: la de Telegram lleva el token.
            resultados.append(f"{nombre}: no se pudo enviar ({type(error).__name__}).")
    return resultados
