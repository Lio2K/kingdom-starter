"""Guards: every finished task is checked twice.

1. Mechanical checks, free and instant (`mechanical`): files outside the task's routes, code without its doc,
   uncommitted work, report too long, task over its spend cap.
2. A model review (`review_prompt` + `parse_verdict`) run by the guard role with a model *different from the
   author's* (`pick_model`), so a model does not grade its own blind spots.
Every fault becomes a lesson in the author's role file (see lessons.py).
"""
import re
import subprocess
from pathlib import Path

CODE = (".py", ".js", ".ts", ".mjs", ".sh", ".bat", ".go", ".rs", ".java", ".kt", ".rb", ".php", ".c", ".cpp")
DOC = (".md", ".rst", ".txt")
MAX_REPORT_LINES = 10
VERDICT = re.compile(r"^\W*(?:VEREDICTO|VERDICT)\s*:\s*(OK|FALLA|FAIL)\b\s*:?\s*(.*)$", re.I | re.M)


def git(repo, *args):
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return p.stdout if p.returncode == 0 else ""


def head(repo):
    return git(repo, "rev-parse", "HEAD").strip() or None


def changed_files(repo, base):
    """Files committed since `base` plus files dirty now (paths relative to the repo)."""
    out = set()
    if base:
        out.update(l for l in git(repo, "diff", "--name-only", f"{base}..HEAD").splitlines() if l)
    return sorted(out | set(dirty_files(repo)))


def dirty_files(repo):
    return [l[3:].split(" -> ")[-1] for l in git(repo, "status", "--porcelain").splitlines() if len(l) > 3]


def within(path, routes):
    path = path.strip("/")
    return any(path == r.strip("/") or path.startswith(r.strip("/") + "/") for r in routes if r.strip("/"))


def mechanical(report, committed, dirty_before, dirty_after, routes, cost, cap, lang="en"):
    """Pure checks. `committed` = files in the task's commits; `dirty_*` = uncommitted files before/after.
    Returns [(type, detail)]."""
    es = lang == "es"
    faults = []
    routes = routes or []
    outside = [f for f in committed if not within(f, routes)]
    if outside:
        faults.append(("out_of_routes", ("Commiteó fuera de sus rutas: " if es else "Committed outside its routes: ")
                       + ", ".join(outside[:5])))
    if any(f.endswith(CODE) for f in committed) and not any(f.endswith(DOC) for f in committed):
        faults.append(("undocumented", "Cambió código sin tocar su documento en el mismo commit." if es
                       else "Changed code without touching its document in the same commit."))
    left = [f for f in dirty_after if f not in set(dirty_before) and within(f, routes)]
    if left:
        faults.append(("uncommitted", ("Dejó sin commitear: " if es else "Left uncommitted: ") + ", ".join(left[:5])))
    lines = [l for l in (report or "").splitlines() if l.strip()]
    if len(lines) > MAX_REPORT_LINES:
        faults.append(("long_report", f"{len(lines)} > {MAX_REPORT_LINES}"))
    if cap and cost > cap:
        faults.append(("spend", f"{cost:.2f} $ > {cap} $"))
    return faults


def pick_model(author_model, models):
    """First guard model that differs from the author's; if all are the same, the first one."""
    models = [m for m in (models or []) if m] or ["haiku", "sonnet"]
    return next((m for m in models if m != author_model), models[0])


def review_prompt(task, report, diffstat, lang="en"):
    if lang == "es":
        return (f"Revisa la tarea #{task['id']} del rol «{task['role']}» en el edificio «{task['building']}».\n"
                f"Encargo:\n{task['brief']}\n\nRutas declaradas: {task['routes'] or '(ninguna)'}\n\n"
                f"Informe del autor:\n{report}\n\nFicheros cambiados:\n{diffstat or '(ninguno)'}\n\n"
                "Comprueba con comandos lo que afirma. Termina con una sola línea: "
                "`VEREDICTO: OK` (o `VEREDICTO: OK: <truco que funcionó, para el playbook>`) o "
                "`VEREDICTO: FALLA: <lección de una línea>`.")
    return (f"Review task #{task['id']} by role '{task['role']}' in building '{task['building']}'.\n"
            f"Brief:\n{task['brief']}\n\nDeclared routes: {task['routes'] or '(none)'}\n\n"
            f"Author's report:\n{report}\n\nChanged files:\n{diffstat or '(none)'}\n\n"
            "Check its claims with commands. End with a single line: "
            "`VERDICT: OK` (or `VERDICT: OK: <trick that worked, for the playbook>`) or "
            "`VERDICT: FAIL: <one-line lesson>`.")


def parse_verdict(text):
    """('ok', trick or '') / ('fail', lesson) / (None, '') if there is no verdict line (the last one wins).
    An OK may carry what worked (`VERDICT: OK: <trick>`): it goes to the playbook."""
    hits = VERDICT.findall(text or "")
    if not hits:
        return None, ""
    word, rest = hits[-1]
    rest = rest.strip().strip("`").strip()
    return ("ok", rest) if word.upper() == "OK" else ("fail", rest or "-")
