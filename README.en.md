<p>
<picture>
  <source media="(max-width: 600px) and (prefers-reduced-motion: reduce)" srcset="assets/header-mobile-still.png">
  <source media="(max-width: 600px)" srcset="assets/header-mobile.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/header-still.png">
  <img src="assets/header.webp" width="100%" alt="kingdom-starter, large, in white dot matrix on black, with the line «A crazy-ideas factory that corrects itself». LED panel with the real figures: tests 119/119, version 0.1.0 and 0 dependencies. A Lio2K inventory label with a KS-0.1.0 barcode and the MIT license, and a single red «running» LED. On load, a band of light sweeps the dots and the red LED switches on">
</picture>
</p>

<p align="center">
  <a href="LICENSE"><img src="assets/badge-license.svg" height="40" alt="MIT license"></a>
  <img src="assets/badge-python.svg" height="40" alt="Python 3.10 or newer">
  <img src="assets/badge-deps.svg" height="40" alt="Zero dependencies">
  <a href="#tests"><img src="assets/badge-tests.svg" height="40" alt="Tests: 119 of 119 passing"></a>
</p>

<p align="center"><a href="README.md">Español</a> · <b>English</b></p>

**Bring your crazy ideas; the kingdom tries them and corrects itself, with very few mistakes.** A team of [Claude Code](https://docs.anthropic.com/en/docs/claude-code) agents researches them, builds them, reviews each other, learns from every mistake and never crosses the lines you set. A **king** (the director agent) keeps the queue full; you only say yes or no.

**Two paths.** The first thing the installer asks is: "Starting from scratch, or do you already have agents or repos set up?".

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/card-paths-mobile.webp">
  <img src="assets/card-paths.webp" width="100%" alt="Two paths in two panels. A, from scratch: init with 4 questions, it builds the whole thing, all switched on; command python3 kingdom.py init. B, I have a setup: integrate à la carte, it proposes what to add piece by piece, nothing without your yes and uninstall undoes it; command python3 kingdom.py integrate &lt;folder&gt;. At the foot, next to the red LED: hooks, .claude/agents or a CLAUDE.md in your folder? It recommends B">
</picture>
</p>

It rests on three pillars, each with its own test in `tests/test_pillars.py`:

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/card-pillars-mobile.webp">
  <img src="assets/card-pillars.webp" width="100%" alt="Three pillars numbered in dots: 01 Self-customizing, the king proposes changes to the kingdom itself and you say yes or no; 02 Self-teaching, mistakes become lessons and whatever gets worse is undone by itself; 03 Autonomous, it picks its next step and works at night within a token cap">
</picture>
</p>

Read them one by one: [Self-customizing](#self-customizing) · [Self-teaching](#self-teaching) · [Autonomous](#autonomous).

## No coding needed

You never have to open a terminal.

1. **Install the two programs it uses:** [Python](https://www.python.org/downloads/) (tick *Add python.exe to PATH* on Windows) and [Claude Code](https://docs.anthropic.com/en/docs/claude-code/setup) (log in once).
2. **Download this project** (green *Code* button → *Download ZIP*) and unzip it.
3. **Double click `instalar.bat`** on Windows, or run `bash instalar.sh` on macOS and Linux. It checks everything; if something is missing it tells you, in plain words, where to get it.
4. **Pick A (from scratch) and answer 4 questions** (with B it asks for the folder: see [Already have agents?](#already-have-agents)): a name, what you want it for, how many tokens it may spend per week, and which name and e-mail sign the commits (`Kingdom <kingdom@localhost>` by default; saved in your projects only, never in your global git, and without it git refuses to commit). Press Enter to accept any suggestion.
5. **The web opens by itself.** From there you talk to the king, change helpers, models and limits with buttons, and answer the king's proposals. No files to edit.

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/steps-mobile.webp">
  <img src="assets/steps.webp" width="100%" alt="Three steps numbered in dots: 01 double click instalar.bat or instalar.sh, 02 four questions (name, what for, tokens and signature), 03 talk to the king on the web, which opens by itself">
</picture>
</p>

Pick a ready-made kingdom in question 2:

| Template | For | Helpers it brings |
| --- | --- | --- |
| **Crazy-ideas factory** | trying odd ideas fast and keeping the ones that hold up | researcher, analyst, developer, writer, tester |
| **Study and learning** | learning a subject with plans, summaries and review questions | tutor, researcher, librarian |
| **Content creator** | articles, scripts, videos or a blog in your voice | writer, designer, marketer, researcher |
| **Software project** | an app, a website or a game with tests (unittest, or pytest if the repo already uses it) and small commits | developer, reviewer, tester, librarian, improver |

Each template writes its own mission into the constitution. If something fails, the kingdom says what happened and how to fix it (for example: *"Claude Code is missing: install it from … and run the installer again"*), never a wall of code. `python3 kingdom.py check` runs the same checks any time.

## Self-customizing

The king watches how the kingdom is used and **proposes changes to it**: add or retire a helper, move a role to another model, lower a cap, adopt a new repo, add a line to the playbook. Nothing changes until you say yes, in the terminal or with a button in the web:

```text
$ python3 kingdom.py propose
#3 Move tester to sonnet
   4 faults in 14 days on Haiku
Apply it? (y/n) y
Applied and logged (change #2).
```

Some proposals come from simple rules (no AI, no tokens): a Haiku role with 3+ faults in two weeks, docs forgotten 3+ times with no librarian, a helper idle for 30 days, spend above 80% of the week. The king and the auditor add their own with `propose --new '<json>' --why "..."`. A *no* is remembered for 14 days. Every accepted change is logged with its undo. Besides that, `init` asks you everything once (`init --redo` asks again and keeps the lessons).

## Self-teaching

Every task leaves something learnt:

- **Faults become lessons.** A mechanical guard (files outside the task, code without its doc, work left uncommitted, task over its cap, and `no_commit`: if the brief asks for a commit and HEAD did not move, the task is "not met" without paying for a review) and a review by a **different model** than the author. Each fault is a one-line lesson in that role's file (max 5, oldest out), read on its next run.
- **What worked goes to the playbook.** A guard can end with `VERDICT: OK: <trick>`; the trick lands in the *What worked* section of `PLAYBOOK.md`.
- **Every change is measured, and undone if it got worse.** The auditor compares cost and faults per task before and after each change (`python3 kingdom.py measure <role> <date|commit>`). If faults or cost went up, it undoes the change by itself and tells you.
- `health.py` runs every 5 minutes and cures without AI: stuck tasks, broken role files, the weekly pause, leftovers.

## Autonomous

When the queue empties and something new finished, the **king** reads the latest tasks with their verdict (ok, not met or not reviewed; the same ones `kingdom.py tasks` shows, the whole history with `--all`) and plans the next step without being asked, at most 3 tasks per turn, and only asks you about what is public or cannot be undone. The token limit and the brakes always apply.

**Night mode** works while you sleep:

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/card-night-mobile.webp">
  <img src="assets/card-night.webp" width="100%" alt="Night mode: works until 08:00 on a LED clock, with at most half of what is left of this week; command python3 kingdom.py night. Next to it, the morning summary ticket (state/morning-&lt;date&gt;.md) with its sections: what got done, what is blocked, lessons learned, tokens spent and proposals">
</picture>
</p>

```bash
python3 kingdom.py night                    # until 08:00, at most half of what is left this week
python3 kingdom.py night --until 07:30 --cap 3
```

In the morning, `state/morning-<date>.md` (also in the web and on your phone, if you set up [ntfy](https://ntfy.sh)) says what got done, what is blocked, which lessons were learnt, how many tokens were spent and which proposals wait for your yes.

## Already have agents?

If you already have your own agents, repos or a `CLAUDE.md`, read [AGENTS.md](AGENTS.md) (written for another AI to read).
Your repos are adopted where they are, without moving them, and the kingdom never touches your global git config or your `CLAUDE.md`.
You can use only the brakes (`brakes/brake.py`) or only the guards (`guards.py`).
First, `python3 kingdom.py assess <folder>` tells you what it would adopt and what would clash, writing nothing. Then `python3 kingdom.py integrate <folder>` asks module by module what you want and installs only that.

## Set up in 5 minutes (with a terminal)

You need Python 3.10+, git and Claude Code (`claude` in your PATH, logged in).

```bash
git clone https://github.com/Lio2K/kingdom-starter my-kingdom && cd my-kingdom
bash demo.sh en                 # optional: a throwaway kingdom in /tmp, simulated, zero tokens
python3 kingdom.py init         # easy mode (4 questions) or expert mode (everything)
python3 kingdom.py serve --open # the workers + the web at http://127.0.0.1:8777
```

<p>
<picture>
  <source media="(max-width: 600px)" srcset="assets/demo-mobile.webp">
  <img src="assets/demo.webp" width="100%" alt="Animated terminal, line by line and simulated, no tokens spent: the installer, four questions, the queue at work with a red LED on the running task, a guard's lesson and night mode">
</picture>
</p>

Expert mode also asks the king's name, which helpers to hire, projects to adopt as buildings, the cap per task, the model per role, agents in parallel and phone alerts. It writes `kingdom.json`, `CONSTITUTION.md` (`CONSTITUCION.md` in Spanish), `PLAYBOOK.md`, `.claude/agents/<role>.md`, the brakes in `.claude/settings.json` and the `/rey` skill. All plain text.

## How it flows

```mermaid
flowchart LR
    O([You]) -->|task or chat| Q[(Queue)]
    K[King] -->|queue empty: next step| Q
    Q --> W[Agents<br/>claude -p per role]
    W -->|every tool call| B{{Brakes}}
    W --> G1[Mechanical guard]
    G1 --> G2[Review by<br/>another model]
    G2 -->|fault| L[Lesson]
    G2 -->|OK + trick| P[Playbook]
    K -->|proposal| O
    O -->|yes| C[Change, measured<br/>and undone if worse]
```

## Role catalog

| Role | Default model | What it does |
| --- | --- | --- |
| **king** *(always)* | Sonnet (Haiku in easy mode) | The director. Plans the next step and proposes changes. |
| **guard** *(always)* | Haiku | Reviews every finished task with a different model than its author. |
| **auditor** *(always)* | Sonnet | Prunes lessons, measures changes and proposes playbook lines. |
| developer | Sonnet | Writes and fixes code with tests, in small commits. |
| reviewer | Sonnet | Hunts bugs, security issues and tech debt, read-only. |
| tester | Haiku | Tests the product like a real user. |
| librarian | Haiku | Keeps docs current, deduplicated and indexed. |
| researcher | Sonnet | Searches the web for data and competitors, always cited. |
| analyst | Sonnet | Stress-tests ideas: assumptions, scenarios, risks, what to measure first. |
| marketer | Sonnet | Content, SEO and communities; drafts only. |
| writer | Sonnet | Articles, scripts and copy in your voice. |
| designer | Sonnet | Interfaces and visuals to a high bar. |
| tutor | Sonnet | Study plans, summaries and review questions. |
| finance | Haiku | Watches token spend per role and proposes savings. |
| improver | Sonnet | Improves the kingdom itself, one fix at a time. |

## The `/rey` skill

`init` installs `.claude/skills/rey/SKILL.md`. Open Claude Code in the kingdom folder and type `/rey`: the chat becomes your king. It reads the constitution, looks at the queue and the spend, greets you in a few lines and delegates with `kingdom.py task`.

## Commands

| Command (es / en) | What it does |
| --- | --- |
| `init [--rehacer/--redo] [--plantilla/--template ideas]` | Guided setup |
| `servir / serve [--abrir/--open] [--simulado/--simulated]` | Agents + web (`--no-web`, `--exit-when-idle`, `--port`) |
| `proponer / propose [--si/--yes N] [--no N] [--nueva/--new JSON]` | The king's proposals |
| `medir / measure <role\|all> <date\|commit> [n]` | Cost and faults per task before and after |
| `noche / night [--hasta/--until 08:00] [--tope/--cap 3]` | Night mode and morning summary |
| `tarea / task <building> <role> "<brief>" --rutas/--routes …` | Queue a task |
| `tareas / tasks` · `gasto / spend` · `faltas / faults` · `lecciones / lessons` | Look around |
| `salud / health` · `auditar / audit` · `comprobar / check` | Health detectors · audit now · is everything installed? |
| `pausa / pause` · `seguir / resume` · `cancelar / cancel <id>` · `ok-publicar / ok-publish` | Control |
| `evaluar / assess <folder>` | Read-only: what it would adopt from your setup and what would clash |
| `integrar / integrate <folder> [--plan]` | Module by module (queue, king, guards, brakes…): what each adds to yours, asks, installs only what you pick; `uninstall` undoes it |
| `quitar / uninstall` | Undoes `init` in `.claude/`: restores `settings.json.bak-kingdom` and deletes the kingdom's roles (never your agents) |

## FAQ

<details><summary><b>How many tokens will it use?</b></summary>

Exactly what you allow, as a token limit in API USD. A **weekly limit** (when reached, the kingdom pauses itself and tells you; it resumes on Monday) and a **cap per task** (passed to Claude Code as `--max-budget-usd`). Night mode has its own cap. Simple roles default to Haiku. `python3 kingdom.py spend` shows the week per role. The demo and `--simulated` never call `claude`, so they use no tokens (the numbers they show are made up).
</details>

<details><summary><b>Can an agent leak my secrets or wreck my repo?</b></summary>

The brakes (`brakes/brake.py`, from [kingdom-guard](https://github.com/Lio2K/kingdom-guard)) run before every tool call and block: `git add -A`/`.`/`-u`/globs; `git add`/`commit` or edits outside the task's routes; reading `.env`, keys and credentials in any spelling (`~`, `$HOME`, `${HOME}`, absolute paths); switching branches; nested `claude -p`; and anything public (push, release, publish, repo create) unless you ran `kingdom.py ok-publish`. Every block becomes a lesson. Known gaps are listed at the top of `brake.py`: paths built at runtime and obfuscated code run by an interpreter. Brakes reduce risk; they are not a sandbox.
</details>

<details><summary><b>Can the web be changed by another website?</b></summary>

No. It listens only on 127.0.0.1, and every change needs a header that only its own page sends (a form on another site cannot), plus a local `Host`.
</details>

<details><summary><b>Does it publish anything on its own?</b></summary>

No. Pushing, releasing or publishing needs your time-boxed OK, and accepting proposals is always yours.
</details>

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

The wizard is tested with simulated keyboard answers (easy and expert modes, the four templates); the queue, guards, brakes, lessons, health, the three pillars, the web settings and chat, plain errors and the installers with temporary kingdoms. No network, no tokens. `python3 assets/make_assets.py` runs the suite and redraws every image with its real test count (the README ones come out as WEBP and PNG through headless Chrome and ffmpeg; without them, `--no-raster` only redoes the SVGs).

## License

[MIT](LICENSE). Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). The fonts in `assets/fonts/` (Archivo) are under the SIL Open Font License 1.1.

<p align="center"><a href="https://github.com/Lio2K"><picture><source media="(prefers-color-scheme: light)" srcset="assets/signature-light.webp"><img src="assets/signature.webp" width="180" alt="Lio, signed by hand"></picture></a><br><sub>Made by Lio · <a href="https://github.com/Lio2K">github.com/Lio2K</a></sub></p>
