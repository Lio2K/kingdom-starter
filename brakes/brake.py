#!/usr/bin/env python3
"""Built-in brakes: a Claude Code PreToolUse hook that blocks what an unattended agent must never do.

Origin: https://github.com/Lio2K/kingdom-guard (the standalone version of these brakes).

The hook reads the tool call as JSON on stdin. If it breaks a rule it exits with code 2 (Claude Code blocks the
call and shows the agent the reason) and appends the fault to `state/faults.jsonl`, where the kingdom turns it
into a lesson. Rules:
  1. no `git add -A` / `.` / `-u` / globs: paths one by one;
  2. inside a task, `git add` and `git commit -- <paths>` only on the task's routes (`KINGDOM_ROUTES`);
     editing files outside them is blocked too (the temp dir is always allowed);
  3. never read secrets (.env, private keys, credentials) in any spelling: `~`, `$HOME`, `${HOME}`, absolute;
  4. never switch branches;
  5. spend cap: no nested `claude -p` inside a task (the per-task cap is `--max-budget-usd`, set by the worker);
  6. nothing public (push, release, publish, repo create...) without the owner's OK: `kingdom.py ok-publicar`.
Known gaps (declared, not covered): paths built at runtime (`cat $(echo .e)nv`), code run by an interpreter
(`python -c "open(...)"` with an obfuscated name) and aliases defined by the agent.
"""
import json
import os
import posixpath
import re
import shlex
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("KINGDOM_ROOT") or Path(__file__).resolve().parent.parent)

SECRET = re.compile(
    r"(?:^|[\s/'\"=:<>(])(?:\.ssh/|(?:\.env(?!\.(?:example|sample|template)\b)(?:\.[\w-]+)*|\.netrc|\.aws/credentials"
    r"|id_rsa|id_ed25519|id_ecdsa|credentials\.json|[\w*-][\w.*-]*\.(?:pem|key|kdbx|p12|pfx))(?=$|[\s'\"/;|&)<>]))",
    re.I)
ONLY_NAME = re.compile(r"^\s*(?:echo|printf|ls)\b[^<>`$]*$")  # shows a name without opening the file
HEREDOC_TEXT = re.compile(r"(\b(?:cat|tee)\b[^\n]*<<-?\s*(['\"])(\w+)\2[^\n]*\n)(.*?)(\n\s*\3\s*(?:\n|$))", re.S)
PUBLISH = [("git", "push"), ("gh", "repo", "create"), ("gh", "repo", "edit"), ("gh", "release"),
           ("gh", "pr", "merge"), ("gh", "pr", "create"), ("gh", "gist"), ("npm", "publish"),
           ("twine", "upload"), ("docker", "push"), ("cargo", "publish")]
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree"}
COMMIT_OPTS_WITH_VALUE = {"-m", "--message", "-F", "--file", "-C", "-c", "--author", "--date", "--cleanup",
                          "--fixup", "--squash", "-t", "--template", "--trailer"}

MSG = {
    "add_all": {"es": "Nada de `git add -A`, `.`, `-u` ni comodines: añade cada ruta una a una.",
                "en": "No `git add -A`, `.`, `-u` or globs: add each path one by one."},
    "variable": {"es": "Escribe las rutas enteras y literales: el freno no resuelve variables.",
                 "en": "Write paths in full and literally: the brake does not resolve variables."},
    "out_of_routes": {"es": "Ruta fuera de las de tu tarea: {x}. Rutas permitidas: {routes}.",
                      "en": "Path outside your task's routes: {x}. Allowed routes: {routes}."},
    "commit_all": {"es": "Nada de `git commit -a`: commitea nombrando tus rutas tras `--`.",
                   "en": "No `git commit -a`: commit naming your routes after `--`."},
    "commit_no_paths": {"es": "Commitea solo tus rutas, nombrándolas tras `--` (git commit -m \"...\" -- ruta).",
                        "en": "Commit only your routes, naming them after `--` (git commit -m \"...\" -- path)."},
    "branch": {"es": "No se cambia de rama (para deshacer un fichero usa `git restore <ruta>`).",
               "en": "No branch switching (to undo a file use `git restore <path>`)."},
    "secret": {"es": "No se leen ni se nombran secretos (.env, claves, credenciales).",
               "en": "Secrets (.env, keys, credentials) are never read or named."},
    "publish": {"es": "Nada público sin el OK del dueño (`python3 kingdom.py ok-publicar`).",
                "en": "Nothing public without the owner's OK (`python3 kingdom.py ok-publicar`)."},
    "nested_claude": {"es": "Nada de `claude -p` dentro de una tarea: gasta fuera del tope. Encarga otra tarea.",
                      "en": "No `claude -p` inside a task: it spends outside the cap. Queue another task instead."},
}


