"""Modules a la carte: `kingdom.py integrar <path>` (alias `integrate`).

The kingdom is ten independent modules. Each one can be switched off in kingdom.json (`"modules": {"guards":
false}`); a missing key means ON, so a kingdom made by `init` keeps everything, as before. Where the switch is
read (so an OFF module never runs):

  queue     cola + trabajador   kingdom.run_command (`tarea`, `servir`), kingdom.serve
  king      rey (director)      kingdom.director_tick, web chat (POST /api/chat)
  guards    guardia             kingdom.after_task (mechanical checks and the cross-model review)
  brakes    frenos (hook)       wizard.write (hook merged only if ON); install() below for another folder
  lessons   lecciones           kingdom.add_fault (no lesson written), kingdom.auditor_tick (no pruning/undo)
  night     modo noche          kingdom.run_night
  web       panel web           kingdom.serve (no web server)
  proposals propuestas          kingdom.auditor_tick (no observe), `proponer`
  doctor    doctor / salud      kingdom.serve (no health loop), `salud`, `comprobar`
  notify    avisos al móvil     kingdom.notify (nothing sent; the event is still logged)

`plan(path)` reads the folder like `evaluar` (read-only) and says, per module, what it adds FRENTE A what is
already there, with a reasoned recommendation and a question. `install(root, target, chosen)` installs only
the chosen modules (plus their dependencies, said aloud) and keeps a manifest in state/integration.json, which
`kingdom.py quitar` uses to undo exactly that.
"""
import json
import re
from pathlib import Path

import assess

ORDER = ("queue", "king", "guards", "brakes", "lessons", "night", "web", "proposals", "doctor", "notify")
ES = {"cola": "queue", "rey": "king", "guardia": "guards", "frenos": "brakes", "lecciones": "lessons",
      "noche": "night", "web": "web", "propuestas": "proposals", "doctor": "doctor", "avisos": "notify"}
NAME = {"es": {v: k for k, v in ES.items()}, "en": {k: k for k in ORDER}}
DEPS = {"queue": (), "king": ("queue",), "guards": ("queue",), "brakes": (), "lessons": ("queue",),
        "night": ("queue", "king"), "web": ("queue",), "proposals": ("queue",), "doctor": (), "notify": ("queue",)}
# Role files each module needs in the kingdom's folder (catalog keys of roles.py).
ROLES = {"queue": ("developer",), "king": ("king",), "guards": ("guard",), "lessons": ("auditor",),
         "proposals": ("auditor",)}
REVIEWER = re.compile(r"review|revis|guard|qa|critic|audit|check", re.I)
DIRECTOR = re.compile(r"director|lead|lider|orchestr|orquest|planner|king|rey|manager", re.I)
NOTIFY = re.compile(r"ntfy|pushover|telegram|slack|discord|webhook", re.I)
LESSON = re.compile(r"lesson|lecci[oó]n|learned|aprendid", re.I)

