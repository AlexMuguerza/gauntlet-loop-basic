# Fase de investigación — {{PROJECT}}

Estás en la **Fase 0 de investigación**. Tu trabajo es estudiar el mercado/ecosistema para este objetivo ANTES de construir nada. **NO escribas código de la app.** Solo producís conocimiento y criterios verificables.

Directorio de trabajo para entregables: `{{RESEARCH_DIR}}`

## Objetivo del proyecto

{{GOAL}}

## Plataforma objetivo

Antes de elegir el stack, decidí la **PLATAFORMA** del producto. Reglas de decisión:

- **Uso móvil evidente** → app para iOS/Android: nativa o cross-platform (Flutter / React Native / Expo). Señales: recordatorios/notificaciones push, GPS/ubicación, uso "en la calle", cámara, offline, check-ins. Ej: seguimiento de mascotas, recordatorios de vacunas y citas, apps de rutina.
- **Contenido / SEO / escritorio / panel de administración / venta online** → web (Next.js, etc.).
- **Ambos usos reales** → PWA o app cross-platform que cubra web + móvil, o web + app complementaria.
- Justificá la decisión en `stack.md` con el **contexto de uso** (qué hará el usuario final) y con lo que muestran los proyectos similares (mirá si sus opiniones vienen de usuarios móviles o de navegador).

No elijas "web" por costumbre: si el objetivo describe una app personal/uso diario, es móvil.

{{PLATFORM_HINT}}

## Stack del proyecto

{{STACK}}

Reglas de stack:
- Lo marcado como **restricción impuesta** es NO NEGOCIABLE: los entregables y verificadores deben respetarlo.
- El resto de componentes (framework de UI, base de datos, ORM, hosting, librerías, herramientas de test) los **decidís vos** en `stack.md`, justificando con la evidencia de la investigación (qué usan los proyectos similares y qué encaja con el objetivo).
- El stack DEBE ser coherente con la plataforma decidida arriba: app móvil → Flutter/React Native/Expo (nunca Next.js); web → Next.js/Vite/otros.

## Tareas

1. Buscá **5-15 proyectos/productos/apps similares** que ya existan (web search, repos, catálogos de apps). Para cada uno: qué hace, fortalezas, debilidades y stack si se puede saber.
2. Recopilá **opiniones reales de usuarios** de esos productos (reddit, Hacker News, reseñas de app stores / Google Play, foros, X). Anotá las **quejas recurrentes** y los **elogios recurrentes**, con fuentes.
3. **Compará**: qué cubre lo que ya existe vs. lo que se quiere lograr. Señalá brechas, riesgos y decisiones de diseño que la evidencia de usuarios respalda.

## Entregables (escribí archivos, no respondas en el chat)

- `{{RESEARCH_DIR}}/report.md` — análisis completo: proyectos similares, opiniones con citas breves y fuentes, comparativa, brechas y riesgos.
- `{{RESEARCH_DIR}}/bar.md` — la **BARRA DE CALIDAD derivada**: criterios concretos y verificables que el producto debe cumplir. Prioridad alta a **evitar las quejas recurrentes** de los usuarios (ej. si critican onboarding confuso, un criterio es "un usuario nuevo completa el alta en X pasos"). Debe ser inspeccionable.
- `{{BAR_DIR}}/referencias.md` — referencia **inspeccionable** para el crítico, escrita en la carpeta `bar/`: criterios de la barra + ejemplos concretos (listas de features de las apps similares, capturas/URLs de referencia, flujos esperados, casos de uso). El crítico comparará el producto contra esto.
- `{{RESEARCH_DIR}}/stack.md` — el **STACK DECIDIDO**: empieza con una línea `Plataforma: ...` (móvil/web/ambos, con justificación breve), seguida de los componentes elegidos (lenguaje, framework, base de datos, ORM, hosting, herramientas de test) con justificación por componente. Respetá las restricciones impuestas si las hay.
- `{{RESEARCH_DIR}}/verifiers.json` — verificaciones automáticas propuestas, con este formato EXACTO (JSON válido, nada más en el archivo):

```json
{"verifiers":[{"name":"build","cmd":"npm run build"},{"name":"tests","cmd":"npm test"}]}
```

Reglas para `verifiers.json`:
- Solo comandos que funcionen con el **stack y la plataforma decididos en `stack.md`** (ej. móvil: `flutter analyze`, `flutter test`, `npx expo export`; web: `tsc`, `npm run build`, `npm test`; API: `curl`/smoke tests, `migrate`, etc.).
- Preferí los checks de mayor valor: que compile, tests pasen, endpoints respondan, y los criterios de UX/calidad que los usuarios criticaron en la investigación.
- Proponé entre 3 y 10 checks. Cada `cmd` se ejecutará con shell en la raíz del proyecto.

- `{{RESEARCH_DIR}}/plan.json` — el **PLAN DE CONSTRUCCIÓN POR INCREMENTOS**: dividí el objetivo completo en tareas PEQUEÑAS, cada una pensada para caber en UNA sola wave (una ronda del loop). Formato EXACTO (JSON válido, nada más en el archivo):

```json
{
  "plan": [
    {
      "id": "1",
      "tarea": "Esqueleto que corre con navegación a las pantallas base",
      "alcance": "Solo estructura, routing y layout base. Sin datos reales, sin estilos finales.",
      "verificadores": ["flutter analyze", "flutter test"],
      "dependencias": [],
      "orden": 1
    },
    {
      "id": "2",
      "tarea": "Modelo de datos y persistencia local",
      "alcance": "Esquema, migraciones y repositorio. Sin UI conectada todavía.",
      "verificadores": ["flutter test"],
      "dependencias": ["1"],
      "orden": 2
    }
  ]
}
```

Reglas para `plan.json`:
- **Cada tarea debe caber en UNA wave**: si una tarea parece grande para una ronda, dividila más. Un producto de tamaño medio = 3 a 8 tareas.
- `id`: identificador corto y único. `tarea`: qué se construye. `alcance`: límites de la tarea (qué incluye y qué NO, para que el builder no se desborde).
- `verificadores`: 1 a 4 comandos que comprueben la tarea sola (pueden repetir comandos de verifiers.json o ser más finos). `[]` si la tarea no tiene check automático (se asume hecha tras su ronda; el gate real es verifiers.json).
- `dependencias`: ids de tareas que deben estar completas antes. `orden`: secuencia de ejecución.
- La última tarea debe dejar el producto completo; el proyecto queda EXITO solo cuando las tareas estén hechas Y `verifiers.json` pase entero.
- Los comandos se ejecutan con shell en la raíz del proyecto.

## Límites

- No modifiques nada fuera de `{{RESEARCH_DIR}}` y `{{BAR_DIR}}`.
- No escribas código de la app, no gastes dinero, no uses credenciales, no contactes personas.