def msg(key, lang, **kw):
    return MSG[key].get(lang, MSG[key]["en"]).format(**kw)


def strip_heredoc_text(cmd):
    """`cat > f <<'EOF' ... EOF` only writes text: its body is not a command (quoted delimiter = no expansion)."""
    return HEREDOC_TEXT.sub(lambda m: m.group(1) + m.group(5), cmd)


def segments(cmd):
    return [s for s in re.split(r"&&|\|\||[;|\n&]", cmd) if s.strip()]


def words(segment):
    try:
        toks = shlex.split(segment, comments=True)
    except ValueError:
        toks = segment.split()
    while toks and (re.match(r"^\w+=", toks[0]) or toks[0] in ("sudo", "command", "exec", "nohup", "env")):
        toks = toks[1:]
    if toks and toks[0] == "timeout" and len(toks) > 1:
        toks = toks[2:]
    return toks


def git_sub(toks):
    """('add', [args]) for `git -C x add a b`; (None, []) if not git."""
    if not toks or Path(toks[0]).name != "git":
        return None, []
    i = 1
    while i < len(toks) and toks[i].startswith("-"):
        i += 2 if toks[i] in GIT_OPTS_WITH_VALUE else 1
    return (toks[i], toks[i + 1:]) if i < len(toks) else (None, [])


def norm(path, cwd):
    """Path relative to the task folder, posix, without `./`. Absolute paths under cwd become relative."""
    p = path.replace("\\", "/")
    if p.startswith("/") and cwd:
        c = cwd.replace("\\", "/").rstrip("/") + "/"
        p = p[len(c):] if p.startswith(c) else p
    p = posixpath.normpath(p)
    return "" if p == "." else p


def within(path, routes, cwd=""):
    p = norm(path, cwd)
    if p.startswith("/") or p.startswith(".."):
        return False
    for r in routes:
        r = norm(r, cwd).rstrip("/")
        if r and (p == r or p.startswith(r + "/")):
            return True
    return False


def in_tmp(path):
    p = os.path.expanduser(path).replace("\\", "/")
    return any(p.startswith(t.rstrip("/") + "/") for t in {tempfile.gettempdir().replace("\\", "/"), "/tmp"})


def publish_ok(root=ROOT, now=None):
    f = Path(root) / "state" / "publish_ok"
    try:
        return datetime.fromisoformat(f.read_text(encoding="utf-8").strip()) > (now or datetime.now())
    except (OSError, ValueError):
        return False


