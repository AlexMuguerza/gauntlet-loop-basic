"""Crítico visual: captura el output real (Playwright) y lo puntúa con un
modelo con visión (opencode run --model <vision> --file captura.png),
a ciegas contra bar/referencias.md. Opcional: si no hay modelo+urls se omite.
"""

import os
import re
import subprocess
import time

from .config import cfg_get
from .constants import ROUNDS_DIR, read_text_safe
from .harness import _terminate, harness_bin


def visual_cfg(cfg):
    v = cfg_get(cfg, "critic_visual", {})
    if not isinstance(v, dict):
        v = {}
    model = str(v.get("model") or "").strip()
    urls = v.get("urls") or []
    if isinstance(urls, str):
        urls = [urls]
    urls = [str(u) for u in urls]
    return {
        "enabled": bool(model and urls),
        "model": model,
        "urls": urls,
        "viewport": str(v.get("viewport") or "1280x800"),
        "full_page": bool(v.get("full_page", True)),
        "start_cmd": v.get("start_cmd") or None,
        "ref": str(v.get("ref") or os.path.join("bar", "referencias.md")),
        "when": str(v.get("when") or "integration"),
        "min_score": int(v.get("min_score") or 7),
        "save_dir": str(v.get("save_dir") or os.path.join("runs", "capturas")),
        "timeout_s": int(v.get("timeout_s") or 120),
    }


def playwright_available():
    try:
        import playwright  # noqa: F401
        return True
    except Exception:
        return False


def _url_responds(url, timeout=3):
    try:
        from urllib.request import Request, urlopen
        req = Request(url, method="GET")
        with urlopen(req, timeout=timeout) as r:
            return r.status < 500
    except Exception:
        return False


