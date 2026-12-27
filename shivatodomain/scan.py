"""Consultas de red: DNS, RDAP y (opcional) la página principal."""

from __future__ import annotations

import difflib
import http.client
import ipaddress
import json
import random
import re
import socket
import string
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html.parser import HTMLParser

import dns.exception
import dns.resolver

from . import __version__
from .variants import separar

AGENTE = f"shivatodomain/{__version__}"
LIMITE_PAGINA = 300_000


def crear_resolver(servidores=None, espera=3.0):
    resolver = dns.resolver.Resolver(configure=not servidores)
    if servidores:
        resolver.nameservers = list(servidores)
    resolver.timeout = espera
    resolver.lifetime = espera * 2
    return resolver


def _consultar(resolver, dominio, tipo):
    """('ok', valores) | ('vacio', []) | ('no-existe', []) | ('error', [])."""
    try:
        respuesta = resolver.resolve(dominio, tipo, search=False)
    except dns.resolver.NXDOMAIN:
        return "no-existe", []
    except dns.resolver.NoAnswer:
        return "vacio", []
    except (dns.exception.DNSException, OSError):
        return "error", []
    if tipo == "MX":
        valores = [r.exchange.to_text().rstrip(".") for r in respuesta]
        valores = [v for v in valores if v]  # MX nulo (RFC 7505): no recibe correo
    else:
        valores = [r.to_text().rstrip(".").lower() for r in respuesta]
    return "ok", sorted(valores)


def resolver_dominio(resolver, dominio) -> dict:
    """estado: 'registrado', 'libre' o 'desconocido' (el DNS no respondió)."""
    info = {"estado": "desconocido", "a": [], "aaaa": [], "ns": [], "mx": []}
    estados = []
    for tipo in ("NS", "A", "AAAA", "MX"):
        estado, valores = _consultar(resolver, dominio, tipo)
        if estado == "no-existe":
            info["estado"] = "libre"
            return info
        estados.append(estado)
        info[tipo.lower()] = valores
    if any(info[t] for t in ("a", "aaaa", "ns", "mx")):
        info["estado"] = "registrado"
    elif "error" not in estados:
        info["estado"] = "libre"
    return info


def ips_comodin(resolver, sufijos) -> dict:
    """Terminaciones que responden a cualquier nombre, con sus IP."""
    comodines = {}
    for sufijo in sufijos:
        azar = "".join(random.choices(string.ascii_lowercase, k=24))
        estado, ips = _consultar(resolver, f"{azar}.{sufijo}", "A")
        if estado == "ok":
            comodines[sufijo] = set(ips)
    return comodines


def escanear(variantes, resolver, hilos=40, progreso=None) -> list[dict]:
    resultados = []
    with ThreadPoolExecutor(max_workers=hilos) as grupo:
        tareas = {
            grupo.submit(resolver_dominio, resolver, v["dominio"]): v for v in variantes
        }
        for hechas, tarea in enumerate(as_completed(tareas), 1):
            resultados.append({**tareas[tarea], **tarea.result()})
            if progreso:
                progreso(hechas, len(tareas))

    sufijos = set()
    for r in resultados:
        if r["estado"] == "registrado":
            sufijos.add(separar(r["dominio"])[1])
    comodines = ips_comodin(resolver, sufijos)
    for r in resultados:
        if r["estado"] != "registrado" or r["ns"] or r["mx"]:
            continue
        ips = comodines.get(separar(r["dominio"])[1])
        if ips and set(r["a"]) <= ips:
            r["estado"] = "libre"
    return resultados


# --- RDAP: fecha de registro, registrador y contacto de abuso ---------------

_rdap_candado = threading.Lock()


def _vcard(entidad, campo):
    for item in (entidad.get("vcardArray") or [None, []])[1]:
        if item[0] == campo and isinstance(item[3], str):
            return item[3]
    return None


def interpretar_rdap(datos: dict) -> dict:
    info = {"creado": None, "registrador": None, "abuso": None}
    for evento in datos.get("events", []):
        if evento.get("eventAction") == "registration":
            info["creado"] = str(evento.get("eventDate", ""))[:10] or None
    pendientes = list(datos.get("entities", []))
    while pendientes:
        entidad = pendientes.pop(0)
        roles = entidad.get("roles", [])
        if "registrar" in roles:
            info["registrador"] = _vcard(entidad, "fn")
        if "abuse" in roles:
            info["abuso"] = _vcard(entidad, "email")
        pendientes.extend(entidad.get("entities", []))
    return info


