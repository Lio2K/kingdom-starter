"""Pillar 2, SELF-TEACHING: every task leaves something learnt, and every change is measured.

- Faults -> lessons in the role's file (lessons.py).
- What worked -> the "What worked" section of PLAYBOOK.md (a guard writes `VERDICT: OK: <trick>`).
- Every applied change (proposals.py) is measured: cost and faults per task of the affected role (or of the whole
  kingdom), the N tasks before against the N tasks after. If it got worse, the auditor undoes it by itself and
  tells the owner. `python3 kingdom.py medir <role|all> <date>` shows the same numbers by hand.
"""
import json
from datetime import datetime
from pathlib import Path

import proposals


def measure(c, role, since, n=10):
    """{'before': {...}, 'after': {...}} with tasks, cost/task and faults/task of `role` ('*' = every role, guards
    and king excluded by the caller) around the date `since`. Only finished tasks count."""
    since = since if isinstance(since, str) else since.isoformat(timespec="seconds")
    who, args = ("", ()) if role in ("*", None) else ("AND role=?", (role,))

    def side(op, order):
        rows = c.execute(f"SELECT id, cost FROM tasks WHERE status IN ('done','blocked') AND reviews IS NULL {who} "
                         f"AND finished{op}? ORDER BY finished {order} LIMIT ?", (*args, since, n)).fetchall()
        ids = [r["id"] for r in rows]
        faults = c.execute(f"SELECT COUNT(*) FROM faults WHERE task IN ({','.join('?' * len(ids))})",
                           ids).fetchone()[0] if ids else 0
        k = len(ids)
        return {"tasks": k, "cost": round(sum(r["cost"] or 0 for r in rows) / k, 4) if k else 0.0,
                "faults": round(faults / k, 3) if k else 0.0}
    return {"before": side("<", "DESC"), "after": side(">=", "ASC")}


def worse(m, rules=None):
    """Plain verdict on a measure: (worse?, why)."""
    rules = rules or {}
    b, a = m["before"], m["after"]
    df = a["faults"] - b["faults"]
    if df > float(rules.get("worse_faults", .25)):
        return True, f"faults/task {b['faults']} -> {a['faults']}"
    if b["cost"] and a["cost"] > b["cost"] * float(rules.get("worse_cost", 1.3)) and df >= 0:
        return True, f"cost/task {b['cost']} -> {a['cost']}"
    return False, f"faults/task {b['faults']} -> {a['faults']}, cost/task {b['cost']} -> {a['cost']}"


def review_changes(c, cfg, root, notify=None, when=None):
    """For every live change with enough tasks after it: keep it, or undo it if it made things worse.
    Returns [(change id, 'kept'|'reverted', why)]."""
    proposals.ensure(c)
    rules = cfg.get("learning", {})
    need = int(rules.get("min_tasks", 3))
    out = []
    for ch in c.execute("SELECT * FROM changes WHERE status='live' ORDER BY id").fetchall():
        m = measure(c, ch["role"] or "*", ch["date"], n=max(need, 10))
        if m["after"]["tasks"] < need or m["before"]["tasks"] < need:
            continue
        bad, why = worse(m, rules)
        if bad and ch["undo"] and json.loads(ch["undo"]):
            kind, payload = json.loads(ch["undo"])
            cfg_now = json.loads((Path(root) / "kingdom.json").read_text(encoding="utf-8"))
            try:
                proposals.undo_change(root, cfg_now, kind, payload)
            except ValueError as e:  # the owner changed it by hand meanwhile: leave it and say so
                why += f" (could not undo: {e})"
                bad = False
        status = "reverted" if bad else "kept"
        c.execute("UPDATE changes SET status=?, note=? WHERE id=?", (status, why, ch["id"]))
        text = f"#{ch['id']} {ch['kind']} {status}: {why}"
        c.execute("INSERT INTO events (date, kind, text) VALUES (?,?,?)",
                  ((when or datetime.now()).isoformat(timespec="seconds"), "learning", text))
        if bad and notify:
            notify(text)
        out.append((ch["id"], status, why))
    return out
