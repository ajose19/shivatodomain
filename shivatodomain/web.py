"""Interfaz web local. Solo escucha en 127.0.0.1."""

from __future__ import annotations

import argparse
import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import parse_qs, urlsplit

from . import FIRMA, engine, game, report
from .variants import separar

TRABAJOS: dict[str, dict] = {}
CANDADO = threading.Lock()


def _trabajar(trabajo: dict, datos: dict) -> None:
    def progreso(fase, hecho, total):
        trabajo["progreso"] = f"{fase}: {hecho}/{total}"

    try:
        trabajo["informe"] = engine.analizar(
            datos["dominio"], web=bool(datos.get("web")),
            certificados=bool(datos.get("certificados")), progreso=progreso)
    except (ValueError, OSError) as error:
        trabajo["error"] = str(error)
    except Exception as error:  # el navegador debe enterarse, no quedarse esperando
        trabajo["error"] = f"Error inesperado: {type(error).__name__}"
        raise


def crear_servidor(puerto: int) -> ThreadingHTTPServer:
    token = secrets.token_urlsafe(24)

    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _enviar(self, codigo, cuerpo, tipo="application/json", extra=()):
            if not isinstance(cuerpo, (bytes, str)):
                cuerpo = json.dumps(cuerpo, ensure_ascii=False)
            if isinstance(cuerpo, str):
                cuerpo = cuerpo.encode()
            self.send_response(codigo)
            self.send_header("Content-Type", f"{tipo}; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            for nombre, valor in extra:
                self.send_header(nombre, valor)
            self.end_headers()
            self.wfile.write(cuerpo)

        def _local(self) -> bool:
            # Frena el DNS rebinding: otra web no puede hablar con esta.
            puerto_real = self.server.server_address[1]
            return self.headers.get("Host") in (f"127.0.0.1:{puerto_real}",
                                                f"localhost:{puerto_real}")

        def do_GET(self):
            if not self._local():
                return self._enviar(403, {"error": "Host no permitido"})
            url = urlsplit(self.path)
            consulta = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path == "/":
                nonce = secrets.token_urlsafe(16)
                html = (resources.files("shivatodomain").joinpath("index.html")
                        .read_text("utf-8").replace("__TOKEN__", token)
                        .replace("__NONCE__", nonce).replace("__FIRMA__", FIRMA))
                csp = (f"default-src 'none'; script-src 'nonce-{nonce}'; "
                       f"style-src 'nonce-{nonce}'; connect-src 'self'; "
                       "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
                return self._enviar(200, html, "text/html",
                                    [("Content-Security-Policy", csp)])
            if not secrets.compare_digest(consulta.get("token", "").encode(), token.encode()):
                return self._enviar(403, {"error": "Recarga la página"})
            trabajo = TRABAJOS.get(consulta.get("id", ""))
            if trabajo is None:
                return self._enviar(404, {"error": "No existe"})
            if url.path == "/api/trabajo":
                return self._enviar(200, dict(trabajo))
            if url.path == "/api/descargar" and "informe" in trabajo:
                formatos = {"html": (report.a_html, "text/html"),
                            "csv": (report.a_csv, "text/csv"),
                            "json": (report.a_json, "application/json")}
                formato = consulta.get("formato", "")
                if formato in formatos:
                    funcion, tipo = formatos[formato]
                    nombre = f"shivatodomain-{trabajo['informe']['dominio']}.{formato}"
                    return self._enviar(200, funcion(trabajo["informe"]), tipo, [
                        ("Content-Disposition", f'attachment; filename="{nombre}"')])
            return self._enviar(404, {"error": "No existe"})

        def do_POST(self):
            recibido = self.headers.get("X-Token", "").encode("latin-1", "replace")
            if not self._local() or not secrets.compare_digest(recibido, token.encode()):
                return self._enviar(403, {"error": "Recarga la página"})
            try:
                largo = int(self.headers.get("Content-Length", 0))
                if not 0 < largo <= 2000:
                    raise ValueError("Petición no válida")
                datos = json.loads(self.rfile.read(largo))
                if not isinstance(datos, dict):
                    raise ValueError("Petición no válida")
                datos["dominio"] = ".".join(separar(str(datos.get("dominio", ""))))
                if self.path == "/api/reto":
                    return self._enviar(200, game.rondas(datos["dominio"]))
                if self.path != "/api/analizar":
                    return self._enviar(404, {"error": "No existe"})
            except ValueError as error:
                return self._enviar(400, {"error": str(error)})
            with CANDADO:
                for actual, t in TRABAJOS.items():
                    if "informe" not in t and "error" not in t:
                        return self._enviar(429, {
                            "error": "Ya hay un análisis en curso", "id": actual})
                identificador = secrets.token_urlsafe(8)
                trabajo = TRABAJOS[identificador] = {"progreso": "Generando variantes…"}
            threading.Thread(target=_trabajar, args=(trabajo, datos), daemon=True).start()
            return self._enviar(202, {"id": identificador})

    return ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="shivatodomain web")
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument("--sin-abrir", action="store_true")
    args = p.parse_args(argv)
    try:
        servidor = crear_servidor(args.puerto)
    except OSError as error:
        print(f"shivatodomain: no se pudo abrir el puerto {args.puerto}: {error}")
        return 1
    url = f"http://127.0.0.1:{servidor.server_address[1]}/"
    print(f"ShivaToDomain en {url} (Ctrl+C para salir)\n{FIRMA}", flush=True)
    if not args.sin_abrir:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0
