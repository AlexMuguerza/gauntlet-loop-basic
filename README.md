# Gauntlet Loop

Sistema autónomo que lleva un proyecto de software a término **sin intervención humana**, basado en el método **Gauntlet Loop** de Matt Shumer (el mismo que generó el proyecto "Claude of Duty": un FPS completo de ~55.000 líneas desde un único prompt).

> "Gantallet loop" = **Gauntlet Loop** (bucle de guantelete): darle al agente una meta ambiciosa + una referencia concreta de calidad, dejar que divida el trabajo, y nunca dejar que el constructor se califique a sí mismo.

---

## 1. Investigación: qué es y cómo funciona

### Qué es un loop de IA (loop engineering)

Un **bucle de IA** convierte una instrucción en un ciclo persistente: generar el trabajo → inspeccionar el resultado real → juzgarlo contra una barra de calidad → corregir la brecha más grande → repetir. Es la disciplina de construir el *sistema* que decide qué hace el agente después, cómo se verifica, qué recuerda y cuándo se detiene.

### Los 3 elementos mínimos de todo loop (Objective / Metric / Boundary)

| Elemento | Pregunta que responde | Versión débil | Versión útil |
|---|---|---|---|
| **Objective** | ¿Qué debe volverse verdadero? | "Mejora el sitio" | "Reconstruye la página de precios para comparar planes y completar checkout en móvil" |
| **Metric** | ¿Qué evidencia prueba que hubo mejora? | "Se ve profesional" | "Sin violaciones de accesibilidad, sin overflow a 360px, tests pasan, un crítico prefiere nuestra jerarquía a la referencia" |
| **Boundary** | ¿Qué puede cambiar y cuándo parar? | "Sigue hasta que sea perfecto" | "No despliegues ni toques billing. Para tras 4 horas, $25 de uso, 3 enfoques fallidos o un bloqueo que requiera credenciales" |

Estos tres son el mínimo. Los loops serios también necesitan: herramientas, feedback observable, estado durable, recuperación de errores, permisos y una ruta de escalado.

### Qué es específicamente el Gauntlet Loop

Patrón **constructor-versus-crítico** de Matt Shumer. El algoritmo:

1. Dale a un agente líder una meta ambiciosa y un ejemplo concreto de "cómo se ve lo genial" (la **barra**).
2. Deja que **divida** el artefacto en las piezas más pequeñas que puedan mejorarse y juzgarse de forma independiente.
3. Asigna cada pieza a un **constructor**.
4. Dale el resultado real a un **crítico separado con contexto limpio** (no le des el historial del constructor).
5. El crítico compara el output directamente contra la referencia, idealmente en **A/B a ciegas**.
6. Si el output pierde, identifica la **brecha más grande** y la devuelve al constructor para otra ronda.
7. Repite hasta que el resultado llegue a la barra, la mejora no justifique el costo, dispare un límite o lo detengas.

### Por qué funciona (los 7 principios)

1. **Especifica el destino, no la ruta** — el modelo elige la arquitectura.
2. **Barra real e inspeccionable** — capturas, tests, benchmarks; no "que se vea increíble".
3. **Descompone el artefacto** — "mejora el árbol" es atacable; "mejora el juego" no.
4. **El constructor no califica su propio trabajo** — el crítico con contexto fresco evita la autocomplacencia.
5. **El crítico inspecciona el artefacto real**, no el resumen del constructor.
6. **No hay ronda final arbitraria** — sigue mientras haya brechas (pero con límites explícitos).
7. **Pase de integración** al final — un agente fresco revisa el todo, resuelve conflictos y suaviza costuras.

### Qué necesita para llevar un proyecto a término sin humanos

- Un **harness agéntico** (Claude Code, Codex, opencode) que pueda: editar archivos, ejecutar código/tests, renderizar, usar herramientas y crear subagentes.
- **Objetivo + barra + límites** declarados antes de arrancar.
- **Estado durable** fuera de la conversación (`workbench.md`, `state.json`, git).
- **Verificadores automáticos** (tests, lint, checks) como señal objetiva de éxito.
- **Controles de presupuesto**: tiempo, intentos, tokens/dinero, estancamiento (repetir el mismo fallo sin cambiar de estrategia = spinning).
- **Ruta de escalado**: cuando se requiere juicio humano, parar y reportar evidencia.
- **Gates de permisos**: empezar read-only/reversible; nunca deployar, borrar, gastar o contactar sin aprobación.

