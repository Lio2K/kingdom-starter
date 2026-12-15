"""Health: detectors that find a problem and cure it without AI (no tokens).

Each detector is `fn(c, cfg, root, ops, when) -> [line]`, one line per action taken. `ops` carries the kingdom's
functions (fault, notify, import_brake, week_spend, meta_get, meta_set) so this module does not import kingdom.py.
`run_all` runs them all; `kingdom.py salud` and the server (every 5 min) call it.
"""
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import lessons
import roles

MAX_ATTEMPTS = 3


def _iso(d):
    return d.isoformat(timespec="seconds")


def stuck_tasks(c, cfg, root, ops, when):
    """A running task whose heartbeat stopped (worker killed, machine slept): back to the queue, or blocked after
    MAX_ATTEMPTS tries."""
    limit = _iso(when - timedelta(minutes=int(cfg.get("stuck_minutes", 10))))
    out = []
    for r in c.execute("SELECT id, attempts FROM tasks WHERE status='running' AND COALESCE(heartbeat, started)<?",
                       (limit,)).fetchall():
        status = "blocked" if r["attempts"] >= MAX_ATTEMPTS else "pending"
        c.execute("UPDATE tasks SET status=?, worker=NULL, error=COALESCE(error,'stuck') WHERE id=?", (status, r["id"]))
        out.append(f"#{r['id']} stuck -> {status}")
    return out


def budget(c, cfg, root, ops, when):
    """Weekly cap reached: pause and tell the owner once. New week (or a higher cap): resume."""
    spent, cap = ops["week_spend"](c, when), float(cfg["budget"]["weekly_usd"])
    paused = ops["meta_get"](c, "paused")
    if spent >= cap and not paused:
        ops["meta_set"](c, "paused", "budget")
        ops["notify"](c, cfg, "Budget", f"{spent:.2f} / {cap:.2f} $")
        return [f"paused: {spent:.2f}/{cap:.2f} $"]
    if spent < cap and paused == "budget":
        ops["meta_set"](c, "paused", None)
        return ["resumed: budget available"]
    return []


def brake_faults(c, cfg, root, ops, when):
    n = ops["import_brake"](c, cfg, root)
    return [f"{n} brake faults -> lessons"] if n else []


def role_files(c, cfg, root, ops, when):
    """A configured role whose file is missing or lost its front matter: rewrite it from the catalog (keeps lessons)."""
    out = []
    for rid, r in cfg.get("roles", {}).items():
        f = Path(root) / ".claude" / "agents" / f"{rid}.md"
        text = f.read_text(encoding="utf-8") if f.exists() else ""
        if text.startswith("---") and f"name: {rid}" in text:
            continue
        if r.get("key") not in roles.CATALOG:
            continue
        keep = lessons.split(text)[1] if text else []
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(roles.render(r["key"], cfg.get("language", "en"), r.get("model", "sonnet"), cfg, keep, name=rid),
                     encoding="utf-8")
        out.append(f"{rid}.md rebuilt")
    return out


def lesson_overflow(c, cfg, root, ops, when):
    """Someone pasted lessons by hand past the cap: keep the newest."""
    out = []
    for rid in cfg.get("roles", {}):
        f = Path(root) / ".claude" / "agents" / f"{rid}.md"
        current = lessons.read(f)
        if len(current) > lessons.MAX_LESSONS:
            lessons.write(f, current[-lessons.MAX_LESSONS:])
            out.append(f"{rid}: {len(current)} -> {lessons.MAX_LESSONS} lessons")
    return out


def tmp_leftovers(c, cfg, root, ops, when):
    """state/tmp/task-<id> folders of tasks that are no longer running."""
    tmp, out = Path(root) / "state" / "tmp", []
    if not tmp.is_dir():
        return out
    for d in tmp.glob("task-*"):
        r = c.execute("SELECT status FROM tasks WHERE id=?", (d.name[5:],)).fetchone()
        if not r or r["status"] != "running":
            shutil.rmtree(d, ignore_errors=True)
            out.append(f"{d.name} removed")
    return out


def database(c, cfg, root, ops, when):
    """Integrity check + WAL checkpoint. A broken database is not cured blindly: the owner is told."""
    ok = c.execute("PRAGMA quick_check").fetchone()[0]
    c.execute("PRAGMA wal_checkpoint(PASSIVE)")
    if ok != "ok":
        ops["notify"](c, cfg, "Database", ok)
        return [f"database: {ok}"]
    return []


def config_sanity(c, cfg, root, ops, when):
    """Building folders that vanished: their pending tasks are blocked instead of failing one by one."""
    out = []
    for name, b in cfg.get("buildings", {}).items():
        p = Path(b["path"]).expanduser()
        p = p if p.is_absolute() else Path(root) / p
        if not p.exists():
            n = c.execute("UPDATE tasks SET status='blocked', error='building missing' WHERE building=? AND "
                          "status='pending'", (name,)).rowcount
            if n:
                out.append(f"{name}: folder missing, {n} tasks blocked")
    return out


DETECTORS = [brake_faults, stuck_tasks, budget, role_files, lesson_overflow, tmp_leftovers, database, config_sanity]


def run_all(c, cfg, root, ops, when=None):
    when = when or datetime.now()
    out = []
    for fn in DETECTORS:
        try:
            out += fn(c, cfg, root, ops, when)
        except Exception as e:  # one broken detector does not stop the others
            out.append(f"{fn.__name__}: {e!r}")
    if out:
        c.execute("INSERT INTO events (date, kind, text) VALUES (?,?,?)", (_iso(when), "health",
                                                                          json.dumps(out)[:500]))
    return out
