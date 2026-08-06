#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gauntlet.py — Autonomous loop governor for agentic work (Gauntlet Loop).

Lleva un proyecto a término sin intervención humana:
  - Declara Objetivo / Métrica / Límites en gauntlet.yaml
  - Lanza un harness agéntico (opencode / claude / codex) en rondas
  - Corrige presupuesto: tiempo, waves, estancamiento, STOP cooperativo
  - Ejecuta verificadores automáticos entre rondas
  - Persiste estado durable (workbench.md + state.json)
  - Escala a humano solo si es imprescindible

Cero dependencias: Python 3.8+ con stdlib.

Shim de entrada: la implementación vive en el paquete `gauntlet_core`.
"""

import sys

from gauntlet_core.cli import main

if __name__ == "__main__":
    sys.exit(main())
