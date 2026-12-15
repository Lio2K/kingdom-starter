"""Plain-language errors: what went wrong and what to do, for people who never used a terminal.

    python3 kingdom.py comprobar        # (check) is everything installed?

`explain(exc, lang)` turns the usual exceptions into one sentence plus the fix; kingdom.py prints that instead of
a traceback (set KINGDOM_DEBUG=1 to see the traceback). `identity(repo)` tells whether git knows who signs the
commits in a building (without it every commit fails with "Author identity unknown").
"""
import errno
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

DEFAULT_IDENTITY = ("Kingdom", "kingdom@localhost")

LINKS = {"python": "https://www.python.org/downloads/",
         "claude": "https://docs.anthropic.com/en/docs/claude-code/setup",
         "git": "https://git-scm.com/downloads"}

MSG = {
    "es": {"python_old": ("Tu Python es la versión {v} y hace falta la 3.10 o más nueva.",
                          "Instala la última desde {python} y vuelve a pulsar instalar."),
           "no_claude": ("Falta Claude Code, el programa que hace el trabajo de los agentes.",
                         "Instálalo desde {claude}, abre una ventana nueva, escribe claude para iniciar sesión una "
                         "vez y vuelve a pulsar instalar. Para probar sin él: python3 kingdom.py servir --simulado"),
           "no_git": ("Falta git, que guarda cada cambio para poder deshacerlo.",
                      "Instálalo desde {git} y vuelve a pulsar instalar."),
           "port": ("La web del reino no puede abrirse: el puerto {port} ya lo usa otro programa (quizá otra "
                    "ventana del reino).", "Cierra la otra ventana o usa otro número: python3 kingdom.py servir "
                                           "--puerto 8780"),
           "no_kingdom": ("Aún no hay reino en esta carpeta.", "Créalo con: python3 kingdom.py init"),
           "locked": ("Otro proceso está usando la base de datos del reino.",
                      "Espera unos segundos y repite; si sigue, cierra las otras ventanas del reino."),
           "bad_json": ("El fichero kingdom.json tiene un error de escritura (línea {line}).",
                        "Ábrelo y repara esa línea, o vuelve a contestar con: python3 kingdom.py init --rehacer"),
           "missing": ("No encuentro {what}.", "Comprueba que estás en la carpeta del reino y que el fichero existe."),
           "value": ("{text}", "Revisa lo que escribiste y vuelve a intentarlo."),
           "other": ("Algo ha fallado: {text}", "Vuelve a intentarlo; si se repite, abre un issue con este texto."),
           "no_identity": ("git no sabe con qué nombre firmar los commits en {repo}, así que todo commit falla "
                           "(«Author identity unknown»).",
                           "Vuelve a contestar con python3 kingdom.py init --rehacer (pregunta la firma y la pone solo "
                           "en ese proyecto) o escribe: git -C \"{repo}\" config user.name \"Tu nombre\" y git -C "
                           "\"{repo}\" config user.email \"tu@correo\""),
           "ok": "Todo listo", "fix": "Solución"},
    "en": {"python_old": ("Your Python is version {v} and 3.10 or newer is needed.",
                          "Install the latest from {python} and run the installer again."),
           "no_claude": ("Claude Code is missing: it is the program that does the agents' work.",
                         "Install it from {claude}, open a new window, type claude to log in once and run the "
                         "installer again. To try without it: python3 kingdom.py serve --simulated"),
           "no_git": ("git is missing: it saves every change so it can be undone.",
                      "Install it from {git} and run the installer again."),
           "port": ("The kingdom's web page cannot open: port {port} is used by another program (maybe another "
                    "kingdom window).", "Close the other window or pick another number: python3 kingdom.py serve "
                                        "--port 8780"),
           "no_kingdom": ("There is no kingdom in this folder yet.", "Create it with: python3 kingdom.py init"),
           "locked": ("Another process is using the kingdom's database.",
                      "Wait a few seconds and try again; if it persists, close the other kingdom windows."),
           "bad_json": ("kingdom.json has a typing mistake (line {line}).",
                        "Open it and fix that line, or answer again with: python3 kingdom.py init --redo"),
           "missing": ("I can't find {what}.", "Check you are in the kingdom's folder and that the file exists."),
           "value": ("{text}", "Check what you typed and try again."),
           "other": ("Something went wrong: {text}", "Try again; if it repeats, open an issue with this text."),
           "no_identity": ("git does not know which name signs the commits in {repo}, so every commit fails "
                           "(\"Author identity unknown\").",
                           "Answer again with python3 kingdom.py init --redo (it asks for the signature and sets it in "
                           "that project only) or type: git -C \"{repo}\" config user.name \"Your name\" and git -C "
                           "\"{repo}\" config user.email \"you@mail\""),
           "ok": "All set", "fix": "Fix"},
}