### Modos de fallo conocidos (diseñados contra ellos)

- Objetivo subjetivo → exigir evidencia inspeccionable.
- Constructor como único juez → crítico con contexto fresco.
- Métrica "gameable" → múltiples guardarraíles.
- Sin presupuesto → quemar tokens infinito.
- El loop repite en vez de adaptarse → exigir estrategia distinta tras fallo repetido.
- Contexto podrido → estado compacto en disco, no en contexto.
- Agentes colisionan → workspaces aislados (git worktrees).
- Progreso auto-reportado → recibos observables (tests, diffs, capturas, logs).
- Permisos demasiado amplios → read-only por defecto.

---

## 2. Arquitectura: cómo cualquiera puede usarlo

El sistema separa dos responsabilidades:

```
┌────────────────────────────────────────────────────────────────────┐
│  GAUNTLET (este proyecto)  = el "gobernador" de seguridad          │
│  - Declara Objetivo / Métrica / Límites en gauntlet.yaml           │
│  - Lanza el agente en rondas (waves)                               │
│  - Corrige presupuesto: tiempo, intentos, estancamiento, STOP      │
│  - Ejecuta verificadores automáticos entre rondas                  │
│  - Persiste estado durable (workbench.md + state.json)             │
│  - Escala a humano solo si es imprescindible                       │
└──────────────────────────────┬─────────────────────────────────────┘
                               │ lanza el prompt de cada ronda
┌──────────────────────────────▼─────────────────────────────────────┐
│  HARNESS AGÉNTICO (opencode / Claude Code / Codex)                 │
│  - Ejecuta el Gauntlet Loop interno: divide, lanza builders,       │
│    críticos con contexto fresco, A/B a ciegas contra la barra      │
│  - Actualiza workbench.md con progreso observable                  │
└────────────────────────────────────────────────────────────────────┘
```

### Flujo de ejecución (modo `waves`)

```
run ──► [ investigación ] ──► [ wave 1 ] ──► verificar ──┐
         (si falta research/)                           │
                                                        │ (falla)
   loop:  chequear límites ──► construir prompt de la próxima ronda ──┐
                                                        │              │
   (pasa)                                                 ▼              │
   pase de integración ──► ÉXITO ◄────────────────────────┴──────────────┘
   (límite) ──► ESCALADO / STOP con evidencia
```

Cada wave:
1. El gobernador escribe `prompt.md` = objetivo + barra + foco de esta ronda + historial compacto + instrucciones Gauntlet.
2. Lanza el harness en modo headless (`opencode run`, `claude -p`, etc.).
3. Al terminar (o timeout), ejecuta los **verificadores** de la config.
4. Decide: `ÉXITO` (todos pasan + crítico final), `OTRA RONDA` (brecha pendiente), `STOP` (límite/estancamiento/`STOP` file), `ESCALAR` (juicio humano).
5. Escribe `state.json` y actualiza `workbench.md` para que la memoria sobreviva entre sesiones.

### Fase 0: investigación autónoma

Si `research_phase: true` y falta `research/`, el `run` investiga primero (sin escribir código de la app):

1. Busca **5-15 proyectos similares** a lo que se quiere lograr.
2. Recopila **opiniones reales de usuarios** de esos productos (reddit, HN, reseñas, foros) con fuentes.
3. Compara lo existente vs. lo deseado: brechas, riesgos, decisiones de diseño.
4. Deriva la **barra de calidad** (`research/bar.md`): criterios verificables, priorizando **evitar las quejas recurrentes** de usuarios.
5. **Propone sus propios verificadores** (`research/verifiers.json`), que con `auto_verifiers: true` se activan solos en el bucle.
6. **Decide el stack** (`research/stack.md`): primero decide la **plataforma** (móvil iOS/Android vs. web vs. ambos, con reglas: recordatorios/GPS/uso diario → móvil; contenido/SEO/escritorio → web) y luego elige lenguaje/framework/BD/ORM/hosting justificado con la evidencia. Si pones `stack_constraints`, esos son NO NEGOCIABLES; si pones `platform: "mobile"|"web"`, la plataforma queda fijada.
7. **Deja referencias inspeccionables en `bar/`** (`bar/referencias.md`): los criterios de la barra en forma concreta (features de similares, flujos esperados, URLs/capturas de referencia) para que el crítico compare contra algo real, no solo contra texto.

