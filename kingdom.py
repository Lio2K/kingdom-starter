#!/usr/bin/env python3
"""kingdom-starter: a city of Claude Code agents working from a queue.

    python3 kingdom.py init                 # guided setup (asks everything; --rehacer to ask again)
    python3 kingdom.py tarea <building> <role> "<brief>" --rutas <path> ...
    python3 kingdom.py servir --abrir       # workers + local web: the workshop, settings and a chat with the king
    python3 kingdom.py proponer             # SELF-CUSTOMIZING: the king's proposals, answered with a yes
    python3 kingdom.py medir <role> <date>  # SELF-TEACHING: cost and faults per task before and after a change
    python3 kingdom.py noche                # AUTONOMOUS: work until morning with a cap, then a summary
    python3 kingdom.py evaluar <path>       # READ-ONLY: what an existing setup would adopt and what would clash
    python3 kingdom.py integrar <path>      # module by module: what each adds to your setup; --plan for an AI

Every command also has an English alias (task, tasks, serve --simulated, propose, measure, night, check...).
Standard library only. MIT licence, by Lio2K.
"""
import argparse
import errno
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import doctor  # noqa: E402
import guards  # noqa: E402
import health  # noqa: E402
import learning  # noqa: E402
import lessons  # noqa: E402
import modules  # noqa: E402
import night  # noqa: E402
import proposals  # noqa: E402
import roles  # noqa: E402

ROOT = Path(os.environ.get("KINGDOM_HOME") or HERE)
SIM_DELAY = float(os.environ.get("KINGDOM_SIM_DELAY", "0.4"))
OPEN = ("pending", "running")

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY, created TEXT, building TEXT, role TEXT, brief TEXT, routes TEXT DEFAULT '[]',
  status TEXT DEFAULT 'pending', priority INTEGER DEFAULT 0, reviews INTEGER, model TEXT, started TEXT,
  finished TEXT, heartbeat TEXT, cost REAL DEFAULT 0, report TEXT, error TEXT, attempts INTEGER DEFAULT 0,
  base TEXT, dirty TEXT, worker TEXT, simulated INTEGER DEFAULT 0, chat INTEGER DEFAULT 0, verdict TEXT);
CREATE TABLE IF NOT EXISTS faults (id INTEGER PRIMARY KEY, date TEXT, role TEXT, task INTEGER, type TEXT,
  detail TEXT, origin TEXT);
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, date TEXT, kind TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""

TEXT = {
    "es": {"no_config": "Aún no hay reino. Ejecuta: python3 kingdom.py init",
           "queued": "Tarea #{id} en cola ({building}/{role}).",
           "director": "La cola está vacía. Mira qué ha terminado (python3 kingdom.py tareas --todas) y encarga "
                       "el siguiente paso con python3 kingdom.py tarea. Si no hay nada que valga la pena, dilo.",
           "auditor": "Auditoría periódica: revisa las faltas y las lecciones y escribe tus propuestas en {file}.",
           "paused_budget": "Reino en pausa: gasto semanal {spent:.2f} $ de {limit:.2f} $.",
           "task_failed": "Tarea #{id} bloqueada", "serving": "{name} en marcha: http://127.0.0.1:{port}",
           "sim_done": "[simulado] {role} terminó: {brief}",
           "sim_lesson": "Comprueba con un comando cada cosa que afirmes antes de informar.",
           "sim_next": "Siguiente paso (simulado): revisa lo hecho y deja una nota en NOTAS.md.",
           "footer": "\n\nTarea #{id}. Rutas: {routes}. Al terminar, informe de máximo 10 líneas.",
           "ok_publish": "OK para publicar hasta {until}.",
           "chat": "\n\nEs un mensaje del dueño desde la web. Contesta en 3-5 líneas, en llano. Si hace falta, encarga "
                   "tareas o propón cambios con python3 kingdom.py proponer --nueva (el dueño los acepta con un sí).",
           "sim_chat": "[simulado] {king}: recibido «{text}». Lo apunto y encargo el siguiente paso.",
           "ask": "¿Aplicar? (s/n) ", "applied": "Aplicado y registrado (cambio #{id}).", "rejected": "Descartado.",
           "no_proposals": "No hay propuestas pendientes.", "night_start": "Modo noche hasta {end}, tope {cap:.2f} "
                                                                           "USD de tokens.",
           "spend": "{spent:.2f} / {limit} USD de tokens esta semana · tope {cap} por tarea",
           "recent": "\n\nÚltimas tareas y su veredicto (lee el informe de las «no cumplido» antes de encargar "
                     "nada; si hace falta, repite el encargo con su lección):\n{rows}",
           "verdicts": {"ok": "ok", "fail": "no cumplido", None: "sin revisar"},
           "signed": "Tarea #{id}: {repo} no tenía firma para los commits; se usa la del reino ({who}).",
           "tasks_hint": "(las últimas {n}; el historial entero con --todas)",
           "module_off": "El módulo «{name}» está desactivado en kingdom.json (modules)."},
    "en": {"no_config": "No kingdom yet. Run: python3 kingdom.py init",
           "queued": "Task #{id} queued ({building}/{role}).",
           "director": "The queue is empty. Look at what finished (python3 kingdom.py tasks --all) and queue the "
                       "next step with python3 kingdom.py task. If nothing is worth doing, say so.",
           "auditor": "Periodic audit: review faults and lessons and write your proposals in {file}.",
           "paused_budget": "Kingdom paused: weekly spend {spent:.2f} $ of {limit:.2f} $.",
           "task_failed": "Task #{id} blocked", "serving": "{name} is running: http://127.0.0.1:{port}",
           "sim_done": "[simulated] {role} finished: {brief}",
           "sim_lesson": "Check every claim with a command before reporting.",
           "sim_next": "Next step (simulated): review what was done and leave a note in NOTES.md.",
           "footer": "\n\nTask #{id}. Routes: {routes}. When done, report in 10 lines max.",
           "ok_publish": "OK to publish until {until}.",
           "chat": "\n\nThis is a message from the owner through the web. Answer in 3-5 plain lines. If needed, "
                   "queue tasks or propose changes with python3 kingdom.py propose --new (the owner accepts with a yes).",
           "sim_chat": "[simulated] {king}: got «{text}». Noted; queuing the next step.",
           "ask": "Apply it? (y/n) ", "applied": "Applied and logged (change #{id}).", "rejected": "Dropped.",
           "no_proposals": "No pending proposals.", "night_start": "Night mode until {end}, cap {cap:.2f} USD of "
                                                                  "tokens.",
           "spend": "{spent:.2f} / {limit} USD of tokens this week · cap {cap} per task",
           "recent": "\n\nLatest tasks and their verdict (read the report of every 'not met' one before queuing "
                     "anything; if needed, queue it again with its lesson):\n{rows}",
           "verdicts": {"ok": "ok", "fail": "not met", None: "not reviewed"},
           "signed": "Task #{id}: {repo} had no commit signature; using the kingdom's ({who}).",
           "tasks_hint": "(the last {n}; the whole history with --all)",
           "module_off": "Module «{name}» is off in kingdom.json (modules)."},
}


