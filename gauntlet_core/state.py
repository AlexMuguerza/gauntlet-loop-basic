"""State helpers: carga/persistencia de state.json y flags de control."""

import json
from datetime import datetime, timezone
from pathlib import Path

from .constants import ROUNDS_DIR, STATE_DIR, STATE_FILE, STOP_FILE, _now


def state_path(proj):
    return proj / STATE_DIR / STATE_FILE


def load_state(proj):
    p = state_path(proj)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            pass
    return {
        "status": "ready",
        "created": _now(),
        "updated": _now(),
        "round": 0,
        "success": False,
        "escalation": "",
        "consecutive_failures": 0,
        "rounds": [],
    }


def save_state(proj, state):
    state["updated"] = _now()
    (proj / STATE_DIR).mkdir(parents=True, exist_ok=True)
    state_path(proj).write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def stop_flag(proj):
    return proj / STATE_DIR / STOP_FILE


def _elapsed_minutes(state, cfg):
    start = state.get("started_at")
    if not start:
        return 0
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(start)).total_seconds() / 60.0
    except (ValueError, TypeError):
        return 0


def interrupted_wave(proj, state):
    """Si el gobernador se cortó a mitad de una wave (agente ya corrió pero la
    wave no se verificó), devuelve (ronda, round_dir) para retomarla sin
    re-lanzar el agente. Devuelve None si no hay wave incompleta."""
    if state.get("status") != "running":
        return None
    rnd = int(state.get("round", 0) or 0) + 1
    rd = proj / ROUNDS_DIR / ("round_%02d" % rnd)
    if rd.is_dir() and (rd / "agent.log").exists() and not (rd / "verify.json").exists():
        return rnd, rd
    return None