def _start_server(proj, start_cmd):
    if not start_cmd:
        return None
    try:
        return subprocess.Popen(start_cmd, shell=True, cwd=str(proj),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    except Exception:
        return None


def capture_pages(vc, proj, rnd):
    """Captura las URLs de critic_visual con Playwright. Devuelve la lista de
    PNGs generados (vacía si Playwright falta, el server no responde o falla)."""
    if not vc["enabled"]:
        return []
    if not playwright_available():
        print("[gauntlet] Crítico visual: Playwright no está instalado "
              "(`pip install playwright` + `playwright install chromium`). Se omite la captura.")
        return []
    save_dir = proj / vc["save_dir"] / ("round_%02d" % rnd)
    save_dir.mkdir(parents=True, exist_ok=True)
    server = None
    try:
        if not all(_url_responds(u, 2) for u in vc["urls"]):
            server = _start_server(proj, vc["start_cmd"])
            if server:
                deadline = time.time() + vc["timeout_s"]
                while time.time() < deadline:
                    if all(_url_responds(u, 1) for u in vc["urls"]):
                        break
                    time.sleep(2)
        shots = []
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            print("[gauntlet] Crítico visual: no se pudo importar playwright.sync_api. Se omite.")
            return []
        try:
            vw, vh = vc["viewport"].lower().split("x")
            vw, vh = int(vw), int(vh)
        except (ValueError, AttributeError):
            vw, vh = 1280, 800
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": vw, "height": vh})
                for i, u in enumerate(vc["urls"]):
                    try:
                        page.goto(u, wait_until="networkidle", timeout=30000)
                    except Exception:
                        try:
                            page.goto(u, timeout=30000)
                        except Exception as e:
                            print("[gauntlet] Crítico visual: no se pudo capturar %s: %s" % (u, e))
                            continue
                    path = save_dir / ("captura_%02d.png" % (i + 1))
                    page.screenshot(path=str(path), full_page=vc["full_page"])
                    shots.append(str(path))
                    print("[gauntlet] Captura: %s" % path)
            finally:
                browser.close()
        return shots
    finally:
        if server:
            _terminate(server)


def _visual_ref_text(cfg, proj, vc):
    ref = proj / vc["ref"]
    if ref.exists():
        return read_text_safe(ref)[:2500]
    bdir = proj / cfg_get(cfg, "bar_dir", "bar")
    files = [p.name for p in sorted(bdir.glob("*")) if p.is_file()] if bdir.exists() else []
    return ("No existe %s. Referencias en bar/: %s"
            % (vc["ref"], ", ".join(files) if files else "(bar vacío)"))


def visual_critique(vc, cfg, proj, rnd, shots, bc):
    """Puntúa las capturas con un modelo con visión (opencode run --file ...),
    a ciegas contra la referencia. Devuelve (score, evidencia, uso)."""
    if not shots:
        return None, "", (0, 0, 0.0)
    prompt = (
        "Sos el crítico VISUAL del Gauntlet Loop. Te adjuntan capturas del estado "
        "actual del proyecto y abajo la referencia de la barra. NO modifiques "
        "ningún archivo del proyecto.\n\n"
        "REFERENCIA DE LA BARRA:\n%s\n\n"
        "TAREA:\n"
        "1. Compará cada captura adjunta a ciegas contra la referencia.\n"
        "2. Listá las brechas concretas (evidencia visual) con prioridad.\n"
        "3. Terminá tu respuesta con una línea EXACTA al final:\n"
        "SCORE: N\n"
        "donde N es tu calificación global 0-10 (10 solo si la barra está cerrada)."
    ) % _visual_ref_text(cfg, proj, vc)
    cmd = None
    bin_name = os.path.basename(harness_bin(cfg) or "opencode").lower()
    if "opencode" in bin_name:
        cmd = ["opencode", "run", prompt]
        for s in shots:
            cmd += ["--file", s]
        cmd += ["--model", vc["model"]]
    elif "codex" in bin_name:
        cmd = ["codex", "exec", "--sandbox", "read-only", prompt]
        for s in shots:
            cmd += ["-i", s]
        cmd += ["--model", vc["model"]]
    elif "claude" in bin_name:
        cmd = ["claude", "-p",
               prompt + "\n\nPara comparar, leé las capturas adjuntas:\n"
               + "\n".join("- %s" % s for s in shots)]
        cmd += ["--model", vc["model"]]
    else:
        print("[gauntlet] Crítico visual: harness '%s' no soportado para imágenes "
              "(usá opencode/codex/claude). Se omite." % bin_name)
        return None, "", (0, 0, 0.0)
    round_dir = proj / ROUNDS_DIR / ("round_%02d" % rnd)
    logf = round_dir / "visual_critic.log"
    logf.parent.mkdir(parents=True, exist_ok=True)
    print("[gauntlet] Crítico visual: opencode run --model %s --file %s (…)"
          % (vc["model"], ", ".join(s for s in shots)), flush=True)
    started = time.time()
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=min(vc["timeout_s"], 600),
                             cwd=str(proj))
        output = (out.stdout or "") + ("\n[stderr]\n" + (out.stderr or "")[-800:] if out.stderr else "")
    except subprocess.TimeoutExpired:
        output = "TIMEOUT del crítico visual"
    logf.write_text(output, encoding="utf-8")
    score = None
    for line in output.splitlines():
        m = re.search(r"SCORE:\s*(\d{1,2})(?:\s*/\s*10)?", line)
        if m:
            score = max(0, min(10, int(m.group(1))))
    if score is None:
        print("[gauntlet] Crítico visual: no emitió SCORE (revisá %s)" % logf)
    else:
        print("[gauntlet] Crítico visual: %d/10 (%.0f s)" % (score, time.time() - started))
    input_tokens = int(len(prompt) / max(1.0, bc["cpt"]))
    output_tokens = int(len(output) / max(1.0, bc["cpt"]))
    cost = input_tokens * bc["price_in"] / 1e6 + output_tokens * bc["price_out"] / 1e6
    return score, output[:2500], (input_tokens, output_tokens, round(cost, 4))


def _visual_due(vc, rnd, success):
    w = vc["when"]
    if w == "always":
        return True
    if w == "integration":
        return success
    if w.startswith("from_"):
        try:
            return rnd >= int(w.split("_", 1)[1])
        except ValueError:
            return True
    return False


def _list_models():
    try:
        r = subprocess.run(["opencode", "models"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
        return (r.stdout or "").splitlines()
    except Exception:
        return []
