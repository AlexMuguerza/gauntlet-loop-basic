"""Constantes globales, rutas y utilidades base del Gauntlet Loop."""

import sys
from pathlib import Path

APP_VERSION = "3.4.0"

if getattr(sys, "frozen", False):
    # Empaquetado con PyInstaller: los templates se extraen a _MEIPASS
    SCRIPT_DIR = Path(sys._MEIPASS)
else:
    SCRIPT_DIR = Path(__file__).resolve().parent.parent

EXIT_OK, EXIT_ERR, EXIT_STOPPED, EXIT_ESCALATED = 0, 1, 2, 3

STATE_DIR = ".gauntlet"
STATE_FILE = "state.json"
STOP_FILE = "STOP"
ROUNDS_DIR = "runs"
RESEARCH_DIR = "research"

# Plantillas que el gobernador mantiene sincronizadas por versión.
# Solo prompt.md y research.md: son instrucciones genéricas. NUNCA se tocan
# gauntlet.yaml ni workbench.md (config y estado vivos del proyecto).
TEMPLATE_VERSION = "6"
TEMPLATE_FILES = ("prompt.md", "research.md")
TEMPLATE_MARKER = ".version"


class GauntletError(Exception):
    pass


def read_text_safe(p):
    data = Path(p).read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _project_templates(proj):
    return proj / "templates"


def template_version(proj):
    m = _project_templates(proj) / TEMPLATE_MARKER
    if m.exists():
        try:
            return int(read_text_safe(m).strip() or 0)
        except ValueError:
            return 0
    return 0


def sync_templates(proj):
    """Si las plantillas del proyecto están viejas (o faltan), las actualiza
    con las del script y avisa. Evita que proyectos existentes usen
    instrucciones desactualizadas (ej. research sin bar/referencias)."""
    td = _project_templates(proj)
    td.mkdir(parents=True, exist_ok=True)
    if template_version(proj) < int(TEMPLATE_VERSION):
        for name in TEMPLATE_FILES:
            src = SCRIPT_DIR / "templates" / name
            if src.exists():
                td.joinpath(name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        td.joinpath(TEMPLATE_MARKER).write_text(str(TEMPLATE_VERSION), encoding="utf-8")
        print("[gauntlet] Plantillas actualizadas a v%s (%s). Re-ejecutá research para regenerar entregables."
              % (TEMPLATE_VERSION, ", ".join(TEMPLATE_FILES)))
