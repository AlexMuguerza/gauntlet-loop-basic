"""Configuración del proyecto: carga de gauntlet.yaml/yml/json y helpers."""

import json

from .constants import GauntletError, RESEARCH_DIR, read_text_safe
from .yaml import _Yaml


def load_config(proj):
    for name in ("gauntlet.yaml", "gauntlet.yml", "gauntlet.json"):
        p = proj / name
        if p.exists():
            text = read_text_safe(p)
            if name.endswith(".json"):
                data = json.loads(text)
            else:
                data = _Yaml(text).parse()
            if not isinstance(data, dict):
                raise GauntletError("%s no tiene forma de mapa" % name)
            data = _merge_research_verifiers(proj, data)
            return data, p
    raise GauntletError(
        "No se encontró gauntlet.yaml / gauntlet.json en %s. "
        "Usá: python gauntlet.py init <carpeta>" % proj
    )


def _merge_research_verifiers(proj, data):
    """Si la fase de investigación propuso verificadores y auto_verifiers está activo,
    se agregan a los de la config (sin duplicar por nombre)."""
    if not data.get("auto_verifiers", True):
        return data
    vj = proj / RESEARCH_DIR / "verifiers.json"
    if not vj.exists():
        return data
    try:
        extra = json.loads(read_text_safe(vj)).get("verifiers", [])
    except (json.JSONDecodeError, TypeError, AttributeError):
        return data
    base = data.get("verifiers", []) or []
    names = set(v.get("name") for v in base if isinstance(v, dict))
    added = 0
    for v in extra:
        if isinstance(v, dict) and v.get("name") and v.get("cmd") and v["name"] not in names:
            base.append({"name": v["name"], "cmd": v["cmd"], "source": "research"})
            names.add(v["name"])
            added += 1
    data["verifiers"] = base
    data["_research_verifiers_applied"] = added
    return data


def cfg_get(cfg, key, default):
    v = cfg.get(key, default)
    return default if v is None else v


def stack_constraints(cfg):
    """Restricciones de stack impuestas por el humano (no negociables).
    Fuentes: stack_constraints (lista) + language (legacy, si tiene valor)."""
    cons = []
    sc = cfg_get(cfg, "stack_constraints", [])
    if isinstance(sc, list):
        cons.extend(x for x in sc if x and isinstance(x, str))
    elif isinstance(sc, str) and sc.strip():
        cons.append(sc.strip())
    lang = str(cfg_get(cfg, "language", "")).strip()
    if lang and "CAMBIA ESTO" not in lang and lang not in cons:
        cons.append(lang)
    return cons


def budget_cfg(cfg):
    b = cfg_get(cfg, "budget", {})
    if not isinstance(b, dict):
        b = {}
    return {
        "max_cost_usd": float(b.get("max_cost_usd", 0) or 0),
        "max_tokens": float(b.get("max_tokens", 0) or 0),
        "price_in": float(b.get("price_per_1m_input", 3.0) or 0),
        "price_out": float(b.get("price_per_1m_output", 15.0) or 0),
        "cpt": float(b.get("estimate_chars_per_token", 4) or 4),
    }