ADDS = {
    "es": {
        "queue": "Cola SQLite y trabajadores que ejecutan cada tarea con `claude -p` en tu carpeta, en paralelo, "
                 "sin pisarse las rutas y con tope de gasto por tarea y por semana.",
        "king": "Un rol director que, cuando la cola se vacía, lee los veredictos y encarga el siguiente paso.",
        "guards": "Tras cada tarea, comprobaciones gratis (commit hecho, rutas, gasto) y una revisión con un "
                  "modelo distinto del autor.",
        "brakes": "Hook PreToolUse que bloquea `git add -A`/`.`, escribir fuera de las rutas de la tarea, leer "
                  "secretos (en todas las grafías de home), cambiar de rama y publicar sin tu OK.",
        "lessons": "Cada falta (de guardias o frenos) se escribe como lección en el fichero del rol (máximo 5); "
                   "el auditor poda las viejas y deshace los cambios que empeoraron.",
        "night": "Modo noche: trabaja hasta una hora o un tope de gasto y deja un resumen por la mañana.",
        "web": "Panel local (127.0.0.1): cola, gasto, ajustes, propuestas y chat con el director.",
        "proposals": "El reino propone cambios (roles, modelos, tope, trabajadores) y tú los aceptas con un sí; "
                     "cada uno se puede deshacer.",
        "doctor": "`comprobar` y `salud`: errores en llano con su arreglo y curas sin IA (tareas atascadas, "
                  "tope, roles rotos). No escribe en tu carpeta.",
        "notify": "Avisos al móvil por ntfy cuando una tarea se bloquea o termina la noche.",
    },
    "en": {
        "queue": "SQLite queue and workers that run each task with `claude -p` in your folder, in parallel, "
                 "without overlapping routes and with a per-task and weekly spend cap.",
        "king": "A director role that, when the queue empties, reads the verdicts and queues the next step.",
        "guards": "After each task, free checks (commit made, routes, spend) and a review by a model different "
                  "from the author's.",
        "brakes": "PreToolUse hook that blocks `git add -A`/`.`, writing outside the task's routes, reading "
                  "secrets (every spelling of home), switching branches and publishing without your OK.",
        "lessons": "Every fault (guards or brakes) becomes a lesson in the role's file (max 5); the auditor "
                   "prunes stale ones and undoes changes that made things worse.",
        "night": "Night mode: works until a time or a spend cap and leaves a morning summary.",
        "web": "Local panel (127.0.0.1): queue, spend, settings, proposals and a chat with the director.",
        "proposals": "The kingdom proposes changes (roles, models, cap, workers) and you accept with a yes; "
                     "each one can be undone.",
        "doctor": "`check` and `health`: plain-language errors with their fix and AI-free cures (stuck tasks, "
                  "cap, broken roles). Writes nothing in your folder.",
        "notify": "Phone notifications through ntfy when a task is blocked or the night ends.",
    },
}