def now():
    return datetime.now().isoformat(timespec="seconds")


def t(cfg, key, **kw):
    return TEXT.get(cfg.get("language", "en"), TEXT["en"])[key].format(**kw)


def verdict_word(cfg, verdict):
    return TEXT.get(cfg.get("language", "en"), TEXT["en"])["verdicts"].get(verdict, verdict)


# ---------------------------------------------------------------- config and storage
def config_path(root=None):
    return Path(root or ROOT) / "kingdom.json"


def load_config(root=None):
    p = config_path(root)
    if not p.exists():
        raise SystemExit(TEXT["es"]["no_config"] + "\n" + TEXT["en"]["no_config"])
    return json.loads(p.read_text(encoding="utf-8"))


def connect(root=None):
    state = Path(root or ROOT) / "state"
    state.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(state / "kingdom.db", timeout=30, isolation_level=None, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript(SCHEMA)
    proposals.ensure(c)
    for column in ("chat INTEGER DEFAULT 0", "verdict TEXT"):  # databases made by an older version
        try:
            c.execute(f"ALTER TABLE tasks ADD COLUMN {column}")
        except sqlite3.OperationalError:
            pass
    return c


def meta_get(c, key, default=None):
    r = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def meta_set(c, key, value):
    c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?,?)", (key, None if value is None else str(value)))


def role_file(root, role):
    return Path(root or ROOT) / ".claude" / "agents" / f"{role}.md"


def building_path(cfg, name, root=None):
    p = Path(cfg["buildings"][name]["path"]).expanduser()
    return p if p.is_absolute() else (Path(root or ROOT) / p).resolve()


def kingdom_building(cfg):
    """The building that is the kingdom itself (path '.')."""
    return next((n for n, b in cfg.get("buildings", {}).items() if b.get("path") == "."), None)


# ---------------------------------------------------------------- queue
def add_task(c, cfg, building, role, brief, routes=(), priority=0, reviews=None, model=None, chat=False):
    if building not in cfg.get("buildings", {}):
        raise ValueError(f"building? {building} ({', '.join(cfg.get('buildings', {}))})")
    if role not in cfg.get("roles", {}):
        raise ValueError(f"role? {role} ({', '.join(cfg.get('roles', {}))})")
    if not (brief or "").strip():
        raise ValueError("empty brief")
    routes = [r.strip().strip("/") for r in (routes or []) if r.strip().strip("/")]
    model = model or cfg["roles"][role].get("model", "sonnet")
    return c.execute("INSERT INTO tasks (created, building, role, brief, routes, priority, reviews, model, chat) "
                     "VALUES (?,?,?,?,?,?,?,?,?)", (now(), building, role, brief.strip(), json.dumps(routes),
                                                    priority, reviews, model, int(bool(chat)))).lastrowid


def overlaps(a, b):
    """Two tasks clash if they write in the same building and one route contains the other."""
    if a["building"] != b["building"]:
        return False
    ra, rb = json.loads(a["routes"] or "[]"), json.loads(b["routes"] or "[]")
    return any(x == y or x.startswith(y + "/") or y.startswith(x + "/") for x in ra for y in rb)


