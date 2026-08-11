"""Comandos del CLI: init, run, research, status, stop, resume, verify, report, doctor."""

import json
import os
import sys
from pathlib import Path

from .config import budget_cfg, cfg_get, load_config
from .constants import (APP_VERSION, EXIT_ERR, EXIT_ESCALATED, EXIT_OK,
                        EXIT_STOPPED, RESEARCH_DIR, SCRIPT_DIR, STATE_DIR,
                        _now, GauntletError, sync_templates)
from .git import (git_available, git_cfg, git_commit, git_ensure, git_head,
                  git_reset_hard)
from .harness import harness_auth, harness_bin, harness_cmd, launch_wave
from .plan import load_plan, next_task, plan_status
from .prompt import render_prompt
from .report import write_report
from .research import do_research, research_needed
from .state import (_elapsed_minutes, interrupted_wave, load_state, save_state,
                    stop_flag)
from .usage import estimate_usage, record_usage, usage_exceeded, usage_summary
from .verifiers import verify_all, verify_cmds
from .visual import (_list_models, _visual_due, capture_pages, playwright_available,
                     visual_cfg, visual_critique)
from .workbench import (append_workbench, parse_score, read_workbench_tail,
                        sparkline, workbench_has_exito)


def cmd_init(args):
    target = Path(args.dir)
    target.mkdir(parents=True, exist_ok=True)
    cfg_tmpl = target / "gauntlet.yaml"
    if not cfg_tmpl.exists():
        src = SCRIPT_DIR / "templates" / "gauntlet.yaml"
        cfg_tmpl.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        if args.goal:
            text = cfg_tmpl.read_text(encoding="utf-8")
            text = text.replace('goal: "CAMBIA ESTO: describe en una frase el producto final"',
                                'goal: "%s"' % args.goal)
            text = text.replace('objective: "CAMBIA ESTO: describe el estado concreto que debe volverse verdadero (inspeccionable)"',
                                'objective: "%s"' % args.goal)
            cfg_tmpl.write_text(text, encoding="utf-8")
    (target / "bar").mkdir(exist_ok=True)
    (target / "templates").mkdir(exist_ok=True)
    for name in ("prompt.md", "workbench.md", "research.md"):
        src = SCRIPT_DIR / "templates" / name
        dst = target / "templates" / name
        if not dst.exists() and src.exists():
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    sync_templates(target)
    wb = target / "workbench.md"
    if not wb.exists():
        wb.write_text(
            "# Workbench — %s\n\n> Panel vivo de progreso. Lo actualiza el agente en cada paso.\n"
            % target.name, encoding="utf-8")
    save_state(target, load_state(target))
    print("Proyecto creado en: %s" % target)
    print("  1) Editá %s (objective, verifiers, boundary)" % (cfg_tmpl.name))
    print("  2) Dejá referencias de calidad en %s" % (target / "bar"))
    print("  3) Ejecutá: python gauntlet.py run -p \"%s\"" % target)
    return EXIT_OK


def cmd_research(args):
    proj = Path(args.project)
    if not proj.is_dir():
        raise GauntletError("La carpeta del proyecto no existe: %s" % proj)
    sync_templates(proj)
    cfg, _ = load_config(proj)
    do_research(cfg, proj)
    if cfg.get("auto_verifiers", True):
        cfg2, _ = load_config(proj)
        n = cfg2.get("_research_verifiers_applied", 0)
        print("Verificadores activos tras la investigación: +%d (auto_verifiers). "
              "Ejecutá `run` para usarlos." % n)
    return EXIT_OK


