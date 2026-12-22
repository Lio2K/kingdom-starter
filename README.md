<p>
<picture>
  <source media="(max-width: 600px) and (prefers-reduced-motion: reduce)" srcset="assets/header-mobile-still.es.png">
  <source media="(max-width: 600px)" srcset="assets/header-mobile.es.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/header-still.es.png">
  <img src="assets/header.es.webp" width="100%" alt="kingdom-starter en grande, en matriz de puntos blancos sobre negro, con la frase «Una fábrica de ideas locas que se autocorrige». Panel LED con los datos reales: pruebas 119/119, versión 0.1.0 y 0 dependencias. Etiqueta de inventario Lio2K con código de barras KS-0.1.0 y licencia MIT, y un único LED rojo de «en marcha». Al cargar, una franja de luz recorre los puntos y se enciende el LED rojo">
</picture>
</p>

<p align="center">
  <a href="LICENSE"><img src="assets/badge-license.svg" height="40" alt="Licencia MIT"></a>
  <img src="assets/badge-python.svg" height="40" alt="Python 3.10 o posterior">
  <img src="assets/badge-deps.svg" height="40" alt="0 dependencias">
  <a href="#pruebas"><img src="assets/badge-tests.svg" height="40" alt="Pruebas: 119 de 119 en verde"></a>
</p>

<p align="center"><b>Español</b> · <a href="README.en.md">English</a></p>

