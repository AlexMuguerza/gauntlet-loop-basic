"""Gauntlet Loop governor — paquete modular.

Split de gauntlet.py (v3.4.0) en módulos pequeños por responsabilidad:
  constants.py  — constantes, rutas, utilidades base
  yaml.py       — parser YAML-lite
  config.py     — configuración del proyecto
  git.py        — snapshots por wave y rollback
  usage.py      — presupuesto de tokens / dólares
  state.py      — state.json y flags de control
  workbench.py  — bitácora del proyecto
  prompt.py     — críticos y misión de cada wave
  harness.py    — lanzamiento del agente (opencode/claude/codex)
  visual.py     — crítico visual con Playwright + modelo con visión
  verifiers.py  — verificadores automáticos
  research.py   — fase de investigación
  report.py     — report.html auditable
  commands.py   — implementación de cada comando
  cli.py        — parser de argumentos
"""

from .constants import APP_VERSION, GauntletError

__version__ = APP_VERSION
__all__ = ["APP_VERSION", "GauntletError"]
