"""Pruebas sin red: python -m unittest"""

import json
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from unittest import mock

from shivatodomain import game, monitor, report, risk, scan, web
from shivatodomain.variants import generar, separar


class Variantes(unittest.TestCase):
    def test_separar(self):
        self.assertEqual(separar("https://www.MiBanco.com.do/login?x=1"), ("mibanco", "com.do"))
        self.assertEqual(separar("ejemplo.com"), ("ejemplo", "com"))
        for malo in ("", "hola", "com.do", "a_b.com", "-a.com"):
            with self.assertRaises(ValueError, msg=malo):
                separar(malo)

    def test_generar(self):
        v = generar("banco.com.do")
        nombres = {x["dominio"] for x in v}
        self.assertEqual(len(nombres), len(v))
        self.assertNotIn("banco.com.do", nombres)
        for esperado in ("vanco.com.do", "banko.com.do", "banc0.com.do", "banco.com",
                         "banco-seguro.com.do", "bnaco.com.do"):
            self.assertIn(esperado, nombres)
        self.assertTrue(any(n.startswith("xn--") for n in nombres))

    def test_tecnica_desconocida(self):
        with self.assertRaises(ValueError):
            generar("banco.com", tecnicas=["magia"])


class Riesgo(unittest.TestCase):
    def base(self, **extra):
        return {"tecnica": "homoglifo", "a": ["1.1.1.1"], "aaaa": [], "mx": ["m.x"],
                "ns": ["n.s"], **extra}

    def test_clon_nuevo_es_alto(self):
        r = risk.evaluar(self.base(creado="2026-12-20"), {"ns": ["otro"]}, "banco",
                         hoy=date(2026, 12, 27))
        self.assertEqual(r["nivel"], "alto")

    def test_mismos_ns_no_alarma(self):
        r = risk.evaluar(self.base(), {"ns": ["n.s"]}, "banco")
        self.assertTrue(r["propio"])
        self.assertLessEqual(r["riesgo"], 20)


class Red(unittest.TestCase):
    def test_dns_caido_no_es_libre(self):
        with mock.patch.object(scan, "_consultar", return_value=("error", [])):
            self.assertEqual(scan.resolver_dominio(None, "a.com")["estado"], "desconocido")

    def test_no_visita_redes_internas(self):
        for host in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "localhost"):
            self.assertFalse(scan._es_publica(host), host)

    def test_certificados(self):
        entradas = [{"name_value": "*.banco-login.xyz\nbanco.com\nbanco.malo.net\notro.com"}]
        self.assertEqual(scan.dominios_en_certificados(entradas, "banco", "banco.com"),
                         ["banco-login.xyz", "malo.net"])


class Salidas(unittest.TestCase):
    informe = {"dominio": "banco.com", "fecha": "2026-12-27", "variantes": 1,
               "sin_respuesta": [], "avisos": [], "hallazgos": [{
                   "dominio": "banc0.com", "unicode": "banc0.com", "tecnica": "homoglifo",
                   "riesgo": 70, "nivel": "alto", "descaro": "Tremendo descaro",
                   "motivos": ["<script>"], "registrador": "=1+1", "a": [], "aaaa": [],
                   "mx": [], "ns": [], "propio": False}]}

    def test_escapa_datos_ajenos(self):
        self.assertNotIn("<script>", report.a_html(self.informe))
        self.assertIn("'=1+1", report.a_csv(self.informe))

    def test_monitoreo(self):
        c = monitor.comparar({"hallazgos": []}, self.informe)
        self.assertEqual(c["nuevos"], ["banc0.com"])
        caido = {**self.informe, "hallazgos": [], "sin_respuesta": ["banc0.com"]}
        self.assertEqual(monitor.comparar(self.informe, caido)["desaparecidos"], [])

    def test_reto(self):
        for ronda in game.rondas("banco.com"):
            self.assertEqual(ronda["opciones"][ronda["real"]], "banco.com")


class Web(unittest.TestCase):
    def test_seguridad_local(self):
        servidor = web.crear_servidor(0)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        url = f"http://127.0.0.1:{servidor.server_address[1]}"
        with urllib.request.urlopen(url) as r:
            self.assertIn("ShivaToDomain", r.read().decode())
        for peticion in (
            urllib.request.Request(url, headers={"Host": "malo.com"}),
            urllib.request.Request(url + "/api/analizar", json.dumps({}).encode()),
        ):
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(peticion)
            self.assertEqual(error.exception.code, 403)

    def test_segundo_analisis_se_engancha_al_primero(self):
        seguir = threading.Event()

        def lento(*args, **kwargs):
            seguir.wait(5)
            return {"dominio": "banco.com"}

        servidor = web.crear_servidor(0)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        self.addCleanup(web.TRABAJOS.clear)
        url = f"http://127.0.0.1:{servidor.server_address[1]}"
        with urllib.request.urlopen(url) as r:
            token = r.read().decode().split('const token = "')[1].split('"')[0]
        peticion = urllib.request.Request(
            url + "/api/analizar", json.dumps({"dominio": "banco.com"}).encode(),
            {"X-Token": token})
        with mock.patch.object(web.engine, "analizar", lento):
            with urllib.request.urlopen(peticion) as r:
                primero = json.load(r)["id"]
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(peticion)
            self.assertEqual(error.exception.code, 429)
            self.assertEqual(json.load(error.exception)["id"], primero)
            seguir.set()


if __name__ == "__main__":
    unittest.main()
