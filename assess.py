"""`kingdom.py evaluar <path>` (alias `assess`): look at an existing setup and say, in plain words, what the
kingdom would adopt and what would clash. READ-ONLY: it only lists folders, reads files and asks git read-only
questions (`rev-parse`, `config --get`); it never runs `git status` (that can rewrite the index) and writes nothing.

It answers "does this fit what I already have?" for:
  - git repos (the folder itself, or its direct subfolders): each one can be adopted as a building where it is;
  - the commit signature: `init` writes user.name/email into a repo's own .git/config only if git cannot sign
    there at all (global included);
  - CLAUDE.md / AGENTS.md and .claude/agents: never edited in an adopted repo;
  - tests: the kingdom never runs them by itself;
  - the folder as the kingdom's home (KINGDOM_HOME): agents with a role's name (kept; the role gets the
    `kingdom-` prefix) and PreToolUse hooks (merged, with a .bak-kingdom copy).
"""
import json
import re
from pathlib import Path

import doctor
import roles

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "state"}

TEXT = {
    "es": {
        "head": "Evaluando {path} (solo lectura: no se escribe nada).",
        "missing": "No existe la carpeta {path}.",
        "adopt": "Adoptaría (cada uno se queda donde está):",
        "repo": "  + {name}: repo git en {path}. Para adoptarlo: python3 kingdom.py proponer --nueva "
                "'{json}' y contesta sí.",
        "plain": "  + {name}: carpeta sin git en {path}. Se puede adoptar, pero los guardias no ven sus commits.",
        "clash": "Chocaría o hay que mirar:",
        "no_sign": "  ! {name}: git no tiene user.name/user.email para firmar ahí (ni en el global). `init` los "
                   "escribiría en su propio .git/config (nunca en el git global).",
        "home_cfg": "  ! Ya hay un kingdom.json aquí: es un reino. `init` se niega sin --rehacer.",
        "home_role": "  = .claude/agents/{file} se llama igual que un rol del reino: no se toca; el rol se "
                     "llamaría kingdom-{file}.",
        "home_hook": "  = .claude/settings.json tiene hooks PreToolUse: `init` añadiría el freno y conservaría los "
                     "tuyos (copia en settings.json.bak-kingdom; `quitar` la restaura).",
        "home_brake": "  ! Sin brakes/brake.py aquí: con KINGDOM_HOME en esta carpeta, el hook apuntaría a un "
                      "fichero que no existe (copia brakes/ antes).",
        "home_const": "  ! {file} ya existe: `init` con KINGDOM_HOME aquí lo reescribiría (deja copia .md.bak).",
        "keep": "Convive (el reino no lo toca):",
        "claude_md": "  = {name}: {files}. El reino no los edita; Claude Code los lee en las tareas de esa carpeta.",
        "agents": "  = {name}: {n} agentes propios en .claude/agents ({names}). No se tocan; las tareas en esa "
                  "carpeta los pueden ver como subagentes.",
        "tests": "  = {name}: pruebas ({where}). El reino no las ejecuta solo: los encargos deben pedirlo.",
        "none": "  (nada)",
    },
    "en": {
        "head": "Assessing {path} (read-only: nothing is written).",
        "missing": "There is no folder {path}.",
        "adopt": "Would adopt (each one stays where it is):",
        "repo": "  + {name}: git repo at {path}. To adopt it: python3 kingdom.py propose --new '{json}' and "
                "answer yes.",
        "plain": "  + {name}: folder without git at {path}. It can be adopted, but the guards cannot see its commits.",
        "clash": "Would clash or needs a look:",
        "no_sign": "  ! {name}: git has no user.name/user.email to sign with there (not even global). `init` "
                   "would write them in its own .git/config (never in the global git config).",
        "home_cfg": "  ! There is a kingdom.json here already: it is a kingdom. `init` refuses without --redo.",
        "home_role": "  = .claude/agents/{file} has the same name as a kingdom role: not touched; the role "
                     "would be kingdom-{file}.",
        "home_hook": "  = .claude/settings.json has PreToolUse hooks: `init` would add the brake and keep yours "
                     "(copy in settings.json.bak-kingdom; `uninstall` restores it).",
        "home_brake": "  ! No brakes/brake.py here: with KINGDOM_HOME in this folder the hook would point to a "
                      "missing file (copy brakes/ first).",
        "home_const": "  ! {file} exists: `init` with KINGDOM_HOME here would rewrite it (keeps a .md.bak copy).",
        "keep": "Coexists (the kingdom does not touch it):",
        "claude_md": "  = {name}: {files}. The kingdom never edits them; Claude Code reads them in tasks run there.",
        "agents": "  = {name}: {n} own agents in .claude/agents ({names}). Not touched; tasks run in that folder "
                  "may see them as subagents.",
        "tests": "  = {name}: tests ({where}). The kingdom does not run them by itself: briefs must ask for it.",
        "none": "  (nothing)",
    },
}


