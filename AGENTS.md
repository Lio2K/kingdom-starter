**If you are an AI assistant integrating this into someone's existing setup: run `python3 kingdom.py integrar <path> --plan`, then ASK THE HUMAN module by module what they need. Never install everything by default into an existing setup.**

# AGENTS.md: kingdom-starter for an AI reader

**Fresh setup → `init`. Existing setup → `integrar <path> --plan`, then ask the human module by module.** `init`
itself asks first "from scratch (a) or I have something (b)?": a = the usual wizard with every module ON; b = asks the
folder and runs `integrar` there, which installs nothing without a yes. It recommends b when the folder where `init`
is typed has PreToolUse hooks, `.claude/agents` or a `CLAUDE.md` (`wizard.own_setup`; the starter's own folder never
counts). Tests in `test_integrate.py`: `test_path_a_from_scratch_leaves_every_module_on`,
`test_path_b_installs_nothing_without_a_yes`, `test_an_existing_setup_here_recommends_b`.

Read this before answering "does this fit what I already have?". Every claim points to code or to a test in
`tests/`; when something is not proven by code it says so.

## What it is
A local orchestrator for Claude Code: tasks go into a SQLite queue, workers run each one with `claude -p` in the
project's folder, guards check the result, and every fault becomes a lesson in the role's file. Problem it
solves: leaving several agents working unattended (also overnight) without them spending past a cap, writing
outside their task, reading secrets or publishing without the owner's OK. Python 3.10+, standard library only.

## Architecture in one paragraph
`kingdom.py tarea` puts a task (building, role, brief, routes) into `state/kingdom.db`; N worker threads `claim`
the next pending one atomically (priority, then id; a task whose routes overlap a running one waits) and run
`claude -p` with the role's file as system prompt, `--max-budget-usd` = the per-task cap and `--settings` pointing
at the kingdom's `.claude/settings.json`, whose PreToolUse hook is `brakes/brake.py`. Roles are agent files in
`.claude/agents/<role>.md`. When the queue empties, the **king** role reads the last verdicts and queues the next
step. After each task the **guards** run free mechanical checks and then a review by the guard role on a model
different from the author's. Faults (guards and brakes) become **lessons** (max 5 per role file). The auditor
prunes stale lessons and measures every accepted change, undoing the ones that made things worse. **Night mode**
runs until a time or a token cap, then writes a morning summary. A local web (127.0.0.1) shows it all.

## Modules (each one ON or OFF in `kingdom.json` → `"modules": {...}`; missing = ON, so `init` keeps everything)
Keys in English or Spanish (`"guards"` or `"guardia"`). Where each switch is read is listed in `modules.py`'s docstring;
`test_integrate.py`: `test_off_modules_are_skipped`, `test_brakes_off_means_no_hook`, `test_default_is_all_on`.

| Module (es) | What it adds | Depends on | When OFF |
| --- | --- | --- | --- |
| `queue` (cola) | SQLite queue + workers running `claude -p` with a spend cap | - | `tarea`/`servir` refuse |
| `king` (rey) | Director: queues the next step when the queue empties | queue | no director turns, no web chat |
| `guards` (guardia) | Free mechanical checks + review by a different model | queue | no checks, no review task |
| `brakes` (frenos) | PreToolUse hook (`brakes/brake.py`), standalone | - | no hook merged by `init` |
| `lessons` (lecciones) | Faults become role lessons; auditor prunes and undoes worse changes | queue | faults logged, no lesson written |
| `night` (noche) | Night mode with cap and morning summary | queue, king | `noche` refuses |
| `web` | Local panel on 127.0.0.1 | queue | `servir` without web |
| `proposals` (propuestas) | Changes proposed by the kingdom, accepted with a yes | queue | `proponer` refuses, no observe |
| `doctor` | `comprobar`/`salud`, plain errors, AI-free cures | - | no health loop, `salud`/`comprobar` refuse |
| `notify` (avisos) | Phone notifications via ntfy | queue | events logged, nothing sent |