def week_start(when=None):
    when = when or datetime.now()
    return (when - timedelta(days=when.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


def week_spend(c, when=None):
    return c.execute("SELECT COALESCE(SUM(cost),0) FROM tasks WHERE finished>=?",
                     (week_start(when).isoformat(timespec="seconds"),)).fetchone()[0]


def budget_ok(c, cfg, when=None):
    return week_spend(c, when) < float(cfg.get("budget", {}).get("weekly_usd", 0) or 0)


def claim(c, cfg, worker="w0"):
    """Take the next pending task atomically, skipping those that clash with a running one."""
    if meta_get(c, "paused") or not budget_ok(c, cfg) or night.over(c, meta_get):
        return None
    c.execute("BEGIN IMMEDIATE")
    try:
        running = c.execute("SELECT * FROM tasks WHERE status='running'").fetchall()
        for task in c.execute("SELECT * FROM tasks WHERE status='pending' ORDER BY priority DESC, id").fetchall():
            if any(overlaps(task, r) for r in running):
                continue
            c.execute("UPDATE tasks SET status='running', started=?, heartbeat=?, worker=?, attempts=attempts+1 "
                      "WHERE id=? AND status='pending'", (now(), now(), worker, task["id"]))
            c.execute("COMMIT")
            return c.execute("SELECT * FROM tasks WHERE id=?", (task["id"],)).fetchone()
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK")
        raise
    return None


def finish(c, task_id, status, report, cost, error=None):
    c.execute("UPDATE tasks SET status=?, finished=?, report=?, cost=?, error=? WHERE id=?",
              (status, now(), report, cost, error, task_id))


# ---------------------------------------------------------------- faults, lessons, notices
def add_fault(c, cfg, root, role, task, kind, detail, origin):
    c.execute("INSERT INTO faults (date, role, task, type, detail, origin) VALUES (?,?,?,?,?,?)",
              (now(), role, task, kind, detail, origin))
    if roles.key_of(role, cfg) != "guard" and modules.on(cfg, "lessons"):  # guard's own: the auditor's job
        lessons.add(role_file(root, role), kind, task or 0, detail)


def import_brake_faults(c, cfg, root=None):
    """Brake faults land in state/faults.jsonl (the hook has no database): move them into the faults table."""
    f = Path(root or ROOT) / "state" / "faults.jsonl"
    if not f.exists():
        return 0
    rows = f.read_text(encoding="utf-8").splitlines()
    f.write_text("", encoding="utf-8")
    n = 0
    for line in rows:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        add_fault(c, cfg, root, d.get("role") or "owner", d.get("task"), d.get("rule", "brake"),
                  d.get("detail", ""), "brake")
        n += 1
    return n


def notify(c, cfg, title, text="", send=True):
    c.execute("INSERT INTO events (date, kind, text) VALUES (?,?,?)", (now(), "notice", f"{title}: {text}"[:500]))
    topic = (cfg.get("notify") or {}).get("ntfy_topic")
    if not (send and topic and modules.on(cfg, "notify")) or os.environ.get("KINGDOM_NO_NOTIFY"):
        return False
    server = (cfg.get("notify") or {}).get("server", "https://ntfy.sh").rstrip("/")
    try:
        req = urllib.request.Request(f"{server}/{topic}", data=text.encode()[:3000], method="POST",
                                     headers={"Title": title.encode("ascii", "ignore").decode()[:120]})
        urllib.request.urlopen(req, timeout=10).close()
        return True
    except OSError:
        return False


def log_error(root, text):
    p = Path(root or ROOT) / "state" / "errors.log"
    with open(p, "a", encoding="utf-8") as f:
        f.write(f"{now()} {text}\n")


# ---------------------------------------------------------------- running a task
def run_claude(prompt, model, cwd, cap, settings, system, env, tools, mode, timeout):
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", model, "--max-budget-usd", str(cap),
           "--settings", str(settings), "--append-system-prompt", system, "--permission-mode", mode]
    if tools:
        cmd += ["--allowedTools", tools]
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env={**os.environ, **env})
        d = json.loads(p.stdout)
        return d.get("result", "") or "", float(d.get("total_cost_usd") or 0), bool(d.get("is_error"))
    except subprocess.TimeoutExpired:
        return "timeout", 0.0, True
    except (ValueError, OSError) as e:
        return f"claude failed: {e}", 0.0, True


def simulate(c, cfg, task):
    """--simulado: no claude, no tokens. Guards fail tasks whose brief says [falla]/[fail]; the king queues one
    follow-up the first time, so the demo shows the whole loop."""
    time.sleep(SIM_DELAY)
    key = roles.key_of(task["role"], cfg)
    es = cfg.get("language") == "es"
    if key == "guard":
        orig = c.execute("SELECT brief FROM tasks WHERE id=?", (task["reviews"],)).fetchone()
        bad = orig and ("[falla]" in orig["brief"] or "[fail]" in orig["brief"])
        word = "VEREDICTO" if es else "VERDICT"
        return (f"{word}: FALLA: {t(cfg, 'sim_lesson')}" if es else f"{word}: FAIL: {t(cfg, 'sim_lesson')}") \
            if bad else f"{word}: OK", 0.004, False
    if key == "king" and task["chat"]:
        return t(cfg, "sim_chat", king=cfg.get("king", "King"), text=" ".join(task["brief"].split())[:80]), 0.01, False
    if key == "king":
        kings = c.execute("SELECT COUNT(*) FROM tasks WHERE role=?", (task["role"],)).fetchone()[0]
        workers = [r for r, v in cfg["roles"].items() if not roles.CATALOG.get(v.get("key"), {}).get("required")]
        if kings <= 1 and workers:
            add_task(c, cfg, next(iter(cfg["buildings"])), workers[0], t(cfg, "sim_next"))
    return t(cfg, "sim_done", role=task["role"], brief=task["brief"][:80]), 0.02, False


def body_of(path):
    text = Path(path).read_text(encoding="utf-8") if Path(path).exists() else ""
    return text.split("---", 2)[2].strip() if text.startswith("---") and text.count("---") >= 2 else text


def execute(c, cfg, task, root=None, simulated=False):
    root = Path(root or ROOT)
    cwd = building_path(cfg, task["building"], root)
    routes = json.loads(task["routes"] or "[]")
    base, dirty_before = guards.head(cwd), guards.dirty_files(cwd)
    c.execute("UPDATE tasks SET base=?, dirty=?, simulated=? WHERE id=?",
              (base, json.dumps(dirty_before), int(simulated), task["id"]))
    if simulated:
        text, cost, error = simulate(c, cfg, task)
    else:
        env = {"KINGDOM_ROOT": str(root), "KINGDOM_TASK": str(task["id"]), "KINGDOM_ROLE": task["role"],
               "KINGDOM_ROUTES": json.dumps(routes), "KINGDOM_LANG": cfg.get("language", "en")}
        env.update(commit_identity(c, cfg, task, cwd))
        prompt = task["brief"] + (t(cfg, "chat") if task["chat"] else "") + \
            t(cfg, "footer", id=task["id"], routes=", ".join(routes) or "-")
        role_cfg = cfg["roles"][task["role"]]
        tools = roles.CATALOG.get(role_cfg.get("key"), {}).get("tools", "")
        stop = threading.Event()
        threading.Thread(target=_heartbeat, args=(root, task["id"], stop), daemon=True).start()
        try:
            text, cost, error = run_claude(prompt, task["model"], cwd, cfg["budget"]["task_usd"],
                                           root / ".claude" / "settings.json", body_of(role_file(root, task["role"])),
                                           env, tools, cfg.get("permission_mode", "acceptEdits"),
                                           int(cfg.get("task_timeout_min", 60)) * 60)
        finally:
            stop.set()
    finish(c, task["id"], "blocked" if error else "done", text, cost, "error" if error else None)
    after_task(c, cfg, dict(c.execute("SELECT * FROM tasks WHERE id=?", (task["id"],)).fetchone()), root, simulated)