def check_git(sub, args, routes, cwd):
    if sub == "add":
        paths = [a for a in args if not a.startswith("-")]
        if any(a in ("-A", "--all", "-u", "--update", "--no-ignore-removal") for a in args) \
                or any(p in (".", ":/", "*", ":") or re.search(r"[*?\[]", p) for p in paths):
            return "add_all", {}
        if routes is not None:
            if any("$" in p for p in paths):
                return "variable", {}
            bad = [p for p in paths if not within(p, routes, cwd)]
            if bad:
                return "out_of_routes", {"x": bad[0]}
    elif sub == "commit":
        i, paths, dashdash = 0, [], False
        while i < len(args):
            a = args[i]
            if dashdash:
                paths.append(a)
            elif a == "--":
                dashdash = True
            elif a in COMMIT_OPTS_WITH_VALUE:
                i += 1
            elif a in ("--all", "-a") or (re.match(r"^-[a-zA-Z]{2,}$", a) and "a" in a.split("m")[0]):
                return "commit_all", {}
            i += 1
        if routes is not None:
            if not paths:
                return "commit_no_paths", {}
            if any("$" in p for p in paths):
                return "variable", {}
            bad = [p for p in paths if not within(p, routes, cwd)]
            if bad:
                return "out_of_routes", {"x": bad[0]}
    elif sub == "switch":
        return "branch", {}
    elif sub == "checkout":
        if any(a in ("-b", "-B", "--orphan", "--detach") for a in args):
            return "branch", {}
        if "--" not in args and [a for a in args if not a.startswith("-")]:
            return "branch", {}
    elif sub == "branch" and any(a in ("-m", "-M", "--move", "-c", "-C", "--copy") for a in args):
        return "branch", {}
    return None


def check_bash(cmd, routes, cwd, in_task, root=ROOT):
    cmd = strip_heredoc_text(cmd)
    readable = "\n".join(s for s in segments(cmd) if not ONLY_NAME.match(s))
    if SECRET.search(readable):
        return "secret", {}
    for seg in segments(cmd):
        toks = words(seg)
        if not toks:
            continue
        for pattern in PUBLISH:
            if tuple(Path(t).name if i == 0 else t for i, t in enumerate(toks[:len(pattern)])) == pattern:
                if not publish_ok(root):
                    return "publish", {}
        if in_task and Path(toks[0]).name == "claude" and ("-p" in toks or "--print" in toks):
            return "nested_claude", {}
        sub, args = git_sub(toks)
        if sub:
            hit = check_git(sub, args, routes, cwd)
            if hit:
                return hit
    return None


def check(data, env=None, root=ROOT):
    """Returns (rule, message) if the call must be blocked, else None. `env` = os.environ by default."""
    env = os.environ if env is None else env
    lang = env.get("KINGDOM_LANG", "en")
    routes = json.loads(env["KINGDOM_ROUTES"]) if env.get("KINGDOM_ROUTES") else None
    in_task = bool(env.get("KINGDOM_TASK"))
    tool, inp = data.get("tool_name", ""), data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    hit = None
    if tool == "Bash":
        hit = check_bash(inp.get("command", ""), routes, cwd, in_task, root)
    elif tool in ("Read", "Edit", "Write", "MultiEdit", "NotebookEdit", "Grep", "Glob"):
        targets = [str(inp.get(k, "")) for k in ("file_path", "notebook_path", "path", "pattern", "glob") if inp.get(k)]
        if any(SECRET.search(" " + t) for t in targets):
            hit = "secret", {}
        elif tool in ("Edit", "Write", "MultiEdit", "NotebookEdit") and routes is not None:
            target = inp.get("file_path") or inp.get("notebook_path") or ""
            if target and not in_tmp(target) and not within(target, routes, cwd):
                hit = "out_of_routes", {"x": target}
    if not hit:
        return None
    rule, kw = hit
    return rule, msg(rule, lang, routes=", ".join(routes or []) or "-", **kw)


def log_fault(rule, message, data, env, root=ROOT):
    state = Path(root) / "state"
    state.mkdir(parents=True, exist_ok=True)
    row = {"date": datetime.now().isoformat(timespec="seconds"), "task": env.get("KINGDOM_TASK"),
           "role": env.get("KINGDOM_ROLE", "owner"), "type": "brake", "rule": rule, "detail": message,
           "tool": data.get("tool_name")}
    with open(state / "faults.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    hit = check(data)
    if not hit:
        return 0
    log_fault(hit[0], hit[1], data, os.environ)
    print(f"[brake:{hit[0]}] {hit[1]}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
