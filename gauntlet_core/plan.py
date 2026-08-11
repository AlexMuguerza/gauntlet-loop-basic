"""Plan de investigación: tareas del objetivo y asignación a waves.

`research/plan.json` (generado por la fase de investigación) divide el objetivo
en tareas pequeñas, cada una con alcance y verificadores propios. El gobernador
asigna UNA tarea por wave y marca cada una como completada cuando sus
verificadores pasan. Así el build avanza por incrementos en vez de intentar
todo el proyecto en la ronda 1.
"""

import json

from .constants import RESEARCH_DIR, read_text_safe

PLAN_FILE = "plan.json"


def plan_path(proj):
    return proj / RESEARCH_DIR / PLAN_FILE


def load_plan(proj):
    """Carga las tareas del plan. Devuelve [] si no hay plan o es inválido."""
    p = plan_path(proj)
    if not p.exists():
        return []
    try:
        data = json.loads(read_text_safe(p))
    except (json.JSONDecodeError, TypeError, OSError):
        print("[gauntlet] AVISO: %s no es JSON válido. Se ignora el plan." % p)
        return []
    raw = data.get("plan") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        print("[gauntlet] AVISO: %s no tiene lista 'plan'. Se ignora." % p)
        return []
    tasks = []
    for i, t in enumerate(raw):
        if not isinstance(t, dict) or not str(t.get("tarea", "")).strip():
            continue
        tasks.append({
            "id": str(t.get("id") or ("t%02d" % (i + 1))),
            "tarea": str(t["tarea"]).strip(),
            "alcance": str(t.get("alcance") or "").strip(),
            "verificadores": [str(c).strip() for c in (t.get("verificadores") or [])
                              if str(c).strip()],
            "dependencias": [str(d).strip() for d in (t.get("dependencias") or [])
                             if str(d).strip()],
            "orden": _as_int(t.get("orden"), i),
        })
    return tasks


def _as_int(v, default):
    s = str(v or "").strip()
    if s.lstrip("-").isdigit():
        return int(s)
    return default


def next_task(plan, done_ids):
    """Primera tarea pendiente (dependencias cumplidas), en orden de ejecución."""
    done = set(done_ids or [])
    pending = [t for t in plan
               if t["id"] not in done
               and all(d in done for d in t["dependencias"])]
    pending.sort(key=lambda t: (t["orden"], t["id"]))
    return pending[0] if pending else None


def plan_status(plan, done_ids):
    """(hechas, total) para el log del gobernador."""
    done = set(done_ids or [])
    return sum(1 for t in plan if t["id"] in done), len(plan)