def cmd_run(args):
    proj = Path(args.project)
    if not proj.is_dir():
        raise GauntletError("La carpeta del proyecto no existe: %s" % proj)
    cfg, _ = load_config(proj)
    (proj / STATE_DIR).mkdir(parents=True, exist_ok=True)
    if stop_flag(proj).exists():
        stop_flag(proj).unlink()
    state = load_state(proj)
    if state.get("success") and not args.force:
        print("El proyecto ya terminó con éxito. Usá --force para repetir.")
        return EXIT_OK

    state.setdefault("plan_done", [])
    plan = load_plan(proj)
    if plan:
        hechas, total = plan_status(plan, state.get("plan_done", []))
        print("[gauntlet] Plan de investigación: %d tareas (%d hechas)." % (total, hechas))

    sync_templates(proj)
    cfg, _ = load_config(proj)

    # --- arranque: resume / checkpoint de wave interrumpida / fresco ---
    # (antes de la investigación para que el presupuesto contemple todo)
    resume_from_wave = None
    if state.get("resume_pending"):
        state["resume_pending"] = False
        state["status"] = "running"
        print("Reanudando desde la ronda %d." % (int(state.get("round", 0)) + 1))
    else:
        resume_from_wave = interrupted_wave(proj, state)
        if resume_from_wave:
            state["status"] = "running"
            print("Checkpoint detectado: la ronda %d ya se ejecutó pero no se verificó."
                  % resume_from_wave[0])
            print("Re-verificando sin re-lanzar el agente.")
        else:
            state["status"] = "running"
            state["round"] = 0
            state["consecutive_failures"] = 0
            state["success"] = False
            state["escalation"] = ""
            state["prev_signal"] = None
            state["stagnation"] = 0
            state["last_failure_key"] = None
            state["score_series"] = []
            state["visual_score_series"] = []
            state["waves"] = []
            state["plan_done"] = []
            state["git"] = {"last_green": None, "best_signal": None, "best_commit": None,
                            "commits": [], "rollbacks": []}
            state["usage"] = {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "waves": []}
            state["started_at"] = _now()
    state.setdefault("git", {"last_green": None, "best_signal": None, "best_commit": None,
                             "commits": [], "rollbacks": []})
    state.setdefault("waves", [])
    state.setdefault("score_series", [])
    state.setdefault("visual_score_series", [])
    state.setdefault("usage", {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "waves": []})
    save_state(proj, state)

    # --- git: snapshots por wave + rollback ---
    gcfg = git_cfg(cfg)
    git_ok = False
    if gcfg["enabled"]:
        git_ok = git_ensure(proj)
        if git_ok and git_head(proj) is None:
            git_commit(proj, "gauntlet: línea base (inicio del loop)")

    bc = budget_cfg(cfg)

    print("== Gauntlet Loop iniciado ==")
    print("Objective: %s" % cfg_get(cfg, "objective", "?"))

    # Fase de investigación: solo se ejecuta si hace falta, o si se fuerza con --research
    if args.research is True:
        print("[gauntlet] Forzando re-investigación (--research).")
        do_research(cfg, proj)
        state = load_state(proj)  # research registró su uso contra el presupuesto
        cfg, _ = load_config(proj)
    elif args.research is False:
        print("[gauntlet] Investigación omitida (--no-research).")
    elif cfg.get("research_phase", True):
        if research_needed(proj):
            do_research(cfg, proj)
            state = load_state(proj)
            cfg, _ = load_config(proj)  # recarga para tomar los verifiers propuestos
        else:
            print("[gauntlet] Fase de investigación YA completada (research/report.md existe). "
                  "Saltando a la fase de build.")
        n = cfg.get("_research_verifiers_applied", 0)
        if n:
            print("[gauntlet] Verificadores de la investigación activos: +%d" % n)

    b = cfg_get(cfg, "boundary", {})
    max_waves = int(b.get("max_waves", 8))
    max_minutes = int(b.get("max_minutes", 120))
    stagnation_max = int(b.get("stagnation", 2))
    esc_max = int(cfg_get(cfg, "escalation", {}).get("max_consecutive_failures", 3))

    rnd = int(state.get("round", 0) or 0) + 1
    pending = resume_from_wave
    prev_signal = state.get("prev_signal")
    stagnation = int(state.get("stagnation", 0) or 0)
    last_failure_key = state.get("last_failure_key")
    focus = ("Primera ronda: descomponé el objetivo, construí, criticá contra la barra y "
             "establecé la línea base. Después actualizá workbench.md.")

    while True:
        if stop_flag(proj).exists():
            state["status"] = "stopped"
            save_state(proj, state)
            write_report(proj, cfg, state)
            print("STOP cooperativo recibido. Estado guardado. Usá `resume` para continuar.")
            return EXIT_STOPPED

        if rnd > max_waves:
            state["status"] = "completed"
            state["success"] = False
            state["escalation"] = "Se alcanzó max_waves=%d sin éxito." % max_waves
            save_state(proj, state)
            write_report(proj, cfg, state)
            print("Límite de waves alcanzado (%d). Sin éxito. Revisá runs/ y workbench.md." % max_waves)
            return EXIT_ESCALATED

        if max_minutes and _elapsed_minutes(state, cfg) >= max_minutes:
            state["status"] = "completed"
            state["success"] = False
            state["escalation"] = "Se agotó el presupuesto de tiempo (%d min)." % max_minutes
            save_state(proj, state)
            write_report(proj, cfg, state)
            print("Presupuesto de tiempo agotado. Estado guardado.")
            return EXIT_ESCALATED

        budget_msg = usage_exceeded(state, bc)
        if budget_msg:
            state["status"] = "completed"
            state["success"] = False
            state["escalation"] = budget_msg
            save_state(proj, state)
            write_report(proj, cfg, state)
            print("Presupuesto agotado: %s" % budget_msg)
            return EXIT_ESCALATED

        print("\n--- Ronda %d ---" % rnd)
        # plan: la tarea asignada a esta wave (una por ronda).
        assigned = next_task(plan, state.get("plan_done", []))
        if assigned:
            focus = ("Completá la tarea asignada de esta ronda (sección 'Tarea de esta ronda'). "
                     "No avances a otras tareas del plan ni intentes terminar el objetivo "
                     "completo: la siguiente ronda continúa el plan.")
        if pending and pending[0] == rnd:
            rc, elapsed, timed_out, stopped, stalled = 0, 0, False, False, False
            round_dir = pending[1]
            pending = None
            print("[gauntlet] Reutilizando ronda %d ya ejecutada (checkpoint)." % rnd)
            mission = ""
            if (round_dir / "mission.md").exists():
                mission = (round_dir / "mission.md").read_text(encoding="utf-8-sig")
        else:
            mission = render_prompt(cfg, proj, rnd, focus, plan_task=assigned)
            rc, elapsed, timed_out, stopped, stalled, round_dir = launch_wave(cfg, proj, mission, rnd)
        msg = "atascado (sin progreso)" if stalled else (
            "timed-out" if timed_out else ("STOP" if stopped else "exit=%d" % rc))
        print("Wave terminó (%s) en %.0f s. Log: %s" % (msg, elapsed, round_dir / "agent.log"))

        # uso estimado de la wave contra el presupuesto
        it, ot, cost = estimate_usage(mission, round_dir, bc)
        record_usage(state, rnd, it, ot, cost)
        us = usage_summary(state)
        print("[gauntlet] Uso estimado wave %d: ~%d in + %d out tokens → acumulado %d tokens / $%.2f"
              % (rnd, it, ot, us["total_tokens"], us["cost_usd"]))

        # checkpoint: la wave terminó pero aún no se verificó. Se guarda el estado
        # ahora para que un cierre a mitad de verificación no pierda el avance.
        state["round"] = rnd - 1
        state.setdefault("waves", []).append({
            "round": rnd, "rc": rc, "elapsed": round(elapsed, 1),
            "passed": None, "total": None, "verdict": "…",
            "score": None, "timed_out": timed_out, "stopped": stopped,
            "stalled": bool(stalled),
        })
        save_state(proj, state)

        results, passed, total = verify_all(cfg, proj, rnd)
        (round_dir / "verify.json").write_text(
            json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

        verdict = "?"
        if total:
            verdict = "PASS" if passed == total else "FAIL (%d/%d)" % (passed, total)
        print("Verificadores: %s" % (verdict if total else "sin verificadores"))

        # --- rúbrica: puntaje del crítico (0-10) leído de workbench.md ---
        score = parse_score(proj)
        if score is not None:
            series = state.get("score_series", [])
            series.append({"round": rnd, "score": score})
            state["score_series"] = series
            vals = [s["score"] for s in series]
            append_workbench(proj, "Progreso (score crítico): %s  %s"
                             % (" → ".join(str(v) for v in vals), sparkline(vals)))
        print("Score del crítico: %s"
              % ("%d/10" % score if score is not None else "(no reportado)"))

        w = state.setdefault("waves", [])[-1]
        w.update({
            "round": rnd, "rc": rc, "elapsed": round(elapsed, 1),
            "passed": passed, "total": total, "verdict": verdict,
            "score": score, "timed_out": timed_out, "stopped": stopped,
            "stalled": bool(stalled),
        })
        append_workbench(proj, "## Ronda %d — %s (verif %d/%d)%s"
                         % (rnd, verdict, passed, total,
                            (" · crítico %d/10" % score) if score is not None else ""))

        # --- git: snapshot de la wave ---
        commit_sha = None
        if git_ok:
            commit_sha = git_commit(proj, "ronda %d: %s (verif %d/%d)"
                                    % (rnd, verdict, passed, total))
            if commit_sha:
                state.setdefault("git", {})["commits"] = \
                    (state.get("git", {}).get("commits") or []) + [{"round": rnd, "sha": commit_sha}]
                state["waves"][-1]["sha"] = commit_sha

        # --- plan: verificación de la tarea asignada a esta wave ---
        if assigned:
            tv = (assigned.get("verificadores") or [])
            if tv:
                tres, tpas, ttot = verify_cmds(cfg, proj, tv)
                if ttot and tpas == ttot:
                    state.setdefault("plan_done", []).append(assigned["id"])
                    print("[gauntlet] Tarea %s completada (verificadores de la tarea OK)."
                          % assigned["id"])
                else:
                    print("[gauntlet] Tarea %s NO completa (%d/%d verificadores de la tarea)."
                          % (assigned["id"], tpas, ttot))
            else:
                # sin verificadores propios: se asume hecha tras su ronda (gate real: verifiers.json)
                state.setdefault("plan_done", []).append(assigned["id"])
                print("[gauntlet] Tarea %s marcada completada (sin verificadores propios)."
                      % assigned["id"])
            state["waves"][-1]["plan_task"] = assigned["id"]

        exito = workbench_has_exito(proj)
        success = bool(total and passed == total) or (not total and exito)
        if plan and success:
            hechas, totalp = plan_status(plan, state.get("plan_done", []))
            if hechas < totalp:
                print("[gauntlet] Verificadores globales OK pero faltan tareas del plan "
                      "(%d/%d). Sigue el loop por el plan." % (hechas, totalp))
                success = False
        if stopped:
            state["status"] = "stopped"
            state["round"] = rnd - 1
            save_state(proj, state)
            write_report(proj, cfg, state)
            print("Detenido por STOP tras la ronda %d." % (rnd - 1))
            return EXIT_STOPPED

        # --- crítico visual: captura + modelo con visión (gate de integración) ---
        vc = visual_cfg(cfg)
        visual_score = None
        visual_evidence = ""
        visual_blocked = False
        if vc["enabled"] and _visual_due(vc, rnd, success):
            shots = capture_pages(vc, proj, rnd)
            if shots:
                vs, evidencia, (vit, vot, vcost) = visual_critique(vc, cfg, proj, rnd, shots, bc)
                record_usage(state, rnd, vit, vot, vcost, kind="visual")
                if vs is not None:
                    visual_score = vs
                    visual_evidence = evidencia
                    series = state.get("visual_score_series", [])
                    blocked = success and vs < vc["min_score"]
                    series.append({"round": rnd, "score": vs, "blocked": blocked})
                    state["visual_score_series"] = series
                    append_workbench(proj, "## Crítico visual — Ronda %d\nSCORE: %d/10%s"
                                     % (rnd, vs, ("  (BLOQUEÓ el EXITO)" if blocked else "")))
                    if blocked:
                        success = False
                        visual_blocked = True
                        print("[gauntlet] Crítico visual bloquea el EXITO (%d/10 < umbral %d)."
                              % (vs, vc["min_score"]))
                else:
                    append_workbench(proj, "## Crítico visual — Ronda %d\n(sin SCORE emitido; "
                                     "ver %s)" % (rnd, round_dir / "visual_critic.log"))
                state.setdefault("waves", [])[-1]["visual_score"] = vs
            else:
                print("[gauntlet] Crítico visual: sin capturas (URLs sin responder o Playwright "
                      "ausente). Esta ronda no se evalúa visualmente.")

        # --- decisiones ---
        if success:
            state["status"] = "done"
            state["success"] = True
            state["round"] = rnd
            if git_ok and commit_sha:
                state["git"]["last_green"] = commit_sha
            save_state(proj, state)
            print("\n== ÉXITO ==")
            print("El objetivo se cumplió. Revisá el resultado final y el pase de integración.")
            write_report(proj, cfg, state)
            return EXIT_OK

        # señal de progreso: score del crítico si hay, si no nº de verificadores
        signal = score if score is not None else passed
        if prev_signal is None or signal > prev_signal:
            stagnation = 0
        else:
            stagnation += 1
        prev_signal = signal

        fail_key = ";".join(sorted(r.get("name", "") for r in results if not r.get("passed")))
        if fail_key:
            state["consecutive_failures"] = (
                state.get("consecutive_failures", 0) + 1 if fail_key == last_failure_key else 1
            )
        else:
            state["consecutive_failures"] = 0
        last_failure_key = fail_key
        state["round"] = rnd

        # mejor estado conocido (para rollback si la wave deja el repo peor)
        if git_ok and commit_sha:
            best_signal = state.get("git", {}).get("best_signal")
            if best_signal is None or signal >= best_signal:
                state["git"]["best_signal"] = signal
                state["git"]["best_commit"] = commit_sha

        # --- escalado (con rollback git al mejor estado conocido) ---
        if state.get("consecutive_failures", 0) >= esc_max:
            state["status"] = "escalated"
            state["escalation"] = ("El mismo conjunto de verificadores falla %d waves seguidas. "
                                   "Se requiere juicio humano o cambio de enfoque." % esc_max)
            if git_ok and gcfg["rollback"]:
                best = state.get("git", {}).get("best_commit")
                head = git_head(proj)
                if best and head and best != head:
                    if git_reset_hard(proj, best):
                        state["git"].setdefault("rollbacks", []).append({"round": rnd, "to": best})
                        nota = "Rollback automático al mejor estado conocido (%s)." % best
                        state["escalation"] += " " + nota
                        append_workbench(proj, nota)
                        print("[gauntlet] Rollback al mejor estado conocido: %s" % best)
                    else:
                        print("[gauntlet] AVISO: no se pudo revertir a %s" % best)
                else:
                    print("[gauntlet] Sin commit de mejor estado para rollback (se mantiene el estado).")
            save_state(proj, state)
            write_report(proj, cfg, state)
            print("\n== ESCALADO ==")
            print(state["escalation"])
            print("Evidencia en %s. Usá `resume` tras ajustar objective/verifiers." % round_dir)
            return EXIT_ESCALATED

        if visual_blocked:
            focus = ("El crítico visual bloqueó el EXITO (score %d < umbral %d). Cerrá las "
                     "brechas visuales detectadas contra la barra:\n%s"
                     % (visual_score, vc["min_score"], visual_evidence[:400]))
        elif stagnation >= stagnation_max:
            print("Estancamiento: %d waves sin mejorar la señal. Forzando cambio de estrategia." % stagnation)
            focus = ("Las waves anteriores no mejoraron la señal (score del crítico / verificadores). "
                     "NO repitas el mismo enfoque: cambiá de estrategia por completo y cerrá la brecha más grande "
                     "que muestran los verificadores fallidos.")
            stagnation = 0
        else:
            focus = _next_focus(results, total, round_dir)
            if not total:
                focus = ("Seguí con el método Gauntlet hasta cerrar brechas. Si el objetivo está cumplido, "
                         "agregá la línea RESULTADO: EXITO en workbench.md.")

        state["prev_signal"] = prev_signal
        state["stagnation"] = stagnation
        state["last_failure_key"] = last_failure_key
        rnd += 1
        save_state(proj, state)


def _next_focus(results, total, round_dir):
    lines = ["La ronda anterior no superó todos los verificadores. Brechas pendientes:"]
    for r in results:
        if not r.get("passed"):
            tail = "\n".join((r.get("output") or "").splitlines()[-8:])
            lines.append("- %s: %s\n%s" % (r.get("name"), r.get("cmd"), tail))
    lines.append("Cerrá esas brechas con el método Gauntlet (constructor + crítico con contexto limpio).")
    return "\n".join(lines)


def cmd_status(args):
    proj = Path(args.project)
    if not proj.is_dir():
        raise GauntletError("Carpeta inexistente: %s" % proj)
    state = load_state(proj)
    series = state.get("score_series", []) or []
    git = state.get("git", {}) or {}
    plan = load_plan(proj)
    pdone = state.get("plan_done", []) or []
    print(json.dumps({
        "status": state.get("status"),
        "round": state.get("round"),
        "success": state.get("success"),
        "escalation": state.get("escalation"),
        "consecutive_failures": state.get("consecutive_failures"),
        "stagnation": state.get("stagnation"),
        "waves_procesadas": len(state.get("waves", []) or []),
        "score_series": series,
        "visual_score_series": state.get("visual_score_series", []) or [],
        "ultimo_commit": (git.get("commits") or [{}])[-1] if git.get("commits") else None,
        "rollbacks": git.get("rollbacks") or [],
        "plan": {"tareas": len(plan), "hechas": len(pdone),
                 "pendiente": next_task(plan, pdone)["tarea"] if next_task(plan, pdone) else None},
        "usage": usage_summary(state),
        "created": state.get("created"),
        "updated": state.get("updated"),
        "stopped": stop_flag(proj).exists(),
        "research": {
            "done": not research_needed(proj),
            "report": (proj / RESEARCH_DIR / "report.md").exists(),
            "bar": (proj / RESEARCH_DIR / "bar.md").exists(),
            "stack": (proj / RESEARCH_DIR / "stack.md").exists(),
            "verifiers": (proj / RESEARCH_DIR / "verifiers.json").exists(),
        },
    }, indent=2, ensure_ascii=False))
    print("\n--- workbench.md (cola) ---")
    print(read_workbench_tail(proj, 25))
    return EXIT_OK


def cmd_stop(args):
    proj = Path(args.project)
    (proj / STATE_DIR).mkdir(parents=True, exist_ok=True)
    stop_flag(proj).write_text(_now(), encoding="utf-8")
    print("Señal de STOP enviada. El gobernador la respeta entre waves / al detectarla.")
    return EXIT_OK


def cmd_resume(args):
    proj = Path(args.project)
    if stop_flag(proj).exists():
        stop_flag(proj).unlink()
    state = load_state(proj)
    state["status"] = "running"
    state["resume_pending"] = True
    state["consecutive_failures"] = 0
    state["escalation"] = ""
    save_state(proj, state)
    print("Reanudando desde la ronda %d. Ejecutá `python gauntlet.py run -p %s`"
          % (int(state.get("round", 0)) + 1, proj))
    return EXIT_OK


def cmd_verify(args):
    proj = Path(args.project)
    cfg, _ = load_config(proj)
    results, passed, total = verify_all(cfg, proj, 0)
    for r in results:
        print("[%s] %s (%.1fs)" % ("OK" if r["passed"] else "FAIL", r["name"], r["elapsed"]))
        if not r["passed"]:
            print(r["output"])
    print("\n%d/%d verificadores pasan" % (passed, total))
    return EXIT_OK if total and passed == total else EXIT_ERR


def cmd_report(args):
    proj = Path(args.project)
    if not proj.is_dir():
        raise GauntletError("Carpeta inexistente: %s" % proj)
    cfg, _ = load_config(proj)
    write_report(proj, cfg, load_state(proj))
    return EXIT_OK


def cmd_doctor(args):
    proj = Path(args.project)

    def check(ok, label, hint=""):
        print(("OK   " if ok else "FALTA") + " " + label
              + ((" — " + hint) if hint and not ok else ""))

    print("== gauntlet doctor (v%s) ==" % APP_VERSION)
    check(sys.version_info >= (3, 8), "Python >= 3.8 (%s)" % sys.version.split()[0])
    check(git_available(), "git instalado")
    check(playwright_available(), "playwright (capturas del crítico visual)",
          "pip install playwright && playwright install chromium")

    if not proj.is_dir():
        check(False, "proyecto (%s)" % proj,
              "crealo con: python gauntlet.py init <carpeta>")
        return EXIT_OK

    try:
        cfg, cfgp = load_config(proj)
        print("Config: %s" % cfgp)
    except GauntletError as e:
        check(False, "config válida", str(e))
        return EXIT_ERR

    hcmd = harness_cmd(cfg)
    hbin = harness_bin(cfg)
    check(bool(hbin), "harness en PATH: %s" % hcmd[0],
          "instalalo (`npm i -g opencode-ai` · `@anthropic-ai/claude-code` · "
          "`@openai/codex`) o ajustá `harness` en gauntlet.yaml")
    if hbin:
        ok, detail = harness_auth(cfg)
        check(ok, "autenticación del harness (%s)" % hcmd[0], detail)

    vc = visual_cfg(cfg)
    if vc["enabled"]:
        check(True, "critic_visual activo (modelo %s)" % vc["model"])
        if "opencode" in os.path.basename(hbin or "opencode").lower():
            models = _list_models()
            found = any(vc["model"] in m for m in models)
            check(found, "modelo con visión %s disponible" % vc["model"],
                  "probá: opencode models | findstr %s" % vc["model"].split("/")[-1])
        else:
            check(True, "modelo %s (se pasa directo al harness)" % vc["model"])
        check(bool(vc["urls"]), "urls a capturar: %s" % ", ".join(vc["urls"]))
        check(bool(vc["start_cmd"]), "start_cmd para levantar la app",
              "agregá critic_visual.start_cmd si la app no queda corriendo tras la wave")
        check((proj / vc["ref"]).exists(), "referencia %s" % vc["ref"])
        check(vc["min_score"] > 0, "umbral de éxito visual: %d/10" % vc["min_score"])
    else:
        check(True, "critic_visual inactivo",
              "definí critic_visual.model + urls para activarlo")

    check(bool(cfg_get(cfg, "verifiers", [])), "verificadores configurados")
    check(not research_needed(proj), "research completo",
          "ejecutá: python gauntlet.py research -p %s" % proj)
    return EXIT_OK
