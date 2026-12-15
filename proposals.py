"""Pillar 1, SELF-CUSTOMIZING: the kingdom watches how it is used and proposes changes to itself.

    python3 kingdom.py proponer            # list pending proposals and answer each one with s/n (y/n)
    python3 kingdom.py proponer --si 3     # accept #3 without questions (also --no 3)
    python3 kingdom.py proponer --nueva '{"kind": "set_model", "role": "tester", "model": "sonnet"}' --motivo "..."

Proposals come from two places: `observe()` (rules, no AI, run by the health loop) and the king or the auditor
(`--nueva`). Nothing changes until the owner says yes. An accepted proposal is applied to kingdom.json (and the
role files), logged in the `changes` table with its undo, and measured later by learning.py, which undoes it if
things got worse.

Kinds: add_role {key} · retire_role {role} · set_model {role, model} · set_budget {task_usd | weekly_usd}
       set_workers {workers} · adopt {name, path} · playbook {add}
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

import roles

KINDS = ("add_role", "retire_role", "set_model", "set_budget", "set_workers", "adopt", "playbook")
MODELS = ("haiku", "sonnet", "opus")
SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (id INTEGER PRIMARY KEY, date TEXT, kind TEXT, payload TEXT, reason TEXT,
  origin TEXT, status TEXT DEFAULT 'pending', decided TEXT);
CREATE TABLE IF NOT EXISTS changes (id INTEGER PRIMARY KEY, date TEXT, proposal INTEGER, kind TEXT, payload TEXT,
  undo TEXT, role TEXT, status TEXT DEFAULT 'live', note TEXT);
"""
WORKED = {"es": "## Lo que funcionó", "en": "## What worked"}


def now(when=None):
    return (when or datetime.now()).isoformat(timespec="seconds")


def ensure(c):
    c.executescript(SCHEMA)


# ---------------------------------------------------------------- describing
def describe(kind, p, lang="en"):
    es = lang == "es"
    if kind == "add_role":
        return (f"Crear el rol {roles.role_id(p['key'], lang)}" if es else f"Add the role {roles.role_id(p['key'], lang)}")
    if kind == "retire_role":
        return f"Retirar el rol {p['role']}" if es else f"Retire the role {p['role']}"
    if kind == "set_model":
        return f"Pasar {p['role']} a {p['model']}" if es else f"Move {p['role']} to {p['model']}"
    if kind == "set_budget":
        k, v = next(iter(p.items()))
        what = {"task_usd": ("tope por tarea", "cap per task"), "weekly_usd": ("límite semanal", "weekly limit")}[k]
        return f"{what[0 if es else 1].capitalize()}: {v:g} USD" + (" de tokens" if es else " of tokens")
    if kind == "set_workers":
        return f"Agentes a la vez: {p['workers']}" if es else f"Agents at the same time: {p['workers']}"
    if kind == "adopt":
        return f"Adoptar {p['path']} como edificio «{p['name']}»" if es else f"Adopt {p['path']} as building '{p['name']}'"
    if kind == "playbook":
        return f"Añadir al playbook: {p['add']}" if es else f"Add to the playbook: {p['add']}"
    return kind


def validate(cfg, kind, p, root=None):
    """Raise ValueError with a plain message if the change cannot be applied to this kingdom."""
    if kind not in KINDS:
        raise ValueError(f"kind? {kind} ({', '.join(KINDS)})")
    rs = cfg.get("roles", {})
    if kind == "add_role":
        if p.get("key") not in roles.CATALOG:
            raise ValueError(f"role? {p.get('key')}")
        if roles.role_id(p["key"], cfg.get("language", "en")) in rs:
            raise ValueError("already there")
    elif kind == "retire_role":
        if p.get("role") not in rs:
            raise ValueError(f"role? {p.get('role')}")
        if roles.CATALOG.get(rs[p["role"]]["key"], {}).get("required"):
            raise ValueError("king, guard and auditor cannot be retired")
    elif kind == "set_model":
        if p.get("role") not in rs or p.get("model") not in MODELS:
            raise ValueError(f"role/model? {p}")
    elif kind == "set_budget":
        if len(p) != 1 or next(iter(p)) not in ("task_usd", "weekly_usd") or float(next(iter(p.values()))) <= 0:
            raise ValueError(f"budget? {p}")
        b = {**cfg["budget"], **{k: float(v) for k, v in p.items()}}
        if b["task_usd"] > b["weekly_usd"]:
            raise ValueError("task cap above the weekly limit")
    elif kind == "set_workers":
        if not 1 <= int(p.get("workers", 0)) <= 8:
            raise ValueError("workers: 1-8")
    elif kind == "adopt":
        path = Path(str(p.get("path", ""))).expanduser()
        if not path.is_dir():
            raise ValueError(f"folder? {path}")
        if not p.get("name") or p["name"] in cfg.get("buildings", {}):
            raise ValueError(f"name? {p.get('name')}")
    elif kind == "playbook":
        if not str(p.get("add", "")).strip():
            raise ValueError("empty line")