def commit_identity(c, cfg, task, cwd):
    """If the brief asks for a commit and git has no signature in the building, sign with the kingdom's (only for
    this task, through git's environment variables: no config is changed) and leave a notice. Returns env vars."""
    if not guards.asks_commit(task["brief"]) or not doctor.is_repo(cwd) or doctor.identity(cwd):
        return {}
    who = cfg.get("git") or dict(zip(("name", "email"), doctor.DEFAULT_IDENTITY))
    c.execute("INSERT INTO events (date, kind, text) VALUES (?,?,?)",
              (now(), "notice", t(cfg, "signed", id=task["id"], repo=cwd, who=f"{who['name']} <{who['email']}>")))
    return {"GIT_AUTHOR_NAME": who["name"], "GIT_AUTHOR_EMAIL": who["email"],
            "GIT_COMMITTER_NAME": who["name"], "GIT_COMMITTER_EMAIL": who["email"]}


def _heartbeat(root, task_id, stop):
    c = connect(root)
    while not stop.wait(30):
        c.execute("UPDATE tasks SET heartbeat=? WHERE id=?", (now(), task_id))
    c.close()


def after_task(c, cfg, task, root=None, simulated=False):
    """Guards: mechanical checks, then a review by a different model. Faults become lessons."""
    import_brake_faults(c, cfg, root)
    key = roles.key_of(task["role"], cfg)
    if task["status"] == "blocked":
        notify(c, cfg, t(cfg, "task_failed", id=task["id"]), (task["report"] or "")[:300], send=not simulated)
        return
    if key == "guard":
        verdict, lesson = guards.parse_verdict(task["report"])
        orig = c.execute("SELECT * FROM tasks WHERE id=?", (task["reviews"],)).fetchone() if task["reviews"] else None
        if orig and verdict and orig["verdict"] != "fail":  # a mechanical «not met» stands
            c.execute("UPDATE tasks SET verdict=? WHERE id=?", (verdict, orig["id"]))
        if orig and verdict == "fail":
            add_fault(c, cfg, root, orig["role"], orig["id"], "review", lesson, "guard")
        elif orig and verdict == "ok" and lesson:  # what worked goes to the playbook (self-teaching)
            proposals.add_worked(Path(root or ROOT) / "PLAYBOOK.md", f"{lesson} (#{orig['id']}, {orig['role']})",
                                 cfg.get("language", "en"))
        return
    if key in ("king", "auditor") or not modules.on(cfg, "guards"):
        return
    cwd = building_path(cfg, task["building"], root)
    committed = [l for l in guards.git(cwd, "diff", "--name-only", f"{task['base']}..HEAD").splitlines() if l] \
        if task["base"] else []
    lang = cfg.get("language", "en")
    faults = guards.mechanical(task["report"], committed, json.loads(task["dirty"] or "[]"), guards.dirty_files(cwd),
                               json.loads(task["routes"] or "[]"), task["cost"], cfg["budget"].get("task_usd"), lang,
                               brief=task["brief"], moved=guards.head(cwd) != task["base"])
    for kind, detail in faults:
        add_fault(c, cfg, root, task["role"], task["id"], kind, detail, "mechanical")
    if any(kind == guards.no_commit_kind(lang) for kind, _ in faults):
        # Asked for a commit, made none: not met, no model needed (and no tokens spent on a review).
        c.execute("UPDATE tasks SET verdict='fail' WHERE id=?", (task["id"],))
        return
    guard = roles.id_for(cfg, "guard")
    if guard in cfg["roles"]:
        model = guards.pick_model(task["model"], cfg.get("guards", {}).get("models"))
        add_task(c, cfg, task["building"], guard,
                 guards.review_prompt({**task, "brief": task["brief"]}, task["report"], "\n".join(committed),
                                      cfg.get("language", "en")), priority=10, reviews=task["id"], model=model)


# ---------------------------------------------------------------- director and auditor
def queue_empty(c):
    return not c.execute("SELECT 1 FROM tasks WHERE status IN ('pending','running') LIMIT 1").fetchone()


def director_tick(c, cfg, when=None):
    """When the queue empties and something finished since the king's last turn, the king plans the next step.
    Also every `director.idle_hours` even without news. Returns the new task id or None."""
    d = cfg.get("director", {})
    king = roles.id_for(cfg, "king")
    if not d.get("enabled", True) or not modules.on(cfg, "king") or king not in cfg.get("roles", {}) or not queue_empty(c) \
            or not budget_ok(c, cfg, when) or meta_get(c, "paused") or night.over(c, meta_get):
        return None
    when = when or datetime.now()
    last = meta_get(c, "director_last")
    news = c.execute("SELECT 1 FROM tasks WHERE status='done' AND role!=? AND id>? LIMIT 1",
                     (king, int(meta_get(c, "director_last_id", 0)))).fetchone()
    idle = last and when - datetime.fromisoformat(last) >= timedelta(hours=float(d.get("idle_hours", 6)))
    if last and not news and not idle:
        return None
    meta_set(c, "director_last", when.isoformat(timespec="seconds"))
    meta_set(c, "director_last_id", c.execute("SELECT COALESCE(MAX(id),0) FROM tasks").fetchone()[0])
    recent = recent_lines(c, cfg, exclude_role=king)
    brief = t(cfg, "director") + (t(cfg, "recent", rows="\n".join(recent)) if recent else "")
    return add_task(c, cfg, kingdom_building(cfg) or next(iter(cfg["buildings"])), king, brief)


def recent_lines(c, cfg, n=10, exclude_role=None):
    """One line per finished task, newest first, with its guard verdict: what the king reads before planning."""
    rows = c.execute("SELECT * FROM tasks WHERE status IN ('done','blocked') AND role!=? AND chat=0 "
                     "AND reviews IS NULL ORDER BY id DESC LIMIT ?", (exclude_role or "", n))
    return [f"#{r['id']} {r['building']}/{r['role']} {r['status']} · {verdict_word(cfg, r['verdict'])} · "
            f"{' '.join(r['brief'].split())[:70]}" for r in rows]


def proposals_file(cfg):
    return "PROPUESTAS.md" if cfg.get("language") == "es" else "PROPOSALS.md"