T = {
    "es": {
        "dep": "Necesita: {deps}.", "nodep": "No depende de nada.",
        "hooks": "Ya tienes hooks PreToolUse ({cmds}); los frenos se SUMAN a los tuyos (no los sustituyen) y "
                 "añaden lo que no cubran de esta lista.",
        "nohooks": "No tienes hooks PreToolUse: hoy nada bloquea esas órdenes.",
        "has_brake": "Ya tienes brake.py del reino en tus hooks.",
        "agents": "Ya tienes {n} agentes propios ({names}) y tu propia forma de lanzarlos.",
        "noagents": "No veo agentes propios en .claude/agents.",
        "reviewer": "Ya tienes un agente revisor ({names}).",
        "director": "Ya tienes un agente que dirige ({names}).",
        "lessons_md": "Tu {files} ya habla de lecciones o aprendizaje.",
        "notify_has": "Ya hay avisos configurados ({what}).",
        "tests": "Tienes pruebas ({where}); los guardias no las ejecutan solos, el encargo debe pedirlo.",
        "yes": "Recomendado: sí, porque {why}", "no": "Probablemente no lo necesitas, porque {why}",
        "r_brake": "es independiente (no crea cola ni reino), se deshace con `quitar` y protege también tus "
                   "sesiones normales de Claude Code.",
        "r_brake_no": "ya lo tienes instalado.",
        "r_doctor": "solo lee y explica; no escribe nada.",
        "r_queue_no": "ya tienes tu sistema de agentes; la cola solo aporta si quieres que trabajen solos, "
                      "en paralelo y con tope de gasto.",
        "r_queue": "no tienes agentes propios y es la base de casi todo lo demás.",
        "r_dep_no": "depende de {deps}, que no te recomiendo.",
        "r_king_no": "ya tienes un agente que dirige.", "r_king": "mantiene la cola llena sin que estés.",
        "r_guard_no": "ya tienes un revisor; la revisión cruzada solo añade otro modelo y gasto.",
        "r_guard": "nadie revisa hoy lo que hacen tus agentes y las comprobaciones mecánicas son gratis.",
        "r_lessons_no": "ya anotas lecciones en tus documentos.",
        "r_lessons": "convierte cada error en una regla del rol sin que tengas que escribirla.",
        "r_night": "aprovecha la noche con tope de gasto.",
        "r_web": "ves la cola y el gasto sin terminal.",
        "r_prop": "ajusta el reino con un sí, con deshacer.",
        "r_notify_no": "ya tienes avisos.", "r_notify": "te enteras de lo bloqueado sin mirar (pide un tema ntfy).",
        "ask": "¿Instalo «{name}»? (s/n/e = explícame) ", "explain": "{adds}\n    {dep}\n    Toca: {files}",
        "added_deps": "Añado lo que necesitan: {deps}.", "summary": "Resumen: instalaría {mods}.",
        "touch": "Ficheros que tocará:", "undo": "Para deshacerlo: python3 kingdom.py quitar",
        "confirm": "¿Instalo esto? (s/n) ", "nothing": "No instalo nada.", "done": "Instalado: {mods}.",
        "q": "¿Quieres «{name}»? {adds}",
        "head": "Plan de integración para {path} (solo lectura: no se ha escrito nada).",
        "ai": "Pregunta al humano módulo a módulo; no instales todo por defecto.",
    },
    "en": {
        "dep": "Needs: {deps}.", "nodep": "Depends on nothing.",
        "hooks": "You already have PreToolUse hooks ({cmds}); the brakes ADD to yours (never replace them) and "
                 "cover whatever in this list yours do not.",
        "nohooks": "You have no PreToolUse hooks: nothing blocks those commands today.",
        "has_brake": "You already have the kingdom's brake.py in your hooks.",
        "agents": "You already have {n} agents of your own ({names}) and your own way to launch them.",
        "noagents": "No agents of your own in .claude/agents.",
        "reviewer": "You already have a reviewer agent ({names}).",
        "director": "You already have an agent that directs ({names}).",
        "lessons_md": "Your {files} already talks about lessons or learning.",
        "notify_has": "Notifications are already set up ({what}).",
        "tests": "You have tests ({where}); the guards do not run them by themselves, the brief must ask for it.",
        "yes": "Recommended: yes, because {why}", "no": "Probably not needed, because {why}",
        "r_brake": "it is standalone (no queue, no kingdom), `uninstall` undoes it and it also protects your "
                   "normal Claude Code sessions.",
        "r_brake_no": "it is already installed.",
        "r_doctor": "it only reads and explains; it writes nothing.",
        "r_queue_no": "you already have your agent system; the queue only adds unattended, parallel work with a "
                      "spend cap.",
        "r_queue": "you have no agents of your own and it is the base of almost everything else.",
        "r_dep_no": "it depends on {deps}, which I do not recommend.",
        "r_king_no": "you already have an agent that directs.", "r_king": "it keeps the queue full while you are away.",
        "r_guard_no": "you already have a reviewer; the cross review only adds another model and spend.",
        "r_guard": "nothing reviews your agents' work today and the mechanical checks are free.",
        "r_lessons_no": "you already write lessons in your docs.",
        "r_lessons": "it turns each mistake into a role rule without you writing it.",
        "r_night": "it uses the night with a spend cap.",
        "r_web": "you see the queue and spend without a terminal.",
        "r_prop": "you tune the kingdom with a yes, with undo.",
        "r_notify_no": "you already have notifications.",
        "r_notify": "you hear about blocked work without looking (needs an ntfy topic).",
        "ask": "Install «{name}»? (y/n/e = explain) ", "explain": "{adds}\n    {dep}\n    Touches: {files}",
        "added_deps": "Adding what they need: {deps}.", "summary": "Summary: I would install {mods}.",
        "touch": "Files it will touch:", "undo": "To undo it: python3 kingdom.py uninstall",
        "confirm": "Install this? (y/n) ", "nothing": "Nothing installed.", "done": "Installed: {mods}.",
        "q": "Do you want «{name}»? {adds}",
        "head": "Integration plan for {path} (read-only: nothing was written).",
        "ai": "Ask the human module by module; never install everything by default.",
    },
}

MANIFEST = Path("state") / "integration.json"


def key(name):
    """Module key from its English or Spanish name."""
    name = str(name).strip().lower()
    return ES.get(name, name)


def on(cfg, name):
    """Is the module ON in this config? Missing `modules` or missing key = ON (the default kingdom)."""
    mods = (cfg or {}).get("modules") or {}
    k = key(name)
    for n, v in mods.items():
        if key(n) == k:
            return bool(v)
    return True


def with_deps(chosen):
    """Chosen keys plus their dependencies, in ORDER."""
    out, todo = set(), [key(c) for c in chosen]
    while todo:
        k = todo.pop()
        if k in ORDER and k not in out:
            out.add(k)
            todo += DEPS[k]
    return [k for k in ORDER if k in out]


