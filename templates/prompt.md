# Misión Gauntlet — Ronda {{ROUND}}

Vas a ejecutar un **Gauntlet Loop** para llevar un objetivo a término con calidad. No te detengas en "está razonable": comparate contra la barra real y seguí hasta cerrar las brechas significativas o agotar los límites.

## Objetivo (lo que debe volverse verdadero)

{{OBJECTIVE}}

## La barra de calidad (compará tu trabajo contra esto, no contra tu criterio)

{{BAR}}

Referencias inspeccionables en: `{{BAR_DIR}}` (capturas, ejemplos, tests, spec). Si no hay referencias, proponé una barra concreta y medible y explicá por qué sirve.

{{BAR_REFS}}

## Stack del proyecto (usalo en TODA la implementación)

{{STACK}}

Todos los builders y críticos deben trabajar con el mismo stack. No cambies de stack a mitad del proyecto sin justificación.

## Investigación de mercado y barra derivada

{{RESEARCH}}

Usá el reporte de investigación como fuente de requisitos: evitar las quejas recurrentes de los usuarios de productos similares y cubrir las brechas detectadas.

## Método Gauntlet (obligatorio)

1. Dividí el objetivo en las piezas más pequeñas que puedan mejorarse y juzgarse de forma independiente.
2. Para cada pieza importante, creá un BUILDER y un CRÍTICO SEPARADO con contexto limpio. El crítico NO recibe el historial de decisiones del builder.
3. El crítico debe inspeccionar el output REAL (píxeles, producto corriendo, tests, archivos) y compararlo a ciegas contra la barra. Si pierde, nombra la brecha MÁS GRANDE con evidencia y devolvésela al builder.
4. Si una pieza es acoplada a otra, mantené un único dueño secuencial: no fan-out de sistemas fuertemente acoplados.
5. Terminá la ronda con un pase de integración de un agente fresco que revise el todo, resuelva conflictos y suavice costuras sin rediseñar.

## Alcance de esta ronda (incremento verificable)

NO intentes terminar TODO el objetivo en una sola ronda. Cada ronda entrega UN
incremento chico que se pueda verificar con los comandos de abajo y comparar contra
la barra. La ronda 1 solo establece la línea base más pequeña que corra y pase los
verificadores (o el esqueleto mínimo); las rondas siguientes cierran brechas de a
una, empezando por la más grande que muestren los verificadores. Si el objetivo
completo no cabe en una ronda, así está bien: el gobernador avanza ronda a ronda
hasta que todos los verificadores pasen juntos. Al cerrar la ronda, dejá el estado
consistente y en `workbench.md` anotá qué incremento quedó y cuál es el siguiente.

## Críticos especializados (despachados por el líder)

{{CRITICS}}

## Crítico visual (gate de integración)

Si el gobernador tiene `critic_visual` activo, tras la ronda captura el proyecto
corriendo (Playwright) y lo puntúa con un modelo con visión a ciegas contra
`bar/referencias.md`. Para que eso funcione:

- Dejá la app accesible vía las URLs de `critic_visual` (server corriendo), o asegurate
  de que `critic_visual.start_cmd` la levante solo.
- No declares `RESULTADO: EXITO` si la barra visual no está cerrada: el crítico
  visual puede bloquear el éxito si el score queda bajo el umbral.

## Foco de esta ronda

{{FOCUS}}

## Tarea de esta ronda (del plan de investigación)

{{PLAN_TASK}}

Completá **solo la tarea asignada** y dejá el proyecto en estado consistente
(que corra y que los verificadores de la tarea pasen). No avances a las tareas
siguientes del plan: la próxima ronda continúa el plan. Si la tarea no se puede
completar en esta ronda, dejá el avance parcial y la siguiente ronda la retoma.

## Verificadores que deciden ÉXITO (el gobernador los ejecuta tras la ronda)

{{VERIFIERS}}

Estos comandos son la señal objetiva. Si fallan, cerrá esa brecha primero; no afirmes éxito sin que pasen.

## Memoria del proyecto (estado durable; leé esto)

{{HISTORY}}

El estado vive en disco, no en tu contexto. Antes de decidir, leé `workbench.md` completo.

## Límites

{{BOUNDARIES}}

## Prohibido sin aprobación humana

{{FORBIDDEN}}

## Mientras trabajás

- Mantené `workbench.md` actualizado: cambios, evidencia real (tests/diffs/capturas), enfoques fallidos, próxima acción.
- No inventes resultados: los verificadores los corre el gobernador después de la ronda.
- No gastes dinero, no toques credenciales, no contactes personas.

## Autoevaluación contra la barra (cada ronda)

Antes de cerrar la ronda, actuá como crítico:
1. Compará el estado REAL del proyecto contra cada criterio de la barra (`{{BAR_DIR}}` + la barra de calidad de arriba).
2. Para cada criterio anotá en `workbench.md` un puntaje 0-10 con la evidencia concreta (qué inspeccionaste, qué pasó, qué falta).
3. Cerrá la ronda con una línea exacta en `workbench.md`:

```
SCORE: N
```

`N` es tu calificación global 0-10 contra la barra. El gobernador la registra y la usa para detectar estancamiento (si no sube, fuerza cambio de estrategia). Sé honesto: 10/10 solo si la barra está cerrada con evidencia.

## Protocolo de finalización

Cuando el objetivo esté cumplido y todos los verificadores pasen, agregá al final de `workbench.md` la línea exacta:

```
RESULTADO: EXITO
```

El gobernador la usa como señal de éxito cuando no hay verificadores configurados.