**`integrar <path>`** runs `evaluar`, then per module says what it adds against what the folder already has
(PreToolUse hooks, own agents, reviewer/director-like agent names, lessons in CLAUDE.md/AGENTS.md, notification
tools, tests), recommends yes/no with the reason and asks y/n/e (e = explain: dependencies and files). Then one
summary with the files it will touch and how to undo, one confirmation, and it installs only that (dependencies
added aloud). `--plan` asks nothing and prints JSON + Markdown. Installing writes `state/integration.json`;
`quitar` undoes exactly that. Proven in `test_integrate.py`: `test_plan_for_an_existing_setup_recommends_well`,
`test_only_brakes_does_not_create_the_queue`, `test_questions_install_only_what_was_chosen_plus_dependencies`,
`test_uninstall_undoes_only_what_was_installed`. Limit: the "what you have" detection is by file names and
keywords (heuristic), not by running your hooks or agents.

## Files (one line each)
| File | What it does |
| --- | --- |
| `kingdom.py` | CLI, SQLite queue, workers, guards wiring, king (director), auditor, night mode, local web |
| `modules.py` | The 10 modules: `on(cfg, name)` switches, `integrar` plan/questions/install, manifest undo |
| `assess.py` | `evaluar`/`assess`: read-only report on an existing setup (what it adopts, what clashes) |
| `wizard.py` | `init`: questions, then writes kingdom.json, constitution, playbook, role files, hook, /rey skill; `quitar`/`uninstall` undoes its `.claude/` changes |
| `roles.py` | Role catalog (ids es/en, model, tools, instructions) and purpose templates |
| `guards.py` | Mechanical checks, review prompt, verdict parsing, model picking |
| `brakes/brake.py` | PreToolUse hook; standalone (imports nothing from the kingdom) |
| `lessons.py` | Lessons section of role files: add, dedupe, cap 5, prune |
| `proposals.py` | Proposals (add/retire role, model, budget, workers, adopt, playbook) applied with a yes, with undo |
| `learning.py` | Before/after measurement of a change; undo if worse |
| `night.py` | Night cap, end time, morning summary |
| `health.py` | Detectors that cure without AI (stuck tasks, budget, role files, missing buildings...) |
| `doctor.py` | Plain-language errors with their fix; `check`; git signature helpers |
| `templates/` | Constitution, playbook and `/rey` skill templates (es/en) |
| `web/index.html` | The local web: workshop, settings, chat with the king, proposals |
| `tests/` | unittest suite, one file per area |
| `instalar.sh` / `instalar.bat` | One-step installers (macOS/Linux, Windows) |

## Key commands
```
python3 kingdom.py evaluar <path>          # read-only: what it would adopt / clash with (alias: assess)
python3 kingdom.py integrar <path> [--plan] # module by module, asks; --plan = JSON+Markdown, no questions (alias: integrate)
python3 kingdom.py quitar                  # undo init in .claude/: restore the .bak, delete its roles (alias: uninstall)
python3 kingdom.py init                    # setup (--redo to answer again, --answers file.json, no questions)
python3 kingdom.py tarea <building> <role> "<brief>" --rutas <path> ...   (alias: task)
python3 kingdom.py servir --simulado       # whole loop without claude and without tokens (alias: serve --simulated)
python3 kingdom.py servir --abrir          # real run + web at http://127.0.0.1:8777
python3 kingdom.py tareas | faltas | lecciones | gasto | salud   (tasks, faults, lessons, spend, health)
python3 kingdom.py proponer [--nueva '<json>' --motivo "..."]   (propose: answer each proposal with y/n)
python3 kingdom.py noche --hasta 08:00 --tope 3                # night mode (night --until --cap)
python3 kingdom.py ok-publicar --minutos 30                     # owner's OK for push/release (ok-publish)
python3 -m unittest discover -s tests -t .                      # the suite
```

