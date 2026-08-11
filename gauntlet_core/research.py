"""Fase de investigación: similares, opiniones, barra, stack y verifiers."""

import json

from .config import budget_cfg, cfg_get, stack_constraints
from .constants import RESEARCH_DIR, SCRIPT_DIR, read_text_safe
from .harness import launch_wave
from .state import load_state, save_state
from .usage import estimate_usage, record_usage, usage_summary


def research_needed(proj):
    return not (proj / RESEARCH_DIR / "report.md").exists()


def research_prompt(cfg, proj):
    tmpl = proj / "templates" / "research.md"
    if not tmpl.exists():
        tmpl = SCRIPT_DIR / "templates" / "research.md"
    text = tmpl.read_text(encoding="utf-8")
    cons = stack_constraints(cfg)
    if cons:
        stack_section = (
            "Restricciones impuestas por el humano (NO NEGOCIABLES): %s\n\n"
            "El resto de componentes (UI, BD, ORM, hosting, librerías, test) los decidís vos en stack.md."
            % ", ".join(cons)
        )
    else:
        stack_section = (
            "Stack libre: decidís vos el mejor stack para el objetivo en research/stack.md, "
            "justificando cada componente con la evidencia de la investigación "
            "(qué usan los proyectos similares, qué encaja con la barra)."
        )
    platform = str(cfg_get(cfg, "platform", "")).strip()
    if platform:
        hint = "PLATAFORMA IMPUESTA por el humano (NO NEGOCIABLE): %s" % platform
    else:
        hint = "Plataforma NO impuesta: decidila vos siguiendo las reglas de arriba."
    return (
        text.replace("{{PROJECT}}", proj.name)
        .replace("{{GOAL}}", str(cfg_get(cfg, "goal", "")) or str(cfg_get(cfg, "objective", "")))
        .replace("{{STACK}}", stack_section)
        .replace("{{PLATFORM_HINT}}", hint)
        .replace("{{RESEARCH_DIR}}", str(proj / RESEARCH_DIR))
        .replace("{{BAR_DIR}}", str(proj / cfg_get(cfg, "bar_dir", "bar")))
    )


def do_research(cfg, proj):
    (proj / RESEARCH_DIR).mkdir(parents=True, exist_ok=True)
    print("== Fase de investigación (búsqueda de similares + opiniones + barra + stack + verifiers) ==", flush=True)
    mission = research_prompt(cfg, proj)
    rc, elapsed, timed_out, stopped, stalled, run_dir = launch_wave(
        cfg, proj, mission, 0, out_dir=proj / RESEARCH_DIR / ".run"
    )
    print("Investigación finalizó (exit=%d, %.0f s). Log: %s" % (rc, elapsed, run_dir / "agent.log"))
    bc = budget_cfg(cfg)
    state = load_state(proj)
    it, ot, cost = estimate_usage(mission, run_dir, bc)
    record_usage(state, 0, it, ot, cost)
    save_state(proj, state)
    us = usage_summary(state)
    print("[gauntlet] Uso estimado investigación: ~%d in + %d out tokens → acumulado %d tokens / $%.2f"
          % (it, ot, us["total_tokens"], us["cost_usd"]))
    for name in ("report.md", "bar.md", "stack.md", "verifiers.json", "plan.json"):
        f = proj / RESEARCH_DIR / name
        print(("OK  " if f.exists() else "FALTA") + " " + str(f))
    vj = proj / RESEARCH_DIR / "verifiers.json"
    if vj.exists():
        try:
            extra = json.loads(read_text_safe(vj)).get("verifiers", [])
            print("Verificaciones propuestas por la investigación: %d" % len(extra))
        except (json.JSONDecodeError, TypeError):
            print("AVISO: verifiers.json no es JSON válido. Se ignorará.")
    pj = proj / RESEARCH_DIR / "plan.json"
    if pj.exists():
        try:
            data = json.loads(read_text_safe(pj))
            tareas = data.get("plan") if isinstance(data, dict) else None
            print("Plan de construcción: %d tareas definidas." % (len(tareas) if isinstance(tareas, list) else 0))
        except (json.JSONDecodeError, TypeError):
            print("AVISO: plan.json no es JSON válido. Se ignorará (el loop avanza sin plan).")
    return rc == 0
