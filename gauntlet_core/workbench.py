"""Workbench: bitácora viva del proyecto."""

import re

from .constants import read_text_safe


def workbench_path(proj):
    return proj / "workbench.md"


def read_workbench_tail(proj, n=60):
    p = workbench_path(proj)
    if not p.exists():
        return "(sin workbench aún)"
    lines = read_text_safe(p).splitlines()
    return "\n".join(lines[-n:])


def workbench_has_exito(proj):
    p = proj / "workbench.md"
    if not p.exists():
        return False
    return re.search(r"RESULTADO:\s*EXITO", read_text_safe(p)) is not None


def append_workbench(proj, text):
    p = proj / "workbench.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_text("", encoding="utf-8")
    with p.open("a", encoding="utf-8") as f:
        f.write("\n" + text.strip() + "\n")


def parse_score(proj):
    """Lee el último `SCORE: N` (0-10) que el crítico dejó en workbench.md.
    Devuelve None si no hay puntaje reportado."""
    p = workbench_path(proj)
    if not p.exists():
        return None
    m = None
    for line in read_text_safe(p).splitlines():
        mm = re.search(r"SCORE:\s*(\d{1,2})(?:\s*/\s*10)?", line)
        if mm:
            m = mm
    if not m:
        return None
    try:
        v = int(m.group(1))
    except ValueError:
        return None
    return max(0, min(10, v))


def sparkline(values):
    if not values:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    chars = "▁▂▃▄▅▆▇█"
    return "".join(chars[int((v - lo) / span * 7)] for v in values)