El agente líder recibe esa investigación en cada ronda (placeholders `{{RESEARCH}}` + `{{STACK}}` + `{{BAR_REFS}}`), así todos los builders y críticos trabajan con el mismo stack y plataforma, y el crítico compara contra criterios basados en evidencia real de usuarios, no solo en opinión.

Puedes ejecutarla sola con `python gauntlet.py research -p <proyecto>` y revisar `research/report.md` antes de correr.

### Componentes

```
loops/
├── README.md               ← esta explicación
├── gauntlet.py             ← CLI (shim): solo stdlib de Python, sin dependencias
├── gauntlet_core/          ← implementación modular del gobernador
│   ├── cli.py              ← parser de argumentos y punto de entrada
│   ├── commands.py         ← comandos: init/run/research/status/stop/resume/verify/report/doctor
│   ├── constants.py        ← versión, rutas, sync de plantillas
│   ├── config.py           ← carga de gauntlet.yaml/yml/json + budget
│   ├── harness.py          ← lanzamiento del agente (opencode/claude/codex)
│   ├── visual.py           ← crítico visual (Playwright + modelo con visión)
│   ├── prompt.py           ← críticos y misión de cada wave
│   ├── git.py              ← snapshots por wave y rollback
│   ├── state.py            ← state.json y flags (STOP, checkpoints)
│   ├── usage.py            ← presupuesto de tokens/dólares
│   ├── workbench.py        ← bitácora del proyecto
│   ├── verifiers.py        ← verificadores automáticos
│   ├── research.py         ← fase de investigación
│   ├── report.py           ← reporte final auditable (report.html)
│   └── yaml.py             ← parser YAML-lite (sin dependencias)
├── gauntlet.yaml           ← config de ejemplo: objective/metric/boundary/harness
├── templates/
│   ├── gauntlet.yaml       ← plantilla del proyecto que genera `init`
│   ├── prompt.md           ← plantilla del prompt Gauntlet (estilo Shumer)
│   ├── research.md         ← plantilla de la fase de investigación autónoma
│   └── workbench.md        ← plantilla del panel de progreso observable
└── projects/<nombre>/      ← cada proyecto tiene su propia carpeta (creada con `init`)
    ├── gauntlet.yaml
    ├── bar/                ← referencias reales de calidad (capturas, ejemplos, tests)
    ├── research/           ← generado por la Fase 0 (report, bar, stack, verifiers)
    ├── workbench.md        ← estado vivo que actualiza el agente
    ├── .gauntlet/state.json
    └── runs/round_*/       ← logs y verificación de cada wave
```

### Comandos

| Comando | Qué hace |
|---|---|
| `python gauntlet.py init <carpeta> --goal "..."` | Crea un proyecto con config y plantillas listas |
| `python gauntlet.py run` | Fase de investigación (si falta) + loop autónomo hasta término |
| `python gauntlet.py research -p <proyecto>` | Ejecuta solo la Fase 0: similares, opiniones, barra, verifiers |
| `python gauntlet.py status` | Muestra estado + investigación + cola del workbench |
| `python gauntlet.py stop` | Señal de STOP cooperativo (entre waves) |
| `python gauntlet.py resume` | Reanuda tras un STOP |
| `python gauntlet.py verify` | Ejecuta solo los verificadores de la config |
| `python gauntlet.py report` | Regenera el reporte final auditable (`report.html`) |
| `python gauntlet.py doctor` | Diagnostica el entorno y el proyecto (git, opencode, playwright, modelo visual, verifiers) |

### Gobernanza extra del gobernador

