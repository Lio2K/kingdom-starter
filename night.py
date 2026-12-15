"""Pillar 3, AUTONOMOUS: the king keeps the queue full by itself, inside the token limit and the brakes, and only
asks about what is public or cannot be undone. Night mode is the same loop with an end time and its own cap:

    python3 kingdom.py noche                       # until 08:00, at most half of what is left this week
    python3 kingdom.py noche --hasta 07:30 --tope 3 --simulado

At the end it writes state/morning-<date>.md (and sends it to the phone if ntfy is on): what got done, what is
blocked, new lessons, tokens spent and what is waiting for the owner's yes.
"""
from datetime import datetime, timedelta
from pathlib import Path

TEXT = {
    "es": {"title": "Resumen de la noche · {name}", "window": "De {start} a {end}.",
           "done": "Hecho", "blocked": "Bloqueado (necesita que lo mires)", "faults": "Faltas que se volvieron lecciones",
           "learning": "Cambios medidos", "spend": "Tokens gastados esta noche: {spent:.2f} USD de un tope de {cap:.2f}.",
           "proposals": "Esperan tu sí o tu no (python3 kingdom.py proponer)", "nothing": "nada",
           "headline": "{done} hechas, {blocked} bloqueadas, {faults} lecciones nuevas."},
    "en": {"title": "Night summary · {name}", "window": "From {start} to {end}.",
           "done": "Done", "blocked": "Blocked (needs a look)", "faults": "Faults that became lessons",
           "learning": "Measured changes", "spend": "Tokens spent tonight: {spent:.2f} USD out of a {cap:.2f} cap.",
           "proposals": "Waiting for your yes or no (python3 kingdom.py propose)", "nothing": "nothing",
           "headline": "{done} done, {blocked} blocked, {faults} new lessons."},
}


def end_time(until="08:00", when=None):
    """Next occurrence of HH:MM after `when` (tonight's 23:00 -> tomorrow 08:00; 05:00 -> today 08:00)."""
    when = when or datetime.now()
    h, m = (int(x) for x in str(until).split(":"))
    end = when.replace(hour=h, minute=m, second=0, microsecond=0)
    return end if end > when else end + timedelta(days=1)


def night_cap(week_left, cfg, cap=None):
    """Tonight's cap: the one given, else a share of what is left this week (night.share, default 0.5)."""
    if cap is not None:
        return max(0.0, min(float(cap), week_left))
    return max(0.0, week_left * float(cfg.get("night", {}).get("share", .5)))


def spent_since(c, since):
    return c.execute("SELECT COALESCE(SUM(cost),0) FROM tasks WHERE finished>=?", (since,)).fetchone()[0]


def over(c, meta_get):
    """True while a night is running and its cap is used up (claim() and the king stop)."""
    since, cap = meta_get(c, "night_since"), meta_get(c, "night_cap")
    return bool(since and cap is not None and spent_since(c, since) >= float(cap))


def summary(c, cfg, since, end=None, cap=0.0):
    """Markdown summary of everything finished since `since`. Returns (headline, text)."""
    T = TEXT.get(cfg.get("language", "en"), TEXT["en"])
    end = end or datetime.now().isoformat(timespec="seconds")
    rows = c.execute("SELECT * FROM tasks WHERE finished>=? AND reviews IS NULL ORDER BY id", (since,)).fetchall()
    done = [r for r in rows if r["status"] == "done"]
    blocked = [r for r in rows if r["status"] == "blocked"]
    faults = c.execute("SELECT * FROM faults WHERE date>=? ORDER BY id", (since,)).fetchall()
    learnt = c.execute("SELECT text FROM events WHERE kind='learning' AND date>=?", (since,)).fetchall() \
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='events'").fetchone() else []
    waiting = c.execute("SELECT id, kind, payload, reason FROM proposals WHERE status='pending'").fetchall() \
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='proposals'").fetchone() else []

    def block(title, lines):
        return f"\n## {title}\n" + ("".join(f"- {l}\n" for l in lines) if lines else f"- {T['nothing']}\n")
    headline = T["headline"].format(done=len(done), blocked=len(blocked), faults=len(faults))
    text = (f"# {T['title'].format(name=cfg.get('name', ''))}\n\n{T['window'].format(start=since, end=end)} "
            f"{headline}\n\n{T['spend'].format(spent=spent_since(c, since), cap=float(cap or 0))}\n"
            + block(T["done"], [f"#{r['id']} {r['role']}: {' '.join(r['brief'].split())[:90]}" for r in done])
            + block(T["blocked"], [f"#{r['id']} {r['role']}: {' '.join((r['report'] or '').split())[:90]}"
                                   for r in blocked])
            + block(T["faults"], [f"{f['role']}: {' '.join((f['detail'] or '').split())[:90]}" for f in faults])
            + block(T["learning"], [r["text"] for r in learnt])
            + block(T["proposals"], [f"#{p['id']} {p['kind']} {p['payload']} · {p['reason']}" for p in waiting]))
    return headline, text


def write_summary(root, c, cfg, since, cap, when=None):
    when = when or datetime.now()
    headline, text = summary(c, cfg, since, when.isoformat(timespec="seconds"), cap)
    f = Path(root) / "state" / f"morning-{when.date().isoformat()}.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    return f, headline, text


def latest_summary(root):
    files = sorted((Path(root) / "state").glob("morning-*.md"))
    return files[-1].read_text(encoding="utf-8") if files else ""