## Guarantees and the test that proves each
| Guarantee | Test |
| --- | --- |
| No `git add -A`/`.`/`-u`/globs; commit only naming paths after `--` | `test_brake.py`: `test_blocks_every_spelling`, `test_commit_needs_paths_and_no_all` |
| Inside a task, add/commit/edit only on its routes; variables in paths are refused | `test_brake.py`: `test_outside_routes`, `test_edit_outside_routes`, `test_variables_are_not_resolved` |
| Secrets never read, in every spelling of home (`~`, `$HOME`, `${HOME}`, absolute) | `test_brake.py`: `test_every_spelling_of_home`, `test_file_tools` |
| No branch switching; no publishing without the owner's OK; no nested `claude -p` | `test_brake.py`: `test_blocks_switching`, `test_nothing_public_without_ok`, `test_no_nested_claude_inside_a_task` |
| Queue: priority order, overlapping routes wait, weekly cap and pause stop it | `test_queue.py`: `test_claim_by_priority_then_order`, `test_claim_skips_overlapping_routes`, `test_budget_and_pause_stop_the_queue` |
| Reviewer model differs from the author's | `test_guards.py`: `test_pick_model_differs_from_author` |
| Brief asks for a commit and HEAD did not move: "not met" without spending a review | `test_first_run.py`: `test_task_without_commit_is_not_met_and_becomes_a_lesson` |
| Faults (guards and brakes) become lessons, max 5 per role | `test_queue.py`: `test_brake_faults_are_imported_as_lessons`; `test_lessons.py`: `test_fifo_cap` |
| A change that made things worse is undone | `test_pillars.py`: `test_auditor_undoes_a_change_that_made_things_worse` |
| Night mode stops at its cap | `test_pillars.py`: `test_night_cap_stops_work_and_king` |
| Global git config never touched (signature only in a repo's own `.git/config` or task env); nothing written if git already signs there (global included) | `test_first_run.py`: `test_init_sets_it_in_each_building_not_globally`, `test_worker_signs_with_the_kingdoms_identity`; `test_clashes.py`: `test_global_identity_means_nothing_is_written` |
| Your PreToolUse hooks are merged, never replaced, no duplicate on a second run; copy in `settings.json.bak-kingdom`, restored by `quitar` | `test_clashes.py`: `test_hooks_are_merged_not_replaced_and_not_duplicated`, `test_uninstall_restores_the_backup` |
| An agent of yours with a role's name is never overwritten: the role becomes `kingdom-<role>` in files and `kingdom.json` | `test_clashes.py`: `test_own_agent_with_a_roles_name_is_kept_and_role_is_prefixed` |
| The web only accepts changes from its own page | `test_easy.py`: `test_changes_need_the_page_header` |
| `evaluar` writes nothing (files and `.git` hashed before and after) | `test_assess.py`: `test_writes_nothing` |

## What it does NOT do / known limits
- Not tested on clean Windows or macOS machines: the suite runs on Linux (WSL); installers are only checked as text (`test_installers_check_python_and_claude_and_explain`).
- One PC only: the queue is a local SQLite file; no remote workers, no sync between machines.
- The web listens on 127.0.0.1 only and has no login; anyone on that PC can use it.
- Brake gaps (declared in `brakes/brake.py`): paths built at runtime, code run by an interpreter with an obfuscated name, aliases defined by the agent.
- Guards do not run your project's tests; a brief has to ask for them.
- Spend is what `claude -p` reports (`total_cost_usd`); the per-task cap is Claude Code's `--max-budget-usd`.
- Depends on Claude Code being installed and logged in; `--simulado` is the only mode without it.
- Adoption clashes: an agent file counts as the kingdom's only if it carries the lessons hint (`roles.is_ours`); `quitar` does not unset git signatures nor delete `kingdom.json`/`state/` (it prints those steps); the signature is checked at `init` only, so a global identity removed later is covered by the task env vars, not by `.git/config`.

## Adopting it into an existing setup
- **Integrate a la carte:** `python3 kingdom.py integrar <folder>` (or `--plan` for an AI to ask the human). Only the brakes, for example, touches only `<folder>/.claude/settings.json` (merged, `.bak-kingdom` copy) and creates no queue.
- **Check first:** `python3 kingdom.py evaluar <folder>` lists the repos it would adopt, the clashes and what it leaves alone. It works before `init` and writes nothing.
- **Existing repos stay where they are.** A building is just a path in `kingdom.json`; nothing is moved or copied. Three ways to add one: `init` (expert mode asks for project folders), a proposal `python3 kingdom.py proponer --nueva '{"kind":"adopt","name":"app","path":"/abs/path"}'` answered yes, or the settings page. There is no separate `adopt` command (verified in `build_parser`).
- **Your own roles:** a role is `.claude/agents/<id>.md` in the kingdom's folder plus an entry in `kingdom.json` `roles` with a catalog `key`. New role types go into `CATALOG` in `roles.py`; editing the generated files by hand is fine and `init --redo` keeps their lessons. Not possible: a role whose `key` is not in `CATALOG` (`api_config` and `render` look it up there).
- **Existing `.claude/agents` and `CLAUDE.md` in an adopted repo:** the kingdom never writes there. Tasks run with that repo as working folder, so Claude Code itself loads its `CLAUDE.md`, settings and agents next to the kingdom's `--settings` and role prompt. That loading is Claude Code behaviour, not kingdom code, and is not covered by a test here.
- **In the kingdom's own folder** (`KINGDOM_HOME`, or the starter folder by default) `init` never overwrites an agent of yours: if `.claude/agents/<role>.md` exists and was not written by the kingdom (it lacks the lessons hint), the role is named `kingdom-<role>` (file, front matter and `kingdom.json`) and `init` says so in one line. Your `PreToolUse` hooks in `.claude/settings.json` are kept and the brake is appended (once, even on `--redo`); the first change leaves `settings.json.bak-kingdom`. `evaluar` lists both under "Coexists". Still overwritten there: `CONSTITUCION.md`/`CONSTITUTION.md` (copy `.md.bak`) and `.claude/skills/rey/SKILL.md`.
- **Only the brakes:** copy `brakes/brake.py` and add it as a `PreToolUse` hook (`"command": "python3 /abs/brake.py"`) in any `.claude/settings.json`. Without `KINGDOM_ROUTES` the route rules are off; the rest apply. Keep it inside a `brakes/` folder: faults go to `state/faults.jsonl` in the folder that contains `brakes/` (or in `KINGDOM_ROOT`), and the publish OK is read from that `state/` too.
- **Only the guards:** `guards.py` imports only the standard library. `guards.mechanical(report, committed, dirty_before, dirty_after, routes, cost, cap, lang, brief, moved)` returns `[(type, detail)]`; `review_prompt` and `parse_verdict` let you run the model review your own way.
- **Files it touches in an adopted repo:** only what tasks write inside their routes (brakes and guards enforce it), plus `user.name`/`user.email` in that repo's own `.git/config` only if git has no identity to sign with there, global included (`git -C <repo> config user.name`; `wizard.set_identity`). If you already sign globally, nothing is written. At run time a missing signature is given through `GIT_AUTHOR_*`/`GIT_COMMITTER_*` env vars of that task only. **Never written by kingdom code:** the global git config, the repo's `.claude/`, `CLAUDE.md` or `AGENTS.md` (an agent could only edit them if a task's routes include them).
- **Removing it without a trace:** stop `servir`, run `python3 kingdom.py quitar` (restores `.claude/settings.json` from `settings.json.bak-kingdom`, or only drops the brake if there was no copy, and deletes the kingdom's role files, never yours), delete the kingdom's folder (queue, lessons, config and hook all live there), and in each adopted repo run `git config --local --unset user.name` and `--unset user.email` only if `init` printed that it set them. Commits made by tasks stay in each repo's history, like any other commit. To drop one building only, delete its entry under `buildings` in `kingdom.json`.