- **Git por wave**: si `git.enabled: true`, el gobernador inicializa el repo del proyecto (si falta), ignora los artefactos propios (`.gauntlet/`, `runs/`, `research/`, `workbench.md`) y hace **commit por wave** con el veredicto en el mensaje. El mejor estado conocido (mayor señal de progreso) queda registrado en `state.json`.
- **Rollback automático**: con `git.rollback_on_escalation: true`, si el mismo conjunto de verificadores falla `max_consecutive_failures` waves seguidas, el gobernador hace `git reset --hard` al **mejor estado conocido** y lo anota en `workbench.md` y en el reporte.
- **Checkpoints por wave**: si el gobernador se corta a mitad de una wave (el agente corrió pero la wave no se verificó), el próximo `run` detecta la wave incompleta (`runs/round_NN/agent.log` sin `verify.json`), **re-verifica sin re-lanzar el agente** y continúa.
- **Rúbrica con score**: el crítico cierra cada ronda escribiendo `SCORE: N` (0-10) en `workbench.md` contra la barra. El gobernador lo registra por wave, dibuja una **curva de progreso** (sparkline) en el workbench y usa el score como señal de estancamiento (si no sube, fuerza cambio de estrategia; sin score, usa el nº de verificadores que pasan).
- **Reporte auditable**: al terminar (éxito/escalado/stop) se genera `report.html` con la curva de score, la tabla de waves (veredicto, exit, commit), los fallos de verificación con salida, los commits/rollbacks de git, el uso/presupuesto y la investigación. También se regenera con `report`.
- **Presupuesto de tokens/dólares**: con `budget.max_cost_usd` o `budget.max_tokens` (0 = sin tope) el gobernador **estima** el consumo de cada wave (entrada = prompt, salida = log del agente, ~4 caracteres por token, precios por millón configurables) y **detiene el loop** si se supera el tope, dejando `report.html` con el detalle. Es un tope de seguridad, no una factura exacta.
- **Críticos especializados por rol**: la sección `critics` de `gauntlet.yaml` define críticos con contexto fresco y rúbrica propia (seguridad, ux, rendimiento, accesibilidad por defecto). `when: "always"` los ejecuta cada ronda; `when: "integration"` solo en el pase de integración (antes de declarar `RESULTADO: EXITO`, y si fallan no se declara éxito). El bloque se inyecta en el prompt como `{{CRITICS}}`. `critics: []` los desactiva.
- **Crítico visual (modelo con visión)**: con `critic_visual` activo (`model` + `urls`), el gobernador captura el proyecto corriendo con **Playwright** y lo puntúa a ciegas contra `bar/referencias.md` con un **modelo que lea imágenes** (`opencode run --file <captura.png> --model <modelo>`). Requiere `pip install playwright && playwright install chromium` y que el modelo configurado admita imágenes (probado con `openrouter/qwen/qwen3-vl-8b-instruct`; en OpenCode Zen algunos modelos como `gemini-3.5-flash-lite` NO ven imágenes). En el pase de integración, `min_score` es un **gate**: si el score visual queda por debajo, se bloquea el `EXITO` aunque pasen los verificadores. `when: "integration" | "always" | "from_N"`. El score visual queda en `state.json` (`visual_score_series`), en `workbench.md` y en `report.html`.
- **Harness intercambiable (opencode / claude / codex)**: el agente que corre cada wave se configura en `harness`. Presets por nombre (`opencode`, `claude`, `codex`) o comandos libres. Cada harness necesita su propia autenticación (`opencode auth login` · `ANTHROPIC_API_KEY` para claude · `codex login`/`OPENAI_API_KEY` para codex). Para correr sin aprobaciones, sumá flags a `harness.args` (claude: `--permission-mode acceptEdits` o `--dangerously-skip-permissions`; codex: `--sandbox workspace-write --dangerously-bypass-approvals-and-sandbox`). Si el harness no está instalado, el `run` falla con un mensaje claro (no un crash) y `gauntlet doctor` verifica presencia en PATH **y** autenticación. El crítico visual adjunta las capturas según el harness: opencode `--file`, codex `-i`, claude path en el prompt.

### Modularización (`gauntlet_core/`)

La lógica del gobernador vive en el paquete `gauntlet_core/` (archivos pequeños por responsabilidad: config, harness, visual, git, state, report, cli…). `gauntlet.py` es solo el punto de entrada que delega en `gauntlet_core.cli.main`. Cero dependencias: **solo stdlib de Python 3.8+**. Esto también facilita el empaquetado: `build_exe.ps1` (PyInstaller) sigue el import a `gauntlet_core` y embebe `templates/` automáticamente.

