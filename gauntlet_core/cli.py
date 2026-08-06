"""CLI: parser de argumentos y punto de entrada."""

import argparse
import sys

from .commands import (cmd_doctor, cmd_init, cmd_report, cmd_research,
                       cmd_resume, cmd_run, cmd_status, cmd_stop, cmd_verify)
from .constants import APP_VERSION, EXIT_ERR, GauntletError


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(
        prog="gauntlet",
        description="Governor autónomo para Gauntlet Loops. Lleva un proyecto a término sin intervención humana.",
    )
    p.add_argument("--version", action="version", version="%(prog)s " + APP_VERSION)
    sub = p.add_subparsers(dest="command", required=True)

    pi = sub.add_parser("init", help="Crea un proyecto Gauntlet")
    pi.add_argument("dir", help="carpeta del proyecto (se crea si no existe)")
    pi.add_argument("--goal", help="objetivo inicial")
    pi.set_defaults(func=cmd_init)

    pr = sub.add_parser("run", help="Ejecuta el loop autónomo (con fase de investigación si falta)")
    pr.add_argument("-p", "--project", default=".", help="carpeta del proyecto (default: .)")
    pr.add_argument("--force", action="store_true", help="re-ejecutar aunque haya terminado con éxito")
    pr.add_argument("--no-research", dest="research", action="store_false", default=None,
                    help="omitir la fase de investigación automática")
    pr.add_argument("--research", dest="research", action="store_true",
                    help="forzar la fase de investigación aunque ya exista")
    pr.set_defaults(func=cmd_run)

    prs = sub.add_parser("research", help="Ejecuta solo la fase de investigación (similares, opiniones, barra, stack, verifiers)")
    prs.add_argument("-p", "--project", default=".")
    prs.add_argument("--force", action="store_true",
                     help="re-ejecutar (research siempre vuelve a correr; el flag es por compatibilidad)")
    prs.set_defaults(func=cmd_research)

    ps = sub.add_parser("status", help="Muestra estado y progreso")
    ps.add_argument("-p", "--project", default=".")
    ps.set_defaults(func=cmd_status)

    pst = sub.add_parser("stop", help="Envía señal de STOP cooperativo")
    pst.add_argument("-p", "--project", default=".")
    pst.set_defaults(func=cmd_stop)

    psu = sub.add_parser("resume", help="Reanuda tras STOP/escalado")
    psu.add_argument("-p", "--project", default=".")
    psu.set_defaults(func=cmd_resume)

    pv = sub.add_parser("verify", help="Ejecuta solo los verificadores")
    pv.add_argument("-p", "--project", default=".")
    pv.set_defaults(func=cmd_verify)

    pre = sub.add_parser("report", help="Regenera el reporte final auditable (report.html)")
    pre.add_argument("-p", "--project", default=".")
    pre.set_defaults(func=cmd_report)

    pdoc = sub.add_parser("doctor", help="Diagnostica entorno y proyecto (git, opencode, playwright, modelo visual, verifiers)")
    pdoc.add_argument("-p", "--project", default=".")
    pdoc.set_defaults(func=cmd_doctor)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except GauntletError as e:
        print("Error: %s" % e, file=sys.stderr)
        return EXIT_ERR
    except KeyboardInterrupt:
        print("\nInterrumpido por el usuario.", file=sys.stderr)
        return EXIT_ERR
