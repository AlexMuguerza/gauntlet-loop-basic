"""Prompt rendering: críticos especializados y la misión de cada wave."""

from .config import cfg_get, stack_constraints
from .constants import RESEARCH_DIR, SCRIPT_DIR, read_text_safe
from .workbench import read_workbench_tail

# Críticos especializados por rol. Cada uno con contexto fresco y su propia
# rúbrica. `when`: "always" (cada ronda) o "integration" (pase de integración,
# antes de declarar EXITO). Se pueden sobreescribir en gauntlet.yaml → `critics`.
DEFAULT_CRITICS = [
    {
        "name": "seguridad",
        "when": "always",
        "rubric": (
            "- Sin secretos/credenciales en código ni en git (.env, tokens, keys)\n"
            "- Sin inyección (SQL/OS/XSS), path traversal ni comandos sin sanear\n"
            "- Entradas validadas, salidas escapadas, headers de seguridad básicos\n"
            "- No ejecutar nada destructivo ni exponer datos de otros usuarios"
        ),
    },
    {
        "name": "ux",
        "when": "always",
        "rubric": (
            "- Flujo principal de punta a punta sin fricción ni pasos de más\n"
            "- Estados claros: carga, vacío, error y éxito bien comunicados\n"
            "- Jerarquía visual y copy alineados con la barra ({{BAR_DIR}})\n"
            "- Sin overflow ni elementos rotos en los viewports de la barra"
        ),
    },
    {
        "name": "rendimiento",
        "when": "integration",
        "rubric": (
            "- Carga inicial razonable; sin trabajo pesado en el hilo principal\n"
            "- Assets optimizados; sin dependencias enormes innecesarias\n"
            "- Sin N+1 ni llamadas en bucle; caché donde corresponda\n"
            "- Métricas de la barra si están definidas (Lighthouse, TTI, etc.)"
        ),
    },
    {
        "name": "accesibilidad",
        "when": "integration",
        "rubric": (
            "- Estructura semántica; navegable solo con teclado\n"
            "- Contraste y foco visible; alt en imágenes\n"
            "- Compatible con lectores de pantalla; WCAG AA como piso"
        ),
    },
]


def critics_cfg(cfg):
    """Lista de críticos activos. Si `critics` no está en la config, usa los
    por defecto. `critics: []` desactiva los críticos especializados."""
    c = cfg_get(cfg, "critics", None)
    if c is None:
        return [dict(x) for x in DEFAULT_CRITICS]
    if not isinstance(c, list):
        return []
    out = []
    for item in c:
        if isinstance(item, dict) and item.get("name"):
            out.append({
                "name": str(item["name"]),
                "when": str(item.get("when") or "always"),
                "rubric": str(item.get("rubric") or "").strip()
                          or "(sin rúbrica: usá la barra del proyecto)",
            })
    return out


def critics_block(cfg):
    critics = critics_cfg(cfg)
    if not critics:
        return ""
    parts = [
        "### Críticos especializados (cada uno con contexto FRESCO y su rúbrica)",
        ("Ejecutá los críticos activos como agentes separados, SIN el historial del "
         "builder, inspeccionando el output real del proyecto. Anotá en workbench.md "
         "los hallazgos por crítico y cerrá la brecha más grande que reporten."),
    ]
    for cr in critics:
        when_txt = ""
        if cr["when"] == "integration":
            when_txt = (" (pase de integración: ejecutalo ANTES de declarar "
                        "RESULTADO: EXITO; si falla su rúbrica, NO declares éxito)")
        elif cr["when"].startswith("from_"):
            when_txt = " (desde la ronda %s en adelante)" % cr["when"].split("_", 1)[1]
        rubric = cr["rubric"].replace("\n", "\n  ")
        parts.append("- **%s**%s:\n  %s" % (cr["name"], when_txt, rubric))
    return "\n\n".join(parts)