def auditor_tick(c, cfg, root=None, when=None, force=False):
    """Every `auditor.every_hours`: prune stale lessons (no AI) and queue the auditor to propose playbook changes."""
    when = when or datetime.now()
    last = meta_get(c, "auditor_last")
    every = timedelta(hours=float(cfg.get("auditor", {}).get("every_hours", 24)))
    if not force and (not last or when - datetime.fromisoformat(last) < every):
        if not last:
            meta_set(c, "auditor_last", when.isoformat(timespec="seconds"))
        return None
    meta_set(c, "auditor_last", when.isoformat(timespec="seconds"))
    # Self-teaching: keep or undo every change that has enough tasks after it; then look for new proposals.
    lessons_on, proposals_on = modules.on(cfg, "lessons"), modules.on(cfg, "proposals")
    if lessons_on:
        learning.review_changes(c, cfg, root or ROOT, lambda text: notify(c, cfg, "Learning", text), when)
    if proposals_on:
        proposals.observe(c, cfg, root or ROOT, when)
    cfg = load_config(root)
    stale = int(cfg.get("auditor", {}).get("stale_days", 30))
    since = (when - timedelta(days=stale)).isoformat(timespec="seconds")
    for role in cfg.get("roles", {}) if lessons_on else ():
        recent = {r["type"] for r in c.execute("SELECT type FROM faults WHERE role=? AND date>=?", (role, since))}
        removed = lessons.prune(role_file(root, role), recent, stale, today=when.date())
        if removed:
            c.execute("INSERT INTO events (date, kind, text) VALUES (?,?,?)",
                      (now(), "audit", f"{role}: -{len(removed)} lessons"))
    auditor, home = roles.id_for(cfg, "auditor"), kingdom_building(cfg)
    if not (lessons_on or proposals_on) or auditor not in cfg.get("roles", {}) or not home \
            or not budget_ok(c, cfg, when):
        return None
    return add_task(c, cfg, home, auditor, t(cfg, "auditor", file=proposals_file(cfg)), routes=[proposals_file(cfg)],
                    priority=-1)


# ---------------------------------------------------------------- server
def api_state(c, cfg, simulated=False, root=None):
    rows = [dict(r) for r in c.execute("SELECT id, building, role, status, brief, cost, created, started, finished "
                                       "FROM tasks WHERE chat=0 ORDER BY id DESC LIMIT 400")]
    for r in rows:
        r["brief"] = r["brief"][:140]
    buildings = []
    for name, b in cfg.get("buildings", {}).items():
        mine = [r for r in rows if r["building"] == name]
        buildings.append({"name": name, "description": b.get("description", ""),
                          "running": [{"id": r["id"], "role": r["role"]} for r in mine if r["status"] == "running"],
                          "pending": sum(r["status"] == "pending" for r in mine),
                          "done": sum(r["status"] == "done" for r in mine)})
    week = week_start().isoformat(timespec="seconds")
    return {
        "name": cfg.get("name"), "king": cfg.get("king"), "language": cfg.get("language", "en"),
        "simulated": simulated, "paused": meta_get(c, "paused"), "workers": cfg.get("workers", 1),
        "night": meta_get(c, "night_until"),
        "buildings": buildings,
        "running": [r for r in rows if r["status"] == "running"],
        "queue": sorted([r for r in rows if r["status"] == "pending"], key=lambda r: r["id"])[:20],
        "recent": [r for r in rows if r["status"] in ("done", "blocked")][:12],
        "spend": {"week": round(week_spend(c), 4), "limit": cfg["budget"]["weekly_usd"],
                  "task_cap": cfg["budget"]["task_usd"]},
        "faults_week": c.execute("SELECT COUNT(*) FROM faults WHERE date>=?", (week,)).fetchone()[0],
        "lessons": sum(len(lessons.read(role_file(root, r))) for r in cfg.get("roles", {})),
        "proposals": [dict(p, text=proposals.describe(p["kind"], p["payload"], cfg.get("language", "en")))
                      for p in proposals.pending(c)],
        "summary": night.latest_summary(root or ROOT),
        "events": [dict(r) for r in c.execute("SELECT date, kind, text FROM events ORDER BY id DESC LIMIT 8")],
    }


def api_config(cfg):
    """What the settings page needs: current roles and the catalog, caps, workers and buildings."""
    lang = cfg.get("language", "en")
    active = {r["key"] for r in cfg.get("roles", {}).values()}
    return {
        "language": lang, "name": cfg.get("name"), "king": cfg.get("king"),
        "purpose": roles.PURPOSES[roles.purpose_key(cfg.get("purpose"))]["label"][lang],
        "roles": [{"id": rid, "key": r["key"], "model": r["model"], "desc": roles.CATALOG[r["key"]]["desc"][lang],
                   "required": bool(roles.CATALOG[r["key"]].get("required"))} for rid, r in cfg["roles"].items()],
        "catalog": [{"key": k, "id": v["id"][lang], "desc": v["desc"][lang]} for k, v in roles.CATALOG.items()
                    if k not in active],
        "models": list(proposals.MODELS), "budget": cfg["budget"], "workers": cfg.get("workers", 1),
        "buildings": [{"name": n, "path": b["path"]} for n, b in cfg.get("buildings", {}).items()],
    }


def api_chat(c):
    rows = c.execute("SELECT id, brief, status, report, created FROM tasks WHERE chat=1 ORDER BY id DESC LIMIT 20")
    return [{"id": r["id"], "text": r["brief"], "status": r["status"], "reply": r["report"] or "",
             "date": r["created"]} for r in rows][::-1]


def owner_change(c, root, kind, payload):
    """A change made by the owner with a button: applied now, logged and measured like an accepted proposal."""
    cfg = load_config(root)
    undo = proposals.apply(root, cfg, kind, payload)
    c.execute("INSERT INTO events (date, kind, text) VALUES (?,?,?)",
              (now(), "change", proposals.describe(kind, payload, cfg.get("language", "en"))))
    return proposals.record(c, kind, payload, undo)


ASSET_TYPES = {".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp"}