# ---------------------------------------------------------------- what the folder already has (read-only)
def _read(p):
    try:
        return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
    except OSError:
        return ""


def existing(path):
    """What the user's folder already has, read without writing anything."""
    path = Path(path).expanduser().resolve()
    hooks, raw = [], ""
    for name in ("settings.json", "settings.local.json"):
        text = _read(path / ".claude" / name)
        raw += text
        try:
            for entry in (json.loads(text).get("hooks") or {}).get("PreToolUse") or [] if text else []:
                hooks += [str(h.get("command", "")) for h in entry.get("hooks") or [] if isinstance(h, dict)]
        except (ValueError, AttributeError):
            pass
    agents = [a[:-3] for a in assess._agent_files(path)]
    docs = [f for f in ("CLAUDE.md", "AGENTS.md") if (path / f).is_file()]
    doc_text = "".join(_read(path / f) for f in docs)
    return {
        "path": str(path), "hooks": hooks, "brake": any("brake.py" in h for h in hooks), "agents": agents,
        "reviewers": [a for a in agents if REVIEWER.search(a)], "directors": [a for a in agents if DIRECTOR.search(a)],
        "docs": docs, "lessons": bool(LESSON.search(doc_text)),
        "notify": sorted({m.group(0).lower() for m in NOTIFY.finditer(raw + doc_text)}),
        "tests": assess._tests(path) if path.is_dir() else [],
    }


def files_for(k, root, target, lang):
    """Plain list of what installing module `k` writes (for the summary and `explícame`)."""
    root, target = Path(root), Path(target)
    agents = root / ".claude" / "agents"
    from roles import role_id
    if k == "brakes":
        return [str(target / ".claude" / "settings.json") + " (+ settings.json.bak-kingdom)"]
    if k == "queue":
        return [str(root / "kingdom.json"), str(root / "state" / "kingdom.db"), str(root / ".claude" / "settings.json"),
                str(agents / f"{role_id('developer', lang)}.md")]
    if k in ROLES:
        return [str(agents / f"{role_id(r, lang)}.md") for r in ROLES[k]]
    if k == "doctor":
        return ["-"]
    return [str(root / "kingdom.json") + f" (modules.{k})"]


def plan(path, root, lang="en"):
    """One dict per module: what it adds, what you have, recommendation, question. Reads only."""
    t, adds = T.get(lang, T["en"]), ADDS.get(lang, ADDS["en"])
    have = existing(path)
    names = lambda xs: ", ".join(xs[:5])  # noqa: E731
    rec = {}
    out = []
    for k in ORDER:
        seen = []
        if k == "brakes":
            seen.append(t["hooks"].format(cmds="; ".join(h[:60] for h in have["hooks"][:3])) if have["hooks"]
                        else t["nohooks"])
            if have["brake"]:
                seen.append(t["has_brake"])
            yes, why = (False, t["r_brake_no"]) if have["brake"] else (True, t["r_brake"])
        elif k == "doctor":
            yes, why = True, t["r_doctor"]
        elif k == "queue":
            seen.append(t["agents"].format(n=len(have["agents"]), names=names(have["agents"])) if have["agents"]
                        else t["noagents"])
            yes, why = (False, t["r_queue_no"]) if have["agents"] else (True, t["r_queue"])
        else:
            bad = [NAME[lang][d] for d in DEPS[k] if not rec.get(d)]
            own = {"king": ("directors", "director", "r_king_no", "r_king"),
                   "guards": ("reviewers", "reviewer", "r_guard_no", "r_guard")}.get(k)
            if own and have[own[0]]:
                seen.append(t[own[1]].format(names=names(have[own[0]])))
                yes, why = False, t[own[2]]
            elif k == "lessons" and have["lessons"]:
                seen.append(t["lessons_md"].format(files=", ".join(have["docs"])))
                yes, why = False, t["r_lessons_no"]
            elif k == "notify" and have["notify"]:
                seen.append(t["notify_has"].format(what=", ".join(have["notify"])))
                yes, why = False, t["r_notify_no"]
            elif bad:
                yes, why = False, t["r_dep_no"].format(deps=", ".join(bad))
            else:
                yes, why = True, t[{"king": "r_king", "guards": "r_guard", "lessons": "r_lessons",
                                    "night": "r_night", "web": "r_web", "proposals": "r_prop",
                                    "notify": "r_notify"}[k]]
            if k == "guards" and have["tests"]:
                seen.append(t["tests"].format(where=", ".join(have["tests"][:3])))
        rec[k] = yes
        deps = [NAME[lang][d] for d in DEPS[k]]
        out.append({"module": k, "name": NAME[lang][k], "adds": adds[k], "you_have": seen,
                    "depends_on": deps, "recommended": yes,
                    "recommendation": t["yes" if yes else "no"].format(why=why),
                    "question": t["q"].format(name=NAME[lang][k], adds=adds[k]),
                    "files": files_for(k, root, path, lang)})
    return out


