"""Git: snapshots por wave y rollback a la última wave verde."""

import subprocess

from .config import cfg_get


def git_cfg(cfg):
    g = cfg_get(cfg, "git", {})
    if not isinstance(g, dict):
        g = {}
    return {"enabled": g.get("enabled", True),
            "rollback": g.get("rollback_on_escalation", True)}


def git_available():
    try:
        r = subprocess.run(["git", "--version"], capture_output=True, timeout=30)
        return r.returncode == 0
    except Exception:
        return False


def _git(proj, *args):
    return subprocess.run(["git", "-C", str(proj)] + list(args),
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=180)


def git_ensure(proj):
    """Asegura un repo git en el proyecto. Nunca toca código existente."""
    if not git_available():
        print("[gauntlet] git no disponible: se continúa sin snapshots ni rollback.")
        return False
    if not (proj / ".git").exists():
        r = _git(proj, "init", "-b", "main")
        if r.returncode != 0:
            print("[gauntlet] AVISO: no se pudo inicializar git: %s" % (r.stderr or r.stdout).strip())
            return False
        print("[gauntlet] Repo git inicializado en %s" % proj)
    for k in ("user.name", "user.email"):
        r = _git(proj, "config", k)
        if r.returncode != 0 or not (r.stdout or "").strip():
            _git(proj, "config", k, "gauntlet")
    gi = proj / ".gitignore"
    if not gi.exists():
        gi.write_text(
            "# Artefactos del gauntlet (no son código del producto)\n"
            ".gauntlet/\nruns/\nresearch/\nworkbench.md\nreport.html\n",
            encoding="utf-8")
    return True


def git_head(proj):
    r = _git(proj, "rev-parse", "--short", "HEAD")
    return (r.stdout or "").strip() if r.returncode == 0 else None


def git_commit(proj, msg):
    _git(proj, "add", "-A")
    _git(proj, "commit", "-m", msg)
    return git_head(proj)


def git_reset_hard(proj, ref):
    r = _git(proj, "reset", "--hard", ref)
    return r.returncode == 0
