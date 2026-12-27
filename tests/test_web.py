"""La web estática (docs/) debe coincidir con el motor de Python."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from shivatodomain.variants import generar

RAIZ = Path(__file__).parent.parent


def cargar(nombre):
    espacio = {"__file__": str(RAIZ / "scripts" / nombre), "__name__": "guion"}
    exec((RAIZ / "scripts" / nombre).read_text("utf-8"), espacio)
    return espacio


class Estatica(unittest.TestCase):
    def test_archivos_al_dia(self):
        """Si falla: python scripts/datos.py && python scripts/pagina.py"""
        docs = RAIZ / "docs"
        self.assertEqual((docs / "datos.json").read_text("utf-8"), cargar("datos.py")["texto"]())
        plantilla = (RAIZ / "scripts" / "plantilla.html").read_text("utf-8")
        for nombre, texto in cargar("pagina.py")["archivos"](plantilla).items():
            self.assertEqual((docs / nombre).read_text("utf-8"), texto, nombre)

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_mismas_variantes_en_javascript(self):
        for dominio in ("angeljose.com", "mibanco.com.do", "qu-llave.mx"):
            guion = (
                "import {readFileSync} from 'node:fs';"
                "import {generar} from './docs/motor.js';"
                "const d = JSON.parse(readFileSync('docs/datos.json', 'utf8'));"
                f"console.log(JSON.stringify(generar(d, {json.dumps(dominio)}).map(v => v.dominio)));"
            )
            salida = subprocess.run(
                ["node", "--input-type=module", "-e", guion], cwd=RAIZ,
                capture_output=True, text=True, encoding="utf-8", check=True).stdout
            js, py = set(json.loads(salida)), {v["dominio"] for v in generar(dominio)}
            self.assertEqual((sorted(py - js), sorted(js - py)), ([], []), dominio)


if __name__ == "__main__":
    unittest.main()