def render_prompt(cfg, proj, rnd, focus, plan_task=None):
    tmpl = proj / "templates" / "prompt.md"
    if not tmpl.exists():
        tmpl = SCRIPT_DIR / "templates" / "prompt.md"
    text = tmpl.read_text(encoding="utf-8")
    b = cfg_get(cfg, "boundary", {})
    verifiers = "\n".join(
        "- %s: `%s`" % (v.get("name", "?"), v.get("cmd", "")) for v in cfg_get(cfg, "verifiers", [])
    ) or "- (ninguno configurado)"
    boundaries = (
        "- max_waves: %s\n- max_minutes: %s\n- estancamiento: %s waves sin mejora"
        % (b.get("max_waves", 8), b.get("max_minutes", 120), b.get("stagnation", 2))
    )
    return (
        text.replace("{{ROUND}}", str(rnd))
        .replace("{{OBJECTIVE}}", str(cfg_get(cfg, "objective", "")))
        .replace("{{BAR}}", _bar_block(cfg, proj))
        .replace("{{BAR_DIR}}", str(proj / cfg_get(cfg, "bar_dir", "bar")))
        .replace("{{BAR_REFS}}", _bar_dir_block(cfg, proj))
        .replace("{{STACK}}", _stack_block(cfg, proj))
        .replace("{{RESEARCH}}", _research_block(proj))
        .replace("{{CRITICS}}", critics_block(cfg))
        .replace("{{FOCUS}}", focus)
        .replace("{{PLAN_TASK}}", _plan_task_block(plan_task))
        .replace("{{VERIFIERS}}", verifiers)
        .replace("{{HISTORY}}", read_workbench_tail(proj, 60))
        .replace("{{BOUNDARIES}}", boundaries)
        .replace("{{FORBIDDEN}}", str(cfg_get(cfg, "forbidden", "")))
    )


def _plan_task_block(task):
    """La tarea asignada a esta wave (del research/plan.json)."""
    if not task:
        return ("(no hay plan de investigación — research/plan.json — o ya está "
                "completo: sin tarea asignada para esta ronda)")
    pv = "\n".join("- `%s`" % v for v in (task.get("verificadores") or []))
    if not pv:
        pv = "- (sin verificadores propios; el gate real es verifiers.json)"
    return ("- **ID**: %s\n- **Tarea**: %s\n- **Alcance**: %s\n"
            "- **Verificadores de la tarea**:\n%s"
            % (task.get("id"), task.get("tarea"),
               task.get("alcance") or "(no especificado)", pv))


def _bar_block(cfg, proj):
    """La barra de calidad para la misión. Si `bar_description` quedó vacío o con
    el placeholder, usa la barra derivada de la investigación (research/bar.md) o
    la referencia del crítico (bar/referencias.md) en su lugar."""
    b = str(cfg_get(cfg, "bar_description", "")).strip()
    if b and "CAMBIA ESTO" not in b:
        return b
    for cand in (proj / RESEARCH_DIR / "bar.md",
                 proj / cfg_get(cfg, "bar_dir", "bar") / "referencias.md"):
        if cand.exists():
            txt = read_text_safe(cand).strip()
            if txt:
                return ("(bar_description en gauntlet.yaml vacío o con placeholder — "
                        "se usa la barra derivada de %s)\n%s" % (cand, txt[:2000]))
    return ("(bar_description sin definir. Proponé una barra concreta y medible y "
            "registrala en gauntlet.yaml → bar_description, o dejá la derivación en "
            "research/bar.md / bar/referencias.md.)")


def _research_block(proj):
    rdir = proj / RESEARCH_DIR
    report = rdir / "report.md"
    bar = rdir / "bar.md"
    parts = []
    if report.exists():
        parts.append("### Investigación de mercado (leela: %s)" % report)
    if bar.exists():
        parts.append("### Barra de calidad derivada de la investigación")
        parts.append(read_text_safe(bar)[:2500])
    if not parts:
        return ""
    return "\n\n" + "\n\n".join(parts)


def _bar_dir_block(cfg, proj):
    """Muestra las referencias concretas que la investigación dejó en bar/."""
    bdir = proj / cfg_get(cfg, "bar_dir", "bar")
    refs = bdir / "referencias.md"
    parts = []
    if refs.exists():
        parts.append("### Referencia inspeccionable del crítico (bar/referencias.md)")
        parts.append(read_text_safe(refs)[:2500])
    else:
        files = [p.name for p in sorted(bdir.glob("*")) if p.is_file()] if bdir.exists() else []
        if files:
            parts.append("Archivos de referencia en bar/: %s" % ", ".join(files))
    return "\n\n".join(parts)


def _stack_block(cfg, proj):
    cons = stack_constraints(cfg)
    parts = []
    if cons:
        parts.append("Restricciones impuestas por el humano (no negociables): %s" % ", ".join(cons))
    else:
        parts.append("Stack libre: lo decidió la fase de investigación (research/stack.md).")
    sfile = proj / RESEARCH_DIR / "stack.md"
    if sfile.exists():
        parts.append("### Stack decidido (research/stack.md)")
        parts.append(read_text_safe(sfile)[:1500])
    return "\n\n".join(parts)
