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
