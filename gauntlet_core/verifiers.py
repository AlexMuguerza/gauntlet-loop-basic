"""Verificadores automáticos entre rondas."""

import subprocess
import time

from .config import cfg_get


def verify_all(cfg, proj, rnd):
    results = []
    verifiers = cfg_get(cfg, "verifiers", [])
    if not verifiers:
        return results, 0, 0
    vtimeout = cfg_get(cfg, "verifier_timeout", 300)
    for v in verifiers:
        name = v.get("name", "?")
        cmd = v.get("cmd", "")
        started = time.time()
        try:
            proc = subprocess.run(
                cmd, shell=True, cwd=str(proj), capture_output=True, text=True, timeout=vtimeout
            )
            passed = proc.returncode == 0
            results.append({
                "name": name,
                "passed": passed,
                "cmd": cmd,
                "elapsed": round(time.time() - started, 1),
                "output": (proc.stdout or "")[-1500:] + ("\n[stderr]\n" + proc.stderr[-800:] if proc.stderr else ""),
            })
        except subprocess.TimeoutExpired:
            results.append({"name": name, "passed": False, "cmd": cmd,
                            "elapsed": round(time.time() - started, 1), "output": "TIMEOUT"})
    passed = sum(1 for r in results if r["passed"])
    return results, passed, len(results)


def verify_cmds(cfg, proj, cmds):
    """Corre comandos sueltos (verificadores propios de una tarea del plan).
    Devuelve (results, passed, total) con la misma forma que verify_all."""
    if not cmds:
        return [], 0, 0
    vtimeout = cfg_get(cfg, "verifier_timeout", 300)
    results = []
    for c in cmds:
        name = c.strip().splitlines()[0][:30] if c.strip() else "?"
        started = time.time()
        try:
            proc = subprocess.run(
                c, shell=True, cwd=str(proj), capture_output=True, text=True, timeout=vtimeout
            )
            results.append({
                "name": name,
                "passed": proc.returncode == 0,
                "cmd": c,
                "elapsed": round(time.time() - started, 1),
                "output": (proc.stdout or "")[-600:],
            })
        except subprocess.TimeoutExpired:
            results.append({"name": name, "passed": False, "cmd": c,
                            "elapsed": round(time.time() - started, 1), "output": "TIMEOUT"})
    passed = sum(1 for r in results if r["passed"])
    return results, passed, len(results)
