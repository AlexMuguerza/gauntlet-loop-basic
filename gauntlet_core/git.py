"""Git: snapshots por wave y rollback a la última wave verde."""

import os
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


# Artefactos de build/tooling que nunca deben entrar al snapshot de una wave.
# Se aseguran de forma aditiva (sin borrar el .gitignore existente del proyecto).
_BUILD_IGNORES = [
    "build/", ".dart_tool/", "node_modules/", "dist/", ".next/",
    ".gradle/", ".idea/", "*.iml", ".metadata",
    ".flutter-plugins-dependencies", "Pods/", "DerivedData/",
]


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
    # Windows: sin core.longpaths, rutas largas (ej. dentro de build/) rompen
    # `git add -A` y el snapshot de la wave falla en silencio.
    if os.name == "nt":
        _git(proj, "config", "core.longpaths", "true")
    gi = proj / ".gitignore"
    if not gi.exists():
        gi.write_text(
            "# Artefactos del gauntlet (no son código del producto)\n"
            ".gauntlet/\nruns/\nresearch/\nworkbench.md\nreport.html\n",
            encoding="utf-8")
    _ensure_ignored(gi)
    return True


def _ensure_ignored(gi):
    """Agrega al .gitignore los artefactos de build que faltan, sin borrar nada."""
    try:
        existing = gi.read_text(encoding="utf-8")
    except OSError:
        existing = ""
    lines = {ln.strip().rstrip("/") for ln in existing.splitlines() if ln.strip()}
    missing = [g for g in _BUILD_IGNORES if g.rstrip("/") not in lines]
    if not missing:
        return
    extra = "\n\n# Artefactos de build/tooling (agregados por gauntlet)\n" + "\n".join(missing) + "\n"
    try:
        with gi.open("a", encoding="utf-8") as f:
            f.write(extra)
        print("[gauntlet] .gitignore actualizado con artefactos de build: %s" % ", ".join(missing))
    except OSError:
        pass


def git_head(proj):
    r = _git(proj, "rev-parse", "--short", "HEAD")
    return (r.stdout or "").strip() if r.returncode == 0 else None


def git_commit(proj, msg):
    """Snapshot de la wave. Devuelve el sha del nuevo commit, o None si no hubo
    commit (fallo de git o nada que commitear). Nunca devuelve el head previo en
    silencio: eso causaba snapshots falsos (sha duplicado) en el estado."""
    r = _git(proj, "add", "-A")
    if r.returncode != 0:
        print("[gauntlet] AVISO: `git add -A` falló en %s: %s"
              % (proj, (r.stderr or r.stdout).strip()[:300]))
        return None
    r = _git(proj, "commit", "-m", msg)
    if r.returncode != 0:
        out = (r.stdout or r.stderr or "").strip()
        if "nothing to commit" in out:
            print("[gauntlet] Sin cambios nuevos para commitear en %s." % proj)
        else:
            print("[gauntlet] AVISO: `git commit` falló en %s: %s"
                  % (proj, out[:300]))
        return None
    return git_head(proj)


def git_reset_hard(proj, ref):
    r = _git(proj, "reset", "--hard", ref)
    return r.returncode == 0
