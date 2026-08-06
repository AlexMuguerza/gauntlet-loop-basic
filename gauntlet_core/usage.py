"""Presupuesto de tokens / dólares (estimado a partir del prompt y del log)."""

from pathlib import Path


def estimate_usage(mission_text, round_dir, bc):
    """Estimación gruesa del consumo de una wave: tokens ~ chars / 4.
    El costo usa precios por millón (por defecto los de Claude Sonnet)."""
    input_tokens = int(len(mission_text or "") / max(1.0, bc["cpt"]))
    log = Path(round_dir) / "agent.log"
    out_chars = log.stat().st_size if log.exists() else 0
    output_tokens = int(out_chars / max(1.0, bc["cpt"]))
    cost = input_tokens * bc["price_in"] / 1e6 + output_tokens * bc["price_out"] / 1e6
    return input_tokens, output_tokens, round(cost, 4)


def record_usage(state, rnd, input_tokens, output_tokens, cost, kind="wave"):
    u = state.setdefault("usage", {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "waves": []})
    u["input_tokens"] = u.get("input_tokens", 0) + input_tokens
    u["output_tokens"] = u.get("output_tokens", 0) + output_tokens
    u["cost_usd"] = round(u.get("cost_usd", 0.0) + cost, 4)
    u.setdefault("waves", []).append({
        "round": rnd, "input_tokens": input_tokens, "output_tokens": output_tokens,
        "cost_usd": round(cost, 4), "kind": kind,
    })
    return u


def usage_summary(state):
    u = state.get("usage", {}) or {}
    return {
        "input_tokens": u.get("input_tokens", 0),
        "output_tokens": u.get("output_tokens", 0),
        "total_tokens": u.get("input_tokens", 0) + u.get("output_tokens", 0),
        "cost_usd": u.get("cost_usd", 0.0),
    }


def usage_exceeded(state, bc):
    """Devuelve el mensaje de límite superado, o None si el presupuesto aguanta."""
    u = usage_summary(state)
    if bc["max_cost_usd"] and u["cost_usd"] >= bc["max_cost_usd"]:
        return ("Se agotó el presupuesto en dólares (estimado $%.2f de $%.2f)."
                % (u["cost_usd"], bc["max_cost_usd"]))
    if bc["max_tokens"] and u["total_tokens"] >= bc["max_tokens"]:
        return ("Se agotó el presupuesto de tokens (estimado %d de %d)."
                % (u["total_tokens"], int(bc["max_tokens"])))
    return None
