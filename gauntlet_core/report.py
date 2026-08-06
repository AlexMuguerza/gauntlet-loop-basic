"""Reporte final auditable (report.html)."""

import html
import json

from .config import budget_cfg, cfg_get
from .constants import RESEARCH_DIR, ROUNDS_DIR, read_text_safe
from .workbench import read_workbench_tail


def write_report(proj, cfg, state):
    try:
        out = proj / "report.html"
        out.write_text(_build_report(proj, cfg, state), encoding="utf-8")
        print("[gauntlet] Reporte final: %s" % out)
    except Exception as e:
        print("AVISO: no se pudo generar el reporte: %s" % e)


def _build_report(proj, cfg, state):
    def esc(s):
        return html.escape(str(s), quote=False)

    status = state.get("status", "?")
    color = {"done": "#1a7f37", "escalated": "#d1242f", "stopped": "#9a6700",
             "completed": "#d1242f", "running": "#0969da"}.get(status, "#57606a")
    title = esc(cfg_get(cfg, "objective", "") or proj.name)

    series = state.get("score_series", []) or []
    bars = []
    for s in series:
        h = max(2, int(100 * (s.get("score") or 0) / 10.0))
        bars.append(
            '<div style="display:flex;flex-direction:column;align-items:center;gap:2px">'
            '<div style="width:18px;height:%dpx;background:#0969da;border-radius:3px 3px 0 0" '
            'title="ronda %d: %d/10"></div>'
            '<div style="font-size:11px;color:#57606a">R%d</div></div>'
            % (h, s.get("round"), s.get("score") or 0, s.get("round")))
    bar_html = ('<div style="display:flex;align-items:flex-end;gap:6px">' + "".join(bars) + "</div>"
                ) if bars else "<p>Sin puntajes de crítico reportados (el agente no cerró con SCORE: N).</p>"

    vseries = state.get("visual_score_series", []) or []
    visual_rows = []
    for s in vseries:
        blk = ' <span style="color:#d1242f">(bloqueó EXITO)</span>' if s.get("blocked") else ""
        visual_rows.append("<li>Ronda %d: <b>%d/10</b>%s</li>" % (s.get("round"), s.get("score"), blk))
    visual_html = ("<h2>Crítico visual (modelo con visión)</h2><ul>%s</ul>"
                   % "".join(visual_rows)) if visual_rows else ""

    waves = state.get("waves", []) or []
    rows = []
    for w in waves:
        total = w.get("total") or 0
        passed = w.get("passed") or 0
        ok = total and passed == total
        vcolor = "#1a7f37" if ok else "#d1242f"
        parado = "STOP" if w.get("stopped") else ("TIMEOUT" if w.get("timed_out") else "")
        rows.append(
            "<tr><td>%d</td><td>%.0fs</td><td style='color:%s'>%s</td><td>%s</td>"
            "<td>%s</td><td>%s</td><td>%s</td></tr>"
            % (w.get("round"), w.get("elapsed") or 0, vcolor, esc(w.get("verdict")),
               ("%d/10" % w["score"]) if w.get("score") is not None else "—",
               w.get("rc"), parado, esc(w.get("sha") or "—")))
    table = (
        "<table border='1' cellspacing='0' cellpadding='6' style='border-collapse:collapse;width:100%'>"
        "<tr><th>Ronda</th><th>Duración</th><th>Verificadores</th><th>Score crítico</th>"
        "<th>Exit</th><th>Parada</th><th>Commit</th></tr>"
        + "".join(rows) + "</table>") if rows else "<p>Sin waves procesadas.</p>"

    fails = []
    for w in waves:
        rd = proj / ROUNDS_DIR / ("round_%02d" % w.get("round"))
        vj = rd / "verify.json"
        if not vj.exists():
            continue
        try:
            res = json.loads(read_text_safe(vj))
        except Exception:
            continue
        for r in res:
            if not r.get("passed"):
                fails.append("<h4>Ronda %d — %s</h4><pre>%s</pre>"
                             % (w.get("round"), esc(r.get("name")), esc(r.get("output", ""))))
    fails_html = "".join(fails) or "<p>Sin fallos de verificación registrados.</p>"

    git = state.get("git", {}) or {}
    commits = "".join("<li>Ronda %d: <code>%s</code></li>"
                      % (c.get("round"), esc(c.get("sha"))) for c in (git.get("commits") or []))
    rollbacks = "".join("<li>Ronda %d → restaurada la wave verde <code>%s</code></li>"
                        % (r.get("round"), esc(r.get("to"))) for r in (git.get("rollbacks") or []))
    git_html = ""
    if commits:
        git_html += "<h3>Commits por wave</h3><ul>%s</ul>" % commits
    if rollbacks:
        git_html += "<h3>Rollbacks automáticos</h3><ul>%s</ul>" % rollbacks
    if not git_html:
        git_html = "<p>Git no registró snapshots (desactivado o sin cambios).</p>"

    research = ""
    for name in ("report.md", "bar.md", "stack.md"):
        f = proj / RESEARCH_DIR / name
        if f.exists():
            research += "<h3>%s</h3><pre>%s</pre>" % (name, esc(read_text_safe(f)[:2500]))

    usage = state.get("usage", {}) or {}
    uin = usage.get("input_tokens", 0)
    uout = usage.get("output_tokens", 0)
    ucost = usage.get("cost_usd", 0.0)
    ub = budget_cfg(cfg)
    topes = []
    if ub["max_cost_usd"]:
        topes.append("$%.2f" % ub["max_cost_usd"])
    if ub["max_tokens"]:
        topes.append("%d tokens" % int(ub["max_tokens"]))
    umsg = ("Tope configurado: %s." % (" + ".join(topes))) if topes else "Sin tope de presupuesto configurado."
    usage_rows = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td><td>$%.4f</td></tr>" % (
            ("investigación" if w.get("round") == 0
             else ("Ronda %d (visual)" % w.get("round") if w.get("kind") == "visual"
                   else "Ronda %d" % w.get("round"))),
            w.get("input_tokens"), w.get("output_tokens"), w.get("cost_usd"))
        for w in (usage.get("waves", []) or []))
    usage_table = (
        "<table border='1' cellspacing='0' cellpadding='6' style='border-collapse:collapse'>"
        "<tr><th>Etapa</th><th>Tokens in (est.)</th><th>Tokens out (est.)</th><th>Costo est.</th></tr>"
        + usage_rows + "</table>") if usage_rows else "<p>Sin uso registrado.</p>"
    usage_html = ("<h2>Uso estimado / presupuesto</h2>"
                  "<p>Total: %d tokens (%d in + %d out) · costo estimado $%.2f · %s</p>%s"
                  % (uin + uout, uin, uout, ucost, umsg, usage_table))

    return (
        "<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'>"
        "<title>Gauntlet Loop — %s</title></head>"
        "<body style='font-family:-apple-system,Segoe UI,Roboto,sans-serif;"
        "max-width:960px;margin:24px auto;padding:0 16px;color:#1f2328'>"
        "<h1>Gauntlet Loop — %s</h1>"
        "<p style='color:%s;font-weight:600;font-size:20px'>Estado: %s</p>"
        "<p>Ronda alcanzada: %s · Creado: %s · Actualizado: %s</p>"
        "<h2>Objetivo</h2><p>%s</p>"
        "<h2>Barra de calidad</h2><p>%s</p>"
        "<h2>Progreso del score del crítico (0-10)</h2>%s"
        "%s"
        "<h2>Waves</h2>%s"
        "<h2>Fallos de verificación (detalle)</h2>%s"
        "%s"
        "%s"
        "<h2>Investigación</h2>%s"
        "<h2>Escalado / notas</h2><p>%s</p>"
        "<h2>Workbench (cola)</h2><pre>%s</pre>"
        "</body></html>"
        % (esc(proj.name), esc(proj.name), color, esc(status),
           state.get("round"), esc(state.get("created")), esc(state.get("updated")),
           title, esc(cfg_get(cfg, "bar_description", "")), bar_html, visual_html, table, fails_html,
           git_html, usage_html, research, esc(state.get("escalation") or "—"),
           esc(read_workbench_tail(proj, 40)))
    )
