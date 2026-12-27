from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import FIRMA, __version__, alerts, engine, game, monitor, report
from .variants import TECNICAS, generar


def _lista(valor):
    return [x.strip().lower() for x in valor.split(",") if x.strip()]


def _lineas(ruta):
    texto = Path(ruta).read_text("utf-8")
    return [l.strip().lower() for l in texto.splitlines() if l.strip() and not l.startswith("#")]


def _parser():
    p = argparse.ArgumentParser(
        prog="shivatodomain",
        description=f"ShivaToDomain destruye el disfraz de los dominios que imitan al tuyo. {FIRMA}",
        epilog="Interfaz web: shivatodomain web · Juego: shivatodomain reto midominio.com",
    )
    p.add_argument("dominio", help="tu dominio, por ejemplo mibanco.com.do")
    p.add_argument("--version", action="version", version=f"ShivaToDomain {__version__} · {FIRMA}")
    p.add_argument("--solo-generar", action="store_true", help="lista variantes sin usar la red")
    p.add_argument("--tecnicas", type=_lista, help="separadas por coma: " + ", ".join(TECNICAS))
    p.add_argument("--palabras", help="archivo con palabras propias de tu marca")
    p.add_argument("--tlds", type=_lista, help="terminaciones separadas por coma")
    p.add_argument("--ignorar", help="archivo con dominios que ya son tuyos")
    p.add_argument("--web", action="store_true",
                   help="descarga la portada de cada hallazgo (su dueño verá tu IP)")
    p.add_argument("--certificados", action="store_true",
                   help="busca tu marca en certificados recientes (crt.sh)")
    p.add_argument("--avisar", action="store_true",
                   help="con --estado, avisa lo nuevo por Telegram o correo")
    p.add_argument("--sin-rdap", action="store_true", help="no consultar fecha ni registrador")
    p.add_argument("--formato", choices=("tabla", "json", "csv", "html"), default="tabla")
    p.add_argument("--salida", help="archivo de salida")
    p.add_argument("--estado", help="archivo de monitoreo: avisa de lo nuevo (salida 2)")
    p.add_argument("--denuncias", help="carpeta para borradores de reporte de abuso")
    p.add_argument("--dns", type=_lista, help="servidores DNS, por ejemplo 1.1.1.1,9.9.9.9")
    p.add_argument("--hilos", type=int, default=40, choices=range(1, 201), metavar="1-200")
    return p


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["web"]:
        from .web import main as web_main
        return web_main(argv[1:])

    if argv[:1] == ["reto"]:
        if len(argv) != 2:
            print("Uso: shivatodomain reto midominio.com", file=sys.stderr)
            return 1
        try:
            return game.jugar(argv[1])
        except ValueError as error:
            print(f"shivatodomain: {error}", file=sys.stderr)
            return 1
        except (KeyboardInterrupt, EOFError):
            return 130

    args = _parser().parse_args(argv)
    try:
        if args.avisar and not args.estado:
            raise ValueError("--avisar necesita --estado")
        palabras = _lineas(args.palabras) if args.palabras else None
        ignorar = _lineas(args.ignorar) if args.ignorar else []

        if args.solo_generar:
            for v in generar(args.dominio, args.tecnicas, palabras, args.tlds):
                print(f"{v['tecnica']:<19}{v['dominio']}")
            return 0

        def progreso(fase, hecho, total):
            if sys.stderr.isatty():
                print(f"\r{fase}: {hecho}/{total}   ", end="", file=sys.stderr)

        estado = Path(args.estado) if args.estado else None
        anterior = None
        if estado:
            from .variants import separar
            anterior = monitor.cargar(estado, ".".join(separar(args.dominio)))

        informe = engine.analizar(
            args.dominio, tecnicas=args.tecnicas, palabras=palabras, tlds=args.tlds,
            ignorar=ignorar, rdap=not args.sin_rdap, web=args.web, hilos=args.hilos,
            dns_servidores=args.dns, progreso=progreso, certificados=args.certificados,
        )
        if sys.stderr.isatty():
            print("\r" + " " * 40 + "\r", end="", file=sys.stderr)

        salida = {"tabla": report.tabla, "json": report.a_json,
                  "csv": report.a_csv, "html": report.a_html}[args.formato](informe)
        if args.salida:
            Path(args.salida).write_text(salida, "utf-8")
        else:
            print(salida)

        print(f"{informe['variantes']} variantes, {len(informe['hallazgos'])} registradas, "
              f"{len(informe['sin_respuesta'])} sin respuesta del DNS.", file=sys.stderr)

        for aviso in informe["avisos"]:
            print(f"Aviso: {aviso}", file=sys.stderr)

        if args.denuncias:
            for ruta in report.denuncias(informe, Path(args.denuncias)):
                print(f"Borrador: {ruta}", file=sys.stderr)

        if estado:
            cambios = monitor.comparar(anterior, informe)
            if anterior is None:
                monitor.guardar(estado, informe, anterior)
                print("Línea base guardada.", file=sys.stderr)
                return 0
            for d in cambios["nuevos"]:
                print(f"NUEVO     {d}", file=sys.stderr)
            for c in cambios["cambiados"]:
                print(f"CAMBIÓ    {c['dominio']} ({', '.join(c['campos'])})", file=sys.stderr)
            for d in cambios["desaparecidos"]:
                print(f"YA NO     {d}", file=sys.stderr)
            hay_novedad = bool(cambios["nuevos"] or cambios["cambiados"])
            if hay_novedad and args.avisar:
                lineas = alerts.enviar(alerts.mensaje(informe, cambios))
                for linea in lineas:
                    print(linea, file=sys.stderr)
                if not any("aviso enviado" in l for l in lineas):
                    # Sin guardar: la próxima ejecución volverá a intentarlo.
                    return 2
            monitor.guardar(estado, informe, anterior)
            if hay_novedad:
                return 2
        return 0
    except (ValueError, OSError) as error:
        print(f"shivatodomain: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