def markdown(items, path, lang="en"):
    t = T.get(lang, T["en"])
    out = [f"# {t['head'].format(path=path)}", "", f"**{t['ai']}**", ""]
    for i, m in enumerate(items, 1):
        out += [f"## {i}. {m['name']} (`{m['module']}`)", "", f"- {m['question']}"]
        out += [f"- {s}" for s in m["you_have"]]
        out += [f"- {t['dep'].format(deps=', '.join(m['depends_on'])) if m['depends_on'] else t['nodep']}",
                f"- **{m['recommendation']}**", f"- {t['touch']} {', '.join(m['files'])}", ""]
    return out


# ---------------------------------------------------------------- asking and installing
def ask_all(items, root, target, lang="en", ask=input, out=print):
    """Ask each module (s/n/explícame), then the summary and one confirmation. Returns the keys to install."""
    t = T.get(lang, T["en"])
    chosen = []
    for m in items:
        out(f"\n{m['name']}: {m['adds']}")
        for s in m["you_have"]:
            out(f"  · {s}")
        out(f"  {m['recommendation']}")
        while True:
            a = (ask(t["ask"].format(name=m["name"])) or "").strip().lower()[:1]
            if a == "e":
                out("    " + t["explain"].format(adds=m["adds"], files=", ".join(m["files"]),
                                                 dep=t["dep"].format(deps=", ".join(m["depends_on"]))
                                                 if m["depends_on"] else t["nodep"]))
                continue
            if a in ("s", "y", "n"):
                break
        if a != "n":
            chosen.append(m["module"])
    final = with_deps(chosen)
    if not final:
        out(t["nothing"])
        return []
    extra = [NAME[lang][k] for k in final if k not in chosen]
    if extra:
        out(t["added_deps"].format(deps=", ".join(extra)))
    out("\n" + t["summary"].format(mods=", ".join(NAME[lang][k] for k in final)))
    out(t["touch"])
    for k in final:
        for f in files_for(k, root, target, lang):
            if f != "-":
                out(f"  {f}")
    out(t["undo"])
    if (ask(t["confirm"]) or "").strip().lower()[:1] not in ("s", "y"):
        out(t["nothing"])
        return []
    return final


def _config(target, final, lang):
    """kingdom.json for an integration: the user's folder as the only building, roles only for chosen modules."""
    import roles
    keys = [r for k in final for r in ROLES.get(k, ())]
    name = re.sub(r"[^a-z0-9_-]+", "-", Path(target).name.lower()).strip("-") or "app"
    return {
        "version": 1, "name": "Kingdom", "king": "Arthur" if lang == "en" else "Arturo", "language": lang,
        "purpose": "software", "mode": "integrated",
        "roles": {roles.role_id(r, lang): {"key": r, "model": roles.CATALOG[r]["model"]} for r in dict.fromkeys(keys)},
        "buildings": {name: {"path": str(target), "description": ""}},
        "budget": {"weekly_usd": 10, "task_usd": 2}, "workers": 1,
        "notify": {"ntfy_topic": "", "server": "https://ntfy.sh"},
        "director": {"enabled": True, "idle_hours": 6}, "auditor": {"every_hours": 24, "stale_days": 30},
        "guards": {"models": ["haiku", "sonnet"]}, "permission_mode": "acceptEdits", "task_timeout_min": 60,
        "web": {"port": 8777}, "night": {"until": "08:00", "share": 0.5},
        "learning": {"min_tasks": 3, "worse_faults": 0.25, "worse_cost": 1.3},
        "modules": {k: k in final for k in ORDER},
    }


