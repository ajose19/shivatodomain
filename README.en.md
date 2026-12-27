# ShivaToDomain

**Unmask the domains pretending to be yours.**

[Español](README.md) · Made by **Angel José** ([@ajose19](https://instagram.com/ajose19) · [angeljose.com](https://angeljose.com))

ShivaToDomain generates lookalikes of your domain, checks which ones are registered and scores how suspicious each one is, with reasons. It focuses on Spanish-speaking and Latin American brands: phonetic typos, Spanish lure words and LatAm TLDs. The interface and command options are in Spanish.

## Install (Python 3.9+)

```bash
pipx install git+https://github.com/ajose19/shivatodomain
```

Or clone it:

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

## Command line

Activate the environment first (`source .venv/bin/activate`).

```bash
shivatodomain example.com                                  # scan
shivatodomain example.com --certificados --web             # CT logs + fetch pages
shivatodomain example.com --formato html --salida out.html # report
shivatodomain example.com --denuncias drafts/              # abuse report drafts
shivatodomain example.com --estado state.json --avisar     # monitor and alert
shivatodomain reto example.com                             # spot-the-fake game
```

Alerts use `SHIVA_TELEGRAM_TOKEN` and `SHIVA_TELEGRAM_CHAT`, or `SHIVA_SMTP_SERVIDOR`, `SHIVA_SMTP_USUARIO`, `SHIVA_SMTP_CLAVE` and `SHIVA_CORREO_PARA`.

A high score is a lead, not proof of fraud. `--web` and `--certificados` contact third parties. Only monitor domains you own or are allowed to protect.

Inspired by [dnstwist](https://github.com/elceef/dnstwist); written separately. MIT © 2026 Angel José.
