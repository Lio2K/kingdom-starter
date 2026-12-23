# Contributing

Thanks for helping! *¿Prefieres español? Escribe en español, se contesta igual.*

## Ground rules
- **Standard library only.** Python 3.10+, no `pip install`. If you need a dependency, open an issue first.
- **Small, focused changes.** One fix or feature per pull request.
- **Tests first-class.** Every change comes with a test: `python3 -m unittest discover -s tests -t .` must pass. If the number of tests changes, update the line under the header in both READMEs.
- **Docs travel with code.** If you change behaviour, update `README.md` (español) and `README.en.md` (English) in the same PR.
- **Brakes only get stricter.** A change to `brakes/brake.py` must keep every existing test green. If you close a gap, also test the other spellings of the same thing (`~`, `$HOME`, `${HOME}`, absolute paths) and list what stays uncovered in the module docstring.
- **No personal data** in examples, fixtures or screenshots.
- **Plain words for people.** Anything a non-technical user reads (wizard, installers, errors, web) avoids jargon and says how to fix it.
- **Hardware labels, not mascots.** Images are drawn with code: black, a dot matrix, 7-segment LEDs, one red LED, a kit inventory label and a pinch of holographic. No chrome, no stickers, no AI-generated characters.

## Layout
| Path | What it is |
| --- | --- |
| `kingdom.py` | CLI, SQLite queue, workers, director, auditor, night mode, local web (settings, chat, proposals) |
| `proposals.py` | Pillar 1, self-customizing: observe usage, propose, apply with a yes, log the undo |
| `learning.py` | Pillar 2, self-teaching: measure before/after every change and undo what got worse |
| `night.py` | Pillar 3, autonomous: night mode cap and the morning summary |
| `doctor.py` | Plain-language errors with their fix, and `kingdom.py check` |
| `instalar.bat` / `instalar.sh` | One-step installers for Windows and macOS/Linux |
| `wizard.py` | `init`: the interactive setup and the files it generates |
| `assess.py` | `evaluar`/`assess`: read-only report on an existing setup (adopt / clash / coexist); must never write |
| `AGENTS.md` / `CLAUDE.md` | The project explained for another AI: architecture, files, guarantees with their tests, limits, adopting it |
| `roles.py` | Role catalog (ids, models, tools, instructions in es/en) |
| `guards.py` | Mechanical checks and guard review helpers |
| `lessons.py` | Lessons in role files: add, dedupe, cap, prune |
| `health.py` | Detectors that cure without AI |
| `brakes/brake.py` | The PreToolUse hook (origin: kingdom-guard) |
| `templates/` | Constitution, playbook and `/rey` skill templates |
| `web/index.html` | The workshop, settings with buttons and the chat with the king |
| `assets/make_assets.py` | Runs the suite, draws the signature of the local web (SVG), puts the fonts into `web/index.html` and calls `raster.py` |
| `assets/raster.py` | The README images in WEBP/PNG (header, cards, steps, demo), photographed with headless Chrome and packed with ffmpeg; frame 0 already shows the real figures |
| `assets/signature.webp` `assets/signature-light.webp` | The signature at the foot of both READMEs (dark and light theme); brand files, no script makes them |

## Adding a role
Add an entry to `CATALOG` in `roles.py` with both languages, and to a purpose in `PURPOSES` if it fits one. Add a line to the role tables of both READMEs.

## Adding a health detector
Write `fn(c, cfg, root, ops, when) -> [lines]` in `health.py`, append it to `DETECTORS` and add a test in `tests/test_health.py`. It must be safe to run every 5 minutes and must never call a model.

## Reporting a security issue
Please do not open a public issue for a way around the brakes: use GitHub's private vulnerability reporting on this repository.