# ---------------------------------------------------------------- applying (pure on cfg + files)
def _save(root, cfg):
    (Path(root) / "kingdom.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _agent(root, rid):
    return Path(root) / ".claude" / "agents" / f"{rid}.md"


def apply(root, cfg, kind, p):
    """Apply one change, write kingdom.json and the files it touches. Returns (kind, payload) that undoes it."""
    validate(cfg, kind, p, root)
    lang = cfg.get("language", "en")
    undo = None
    if kind == "add_role":
        rid = roles.free_id(Path(root) / ".claude" / "agents", roles.role_id(p["key"], lang))
        model = p.get("model") or roles.CATALOG[p["key"]]["model"]
        cfg["roles"][rid] = {"key": p["key"], "model": model}
        f, retired = _agent(root, rid), _agent(root, rid).with_suffix(".md.retired")
        f.parent.mkdir(parents=True, exist_ok=True)
        if retired.exists():  # coming back keeps its lessons
            retired.replace(f)
        else:
            f.write_text(roles.render(p["key"], lang, model, cfg, name=rid), encoding="utf-8")
        undo = ("retire_role", {"role": rid})
    elif kind == "retire_role":
        r = cfg["roles"].pop(p["role"])
        f = _agent(root, p["role"])
        if f.exists():
            f.replace(f.with_suffix(".md.retired"))
        undo = ("add_role", {"key": r["key"], "model": r["model"]})
    elif kind == "set_model":
        old = cfg["roles"][p["role"]]["model"]
        cfg["roles"][p["role"]]["model"] = p["model"]
        f = _agent(root, p["role"])
        if f.exists():
            f.write_text(f.read_text(encoding="utf-8").replace(f"\nmodel: {old}\n", f"\nmodel: {p['model']}\n", 1),
                         encoding="utf-8")
        undo = ("set_model", {"role": p["role"], "model": old})
    elif kind == "set_budget":
        k, v = next(iter(p.items()))
        undo = ("set_budget", {k: cfg["budget"][k]})
        cfg["budget"][k] = float(v)
    elif kind == "set_workers":
        undo = ("set_workers", {"workers": cfg.get("workers", 1)})
        cfg["workers"] = int(p["workers"])
    elif kind == "adopt":
        cfg["buildings"][p["name"]] = {"path": str(Path(p["path"]).expanduser().resolve()),
                                       "description": p.get("description", "")}
        undo = ("unadopt", {"name": p["name"]})
    elif kind == "playbook":
        add_worked(Path(root) / "PLAYBOOK.md", p["add"], lang, maximum=None)
        undo = ("unplaybook", {"line": p["add"]})
    _save(root, cfg)
    return undo


def undo_change(root, cfg, kind, p):
    """Undo with the payload stored by apply(); two kinds have no forward twin."""
    if kind == "unadopt":
        cfg["buildings"].pop(p["name"], None)
        _save(root, cfg)
        return ("adopt", p)
    if kind == "unplaybook":
        remove_worked(Path(root) / "PLAYBOOK.md", p["line"])
        return ("playbook", {"add": p["line"]})
    return apply(root, cfg, kind, p)


# ---------------------------------------------------------------- the "what worked" section of the playbook
def _worked_lines(text, title):
    lines = text.splitlines()
    if title not in lines:
        return lines, None
    return lines, lines.index(title)


def add_worked(path, line, lang="en", maximum=10):
    """Append a trick to the playbook's "What worked" section (dedupe, FIFO cap). Returns True if added."""
    path, line = Path(path), " ".join(str(line).split())[:200]
    if not line or not path.exists():
        return False
    title = WORKED["es" if lang == "es" else "en"]
    text = path.read_text(encoding="utf-8")
    if title not in text.splitlines():
        text = text.rstrip("\n") + f"\n\n{title}\n"
    head, _, tail = text.partition(title + "\n")
    items = [l for l in tail.splitlines() if l.startswith("- ")]
    other = [l for l in tail.splitlines() if not l.startswith("- ")]
    if any(l[2:].strip().lower() == line.lower() for l in items):
        return False
    items.append(f"- {line}")
    if maximum:
        items = items[-maximum:]
    path.write_text(head + title + "\n" + "".join(l + "\n" for l in other if l.strip()) +
                    "".join(l + "\n" for l in items), encoding="utf-8")
    return True


def remove_worked(path, line):
    path = Path(path)
    if path.exists():
        text = path.read_text(encoding="utf-8")
        path.write_text("".join(l + "\n" for l in text.splitlines() if l.strip() != f"- {line}".strip()),
                        encoding="utf-8")


# ---------------------------------------------------------------- storing and deciding
def propose(c, cfg, kind, payload, reason="", origin="king", root=None, when=None):
    """Store a proposal. Returns its id, or None if an equal one is pending or was rejected in the last 14 days."""
    ensure(c)
    validate(cfg, kind, payload, root)
    body = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    since = now((when or datetime.now()) - timedelta(days=14))
    if c.execute("SELECT 1 FROM proposals WHERE kind=? AND payload=? AND (status='pending' OR "
                 "(status='rejected' AND decided>=?))", (kind, body, since)).fetchone():
        return None
    return c.execute("INSERT INTO proposals (date, kind, payload, reason, origin) VALUES (?,?,?,?,?)",
                     (now(when), kind, body, reason, origin)).lastrowid


def pending(c):
    ensure(c)
    return [dict(r, payload=json.loads(r["payload"])) for r in
            c.execute("SELECT * FROM proposals WHERE status='pending' ORDER BY id")]


def record(c, kind, payload, undo, proposal=None, when=None):
    """Log an applied change (also the owner's own edits from the web) so learning.py can measure it."""
    ensure(c)
    role = payload.get("role") or (undo[1].get("role") if undo else None)
    return c.execute("INSERT INTO changes (date, proposal, kind, payload, undo, role) VALUES (?,?,?,?,?,?)",
                     (now(when), proposal, kind, json.dumps(payload, ensure_ascii=False),
                      json.dumps(undo, ensure_ascii=False), role)).lastrowid


def decide(c, root, pid, yes, when=None):
    """The owner's answer. Yes -> applied, logged and measured later. Returns the change id (or None)."""
    ensure(c)
    row = c.execute("SELECT * FROM proposals WHERE id=? AND status='pending'", (pid,)).fetchone()
    if not row:
        raise ValueError(f"#{pid}?")
    if not yes:
        c.execute("UPDATE proposals SET status='rejected', decided=? WHERE id=?", (now(when), pid))
        return None
    cfg = json.loads((Path(root) / "kingdom.json").read_text(encoding="utf-8"))
    payload = json.loads(row["payload"])
    undo = apply(root, cfg, row["kind"], payload)
    c.execute("UPDATE proposals SET status='accepted', decided=? WHERE id=?", (now(when), pid))
    c.execute("INSERT INTO events (date, kind, text) VALUES (?,?,?)",
              (now(when), "change", describe(row["kind"], payload, cfg.get("language", "en"))))
    return record(c, row["kind"], payload, undo, pid, when)


# ---------------------------------------------------------------- observing (rules, no AI)
def observe(c, cfg, root=None, when=None):
    """Look at how the kingdom is used and store proposals. Returns the new ids. Rules:
    - a role on Haiku with 3+ faults in 14 days -> move it to Sonnet;
    - 3+ "code without its doc" faults in 14 days and no librarian -> add the librarian;
    - an optional role with no task in 30 days (kingdom older than 30 days) -> retire it;
    - week spend above 80% of the limit -> lower the cap per task by a quarter."""
    ensure(c)
    when = when or datetime.now()
    since14, since30 = now(when - timedelta(days=14)), now(when - timedelta(days=30))
    lang, new = cfg.get("language", "en"), []
    es = lang == "es"

    def add(kind, payload, reason):
        try:
            pid = propose(c, cfg, kind, payload, reason, "observe", root, when)
        except ValueError:
            return
        if pid:
            new.append(pid)
    for rid, r in cfg.get("roles", {}).items():
        n = c.execute("SELECT COUNT(*) FROM faults WHERE role=? AND date>=?", (rid, since14)).fetchone()[0]
        if r.get("model") == "haiku" and n >= 3:
            add("set_model", {"role": rid, "model": "sonnet"},
                f"{n} faltas en 14 días con Haiku" if es else f"{n} faults in 14 days on Haiku")
    undoc = c.execute("SELECT COUNT(*) FROM faults WHERE type='undocumented' AND date>=?", (since14,)).fetchone()[0]
    if undoc >= 3 and not any(r.get("key") == "librarian" for r in cfg.get("roles", {}).values()):
        add("add_role", {"key": "librarian"}, f"{undoc} veces código sin documento" if es
            else f"{undoc} times code without its doc")
    first = c.execute("SELECT MIN(created) FROM tasks").fetchone()[0]
    if first and first < since30:
        for rid, r in cfg.get("roles", {}).items():
            if roles.CATALOG.get(r.get("key"), {}).get("required"):
                continue
            if not c.execute("SELECT 1 FROM tasks WHERE role=? AND created>=? LIMIT 1", (rid, since30)).fetchone():
                add("retire_role", {"role": rid}, "sin tareas en 30 días" if es else "no tasks in 30 days")
    week = (when - timedelta(days=when.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    spent = c.execute("SELECT COALESCE(SUM(cost),0) FROM tasks WHERE finished>=?", (now(week),)).fetchone()[0]
    limit, cap = float(cfg["budget"]["weekly_usd"]), float(cfg["budget"]["task_usd"])
    if spent > .8 * limit and cap > .25:
        add("set_budget", {"task_usd": round(cap * .75, 2)},
            f"gasto de tokens al {100 * spent / limit:.0f} % del límite" if es
            else f"token spend at {100 * spent / limit:.0f}% of the limit")
    return new