def make_handler(root, simulated, port=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code, data):
            self._send(code, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in ("/api/state", "/api/config", "/api/chat"):
                c = connect(root)
                try:
                    cfg = load_config(root)
                    data = {"/api/state": lambda: api_state(c, cfg, simulated, root),
                            "/api/config": lambda: api_config(cfg), "/api/chat": lambda: api_chat(c)}[path]()
                finally:
                    c.close()
                return self._json(200, data)
            if path in ("/", "/index.html"):
                return self._send(200, (HERE / "web" / "index.html").read_bytes(), "text/html; charset=utf-8")
            name = path.rsplit("/", 1)[-1]
            asset = HERE / "assets" / name
            if path == f"/assets/{name}" and asset.suffix in ASSET_TYPES and asset.is_file() and ".." not in name:
                return self._send(200, asset.read_bytes(), ASSET_TYPES[asset.suffix])
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            # Only the page served here may change things: custom header (no cross-site form can send it) and
            # a local Host (no DNS rebinding).
            host = (self.headers.get("Host") or "").split(":")[0]
            if self.headers.get("X-Kingdom") != "1" or host not in ("127.0.0.1", "localhost"):
                return self._json(403, {"error": "forbidden"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > 20000:
                return self._json(413, {"error": "too big"})
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._json(400, {"error": "json"})
            c, lang = connect(root), "en"
            try:
                cfg = load_config(root)
                lang = cfg.get("language", "en")
                path = self.path.split("?")[0]
                if path == "/api/chat":
                    if not modules.on(cfg, "king"):
                        return self._json(409, {"error": "module off: king"})
                    text = " ".join(str(body.get("text", "")).split())[:2000]
                    king = roles.id_for(cfg, "king")
                    tid = add_task(c, cfg, kingdom_building(cfg) or next(iter(cfg["buildings"])), king, text,
                                   priority=20, chat=True)
                    return self._json(200, {"id": tid})
                if path == "/api/config":
                    kind = body.pop("kind", "")
                    return self._json(200, {"change": owner_change(c, root, kind, body)})
                if path == "/api/proposals":
                    return self._json(200, {"change": proposals.decide(c, root, int(body.get("id", 0)),
                                                                       bool(body.get("yes")))})
                if path == "/api/pause":
                    meta_set(c, "paused", "owner" if body.get("paused") else None)
                    return self._json(200, {"paused": bool(body.get("paused"))})
                return self._json(404, {"error": "not found"})
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"error": doctor.explain(ValueError(str(e)), lang)})
            finally:
                c.close()
    return Handler


def worker_loop(root, simulated, stop, n):
    c = connect(root)
    while not stop.is_set():
        try:
            cfg = load_config(root)
            task = claim(c, cfg, f"w{n}")
            if not task:
                stop.wait(0.2 if simulated else 3)
                continue
            execute(c, cfg, task, root, simulated)
        except Exception as e:  # a worker never dies: log and go on
            log_error(root, f"worker {n}: {e!r}")
            stop.wait(1)
    c.close()


def start_web(root, simulated, port):
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(root, simulated, port))
    except OSError as e:
        e.port = port
        raise
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def serve(root=None, simulated=False, web=True, exit_when_idle=False, port=None, max_seconds=None, until=None,
          open_browser=False):
    """Workers, the web and the king's loop. `until` (datetime) = night mode: stop then, even if work is left."""
    root = Path(root or ROOT)
    cfg = load_config(root)
    if not modules.on(cfg, "queue"):
        print(t(cfg, "module_off", name="queue"), flush=True)
        return
    web = web and modules.on(cfg, "web")
    if not simulated and not shutil.which("claude"):
        raise FileNotFoundError(errno.ENOENT, "claude", "claude")
    c = connect(root)
    stop = threading.Event()
    server = None
    if web:
        port = int(port or cfg.get("web", {}).get("port", 8777))
        server = start_web(root, simulated, port)
        print(t(cfg, "serving", name=cfg["name"], port=port), flush=True)
        if open_browser:
            webbrowser.open(f"http://127.0.0.1:{port}")
    for n in range(max(1, int(cfg.get("workers", 1)))):
        threading.Thread(target=worker_loop, args=(root, simulated, stop, n), daemon=True).start()
    started, last_health, idle_ticks = time.time(), 0.0, 0
    try:
        while not stop.is_set():
            cfg = load_config(root)
            if modules.on(cfg, "doctor") and time.time() - last_health > (5 if simulated else 300):
                for line in health.run_all(c, cfg, root, ops=health_ops()):
                    print("health:", line, flush=True)
                last_health = time.time()
            new = director_tick(c, cfg)
            auditor_tick(c, cfg, root)
            idle_ticks = idle_ticks + 1 if queue_empty(c) and not new else 0
            if exit_when_idle and idle_ticks >= 3:
                break
            if night.over(c, meta_get) and exit_when_idle:
                break
            if max_seconds and time.time() - started > max_seconds:
                break
            if until and datetime.now() >= until:
                break
            time.sleep(0.3 if simulated else 5)
    except KeyboardInterrupt:
        pass
    stop.set()
    c.close()
    if server:
        server.shutdown()
        server.server_close()


def run_night(root=None, until="08:00", cap=None, simulated=False, web=True, port=None, exit_when_idle=False,
              when=None):
    """Night mode: the king keeps the queue full until `until` or until tonight's cap is spent; then the summary."""
    root = Path(root or ROOT)
    cfg = load_config(root)
    if not modules.on(cfg, "night"):
        print(t(cfg, "module_off", name="night"), flush=True)
        return None
    c = connect(root)
    when = when or datetime.now()
    end = night.end_time(until, when)
    left = max(0.0, float(cfg["budget"]["weekly_usd"]) - week_spend(c, when))
    tonight = night.night_cap(left, cfg, cap)
    since = when.isoformat(timespec="seconds")
    meta_set(c, "night_since", since)
    meta_set(c, "night_cap", tonight)
    meta_set(c, "night_until", end.isoformat(timespec="seconds"))
    meta_set(c, "director_last", None)  # the king plans right away
    print(t(cfg, "night_start", end=end.strftime("%H:%M"), cap=tonight), flush=True)
    try:
        serve(root, simulated, web, exit_when_idle, port, until=end)
    finally:
        f, headline, text = night.write_summary(root, c, load_config(root), since, tonight)
        for key in ("night_since", "night_cap", "night_until"):
            meta_set(c, key, None)
        notify(c, cfg, night.TEXT.get(cfg.get("language", "en"), night.TEXT["en"])["title"].format(name=cfg["name"]),
               text[:2800], send=not simulated)
        c.close()
    print(text, flush=True)
    return f