def install(root, target, chosen, lang="en"):
    """Install only `chosen` (plus dependencies). Writes the manifest state/integration.json. Returns its dict."""
    import roles
    import wizard
    root, target = Path(root).resolve(), Path(target).expanduser().resolve()
    final = with_deps(chosen)
    man_file = root / MANIFEST
    man = json.loads(man_file.read_text(encoding="utf-8")) if man_file.exists() else \
        {"settings": [], "roles": [], "config_created": False, "modules": []}
    brake = (root / "brakes" / "brake.py").resolve()
    if "brakes" in final:
        wizard.merge_hook(target / ".claude" / "settings.json", brake)
        man["settings"] = sorted(set(man["settings"]) | {str(target)})
    if "queue" in final:
        cfg_file = root / "kingdom.json"
        if cfg_file.exists():
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            cfg.setdefault("modules", {}).update({k: True for k in final})
        else:
            cfg = _config(target, final, lang)
            man["config_created"] = True
        agents = root / ".claude" / "agents"
        agents.mkdir(parents=True, exist_ok=True)
        new = _config(target, final, lang)["roles"]
        for rid, r in new.items():
            if any(v.get("key") == r["key"] for v in cfg["roles"].values()) and rid not in cfg["roles"]:
                continue
            rid2 = roles.free_id(agents, rid)
            f = agents / f"{rid2}.md"
            if not f.exists():
                f.write_text(roles.render(r["key"], cfg["language"], r["model"], cfg, name=rid2), encoding="utf-8")
                man["roles"].append(rid2)
            cfg["roles"].setdefault(rid2, r)
        cfg_file.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        settings = root / ".claude" / "settings.json"
        if not settings.exists():
            man.setdefault("created", []).append(str(settings))
        if "brakes" in final:
            wizard.merge_hook(settings, brake)
            man["settings"] = sorted(set(man["settings"]) | {str(root)})
        elif not settings.exists():  # `claude -p --settings` needs the file
            settings.write_text("{}\n", encoding="utf-8")
        import kingdom
        kingdom.connect(root).close()  # the queue
    man["lang"] = lang if lang in ("es", "en") else "en"
    man["modules"] = sorted(set(man["modules"]) | set(final), key=ORDER.index)
    man_file.parent.mkdir(exist_ok=True)
    man_file.write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return man


def undo(root):
    """Undo state/integration.json: settings restored, the kingdom's role files and the config it created
    removed. Your agents, CLAUDE.md and hooks are never touched. Returns plain lines (None if no manifest)."""
    import roles
    import wizard
    root = Path(root)
    man_file = root / MANIFEST
    if not man_file.exists():
        return None
    man = json.loads(man_file.read_text(encoding="utf-8"))
    out = []
    for folder in man.get("settings", []):
        out.append(f"{folder}: " + wizard.UNINSTALL[man.get("lang", "en")]["un_" + wizard.restore_settings(folder)])
    for rid in man.get("roles", []):
        f = root / ".claude" / "agents" / f"{rid}.md"
        if f.exists() and roles.is_ours(f):
            f.unlink()
            out.append(f"- {f}")
    for f in man.get("created", []):
        p = Path(f)
        if p.exists() and p.read_text(encoding="utf-8").strip() == "{}":
            p.unlink()
            out.append(f"- {p}")
    if man.get("config_created") and (root / "kingdom.json").exists():
        (root / "kingdom.json").unlink()
        out.append(f"- {root / 'kingdom.json'}")
    man_file.unlink()
    return out


def cli(root, path, lang="en", plan_only=False, ask=input, out=print):
    """`integrar <path> [--plan]`."""
    t = T.get(lang, T["en"])
    for line in assess.assess(path, lang):
        out(line)
    items = plan(path, root, lang)
    if plan_only:
        out("\n```json\n" + json.dumps({"path": str(Path(path).expanduser().resolve()), "instruction": t["ai"],
                                        "modules": items}, indent=2, ensure_ascii=False) + "\n```\n")
        out("\n".join(markdown(items, path, lang)))
        return []
    final = ask_all(items, root, path, lang, ask, out)
    if final:
        install(root, path, final, lang)
        out(t["done"].format(mods=", ".join(NAME[lang][k] for k in final)))
    return final
