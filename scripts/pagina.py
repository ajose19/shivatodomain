"""Genera la página estática, robots.txt, sitemap.xml y llms.txt en docs/."""

import json
from html import escape
from pathlib import Path

URL = "https://shivatodomain.angeljose.com/"
TITULO = "ShivaToDomain: detector gratis de dominios falsos y phishing"
DESCRIPCION = (
    "Herramienta gratis y open source para encontrar dominios que imitan al tuyo: "
    "typosquatting y phishing, con errores típicos del español y terminaciones de "
    "Latinoamérica. Creada por Angel José."
)
PREGUNTAS = [
    ("¿Qué es el typosquatting?",
     "Registrar un dominio casi igual a otro, por ejemplo cambiando una letra, para "
     "engañar a quien no se fija. Se usa para phishing contra bancos y tiendas."),
    ("¿Cómo sé si alguien imita mi dominio?",
     "Escribe tu dominio en ShivaToDomain. Genera variantes, comprueba cuáles existen "
     "y las ordena por riesgo, explicando cada puntuación."),
    ("¿Un riesgo alto significa que es un fraude?",
     "No. Es una pista para revisar primero, no una prueba."),
    ("¿A dónde van mis búsquedas?",
     "La consulta sale de tu navegador hacia los DNS de Google y Cloudflare, y hacia "
     "rdap.org y los registros de dominios. Este sitio no las recibe ni las guarda."),
    ("¿Es gratis?",
     "Sí. El código es abierto, con licencia MIT. La versión para terminal añade "
     "monitoreo, alertas y borradores de denuncia."),
]
REPO = "https://github.com/ajose19/shivatodomain"


def pagina(plantilla: str) -> str:
    datos = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebApplication", "name": "ShivaToDomain", "url": URL,
         "description": DESCRIPCION, "applicationCategory": "SecurityApplication",
         "operatingSystem": "Web", "inLanguage": "es", "isAccessibleForFree": True,
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
         "sameAs": [REPO],
         "author": {"@type": "Person", "name": "Angel José", "url": "https://angeljose.com",
                    "sameAs": ["https://instagram.com/ajose19", "https://github.com/ajose19"]}},
        {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": p,
             "acceptedAnswer": {"@type": "Answer", "text": r}} for p, r in PREGUNTAS]},
    ]}
    preguntas = "".join(f"<h3>{escape(p)}</h3><p>{escape(r)}</p>" for p, r in PREGUNTAS)
    for marca, valor in (("__TITULO__", TITULO), ("__DESCRIPCION__", escape(DESCRIPCION)),
                         ("__URL__", URL), ("__REPO__", REPO), ("__PREGUNTAS__", preguntas),
                         ("__DATOS__", json.dumps(datos, ensure_ascii=False).replace("<", "\\u003c"))):
        plantilla = plantilla.replace(marca, valor)
    return plantilla


def archivos(plantilla: str) -> dict[str, str]:
    preguntas = "\n".join(f"## {p}\n{r}\n" for p, r in PREGUNTAS)
    return {
        "index.html": pagina(plantilla),
        "robots.txt": f"User-agent: *\nAllow: /\n\nSitemap: {URL}sitemap.xml\n",
        "sitemap.xml": ('<?xml version="1.0" encoding="UTF-8"?>\n'
                        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                        f"<url><loc>{URL}</loc></url></urlset>\n"),
        "llms.txt": (f"# ShivaToDomain\n\n> {DESCRIPCION}\n\n- Web: {URL}\n- Código: {REPO}\n"
                     f"- Autor: Angel José (https://angeljose.com)\n\n{preguntas}"),
        # Sin salto de línea: así lo escribe GitHub al guardar el dominio.
        "CNAME": "shivatodomain.angeljose.com",
        ".nojekyll": "",
    }


if __name__ == "__main__":
    raiz = Path(__file__).parent
    for nombre, texto in archivos((raiz / "plantilla.html").read_text("utf-8")).items():
        (raiz.parent / "docs" / nombre).write_text(texto, "utf-8")