def health_ops():
    return {"fault": add_fault, "notify": notify, "import_brake": import_brake_faults, "week_spend": week_spend,
            "meta_get": meta_get, "meta_set": meta_set}


# ---------------------------------------------------------------- CLI
def print_tasks(c, cfg, all_=False, n=10, out=print):
    """The last `n` tasks plus every open one (all of them with --todas), with the guard's verdict."""
    q = "SELECT * FROM tasks " + ("" if all_ else "WHERE status IN ('pending','running') OR id IN "
                                  "(SELECT id FROM tasks ORDER BY id DESC LIMIT ?) ") + "ORDER BY id DESC"
    rows = c.execute(q, () if all_ else (n,)).fetchall()
    for r in rows:
        verdict = verdict_word(cfg, r["verdict"]) if r["status"] in ("done", "blocked") and not r["reviews"] else ""
        out(f"#{r['id']:<4} {r['status']:<8} {verdict:<12} {r['building']}/{r['role']:<13} {r['cost']:.3f}$  "
            f"{' '.join(r['brief'].split())[:70]}")
    if rows and not all_:
        out(t(cfg, "tasks_hint", n=n))
    return len(rows)


def cli_proposals(c, cfg, a, ask=input):
    """`proponer`: observe, then answer each pending proposal (or --si/--no/--nueva without questions)."""
    lang = cfg.get("language", "en")
    if a.new:
        d = json.loads(a.new)
        kind = d.pop("kind", "")
        print(proposals.propose(c, cfg, kind, d, a.why or "", "king", ROOT))
        return
    if a.yes or a.no:
        change = proposals.decide(c, ROOT, a.yes or a.no, bool(a.yes))
        print(t(cfg, "applied", id=change) if change else t(cfg, "rejected"))
        return
    proposals.observe(c, cfg, ROOT)
    todo = proposals.pending(c)
    if not todo:
        print(t(cfg, "no_proposals"))
    for p in todo:
        print(f"\n#{p['id']} {proposals.describe(p['kind'], p['payload'], lang)}\n   {p['reason']}")
        answer = ask(t(cfg, "ask")).strip().lower()[:1]
        if answer in ("s", "y"):
            print(t(cfg, "applied", id=proposals.decide(c, ROOT, p["id"], True)))
        elif answer == "n":
            proposals.decide(c, ROOT, p["id"], False)
            print(t(cfg, "rejected"))


def cli_measure(c, cfg, a):
    role = "*" if a.role in ("todos", "all", "*") else a.role
    since = a.since
    if not since[:4].isdigit():  # a commit: its date
        since = guards.git(ROOT, "log", "-1", "--format=%cI", since).strip()[:19] or since
    m = learning.measure(c, role, since, a.n)
    bad, why = learning.worse(m, cfg.get("learning"))
    for side in ("before", "after"):
        s = m[side]
        print(f"{side:<7} {s['tasks']:>3} tasks · {s['cost']:.3f} $/task · {s['faults']:.2f} faults/task")
    print(("WORSE: " if bad else "ok: ") + why)


def build_parser():
    ap = argparse.ArgumentParser(prog="kingdom.py", description="kingdom-starter")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="guided setup / asistente")
    p.add_argument("--rehacer", "--redo", dest="redo", action="store_true")
    p.add_argument("--respuestas", "--answers", dest="answers", help="JSON with answers (no questions)")
    p.add_argument("--plantilla", "--template", dest="template", help="ideas, study, content or software")
    p = sub.add_parser("tarea", aliases=["task"])
    p.add_argument("building")
    p.add_argument("role")
    p.add_argument("brief")
    p.add_argument("--rutas", "--routes", dest="routes", nargs="*", default=[])
    p.add_argument("--prioridad", "--priority", dest="priority", type=int, default=0)
    p = sub.add_parser("tareas", aliases=["tasks"])
    p.add_argument("--todas", "--all", dest="all", action="store_true")
    for name, alias in (("servir", "serve"), ("noche", "night")):
        p = sub.add_parser(name, aliases=[alias])
        p.add_argument("--simulado", "--simulated", dest="simulated", action="store_true")
        p.add_argument("--sin-web", "--no-web", dest="no_web", action="store_true")
        p.add_argument("--salir-al-vaciar", "--exit-when-idle", dest="exit_idle", action="store_true")
        p.add_argument("--puerto", "--port", dest="port", type=int)
        p.add_argument("--abrir", "--open", dest="open", action="store_true")
        if name == "noche":
            p.add_argument("--hasta", "--until", dest="until")
            p.add_argument("--tope", "--cap", dest="cap", type=float)
    p = sub.add_parser("proponer", aliases=["propose"])
    p.add_argument("--si", "--yes", dest="yes", type=int)
    p.add_argument("--no", dest="no", type=int)
    p.add_argument("--nueva", "--new", dest="new")
    p.add_argument("--motivo", "--why", dest="why")
    p = sub.add_parser("medir", aliases=["measure"])
    p.add_argument("role")
    p.add_argument("since")
    p.add_argument("n", nargs="?", type=int, default=10)
    for name, alias in (("gasto", "spend"), ("faltas", "faults"), ("lecciones", "lessons"), ("salud", "health"),
                        ("auditar", "audit"), ("pausa", "pause"), ("seguir", "resume"), ("comprobar", "check")):
        sub.add_parser(name, aliases=[alias])
    p = sub.add_parser("ok-publicar", aliases=["ok-publish"])
    p.add_argument("--minutos", "--minutes", dest="minutes", type=int, default=30)
    p = sub.add_parser("cancelar", aliases=["cancel"])
    p.add_argument("id", type=int)
    p = sub.add_parser("evaluar", aliases=["assess"], help="read-only: what would be adopted and what would clash")
    p.add_argument("path")
    sub.add_parser("quitar", aliases=["uninstall"], help="undo .claude/ changes made by init (restores the .bak)")
    p = sub.add_parser("integrar", aliases=["integrate"], help="module by module: what each adds to your setup")
    p.add_argument("path")
    p.add_argument("--plan", action="store_true", help="no questions: JSON + Markdown for an AI to ask the human")
    return ap


