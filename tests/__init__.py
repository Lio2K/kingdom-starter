"""Shared helpers for the tests: a throwaway kingdom in a temp folder, built with scripted answers."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("KINGDOM_SIM_DELAY", "0")
os.environ["KINGDOM_NO_NOTIFY"] = "1"


def git_repo(path):
    path.mkdir(parents=True, exist_ok=True)
    for args in (["init", "-q"], ["config", "user.email", "test@example.com"], ["config", "user.name", "test"],
                 ["commit", "-q", "--allow-empty", "-m", "start"]):
        subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True)
    return path


class TempKingdom:
    """`with TempKingdom() as k:` -> k.root (copy of the starter), k.app (a git repo adopted as building 'app')."""

    def __init__(self, lang="es", **answers):
        self.lang, self.answers = lang, answers

    def __enter__(self):
        import wizard
        self.tmp = Path(tempfile.mkdtemp(prefix="kingdom-test-"))
        self.root = self.tmp / "k"
        self.root.mkdir()
        for name in ("brakes", "templates", "web"):
            shutil.copytree(ROOT / name, self.root / name)
        self.app = git_repo(self.tmp / "app")
        answers = {"language": self.lang, "name": "Test", "king": "Rey Test", "purpose": "code",
                   "buildings": [{"name": "app", "path": str(self.app)}], "weekly_usd": 10, "task_usd": 2,
                   "workers": 1, **self.answers}
        self.cfg = wizard.run(self.root, answers=answers, out=lambda *a: None)
        return self

    def __exit__(self, *exc):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def config(self):
        return json.loads((self.root / "kingdom.json").read_text(encoding="utf-8"))
