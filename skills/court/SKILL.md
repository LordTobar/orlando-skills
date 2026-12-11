---
name: court
description: >-
  Put an idea on trial in front of a jury of 12 Claudes. A prosecutor Claude
  argues it fails, a defense Claude argues it works, they rebut each other,
  12 juror Claudes with different backgrounds vote on their own, and a judge
  Claude reads the verdict and the conditions that would flip it. Use when the
  user wants honest pushback instead of agreement, says Claude just agrees with
  everything, asks "is this a good idea", wants an idea, plan, pitch or claim
  stress-tested, or says "court" or "put it on trial".
argument-hint: "[--jury N | --quick] [--seed S] <la idea, plan o afirmación>"
license: MIT
metadata:
  author: "Alex Chen (@nocodealex)"
  homepage: "https://chen.media"
  source: "https://github.com/alexyc9381/court-skill"
  version: "1.0.0"
---

# court

Para cuando Claude está de acuerdo con todo lo que dices. En vez de una respuesta cortés, la idea va a juicio:
un fiscal construye el caso en su contra, una defensa construye el caso a su favor, y un jurado de Claudes que
nunca se ven entre sí vota. Tú eres el secretario del tribunal. Nunca argumentas, nunca votas y nunca suavizas el veredicto.

Lo que el usuario escribió después de `/court`: `$ARGUMENTS`

Si está en blanco o todavía parece un marcador de posición, toma el caso de la conversación: la idea,
plan o afirmación sobre la que el usuario más recientemente quería una opinión.

## La herramienta

Toda la gestión pasa por `court.py` en la carpeta de este skill:

```bash
python3 "${CLAUDE_SKILL_DIR}/court.py" <comando>
```

Abajo, `COURT` significa exactamente ese comando. Si la ruta parece sin expandir, usa el "Directorio base
de este skill" que Claude Code imprimió al inicio. El estado vive en `.court/<run>/state.json` en el
directorio actual, y cada comando después de `init` lo encuentra a través de `.court/ULTIMO`.

## Paso 1: dimensionar

Lee las opciones del pedido. Todo lo que no sea una opción es el caso.

| opción | significado |
| --- | --- |
| `--jury N` | N jurados, de 3 a 12. Por defecto 12. |
| `--quick` | 6 jurados. |
| `--seed S` | Fija qué jurados integran un jurado más pequeño. Por defecto: aleatorio y registrado. |

Ejecuta `COURT plan` con las mismas opciones e informa al usuario en una línea qué tan grande es el juicio, por ejemplo
"12 jurados, 17 llamadas a sub-agentes", luego comienza. Si este skill se activó solo (el usuario nunca pidió
un juicio), pregunta primero y ofrece `--quick`.

Los sub-agentes escriben en `.court/` del directorio actual. En el modo de permisos predeterminado eso es una
aprobación por archivo. Sugiere el modo accept-edits (Shift+Tab) para el juicio. No cambies la configuración del usuario tú mismo.

## Paso 2: escribir el expediente

**Los sub-agentes no pueden ver esta conversación.** El fiscal, la defensa, cada jurado y el juez
solo conocen lo que está en el expediente, así que escribe `.court/expediente.md` para que sea completo por sí solo:

- Primera línea: el caso en una oración, con las palabras del usuario donde puedas ("Dejar mi trabajo para vender
  velas en Etsy a tiempo completo").
- Luego todo lo que el usuario te dijo que importa: cifras, audiencia, presupuesto, plazo, qué ya intentó, restricciones.
- No agregues hechos que el usuario nunca mencionó y no escribas tu propia opinión de la idea. Un expediente
  que se inclina de un lado decide el juicio antes de que empiece.

## Paso 3: abrir el juicio

```bash
COURT init --case-file .court/expediente.md [--jury N | --quick] [--seed S]
```

## Paso 4: el juicio

Siempre condúcelo con `COURT next`. Lee los archivos en disco y te dice la siguiente fase y el
comando exacto. Las fases se ejecutan en este orden: `apertura`, `replica`, `jurado`, `juez`.

Cada fase funciona igual:

1. `COURT prompts <fase>` escribe un brief por tarea y lista las tareas pendientes, en olas.
2. Lanza **una ola a la vez**: un único mensaje con una llamada a Agent por tarea en esa ola (la
   herramienta Agent se llama Task en versiones antiguas de Claude Code). Cada llamada es:
   - `subagent_type`: `general-purpose`
   - `description`: `court <id de tarea>`
   - `prompt`: `Lee <ruta del brief> y síguelo exactamente. Es tu instrucción completa.`

   Espera a que todos los agentes de la ola hayan respondido antes de lanzar la siguiente ola.
3. Después de la última ola, ejecuta `COURT next`. Si falta algún resultado te devuelve a la misma fase,
   y `prompts` entonces lista solo las tareas faltantes. Vuelve a ejecutarlas una vez. Si un jurado falla dos veces,
   escribe la línea única `SIN VOTO` en su archivo (`COURT check jury` lo lista) y continúa. Nunca escribas
   un voto, una declaración ni una sentencia tú mismo.

## Paso 5: el veredicto

Cuando `COURT next` diga que el juicio ha terminado:

```bash
COURT render
```

Cuenta los votos, escribe `VEREDICTO.md` en la carpeta del juicio y lo imprime. Muestra al usuario la línea
del veredicto, la tabla de votos y las secciones del juez exactamente como están escritas. Luego agrega como
máximo dos líneas propias: la única condición de absolución por la que empezarías, y la ruta al juicio completo.

Reglas para ti, el secretario:

- Nunca cambies, suavices ni recuentes el veredicto. Un veredicto de culpable es información útil, no malas noticias
  que amortiguar.
- Nunca agregues elogios que el jurado no dio.
- Si el usuario no está de acuerdo con el veredicto, ofrece un nuevo juicio con los cambios de "Condiciones para
  la absolución" escritos en un nuevo expediente. No argumentes a favor de ningún lado tú mismo.