ALIASES = {"task": "tarea", "tasks": "tareas", "serve": "servir", "spend": "gasto", "faults": "faltas",
           "lessons": "lecciones", "health": "salud", "audit": "auditar", "pause": "pausa", "resume": "seguir",
           "ok-publish": "ok-publicar", "cancel": "cancelar", "propose": "proponer", "measure": "medir",
           "night": "noche", "check": "comprobar", "assess": "evaluar", "uninstall": "quitar",
           "integrate": "integrar"}


def lang_guess():
    try:
        return load_config().get("language", "en")
    except (SystemExit, ValueError, OSError):
        return "es" if (os.environ.get("LANG", "") + os.environ.get("LANGUAGE", "")).startswith("es") else "en"


def main(argv=None):
    """Runs a command; errors come out in plain words with their fix (KINGDOM_DEBUG=1 for the traceback)."""
    try:
        return run_command(argv)
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception as e:
        if os.environ.get("KINGDOM_DEBUG"):
            raise
        print(doctor.explain(e, lang_guess()), file=sys.stderr)
        return 1


def run_command(argv=None):
    a = build_parser().parse_args(argv)
    cmd = ALIASES.get(a.cmd, a.cmd)
    if cmd == "comprobar":
        if config_path().exists() and not modules.on(load_config(), "doctor"):
            print(t(load_config(), "module_off", name="doctor"))
            return 1
        ok, text = doctor.report(lang_guess())
        unsigned = doctor.missing_identity(load_config(), ROOT, lang_guess()) if config_path().exists() else []
        print("\n".join([text, *unsigned]))
        return 0 if ok and not unsigned else 1
    if cmd == "evaluar":  # read-only, works before init
        import assess
        print("\n".join(assess.assess(a.path, lang_guess())))
        return 0
    if cmd == "integrar":  # asks module by module; --plan only prints (for an AI to ask the human)
        modules.cli(ROOT, a.path, lang_guess(), a.plan)
        return 0
    if cmd == "init":
        import wizard
        answers = json.loads(Path(a.answers).read_text(encoding="utf-8")) if a.answers else None
        if a.template:
            answers = {**(answers or {}), "purpose": a.template}
        wizard.run(ROOT, redo=a.redo, answers=answers)
        return 0
    if cmd == "quitar":
        import wizard
        undone = modules.undo(ROOT)  # an `integrar` install: undo exactly that
        if undone is not None:
            print("\n".join(undone + [wizard.UNINSTALL[lang_guess()]["un_rest"]]))
            return 0
        print("\n".join(wizard.uninstall(ROOT, load_config() if config_path().exists() else {})))
        return 0
    if not config_path().exists():
        print(doctor.say("no_kingdom", lang_guess()), file=sys.stderr)
        return 1
    cfg = load_config()
    off = {"tarea": "queue", "servir": "queue", "noche": "night", "proponer": "proposals", "salud": "doctor"}.get(cmd)
    if off and not modules.on(cfg, off):
        print(t(cfg, "module_off", name=off), file=sys.stderr)
        return 1
    c = connect()
    try:
        if cmd == "tarea":
            tid = add_task(c, cfg, a.building, a.role, a.brief, a.routes, a.priority)
            print(t(cfg, "queued", id=tid, building=a.building, role=a.role))
        elif cmd == "tareas":
            print_tasks(c, cfg, a.all)
        elif cmd == "servir":
            serve(ROOT, a.simulated, not a.no_web, a.exit_idle, a.port, open_browser=a.open)
        elif cmd == "noche":
            run_night(ROOT, a.until or cfg.get("night", {}).get("until", "08:00"), a.cap, a.simulated, not a.no_web,
                      a.port, a.exit_idle)
        elif cmd == "proponer":
            cli_proposals(c, cfg, a)
        elif cmd == "medir":
            cli_measure(c, cfg, a)
        elif cmd == "gasto":
            print(t(cfg, "spend", spent=week_spend(c), limit=cfg["budget"]["weekly_usd"], cap=cfg["budget"]["task_usd"]))
            for r in c.execute("SELECT role, ROUND(SUM(cost),3) s, COUNT(*) n FROM tasks WHERE finished>=? GROUP BY role "
                               "ORDER BY s DESC", (week_start().isoformat(timespec="seconds"),)):
                print(f"  {r['role']:<14} {r['s']:>8}  ({r['n']})")
        elif cmd == "faltas":
            for r in c.execute("SELECT * FROM faults ORDER BY id DESC LIMIT 30"):
                print(f"{r['date']} #{r['task']} {r['role']:<13} {r['type']:<14} {r['detail'][:80]}")
        elif cmd == "lecciones":
            for role in cfg["roles"]:
                for l in lessons.read(role_file(None, role)):
                    print(f"{role:<14} {l}")
        elif cmd == "salud":
            for line in health.run_all(c, cfg, ROOT, ops=health_ops()) or ["ok"]:
                print(line)
        elif cmd == "auditar":
            print(auditor_tick(c, cfg, ROOT, force=True))
        elif cmd == "pausa":
            meta_set(c, "paused", "owner")
        elif cmd == "seguir":
            meta_set(c, "paused", None)
        elif cmd == "ok-publicar":
            until = (datetime.now() + timedelta(minutes=a.minutes)).isoformat(timespec="seconds")
            (ROOT / "state" / "publish_ok").write_text(until, encoding="utf-8")
            print(t(cfg, "ok_publish", until=until))
        elif cmd == "cancelar":
            c.execute("UPDATE tasks SET status='cancelled', finished=? WHERE id=? AND status='pending'", (now(), a.id))
    finally:
        c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