> **Escalado**: la cuenta de fallos consecutivos ahora incluye la primera wave fallida. `max_consecutive_failures: 2` significa literalmente "el mismo fallo 2 waves seguidas".

### Quickstart

Pasos para crear y correr un proyecto con el Gauntlet Loop:

**1. Crear el proyecto**

```bash
python gauntlet.py init mi-app --goal "describe en una frase el producto final"
```

Genera `mi-app/` con `gauntlet.yaml`, `bar/`, `templates/` y `workbench.md`.

**2. Configurar `mi-app/gauntlet.yaml`**

- `objective`: estado concreto e inspeccionable que debe volverse verdadero.
- `bar_description` + referencias en `bar/referencias.md` (capturas, ejemplos, criterios de calidad reales).
- `verifiers`: comandos que prueban el objetivo (`python -m pytest`, lint, build, etc.).
- `boundary`: `max_waves`, `max_minutes`, `stagnation` (topes del loop).
- `harness`: `preset: opencode` (o `claude` / `codex`).
- `critic_visual` (opcional): `model` + `urls` para activar el gate visual con Playwright.

**3. Diagnóstico (recomendado)**

```bash
python gauntlet.py doctor -p mi-app
```

Verifica Python, git, playwright, el harness en el PATH + su autenticación, el crítico visual y los verificadores.

**4. Lanzar el loop**

```bash
python gauntlet.py run -p mi-app
```

Investiga solo (si falta `research/`), luego construye por waves hasta cumplir la barra, agotar el presupuesto o escalar a juicio humano.

**5. Seguimiento**

```bash
python gauntlet.py status -p mi-app   # estado y progreso
python gauntlet.py stop -p mi-app     # detención cooperativa
python gauntlet.py report -p mi-app   # reporte final auditable (report.html)
```

---

## 3. Seguridad y límites por defecto (boundaries)

El gobernador impone automáticamente:

- `max_waves`: tope de rondas.
- `max_minutes`: presupuesto total de tiempo.
- `stagnation`: si 2 waves consecutivas no mejoran la señal (score del crítico si hay, si no verificadores), fuerza a cambiar de estrategia.
- `escalation`: fallo idéntico repetido sin estrategia nueva → pausa y reporta con evidencia.
- `STOP` file cooperativo: `gauntlet.py stop`.
- Los prompts prohíben de fábrica: deploy a producción, operaciones destructivas de BD, credenciales, gasto de dinero, contacto con personas. Todo eso requiere aprobación humana explícita.

> **Nota sobre `auto_verifiers`:** los verificadores que propone la fase de investigación son comandos de shell que se ejecutan en la raíz del proyecto (igual que los que configures a mano). El agente de investigación ya tiene acceso a shell vía el harness, pero si no quieres que el gobernador ejecute verificadores auto-generados sin revisarlos, pon `auto_verifiers: false` y copia manualmente los que quieras de `research/verifiers.json` a tu `gauntlet.yaml`.

Recuerda: **nunca pases credenciales ni permisos amplios a un loop autónomo** para tareas irreversibles. Empieza con tareas read-only o reversibles.

> **Plantillas auto-sincronizadas:** `prompt.md` y `research.md` del proyecto se versionan (archivo `templates/.version`). Si el gobernador detecta que están desactualizadas, las actualiza solo y avisa. Esto evita que proyectos viejos usen instrucciones obsoletas. `gauntlet.yaml` y `workbench.md` nunca se tocan (son tu config y el estado vivo).

> **Empaquetar como .exe:** `build_exe.ps1` genera `dist\gauntlet.exe` (un solo archivo, sin Python) con PyInstaller. Los `templates/` van embebidos. En la máquina de destino solo hace falta `git` y el harness de IA (opencode/claude/codex) configurado en cada `gauntlet.yaml`. Sin firma digital, Windows SmartScreen advertirá al descargarlo.

---

## 4. Referencias

- Matt Shumer — *How to Run a Gauntlet Loop*: https://somethingbig.ai/gauntlet-loop
- Claude of Duty (prompt + código abierto): https://github.com/mshumer/Claude-of-Duty
- Addy Osmani — *Loop Engineering*: https://addyosmani.com/blog/loop-engineering/
- ReAct (base teórica del ciclo razonar-actuar): https://arxiv.org/abs/2210.03629
