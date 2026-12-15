"""`kingdom.py init`: a guided, interactive setup. Asks, validates, and writes:

  kingdom.json                       every answer, editable by hand afterwards
  CONSTITUCION.md / CONSTITUTION.md  the rules of the kingdom, filled with the answers
  PLAYBOOK.md                        how every task is done (created once, never overwritten)
  .claude/agents/<role>.md           one file per chosen role (lessons are kept on --rehacer)
  .claude/settings.json              the brakes hook (other settings are kept)
  .claude/skills/rey/SKILL.md        the /rey skill: turns a Claude Code chat into the king
  <building>/.git/config             user.name / user.email for the kingdom's commits, only in adopted git
                                     buildings that have none of their own (the global git config is never touched)

`run(..., answers={...})` skips the questions (used by tests and demo.sh): missing answers take the default.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import doctor
import lessons
import roles

HERE = Path(__file__).resolve().parent
MODELS = ("sonnet", "haiku", "opus")

Q = {
    "es": {"intro": "\n👑  Vamos a montar tu reino. Si no sabes qué poner, pulsa Enter: vale lo que va entre "
                    "corchetes.\n",
           "exists": "Ya hay un reino en esta carpeta. Para volver a contestar: python3 kingdom.py init --rehacer",
           "mode": "¿Modo fácil (4 preguntas y lo demás de serie) o experto (todas las opciones)? f = fácil, "
                   "e = experto",
           "name": "¿Cómo se llama tu reino? (ej.: Taller de Ana)",
           "king": "¿Cómo se llama el rey, el agente que reparte el trabajo? (ej.: Arturo)",
           "purpose": "¿Para qué lo quieres? Escribe el número",
           "roles": "¿Qué ayudantes quieres? Números separados por comas (Enter = los marcados con x)",
           "always": "Siempre están: {roles}",
           "building": "Carpeta de un proyecto que quieras que cuiden (ej.: ~/proyectos/mi-web; Enter si no hay "
                       "más)",
           "building_name": "  ¿Cómo lo llamamos?",
           "weekly": "¿Cuántos tokens puede gastar a la semana, en USD de la API? Al llegar, se para solo "
                     "(ej.: 20)",
           "task": "¿Y como máximo cada tarea, en USD de tokens? (ej.: 2)",
           "models": "¿Usar los modelos recomendados (Sonnet casi siempre, Haiku para lo sencillo)? s/n",
           "model_of": "  Modelo de {role} (sonnet / haiku / opus)",
           "workers": "¿Cuántos agentes trabajan a la vez? (1 a 8; más es más rápido y gasta más)",
           "git": "¿Con qué nombre y correo firman los commits del reino? Se guarda solo en tus proyectos, no en "
                  "tu git (ej.: Ana <ana@correo.com>)",
           "e_git": "escribe un nombre y un correo así: Ana <ana@correo.com>",
           "git_set": "  (firma de los commits «{who}» puesta en: {where})",
           "ntfy": "Avisos al móvil con la app gratuita ntfy: inventa un nombre de canal (ej.: reino-ana-7; "
                   "Enter = sin avisos)",
           "e_number": "pon un número mayor que 0, por ejemplo 20", "e_task": "no puede ser más que el límite "
                                                                             "semanal",
           "e_range": "pon un número del 1 al 8", "e_path": "no encuentro esa carpeta: cópiala tal cual desde el "
                                                            "explorador de archivos",
           "e_choice": "elige uno de los números de la lista", "e_model": "escribe sonnet, haiku u opus",
           "e_topic": "solo letras sin tilde, números, - y _", "e_dup": "ese nombre ya está usado",
           "e_mode": "escribe f (fácil) o e (experto)",
           "done": "\n✅  Reino «{name}» listo. Siguiente paso: python3 kingdom.py servir --abrir   (o --simulado "
                   "para probarlo sin gastar tokens)\n", "kept": "  (se conservan las lecciones de {n} ayudantes)"},
    "en": {"intro": "\n👑  Let's set up your kingdom. Not sure what to type? Press Enter: the value in brackets "
                    "is fine.\n",
           "exists": "There is a kingdom in this folder already. To answer again: python3 kingdom.py init --redo",
           "mode": "Easy mode (4 questions, the rest by default) or expert (every option)? e = easy, x = expert",
           "name": "What is your kingdom called? (e.g. Ann's Workshop)",
           "king": "What is the king called, the agent that hands out the work? (e.g. Arthur)",
           "purpose": "What do you want it for? Type the number",
           "roles": "Which helpers do you want? Comma-separated numbers (Enter = the ones marked x)",
           "always": "Always there: {roles}",
           "building": "Folder of a project you want looked after (e.g. ~/projects/my-site; Enter when done)",
           "building_name": "  What do we call it?",
           "weekly": "How many tokens may it spend per week, in API USD? It stops by itself when reached "
                     "(e.g. 20)",
           "task": "And at most per task, in token USD? (e.g. 2)",
           "models": "Use the recommended models (Sonnet mostly, Haiku for simple jobs)? y/n",
           "model_of": "  Model for {role} (sonnet / haiku / opus)",
           "workers": "How many agents work at the same time? (1 to 8; more is faster and spends more)",
           "git": "Which name and e-mail sign the kingdom's commits? Saved in your projects only, not in your git "
                  "(e.g. Ann <ann@mail.com>)",
           "e_git": "type a name and an e-mail like this: Ann <ann@mail.com>",
           "git_set": "  (commit signature '{who}' set in: {where})",
           "ntfy": "Phone alerts with the free ntfy app: make up a channel name (e.g. ann-kingdom-7; Enter = "
                   "no alerts)",
           "e_number": "type a number above 0, for example 20", "e_task": "it cannot be more than the weekly "
                                                                         "limit",
           "e_range": "type a number from 1 to 8", "e_path": "I can't find that folder: copy it exactly from your "
                                                            "file explorer",
           "e_choice": "pick one of the numbers in the list", "e_model": "type sonnet, haiku or opus",
           "e_topic": "only plain letters, digits, - and _", "e_dup": "that name is taken",
           "e_mode": "type e (easy) or x (expert)",
           "done": "\n✅  Kingdom '{name}' is ready. Next step: python3 kingdom.py serve --open   (or --simulated "
                   "to try it without spending tokens)\n", "kept": "  (lessons kept for {n} helpers)"},
}
MODES = {"es": {"easy": ("f", "facil", "fácil", "easy"), "expert": ("e", "experto", "expert")},
         "en": {"easy": ("e", "easy", "facil"), "expert": ("x", "expert", "experto")}}
DEFAULTS = {"es": {"name": "Mi Reino", "king": "Arturo", "home": "reino"},
            "en": {"name": "My Kingdom", "king": "Arthur", "home": "kingdom"}}


class Asker:
    """ask(key, prompt, default, check): from `answers` if given (no prompt), else interactive with re-asking."""

    def __init__(self, answers=None, ask=input, out=print):
        self.answers, self.ask, self.out = answers, ask, out

    def __call__(self, key, prompt, default="", check=None):
        if self.answers is not None:
            value = self.answers.get(key, default)
            return check(value) if check else value
        while True:
            raw = self.ask(f"{prompt} [{default}]: ").strip()
            try:
                return check(raw or default) if check else (raw or default)
            except ValueError as e:
                self.out(f"  ✗ {e}")


def _positive(msg):
    def check(v):
        try:
            x = float(v)
        except (TypeError, ValueError):
            raise ValueError(msg)
        if x <= 0:
            raise ValueError(msg)
        return x
    return check


def slug(text):
    s = re.sub(r"[^a-z0-9_-]+", "-", str(text).lower()).strip("-")
    return s or "edificio"


def ask_roles(asker, q, lang, purpose, default_keys):
    optional = [k for k, v in roles.CATALOG.items() if not v.get("required")]
    if asker.answers is not None:
        chosen = asker.answers.get("roles", default_keys)
        bad = [k for k in chosen if k not in optional]
        if bad:
            raise ValueError(f"unknown roles: {bad}")
        return list(chosen)
    asker.out(q["always"].format(roles=", ".join(roles.role_id(k, lang) for k in roles.required_keys())))
    for i, k in enumerate(optional, 1):
        mark = "x" if k in default_keys else " "
        asker.out(f"  [{mark}] {i:>2}. {roles.role_id(k, lang):<14} {roles.CATALOG[k]['desc'][lang]}")
    default = ",".join(str(optional.index(k) + 1) for k in default_keys if k in optional)

    def check(v):
        try:
            nums = [int(x) for x in str(v).replace(" ", "").split(",") if x]
        except ValueError:
            raise ValueError(q["e_choice"])
        if not nums or any(n < 1 or n > len(optional) for n in nums):
            raise ValueError(q["e_choice"])
        return [optional[n - 1] for n in dict.fromkeys(nums)]
    return asker("roles", q["roles"], default, check)


def ask_buildings(asker, q, previous):
    if asker.answers is not None:
        if "buildings" not in asker.answers:
            return {n: b for n, b in previous.items() if b.get("path") != "."}
        out = {}
        for b in asker.answers.get("buildings", []):
            p = Path(b["path"]).expanduser()
            if not p.is_dir():
                raise ValueError(f"{q['e_path']}: {p}")
            out[slug(b.get("name") or p.name)] = {"path": str(p.resolve()), "description": b.get("description", "")}
        return out
    out = {n: b for n, b in previous.items() if b.get("path") != "."}
    for n, b in out.items():
        asker.out(f"  · {n}: {b['path']}")
    while True:
        raw = asker.ask(f"{q['building']}: ").strip()
        if not raw:
            return out
        p = Path(raw).expanduser()
        if not p.is_dir():
            asker.out(f"  ✗ {q['e_path']}")
            continue
        name = slug(asker.ask(f"{q['building_name']} [{slug(p.name)}]: ").strip() or p.name)
        if name in out:
            asker.out(f"  ✗ {q['e_dup']}")
            continue
        out[name] = {"path": str(p.resolve()), "description": ""}


def collect(asker, previous=None):
    """Ask everything and return the config dict (nothing is written here)."""
    prev = previous or {}

    def lang_check(v):
        v = str(v).lower()[:2]
        if v not in ("es", "en"):
            raise ValueError("es / en")
        return v
    lang = asker("language", "Idioma / Language (es/en)", prev.get("language", "es"), lang_check)
    q, d = Q[lang], DEFAULTS[lang]
    asker.out(q["intro"])

    def mode_check(v):
        v = str(v).strip().lower()
        for mode, words in MODES[lang].items():
            if v in words:
                return mode
        raise ValueError(q["e_mode"])
    # Answer files (tests, demo) default to expert so every given answer is used; people default to easy.
    mode = asker("mode", q["mode"], "expert" if asker.answers is not None else ("f" if lang == "es" else "e"),
                 mode_check)
    easy = mode == "easy"
    name = asker("name", q["name"], prev.get("name", d["name"]), lambda v: str(v).strip() or d["name"])
    king = prev.get("king", d["king"]) if easy else \
        asker("king", q["king"], prev.get("king", d["king"]), lambda v: str(v).strip() or d["king"])
    keys = list(roles.PURPOSES)
    for i, k in enumerate(keys, 1):
        p = roles.PURPOSES[k]
        asker.out(f"  {i}. {p['label'][lang]:<24} {p['example'][lang]}")

    def purpose_check(v):
        if v in keys or v in roles.PURPOSE_ALIASES:
            return roles.purpose_key(v)
        if str(v).isdigit() and 1 <= int(v) <= len(keys):
            return keys[int(v) - 1]
        raise ValueError(q["e_choice"])
    prev_purpose = roles.purpose_key(prev.get("purpose"))
    purpose = asker("purpose", q["purpose"], str(keys.index(prev_purpose) + 1) if asker.answers is None
                    else prev_purpose, purpose_check)
    prev_keys = [r["key"] for r in prev.get("roles", {}).values() if not roles.CATALOG[r["key"]].get("required")]
    template = roles.PURPOSES[purpose]["roles"]
    if easy:
        chosen = prev_keys or list(template)
        buildings = {n: b for n, b in prev.get("buildings", {}).items() if b.get("path") != "."}
    else:
        chosen = ask_roles(asker, q, lang, purpose, prev_keys or template)
        buildings = ask_buildings(asker, q, prev.get("buildings", {}))
    buildings = {d["home"]: {"path": ".", "description": name}, **buildings}
    weekly = asker("weekly_usd", q["weekly"], prev.get("budget", {}).get("weekly_usd", 20), _positive(q["e_number"]))

    def task_check(v):
        x = _positive(q["e_number"])(v)
        if x > weekly:
            raise ValueError(q["e_task"])
        return x
    default_cap = prev.get("budget", {}).get("task_usd", min(2, weekly))
    task_cap = min(default_cap, weekly) if easy else asker("task_usd", q["task"], default_cap, task_check)

    all_keys = roles.required_keys() + chosen
    models = {k: roles.CATALOG[k]["model"] for k in all_keys}
    if easy:  # the empty-queue king is the most frequent turn: haiku is enough; sonnet if the owner picks it
        models["king"] = "haiku"
    prev_models = {r["key"]: r["model"] for r in prev.get("roles", {}).values()}
    models.update({k: m for k, m in prev_models.items() if k in models})

    def model_check(v):
        if str(v).lower() not in MODELS:
            raise ValueError(q["e_model"])
        return str(v).lower()
    if asker.answers is not None:
        for k, m in (asker.answers.get("models") or {}).items():
            if k in models:
                models[k] = model_check(m)
    elif not easy and asker("models", q["models"], "s" if lang == "es" else "y").lower()[:1] in ("n",):
        for k in all_keys:
            models[k] = asker(f"model_{k}", q["model_of"].format(role=roles.role_id(k, lang)), models[k], model_check)

    def workers_check(v):
        try:
            n = int(v)
        except (TypeError, ValueError):
            raise ValueError(q["e_range"])
        if not 1 <= n <= 8:
            raise ValueError(q["e_range"])
        return n
    workers = prev.get("workers", 2) if easy else asker("workers", q["workers"], prev.get("workers", 2), workers_check)

    def topic_check(v):
        v = str(v or "").strip()
        if v and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", v):
            raise ValueError(q["e_topic"])
        return v
    prev_topic = (prev.get("notify") or {}).get("ntfy_topic", "")
    topic = prev_topic if easy else asker("ntfy_topic", q["ntfy"], prev_topic, topic_check)

    def git_check(v):
        if isinstance(v, dict):  # answer files may give {"name": ..., "email": ...}
            v = f"{v.get('name', '')} <{v.get('email', '')}>"
        try:
            name, email = doctor.parse_identity(v)
        except ValueError:
            raise ValueError(q["e_git"])
        return {"name": name, "email": email}
    prev_git = prev.get("git") or {}
    default_git = (f"{prev_git['name']} <{prev_git['email']}>" if prev_git.get("email")
                   else "{} <{}>".format(*doctor.DEFAULT_IDENTITY))
    git_id = asker("git", q["git"], default_git, git_check)

    return {
        "version": 1, "git": git_id, "name": name, "king": king, "language": lang, "purpose": purpose, "mode": mode,
        "roles": {roles.role_id(k, lang): {"key": k, "model": models[k]} for k in all_keys},
        "buildings": buildings,
        "budget": {"weekly_usd": weekly, "task_usd": task_cap},
        "workers": workers,
        "notify": {"ntfy_topic": topic, "server": (prev.get("notify") or {}).get("server", "https://ntfy.sh")},
        "director": prev.get("director", {"enabled": True, "idle_hours": 6}),
        "auditor": prev.get("auditor", {"every_hours": 24, "stale_days": 30}),
        "guards": prev.get("guards", {"models": ["haiku", "sonnet"]}),
        "permission_mode": prev.get("permission_mode", "acceptEdits"),
        "task_timeout_min": prev.get("task_timeout_min", 60),
        "web": prev.get("web", {"port": 8777}),
        "night": prev.get("night", {"until": "08:00", "share": 0.5}),
        "learning": prev.get("learning", {"min_tasks": 3, "worse_faults": 0.25, "worse_cost": 1.3}),
    }


def fill(template, cfg):
    lang = cfg["language"]
    role_lines = "\n".join(f"- **{rid}** ({r['model']}): {roles.CATALOG[r['key']]['desc'][lang]}"
                           for rid, r in cfg["roles"].items())
    building_lines = "\n".join(f"- **{n}**: `{b['path']}`" for n, b in cfg["buildings"].items())
    purpose = roles.PURPOSES[roles.purpose_key(cfg.get("purpose"))]
    values = {"name": cfg["name"], "king": cfg["king"], "purpose": purpose["label"][lang],
              "mission": purpose["mission"][lang],
              "roles": role_lines, "buildings": building_lines, "weekly": f"{cfg['budget']['weekly_usd']:g}",
              "task": f"{cfg['budget']['task_usd']:g}", "workers": str(cfg["workers"]),
              "notify": cfg["notify"]["ntfy_topic"] or ("sin avisos" if lang == "es" else "none")}
    for k, v in values.items():
        template = template.replace("{{" + k + "}}", v)
    return template


def python_cmd():
    """The Python running the wizard (on Windows `python3` often does not exist; this one surely does)."""
    return Path(sys.executable).as_posix() if sys.executable else "python3"


def constitution_name(lang):
    return "CONSTITUCION.md" if lang == "es" else "CONSTITUTION.md"


def write(root, cfg):
    """Write every generated file. Returns how many role files kept their lessons."""
    root = Path(root)
    lang = cfg["language"]
    (root / "state").mkdir(exist_ok=True)
    (root / "kingdom.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    const = root / constitution_name(lang)
    if const.exists():
        shutil.copy(const, const.with_suffix(".md.bak"))
    const.write_text(fill((HERE / "templates" / f"constitution.{lang}.md").read_text(encoding="utf-8"), cfg),
                     encoding="utf-8")
    playbook = root / "PLAYBOOK.md"
    if not playbook.exists():
        playbook.write_text(fill((HERE / "templates" / f"playbook.{lang}.md").read_text(encoding="utf-8"), cfg),
                            encoding="utf-8")
    agents = root / ".claude" / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    kept = 0
    for rid, r in cfg["roles"].items():
        f = agents / f"{rid}.md"
        old = lessons.read(f)
        kept += bool(old)
        f.write_text(roles.render(r["key"], lang, r["model"], cfg, old), encoding="utf-8")
    settings_file = root / ".claude" / "settings.json"
    settings = json.loads(settings_file.read_text(encoding="utf-8")) if settings_file.exists() else {}
    brake = (root / "brakes" / "brake.py").resolve()
    settings.setdefault("hooks", {})["PreToolUse"] = [{
        "matcher": "Bash|Read|Edit|Write|MultiEdit|NotebookEdit|Grep|Glob",
        "hooks": [{"type": "command", "command": f'"{python_cmd()}" "{brake}"'}]}]
    settings_file.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    skill = root / ".claude" / "skills" / "rey" / "SKILL.md"
    skill.parent.mkdir(parents=True, exist_ok=True)
    skill.write_text(fill((HERE / "templates" / f"skill-rey.{lang}.md").read_text(encoding="utf-8"), cfg),
                     encoding="utf-8")
    return kept


def set_identity(root, cfg):
    """Put the kingdom's commit signature in every adopted git building that has none of its own (its own
    .git/config only: never --global). Returns the paths changed."""
    who = cfg.get("git") or dict(zip(("name", "email"), doctor.DEFAULT_IDENTITY))
    done = []
    for b in cfg.get("buildings", {}).values():
        p = Path(b["path"]).expanduser()
        p = p if p.is_absolute() else (Path(root) / p).resolve()
        if not p.is_dir() or not doctor.is_repo(p) or doctor.identity(p, local=True):
            continue
        for key in ("name", "email"):
            subprocess.run(["git", "-C", str(p), "config", f"user.{key}", who[key]], capture_output=True)
        done.append(str(p))
    return done


def run(root, redo=False, answers=None, ask=input, out=print):
    root = Path(root)
    cfg_file = root / "kingdom.json"
    previous = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else None
    if previous and not redo:
        lang = previous.get("language", "en")
        out(Q[lang]["exists"])
        return None
    cfg = collect(Asker(answers, ask, out), previous if redo else None)
    kept = write(root, cfg)
    q = Q[cfg["language"]]
    signed = set_identity(root, cfg)
    if signed:
        out(q["git_set"].format(who=f"{cfg['git']['name']} <{cfg['git']['email']}>", where=", ".join(signed)))
    out(q["done"].format(name=cfg["name"]))
    if kept:
        out(q["kept"].format(n=kept))
    return cfg


if __name__ == "__main__":
    run(HERE, redo="--rehacer" in sys.argv or "--redo" in sys.argv)