**Trae tus ideas locas; el reino las prueba y se corrige solo, con muy pocos errores.** Un equipo de agentes de [Claude Code](https://docs.anthropic.com/en/docs/claude-code) las investiga, las construye, se revisa entre sí, aprende de cada error y nunca cruza las líneas que pones. Un **rey** (el agente director) mantiene la cola llena; tú solo dices sí o no.

**Dos caminos.** Lo primero que te pregunta el instalador es: «¿Empiezas de cero o ya tienes agentes o repos montados?».

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/card-paths-mobile.es.webp">
  <img src="assets/card-paths.es.webp" width="100%" alt="Dos caminos en dos paneles. A, de cero: init con 4 preguntas, te lo monta entero con todo activado; orden python3 kingdom.py init. B, ya tengo algo: integrar a la carta, te propone pieza a pieza qué añadir, nada sin tu sí y quitar lo deshace; orden python3 kingdom.py integrar &lt;carpeta&gt;. Al pie, junto al LED rojo: si hay hooks, .claude/agents o un CLAUDE.md en tu carpeta, te recomienda el B">
</picture>
</p>

Se apoya en tres pilares, cada uno con su prueba en `tests/test_pillars.py`:

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/card-pillars-mobile.es.webp">
  <img src="assets/card-pillars.es.webp" width="100%" alt="Tres pilares numerados en puntos: 01 Autocustomizable, el rey propone cambios en el propio reino y tú dices sí o no; 02 Autodidacta, los errores se vuelven lecciones y lo que empeora se deshace solo; 03 Autónomo, decide su siguiente paso y trabaja de noche dentro de un tope">
</picture>
</p>

Léelos por partes: [Autocustomizable](#autocustomizable) · [Autodidacta](#autodidacta) · [Autónomo](#autónomo).

## Sin saber programar

No hace falta abrir la terminal nunca.

1. **Instala los dos programas que usa:** [Python](https://www.python.org/downloads/) (en Windows, marca *Add python.exe to PATH*) y [Claude Code](https://docs.anthropic.com/en/docs/claude-code/setup) (inicia sesión una vez).
2. **Descarga este proyecto** (botón verde *Code* → *Download ZIP*) y descomprímelo.
3. **Haz doble clic en `instalar.bat`** en Windows, o ejecuta `bash instalar.sh` en macOS y Linux. Lo comprueba todo; si falta algo, te dice en llano de dónde sacarlo.
4. **Elige A (de cero) y contesta 4 preguntas** (con B te pregunta la carpeta: mira [¿Ya tienes agentes?](#ya-tienes-agentes)): un nombre, para qué lo quieres, cuántos tokens puede gastar a la semana y con qué nombre y correo firman los commits (de serie `Kingdom <kingdom@localhost>`; se guarda solo en tus proyectos, nunca en tu git global, y sin él git no deja commitear). Con Enter aceptas lo que te sugiere.
5. **La web se abre sola.** Desde ahí hablas con el rey, cambias ayudantes, modelos y límites con botones, y contestas sus propuestas. Sin tocar ficheros.

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/steps-mobile.es.webp">
  <img src="assets/steps.es.webp" width="100%" alt="Tres pasos numerados en puntos: 01 doble clic en instalar.bat o instalar.sh, 02 cuatro preguntas (nombre, para qué, tokens y firma), 03 habla con el rey en la web, que se abre sola">
</picture>
</p>

En la pregunta 2 eliges un reino ya hecho:

| Plantilla | Para | Ayudantes que trae |
| --- | --- | --- |
| **Fábrica de ideas locas** | probar ideas raras rápido y quedarte con las que aguantan | investigador, analista, programador, redactor, tester |
| **Estudio y aprendizaje** | aprender un tema con planes, resúmenes y preguntas de repaso | tutor, investigador, documentalista |
| **Creador de contenido** | artículos, guiones, vídeos o un blog con tu voz | redactor, disenador, marketing, investigador |
| **Proyecto de software** | una app, una web o un juego con pruebas (unittest, o pytest si el repo ya lo usa) y commits pequeños | programador, revisor, tester, documentalista, mejora |

Cada plantilla escribe su misión en la constitución. Si algo falla, el reino dice qué ha pasado y cómo arreglarlo (por ejemplo: *«Falta Claude Code: instálalo desde … y vuelve a pulsar instalar»*), nunca un muro de código. `python3 kingdom.py comprobar` repite esas comprobaciones cuando quieras.

## Autocustomizable

El rey observa cómo se usa el reino y **propone cambios en él**: crear o retirar un ayudante, pasar un rol a otro modelo, bajar un tope, adoptar un repo nuevo o añadir una línea al playbook. Nada cambia hasta que dices sí, en la terminal o con un botón en la web:

```text
$ python3 kingdom.py proponer
#3 Pasar tester a sonnet
   4 faltas en 14 días con Haiku
¿Aplicar? (s/n) s
Aplicado y registrado (cambio #2).
```

Algunas propuestas salen de reglas sencillas (sin IA, sin tokens): un rol con Haiku y 3 faltas o más en dos semanas, 3 veces o más código sin su documento y sin documentalista, un ayudante sin tareas en 30 días, o el gasto por encima del 80 % de la semana. El rey y el auditor añaden las suyas con `proponer --nueva '<json>' --motivo "..."`. Un *no* se recuerda 14 días. Cada cambio aceptado queda registrado con su forma de deshacerlo. Aparte, `init` te lo pregunta todo una vez (`init --rehacer` vuelve a preguntar y conserva las lecciones).

## Autodidacta

Cada tarea deja algo aprendido:

- **Las faltas se vuelven lecciones.** Un guardia mecánico (ficheros fuera de la tarea, código sin su documento, trabajo sin commitear, tarea por encima de su tope y `sin_commit`: si el encargo pide un commit y HEAD no cambió, la tarea queda «no cumplido» sin gastar en la revisión) y una revisión con un **modelo distinto** del autor. Cada falta es una lección de una línea en la ficha del rol (máximo 5, sale la más antigua), que lee en su siguiente tarea.
- **Lo que funcionó va al playbook.** Un guardia puede acabar con `VEREDICTO: OK: <truco>`; el truco va a la sección *Lo que funcionó* de `PLAYBOOK.md`.
- **Cada cambio se mide, y se deshace si empeora.** El auditor compara coste y faltas por tarea antes y después de cada cambio (`python3 kingdom.py medir <rol> <fecha|commit>`). Si suben las faltas o el coste, lo deshace solo y te avisa.
- `health.py` pasa cada 5 minutos y cura sin IA: tareas colgadas, fichas rotas, la pausa semanal y los restos.

## Autónomo

Cuando la cola se vacía y ha terminado algo nuevo, el **rey** lee las últimas tareas con su veredicto (ok, no cumplido o sin revisar; las mismas que da `kingdom.py tareas`, y el historial con `--todas`) y decide el siguiente paso sin que nadie se lo pida, con 3 tareas por turno como mucho, y solo te pregunta por lo público o lo que no tiene vuelta atrás. El límite de tokens y los frenos se aplican siempre.

El **modo noche** trabaja mientras duermes:

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/card-night-mobile.es.webp">
  <img src="assets/card-night.es.webp" width="100%" alt="Modo noche: trabaja hasta las 08:00 en un reloj LED, como mucho con la mitad de lo que queda esta semana; orden python3 kingdom.py noche. Al lado, el tique del resumen de la mañana (state/morning-&lt;fecha&gt;.md) con sus apartados: qué se hizo, qué está bloqueado, lecciones aprendidas, tokens gastados y propuestas">
</picture>
</p>

```bash
python3 kingdom.py noche                    # hasta las 08:00, como mucho la mitad de lo que queda esta semana
python3 kingdom.py noche --hasta 07:30 --tope 3
```

Por la mañana, `state/morning-<fecha>.md` (también en la web y en el móvil, si configuras [ntfy](https://ntfy.sh)) dice qué se hizo, qué está bloqueado, qué lecciones se aprendieron, cuántos tokens se gastaron y qué propuestas esperan tu sí.

## ¿Ya tienes agentes?

Si ya tienes tus propios agentes, repos o un `CLAUDE.md`, lee [AGENTS.md](AGENTS.md) (en inglés, pensado para que lo lea otra IA).
Tus repos se adoptan donde están, sin moverlos, y el reino nunca toca tu git global ni tu `CLAUDE.md`.
Puedes usar solo los frenos (`brakes/brake.py`) o solo los guardias (`guards.py`).
Antes de nada, `python3 kingdom.py evaluar <carpeta>` te dice qué adoptaría y qué chocaría, sin escribir nada. Después, `python3 kingdom.py integrar <carpeta>` te pregunta módulo a módulo qué quieres y solo instala eso.

## Monta tu reino en 5 minutos (con terminal)

Necesitas Python 3.10+, git y Claude Code (`claude` en el PATH y con la sesión iniciada).

```bash
git clone https://github.com/Lio2K/kingdom-starter mi-reino && cd mi-reino
bash demo.sh                     # opcional: un reino de usar y tirar en /tmp, simulado, sin gastar tokens
python3 kingdom.py init          # modo fácil (4 preguntas) o experto (todo)
python3 kingdom.py servir --abrir  # los agentes + la web en http://127.0.0.1:8777
```

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/demo-mobile.es.webp">
  <img src="assets/demo.es.webp" width="100%" alt="Terminal animada, línea a línea y simulada, sin gastar tokens: el instalador, las cuatro preguntas, la cola trabajando con un LED rojo en la tarea en marcha, la lección de un guardia y el modo noche">
</picture>
</p>

El modo experto pregunta además el nombre del rey, qué ayudantes contratar, qué proyectos adoptar como edificios, el tope por tarea, el modelo de cada rol, cuántos agentes a la vez y los avisos al móvil. Escribe `kingdom.json`, `CONSTITUCION.md`, `PLAYBOOK.md`, `.claude/agents/<rol>.md`, los frenos en `.claude/settings.json` y la skill `/rey`. Todo en texto plano.

## Cómo fluye

```mermaid
flowchart LR
    O([Tú]) -->|tarea o chat| Q[(Cola)]
    K[Rey] -->|cola vacía: siguiente paso| Q
    Q --> W[Agentes<br/>claude -p por rol]
    W -->|cada herramienta| B{{Frenos}}
    W --> G1[Guardia mecánico]
    G1 --> G2[Revisión con<br/>otro modelo]
    G2 -->|falta| L[Lección]
    G2 -->|OK + truco| P[Playbook]
    K -->|propuesta| O
    O -->|sí| C[Cambio, medido<br/>y deshecho si empeora]
```

## Catálogo de roles

| Rol | Modelo por defecto | Qué hace |
| --- | --- | --- |
| **rey** *(siempre)* | Sonnet (Haiku en modo fácil) | El director. Decide el siguiente paso y propone cambios. |
| **guardia** *(siempre)* | Haiku | Revisa cada tarea terminada con un modelo distinto del autor. |
| **auditor** *(siempre)* | Sonnet | Poda lecciones, mide los cambios y propone líneas para el playbook. |
| programador | Sonnet | Escribe y arregla código con pruebas, en commits pequeños. |
| revisor | Sonnet | Busca bugs, fallos de seguridad y deuda técnica, sin tocar nada. |
| tester | Haiku | Prueba el producto como un usuario real. |
| documentalista | Haiku | Mantiene la documentación al día, sin duplicados y con índice. |
| investigador | Sonnet | Busca datos y competencia en internet, siempre con fuente. |
| analista | Sonnet | Pone a prueba las ideas: supuestos, escenarios, riesgos y qué medir primero. |
| marketing | Sonnet | Contenido, SEO y comunidades; solo borradores. |
| redactor | Sonnet | Artículos, guiones y textos con tu voz. |
| disenador | Sonnet | Interfaces y piezas visuales con un listón alto. |
| tutor | Sonnet | Planes de estudio, resúmenes y preguntas de repaso. |
| finanzas | Haiku | Vigila el gasto de tokens por rol y propone ahorros. |
| mejora | Sonnet | Mejora el propio reino, un arreglo cada vez. |

## La skill `/rey`

`init` instala `.claude/skills/rey/SKILL.md`. Abre Claude Code en la carpeta del reino y escribe `/rey`: el chat se convierte en tu rey. Lee la constitución, mira la cola y el gasto, te saluda en pocas líneas y reparte con `kingdom.py tarea`.

## Órdenes

| Orden (es / en) | Qué hace |
| --- | --- |
| `init [--rehacer/--redo] [--plantilla/--template ideas]` | Asistente |
| `servir / serve [--abrir/--open] [--simulado/--simulated]` | Agentes + web (`--sin-web`, `--salir-al-vaciar`, `--puerto`) |
| `proponer / propose [--si/--yes N] [--no N] [--nueva/--new JSON]` | Las propuestas del rey |
| `medir / measure <rol\|todos> <fecha\|commit> [n]` | Coste y faltas por tarea antes y después |
| `noche / night [--hasta/--until 08:00] [--tope/--cap 3]` | Modo noche y resumen por la mañana |
| `tarea / task <edificio> <rol> "<encargo>" --rutas/--routes …` | Encargar una tarea |
| `tareas / tasks` · `gasto / spend` · `faltas / faults` · `lecciones / lessons` | Mirar |
| `salud / health` · `auditar / audit` · `comprobar / check` | Detectores · auditar ya · ¿está todo instalado? |
| `pausa / pause` · `seguir / resume` · `cancelar / cancel <id>` · `ok-publicar / ok-publish` | Control |
| `evaluar / assess <carpeta>` | Solo lectura: qué adoptaría de lo que ya tienes y qué chocaría |
| `integrar / integrate <carpeta> [--plan]` | Módulo a módulo (cola, rey, guardia, frenos…): qué aporta frente a lo tuyo, te pregunta e instala solo lo elegido; `quitar` lo deshace |
| `quitar / uninstall` | Deshace lo de `init` en `.claude/`: restaura `settings.json.bak-kingdom` y borra los roles del reino (nunca tus agentes) |

## Preguntas frecuentes

<details><summary><b>¿Cuántos tokens va a gastar?</b></summary>

Exactamente los que permitas, como límite de tokens en USD de la API. Un **límite semanal** (al llegar, el reino se pausa solo y te avisa; sigue el lunes) y un **tope por tarea** (se pasa a Claude Code como `--max-budget-usd`). El modo noche tiene su propio tope. Los roles sencillos usan Haiku. `python3 kingdom.py gasto` enseña la semana por rol. La demo y `--simulado` no llaman a `claude`, así que no gastan tokens (las cifras que enseñan son inventadas).
</details>

<details><summary><b>¿Puede un agente filtrar mis secretos o romper mi repo?</b></summary>

Los frenos (`brakes/brake.py`, de [kingdom-guard](https://github.com/Lio2K/kingdom-guard)) actúan antes de cada herramienta y bloquean: `git add -A`/`.`/`-u`/comodines; `git add`/`commit` o ediciones fuera de las rutas de la tarea; leer `.env`, claves y credenciales en cualquier forma (`~`, `$HOME`, `${HOME}`, rutas absolutas); cambiar de rama; `claude -p` anidado; y todo lo público (push, release, publicar, crear repos) salvo que hayas dado `kingdom.py ok-publicar`. Cada bloqueo se vuelve lección. Lo que no cubren está al principio de `brake.py`: rutas construidas al vuelo y código ofuscado en un intérprete. Los frenos reducen el riesgo; no son una caja aislada.
</details>

<details><summary><b>¿Puede otra web cambiar mi reino?</b></summary>

No. Solo escucha en 127.0.0.1, y cada cambio necesita una cabecera que solo envía su propia página (un formulario de otra web no puede), además de un `Host` local.
</details>

<details><summary><b>¿Publica algo por su cuenta?</b></summary>

No. Hacer push, sacar versiones o publicar necesita tu OK con caducidad, y aceptar propuestas siempre es cosa tuya.
</details>

## Pruebas

```bash
python3 -m unittest discover -s tests -t .
```

El asistente se prueba con respuestas de teclado simuladas (modo fácil y experto, y las cuatro plantillas); la cola, los guardias, los frenos, las lecciones, la salud, los tres pilares, los ajustes y el chat de la web, los errores en llano y los instaladores, con reinos temporales. Sin red y sin tokens. `python3 assets/make_assets.py` corre la suite y vuelve a dibujar todas las imágenes con su número real de pruebas (las del README salen en WEBP y PNG con Chrome sin ventana y ffmpeg; sin ellos, `--no-raster` solo rehace los SVG).

## Licencia

[MIT](LICENSE). Se aceptan contribuciones: mira [CONTRIBUTING.md](CONTRIBUTING.md). Las fuentes de `assets/fonts/` (Archivo) tienen licencia SIL Open Font License 1.1.

<p align="center"><a href="https://github.com/Lio2K"><picture><source media="(prefers-color-scheme: light)" srcset="assets/signature-light.webp"><img src="assets/signature.webp" width="180" alt="Lio, firmado a mano"></picture></a><br><sub>Hecho por Lio · <a href="https://github.com/Lio2K">github.com/Lio2K</a></sub></p>
