# ShivaToDomain

**Destruye el disfraz de los dominios que se hacen pasar por el tuyo.**

[English](README.en.md) · Hecho por **Angel José** ([@ajose19](https://instagram.com/ajose19) · [angeljose.com](https://angeljose.com))

`mibanco.com.do` es tuyo. ¿Y `mivanco.com.do`, `mibanc0.com.do` o `mibanco-seguro.com`? ShivaToDomain genera esas variantes, averigua cuáles existen y te dice cuáles huelen a phishing, con sus motivos.

## Qué hace

- **17 técnicas** de imitación, incluidas las del español (b/v, s/z/c, y/ll, la h) y palabras gancho como `-seguro`, `-clientes` o `-verificacion`.
- **Terminaciones de Latinoamérica**: `.com.do`, `.com.mx`, `.com.co`, `.com.ar`, `.lat` y más.
- **Medidor de descaro**: puntuación de 0 a 100 que explica cada punto.
- **Certificados recientes** (crt.sh): encuentra nombres con tu marca que la lista de variantes no adivina.
- **Monitoreo** con aviso por Telegram o correo cuando aparece uno nuevo.
- **Borradores de reporte de abuso** con el contacto del registrador, cuando RDAP lo publica.
- **Interfaz web local** y **modo reto** para entrenar el ojo de tu gente.
- Salida en tabla, JSON, CSV y HTML.

## Instalación

Necesitas Python 3.9 o más reciente. Con [pipx](https://pipx.pypa.io):

```bash
pipx install git+https://github.com/ajose19/shivatodomain
```

O clonando el proyecto:

```bash
git clone https://github.com/ajose19/shivatodomain
```
```bash
cd shivatodomain
```

```bash
python3 -m venv .venv
```
```bash
.venv/bin/pip install .
```
```bash
.venv/bin/shivatodomain web
```

En Windows usa `.venv\Scripts\` en lugar de `.venv/bin/`.

## Uso

Activa primero el entorno (`source .venv/bin/activate`).

```bash
shivatodomain midominio.com.do
shivatodomain midominio.com.do --certificados --web
shivatodomain midominio.com.do --formato html --salida reporte.html
shivatodomain midominio.com.do --denuncias denuncias/
shivatodomain midominio.com.do --solo-generar      # sin usar la red
shivatodomain reto midominio.com.do
```

`--ignorar mios.txt` excluye tus otros dominios y `--palabras marca.txt` **sustituye** la lista de palabras gancho (uno por línea).

## Monitoreo y avisos

```bash
shivatodomain midominio.com.do --estado midominio.estado.json --avisar
```

La primera ejecución guarda la línea base. Las siguientes terminan con código `2` si hay dominios nuevos o cambios. Prográmalo con cron:

```
0 7 * * * /ruta/.venv/bin/shivatodomain midominio.com.do --estado /ruta/midominio.estado.json --avisar
```

| Canal | Variables de entorno |
|---|---|
| Telegram | `SHIVA_TELEGRAM_TOKEN`, `SHIVA_TELEGRAM_CHAT` |
| Correo (SSL, puerto 465) | `SHIVA_SMTP_SERVIDOR`, `SHIVA_SMTP_USUARIO`, `SHIVA_SMTP_CLAVE`, `SHIVA_CORREO_PARA` |

No guardes esas claves en el repositorio.

## Qué sale de tu equipo

| Cuándo | A quién | Qué |
|---|---|---|
| Siempre | Tu servidor DNS | Tu dominio y sus variantes |
| Salvo `--sin-rdap` (en la web, siempre) | rdap.org y registros | Los dominios encontrados |
| `--certificados` | crt.sh | El nombre de tu marca |
| `--web` | Cada dominio encontrado y el tuyo | Una visita: verán tu IP |

## Límites

- El riesgo sirve para priorizar. **No prueba que un dominio sea fraudulento.**
- Muchas terminaciones nacionales no publican RDAP: ahí faltan fecha y registrador.
- `--web` solo lee el HTML inicial; no ejecuta JavaScript ni compara capturas de pantalla.
- Un dominio "sin respuesta" no significa que esté libre.

## Uso responsable

Para proteger dominios propios o que tengas permiso de vigilar. No visites los dominios sospechosos desde tu equipo de trabajo y no envíes un reporte sin revisarlo.

## Créditos y licencia

Inspirado en [dnstwist](https://github.com/elceef/dnstwist) de Marcin Ulikowski; el código de ShivaToDomain está escrito aparte. Licencia MIT © 2026 Angel José: úsalo y modifícalo, conservando el aviso de autor.