def consultar_rdap(dominio: str) -> dict:
    """Muchas terminaciones nacionales no tienen RDAP: devuelve campos vacíos."""
    vacio = {"creado": None, "registrador": None, "abuso": None}
    nombre, sufijo = separar(dominio)
    peticion = urllib.request.Request(
        f"https://rdap.org/domain/{nombre}.{sufijo}",
        headers={"User-Agent": AGENTE, "Accept": "application/rdap+json"},
    )
    for intento in range(3):
        with _rdap_candado:  # rdap.org limita la frecuencia: de una en una
            time.sleep(0.5)
        try:
            with urllib.request.urlopen(peticion, timeout=10) as respuesta:
                return interpretar_rdap(json.load(respuesta))
        except urllib.error.HTTPError as error:
            if error.code != 429:
                break
            time.sleep(3 * (intento + 1))
        except (OSError, ValueError, http.client.HTTPException):
            break
    return vacio


# --- Certificate Transparency ------------------------------------------------

def dominios_en_certificados(entradas: list, marca: str, original: str) -> list[str]:
    encontrados = set()
    for entrada in entradas:
        for nombre in str(entrada.get("name_value", "")).lower().split():
            try:
                etiqueta, sufijo = separar(nombre.removeprefix("*."))
            except ValueError:
                continue
            dominio = f"{etiqueta}.{sufijo}"
            completo = nombre.removeprefix("*.")
            if dominio != original and marca in completo:
                encontrados.add(dominio)
    return sorted(encontrados)


def consultar_certificados(marca: str, original: str, limite=300) -> list[str]:
    """Busca en crt.sh certificados que mencionen la marca. Lanza OSError si falla."""
    consulta = urllib.parse.urlencode({"q": f"%{marca}%", "output": "json", "exclude": "expired"})
    peticion = urllib.request.Request(f"https://crt.sh/?{consulta}",
                                      headers={"User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(peticion, timeout=60) as respuesta:
            entradas = json.load(respuesta)
    except (ValueError, http.client.HTTPException) as error:
        raise OSError("crt.sh devolvió una respuesta ilegible") from error
    return dominios_en_certificados(entradas, marca, original)[:limite]


# --- Página web --------------------------------------------------------------

class _Pagina(HTMLParser):
    def __init__(self):
        super().__init__()
        self.titulo = ""
        self.texto = []
        self.clave = False
        self._pila = None

    def handle_starttag(self, etiqueta, atributos):
        if etiqueta in ("title", "script", "style"):
            self._pila = etiqueta
        if etiqueta == "input" and (dict(atributos).get("type") or "").lower() == "password":
            self.clave = True

    def handle_endtag(self, etiqueta):
        if etiqueta == self._pila:
            self._pila = None

    def handle_data(self, datos):
        if self._pila == "title":
            self.titulo += datos
        elif not self._pila and datos.strip():
            self.texto.append(datos.strip())


def _es_publica(host: str) -> bool:
    try:
        direcciones = socket.getaddrinfo(host, None)
    except (OSError, UnicodeError):
        return False
    return bool(direcciones) and all(
        ipaddress.ip_address(d[4][0].split("%")[0]).is_global for d in direcciones
    )


class _SoloPublicas(urllib.request.HTTPRedirectHandler):
    """Un dominio hostil no debe poder redirigirnos hacia la red interna."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        destino = urllib.parse.urlsplit(newurl)
        if destino.scheme not in ("http", "https") or not _es_publica(destino.hostname or ""):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def leer_pagina(dominio: str) -> dict | None:
    """Descarga solo el HTML inicial. No ejecuta nada ni envía formularios."""
    if not _es_publica(dominio):
        return None
    abridor = urllib.request.build_opener(_SoloPublicas)
    for esquema in ("https", "http"):
        peticion = urllib.request.Request(
            f"{esquema}://{dominio}/", headers={"User-Agent": "Mozilla/5.0 " + AGENTE}
        )
        try:
            with abridor.open(peticion, timeout=8) as respuesta:
                cuerpo = respuesta.read(LIMITE_PAGINA)
                juego = respuesta.headers.get_content_charset() or "utf-8"
                destino = urllib.parse.urlsplit(respuesta.geturl()).hostname
            try:
                html = cuerpo.decode(juego, "replace")
            except LookupError:
                html = cuerpo.decode("utf-8", "replace")
            pagina = _Pagina()
            pagina.feed(html)
        except (OSError, ValueError, http.client.HTTPException):
            continue
        return {
            "titulo": " ".join(pagina.titulo.split())[:200],
            "clave": pagina.clave,
            "texto": re.sub(r"\s+", " ", " ".join(pagina.texto))[:5000],
            "destino": destino,
        }
    return None


def parecido(texto_a: str, texto_b: str) -> float:
    if len(texto_a) < 80 or len(texto_b) < 80:
        return 0.0
    return difflib.SequenceMatcher(None, texto_a, texto_b, autojunk=False).ratio()
