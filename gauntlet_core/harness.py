"""Harness: el agente que ejecuta cada wave.

Presets por nombre o comandos libres. El prompt siempre es la misión en un
archivo (mission.md); el harness lee el archivo y trabaja. opencode está
probado; claude/codex necesitan su propia autenticación y, para correr sin
aprobaciones, flags extra en `args`.
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .config import cfg_get
from .constants import GauntletError, ROUNDS_DIR, read_text_safe
from .state import stop_flag

HARNESS_PRESETS = {
    # preset: (comando, flags). Cada harness en headless con su flag de no-interactivo.
    "opencode": (["opencode"], ["run"]),
    "claude": (["claude"], ["-p"]),                      # requiere ANTHROPIC_API_KEY
    "codex": (["codex"], ["exec", "--sandbox", "workspace-write"]),  # requiere codex login / OPENAI_API_KEY
}


def harness_cmd(cfg):
    """Resuelve la línea de comando del harness.
    Reglas:
      - `harness.preset`: nombre de preset; `command`/`args` lo sobreescriben.
      - Sin preset: si `command` y `args` están, se usan exactos.
      - Si solo está `command`, se infieren las flags por defecto del binario
        conocido (claude → -p, codex → exec --sandbox, opencode → run);
        binarios desconocidos se lanzan sin flags.
      - Sin nada: `opencode run`."""
    h = cfg_get(cfg, "harness", {})
    if not isinstance(h, dict):
        h = {}
    preset = str(h.get("preset") or "").strip().lower()
    command = h.get("command")
    args = h.get("args")
    if isinstance(command, str):
        command = [command]
    if isinstance(args, str):
        args = [args] if args.strip() else []

    if preset:
        if preset not in HARNESS_PRESETS:
            raise GauntletError("Preset de harness desconocido: %s (usá: %s)"
                                % (preset, ", ".join(sorted(HARNESS_PRESETS))))
        base_cmd, base_args = HARNESS_PRESETS[preset]
        return list(command or base_cmd) + list(args if args is not None else base_args)

    if command is None:
        return ["opencode"] + (list(args) if args else ["run"])

    command = list(command)
    if args is None:
        _, base_args = HARNESS_PRESETS.get(command[0].lower(), (None, []))
        return command + list(base_args)
    return command + list(args)


def harness_bin(cfg):
    """Devuelve la ruta resuelta del binario del harness, o None si no existe."""
    cmd = harness_cmd(cfg)
    bin0 = cmd[0]
    if os.path.sep in bin0 and os.path.exists(bin0):
        return bin0
    return shutil.which(bin0)


def harness_auth(cfg):
    """Verifica (best-effort) la autenticación del harness configurado."""
    bin0 = harness_cmd(cfg)[0]
    name = os.path.basename(bin0).lower()
    if "opencode" in name:
        try:
            r = subprocess.run(["opencode", "auth", "list"], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=60)
            out = (r.stdout or "") + (r.stderr or "")
            provs = [l.strip() for l in out.splitlines()
                     if "●" in l or l.strip().startswith("opencode") or " api " in (" " + l.lower() + " ")]
            if provs:
                return True, "providers: %s" % "; ".join(provs[:4])
            return False, "opencode auth list sin proveedores (ejecutá `opencode auth login`)"
        except Exception as e:
            return False, "no se pudo consultar opencode auth: %s" % e
    if "claude" in name:
        if os.environ.get("ANTHROPIC_API_KEY"):
            return True, "env ANTHROPIC_API_KEY"
        if (Path.home() / ".claude" / ".credentials.json").exists():
            return True, "credenciales en ~/.claude"
        return False, "sin ANTHROPIC_API_KEY ni ~/.claude/.credentials.json (`claude` para loguearte)"
    if "codex" in name:
        if os.environ.get("OPENAI_API_KEY"):
            return True, "env OPENAI_API_KEY"
        if (Path.home() / ".codex" / "auth.json").exists():
            return True, "credenciales en ~/.codex/auth.json (`codex login`)"
        return False, "sin OPENAI_API_KEY ni ~/.codex/auth.json (`codex login`)"
    return True, "proveedor '%s': autenticación no verificable (revisala a mano)" % bin0


def launch_wave(cfg, proj, mission_text, rnd, out_dir=None):
    h = cfg_get(cfg, "harness", {})
    cmd = harness_cmd(cfg)
    if harness_bin(cfg) is None:
        raise GauntletError(
            "No se encontró el harness '%s' en el PATH. Instalalo (opencode: "
            "`npm i -g opencode-ai` · claude: `npm i -g @anthropic-ai/claude-code` "
            "· codex: `npm i -g @openai/codex`) o ajustá `harness` en gauntlet.yaml."
            % cmd[0])
    timeout_min = h.get("timeout_minutes", 30)
    # Watchdog de atascado: si el log no crece durante N minutos, la wave se da
    # por estancada (el harness quedó imprimiendo heartbeats sin producir trabajo).
    stall_min = h.get("stall_timeout_minutes") or 0
    try:
        stall_min = float(stall_min)
    except (TypeError, ValueError):
        stall_min = 0.0
    round_dir = Path(out_dir) if out_dir else proj / ROUNDS_DIR / ("round_%02d" % rnd)
    round_dir.mkdir(parents=True, exist_ok=True)
    mission = round_dir / "mission.md"
    mission.write_text(mission_text, encoding="utf-8")

    if h.get("stdin"):
        cmd.append("-")
        stdin_text = mission_text
    else:
        stdin_text = None
        if h.get("prompt_arg"):
            cmd += [h["prompt_arg"], str(mission)]
        else:
            cmd.append("Leé y seguí exactamente las instrucciones de la misión en este archivo: %s" % mission)

    logf = (round_dir / "agent.log").open("w", encoding="utf-8")
    started = time.time()
    proc = None
    print("[gauntlet] Lanzando harness: %s" % " ".join(cmd), flush=True)
    print("[gauntlet] Misión: %s  (log: %s)" % (mission, round_dir / "agent.log"), flush=True)
    offset = 0
    last_beat = time.time()
    last_growth = time.time()
    max_size = 0
    try:
        try:
            proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE if stdin_text is not None else None,
                stdout=logf, stderr=subprocess.STDOUT, cwd=str(proj), shell=False,
                creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            )
        except FileNotFoundError:
            print("[gauntlet] ERROR: no se pudo ejecutar el harness: %s" % cmd[0], flush=True)
            return 127, time.time() - started, False, False, False, round_dir
        if stdin_text is not None:
            try:
                proc.stdin.write(stdin_text.encode("utf-8"))
                proc.stdin.close()
            except Exception:
                pass
        while True:
            try:
                rc = proc.wait(timeout=2)
                offset = _stream_log(round_dir / "agent.log", offset)
                print("[gauntlet] Proceso terminó (exit=%d) tras %d s."
                      % (rc, int(time.time() - started)), flush=True)
                return rc, time.time() - started, False, False, False, round_dir
            except subprocess.TimeoutExpired:
                pass
            offset = _stream_log(round_dir / "agent.log", offset)
            now = time.time()
            size = _log_size(round_dir / "agent.log")
            if size > max_size:
                max_size = size
                last_growth = now
            if stall_min and (now - last_growth) > stall_min * 60:
                print("[gauntlet] ATRASCADO: el log no crece desde hace %.0f min "
                      "(última línea: %s). Terminando la wave."
                      % (stall_min, _tail_line(round_dir / "agent.log")), flush=True)
                _terminate(proc)
                return -1, time.time() - started, False, False, True, round_dir
            if now - last_beat >= 15:
                mm, ss = divmod(int(now - started), 60)
                print("[gauntlet] %02d:%02d — agente trabajando… última línea: %s"
                      % (mm, ss, _tail_line(round_dir / "agent.log")), flush=True)
                last_beat = now
            if stop_flag(proj).exists():
                _terminate(proc)
                return -1, time.time() - started, False, True, False, round_dir
            if timeout_min and (time.time() - started) > timeout_min * 60:
                _terminate(proc)
                return -1, time.time() - started, True, False, False, round_dir
    finally:
        logf.close()
        if proc and proc.poll() is None:
            _terminate(proc)


def _log_size(path):
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _stream_log(path, offset):
    try:
        with open(path, "rb") as f:
            f.seek(offset)
            data = f.read()
    except OSError:
        return offset
    if data:
        try:
            sys.stdout.write(data.decode("utf-8", errors="replace"))
            sys.stdout.flush()
        except OSError:
            pass
        offset += len(data)
    return offset


def _tail_line(path):
    try:
        lines = [l for l in read_text_safe(path).splitlines() if l.strip()]
        return (lines[-1] if lines else "")[:120]
    except OSError:
        return ""


def _terminate(proc):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True)
        else:
            import signal
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