def _slug(text):
    return re.sub(r"[^a-z0-9_-]+", "-", str(text).lower()).strip("-") or "building"


def _agent_files(folder):
    d = folder / ".claude" / "agents"
    return sorted(f.name for f in d.glob("*.md")) if d.is_dir() else []


def _tests(folder):
    """Where the tests are, found without running anything (depth 2 at most)."""
    found = [d.name + "/" for d in sorted(folder.iterdir()) if d.is_dir() and d.name in ("tests", "test", "__tests__")]
    found += sorted(f.name for f in folder.glob("test_*.py"))
    for name in ("pytest.ini", "tox.ini"):
        if (folder / name).is_file():
            found.append(name)
    pkg = folder / "package.json"
    if pkg.is_file():
        try:
            if "test" in (json.loads(pkg.read_text(encoding="utf-8")).get("scripts") or {}):
                found.append("package.json (npm test)")
        except (ValueError, OSError):
            pass
    return found


def candidates(path):
    """The folder itself if it is a git repo; else its direct subfolders that are repos; else the folder."""
    if doctor.is_repo(path):
        return [path]
    subs = [d for d in sorted(path.iterdir()) if d.is_dir() and not d.name.startswith(".") and d.name not in SKIP]
    repos = [d for d in subs if (d / ".git").exists()]
    return repos or [path]


def home_clashes(path, t):
    """(clashes, kept) if this folder were the kingdom's home (KINGDOM_HOME). Agents and hooks of yours are
    kept by `init` (prefix / merge), so they go to `kept`, not to the clashes."""
    out, kept = [], []
    if (path / "kingdom.json").is_file():
        out.append(t["home_cfg"])
    ids = {v["id"][lang] for v in roles.CATALOG.values() for lang in ("es", "en")}
    kept += [t["home_role"].format(file=f) for f in _agent_files(path)
             if f[:-3] in ids and not roles.is_ours(path / ".claude" / "agents" / f)]
    settings = path / ".claude" / "settings.json"
    if settings.is_file():
        try:
            if (json.loads(settings.read_text(encoding="utf-8")).get("hooks") or {}).get("PreToolUse"):
                kept.append(t["home_hook"])
        except (ValueError, OSError, AttributeError):
            pass
    if (out or kept) and not (path / "brakes" / "brake.py").is_file():
        out.append(t["home_brake"])
    out += [t["home_const"].format(file=f) for f in ("CONSTITUCION.md", "CONSTITUTION.md") if (path / f).is_file()]
    return out, kept


def assess(path, lang="en"):
    """Lines of plain text. Reads only."""
    t = TEXT.get(lang, TEXT["en"])
    path = Path(path).expanduser().resolve()
    if not path.is_dir():
        return [t["missing"].format(path=path)]
    adopt, clash, keep = [], [], []
    for folder in candidates(path):
        name = _slug(folder.name)
        repo = doctor.is_repo(folder)
        if repo:
            payload = json.dumps({"kind": "adopt", "name": name, "path": str(folder)}, ensure_ascii=False)
            adopt.append(t["repo"].format(name=name, path=folder, json=payload))
            if not doctor.identity(folder):
                clash.append(t["no_sign"].format(name=name))
        else:
            adopt.append(t["plain"].format(name=name, path=folder))
        docs = [f for f in ("CLAUDE.md", "AGENTS.md") if (folder / f).is_file()]
        if docs:
            keep.append(t["claude_md"].format(name=name, files=", ".join(docs)))
        agents = _agent_files(folder)
        if agents:
            keep.append(t["agents"].format(name=name, n=len(agents), names=", ".join(a[:-3] for a in agents[:6])))
        tests = _tests(folder)
        if tests:
            keep.append(t["tests"].format(name=name, where=", ".join(tests[:4])))
    home_clash, home_keep = home_clashes(path, t)
    clash += home_clash
    keep += home_keep
    out = [t["head"].format(path=path)]
    for title, rows in (("adopt", adopt), ("clash", clash), ("keep", keep)):
        out += ["", t[title], *(rows or [t["none"]])]
    return out
