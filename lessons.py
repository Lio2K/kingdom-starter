"""Lessons: every fault becomes one line in the role's file, so the next run of that agent reads it.

Format of a lesson line: `N. (<type>, #<task>, <YYYY-MM-DD>) <text>`. FIFO with a cap (default 5): the file is
loaded in every call of that agent, so short beats complete. The auditor prunes stale ones.
"""
import re
from datetime import date, datetime, timedelta
from pathlib import Path

MAX_LESSONS = 5
TITLES = ("## Lecciones", "## Lessons")
LINE = re.compile(r"^\d+\.\s+(.*)$")
META = re.compile(r"^\((?P<type>[\w-]+), #(?P<task>\d+), (?P<day>\d{4}-\d{2}-\d{2})\)\s*(?P<text>.*)$")


def split(text):
    """(head up to and including the title + hint, [lessons]). No section -> (text, [])."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip() in TITLES:
            head, rest = lines[:i + 1], lines[i + 1:]
            if rest and not LINE.match(rest[0]):  # the hint line under the title
                head, rest = head + rest[:1], rest[1:]
            lessons = [m.group(1) for m in map(LINE.match, rest) if m]
            return "\n".join(head) + "\n", lessons
    return text, []


def read(path):
    p = Path(path)
    return split(p.read_text(encoding="utf-8"))[1] if p.exists() else []


def write(path, lessons):
    p = Path(path)
    head, _ = split(p.read_text(encoding="utf-8"))
    if not any(t in head for t in TITLES):
        head = head.rstrip("\n") + "\n\n" + TITLES[0] + "\n"
    p.write_text(head + "".join(f"{i}. {l}\n" for i, l in enumerate(lessons, 1)), encoding="utf-8")


def _same(a, b):
    def bare(x):
        m = META.match(x)
        return (m.group("text") if m else x).strip().lower()
    return bare(a) == bare(b)


def add(path, kind, task, text, maximum=MAX_LESSONS, today=None):
    """Add a lesson (dedupe by text). Returns True if the file changed."""
    p = Path(path)
    text = " ".join(str(text).split())[:200]
    if not p.exists() or not text:
        return False
    day = (today or date.today()).isoformat()
    line = f"({kind}, #{task}, {day}) {text}"
    current = read(p)
    if any(_same(line, l) for l in current):
        return False
    write(p, (current + [line])[-maximum:])
    return True


def prune(path, recent_types, stale_days=30, maximum=MAX_LESSONS, today=None):
    """Drop lessons older than `stale_days` whose fault type did not happen again (`recent_types`), and trim to
    `maximum`. Returns the removed lines. Lessons without metadata (written by hand) are kept."""
    current = read(path)
    limit = (today or date.today()) - timedelta(days=stale_days)
    keep, removed = [], []
    for l in current:
        m = META.match(l)
        old = m and datetime.strptime(m.group("day"), "%Y-%m-%d").date() < limit
        (removed if old and m.group("type") not in recent_types else keep).append(l)
    if len(keep) > maximum:
        removed += keep[:-maximum]
        keep = keep[-maximum:]
    if removed:
        write(path, keep)
    return removed