def say(key, lang="en", **kw):
    m = MSG.get(lang, MSG["en"])
    problem, fix = m[key]
    kw = {**LINKS, **kw}
    return f"✗ {problem.format(**kw)}\n  → {m['fix']}: {fix.format(**kw)}"


def checks(lang="en", which=shutil.which, version=None):
    """[(ok, text)] for Python, git and Claude Code."""
    v = version or sys.version_info
    out = [(tuple(v[:2]) >= (3, 10), say("python_old", lang, v=f"{v[0]}.{v[1]}"))]
    out.append((bool(which("git")), say("no_git", lang)))
    out.append((bool(which("claude")), say("no_claude", lang)))
    return out


def _git_config(repo, key, *scope):
    try:
        p = subprocess.run(["git", "-C", str(repo), "config", *scope, key], capture_output=True, text=True)
    except OSError:
        return ""
    return p.stdout.strip() if p.returncode == 0 else ""


def is_repo(path):
    try:
        p = subprocess.run(["git", "-C", str(path), "rev-parse", "--git-dir"], capture_output=True, text=True)
    except OSError:
        return False
    return p.returncode == 0


def identity(repo, local=False):
    """(name, email) git would sign with in `repo` (only its own .git/config if local=True), or None."""
    scope = ("--local",) if local else ()
    name, email = _git_config(repo, "user.name", *scope), _git_config(repo, "user.email", *scope)
    return (name, email) if name and email else None


def parse_identity(text):
    """'Ana <ana@x.com>' -> ('Ana', 'ana@x.com'). ValueError if there is no e-mail."""
    text = str(text or "").strip()
    if "<" in text and text.endswith(">"):
        name, email = text[:-1].split("<", 1)
    else:
        name, email = "", text
    name, email = name.strip() or DEFAULT_IDENTITY[0], email.strip()
    if "@" not in email or " " in email:
        raise ValueError(email)
    return name, email


def missing_identity(cfg, root, lang="en"):
    """Plain messages for every git building whose commits would fail for lack of a signature."""
    out = []
    for b in (cfg or {}).get("buildings", {}).values():
        p = Path(b["path"]).expanduser()
        p = p if p.is_absolute() else (Path(root) / p).resolve()
        if p.is_dir() and is_repo(p) and not identity(p):
            out.append(say("no_identity", lang, repo=p))
    return out


def explain(exc, lang="en"):
    """One plain sentence and its fix for an exception."""
    if "Author identity unknown" in str(exc) or "tell me who you are" in str(exc):
        return say("no_identity", lang, repo=getattr(exc, "repo", "."))
    if isinstance(exc, OSError) and exc.errno in (errno.EADDRINUSE, 10048):
        return say("port", lang, port=getattr(exc, "port", "8777"))
    if isinstance(exc, FileNotFoundError):
        what = exc.filename or str(exc)
        return say("no_claude", lang) if "claude" in str(what) else say("missing", lang, what=what)
    if isinstance(exc, sqlite3.OperationalError) and "locked" in str(exc):
        return say("locked", lang)
    if exc.__class__.__name__ == "JSONDecodeError":
        return say("bad_json", lang, line=getattr(exc, "lineno", "?"))
    if isinstance(exc, ValueError):
        return say("value", lang, text=exc)
    if isinstance(exc, subprocess.SubprocessError):
        return say("other", lang, text=exc)
    return say("other", lang, text=f"{exc.__class__.__name__}: {exc}")


def report(lang="en", **kw):
    """Text for `kingdom.py comprobar` and the installers. Returns (all_ok, text)."""
    res = checks(lang, **kw)
    ok = all(o for o, _ in res)
    lines = [t for o, t in res if not o] or [f"✓ {MSG.get(lang, MSG['en'])['ok']}: Python, git, Claude Code"]
    return ok, "\n".join(lines)
