"""The three clashes `evaluar` used to warn about no longer exist: git identity, PreToolUse hooks, agent names."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import health
import kingdom
import roles
import wizard
from tests import ROOT


def local(repo, key):
    p = subprocess.run(["git", "-C", str(repo), "config", "--local", key], capture_output=True, text=True)
    return p.stdout.strip()


class Clashes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kingdom-clash-"))
        self.root = self.tmp / "k"
        self.root.mkdir()
        for name in ("brakes", "templates"):
            shutil.copytree(ROOT / name, self.root / name)
        self.glob = self.tmp / "gitconfig"
        self.glob.write_text("", encoding="utf-8")
        self.env = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(self.glob), "GIT_CONFIG_NOSYSTEM": "1"})
        self.env.start()
        for key in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
            os.environ.pop(key, None)
        self.app = self.tmp / "app"
        self.app.mkdir()
        subprocess.run(["git", "-C", str(self.app), "init", "-q"], check=True, capture_output=True)

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def init(self, lang="en", redo=False):
        out = []
        cfg = wizard.run(self.root, redo=redo, out=out.append,
                         answers={"language": lang, "buildings": [{"name": "app", "path": str(self.app)}]})
        return cfg, out

    # 1) identity
    def test_global_identity_means_nothing_is_written(self):
        self.glob.write_text("[user]\n\tname = Ana\n\temail = ana@example.com\n", encoding="utf-8")
        _, out = self.init()
        self.assertEqual((local(self.app, "user.name"), local(self.app, "user.email")), ("", ""))
        self.assertFalse(any("signature" in o for o in out))
        self.assertIn("ana@example.com", self.glob.read_text(encoding="utf-8"), "global untouched")

    def test_no_identity_at_all_is_set_locally_only(self):
        self.init()
        self.assertEqual(local(self.app, "user.email"), "kingdom@localhost")
        self.assertEqual(self.glob.read_text(encoding="utf-8"), "")

    # 2) hooks
    def write_settings(self):
        f = self.root / ".claude" / "settings.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        mine = {"model": "opus", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": "my-check.sh"}]}], "Stop": [{"hooks": []}]}}
        f.write_text(json.dumps(mine), encoding="utf-8")
        return f, mine

    def test_hooks_are_merged_not_replaced_and_not_duplicated(self):
        f, mine = self.write_settings()
        self.init()
        self.init(redo=True)
        s = json.loads(f.read_text(encoding="utf-8"))
        commands = [h["command"] for e in s["hooks"]["PreToolUse"] for h in e["hooks"]]
        self.assertEqual(commands[0], "my-check.sh")
        self.assertEqual(sum("brake.py" in c for c in commands), 1, commands)
        self.assertEqual(len(commands), 2)
        self.assertEqual(s["model"], "opus")
        self.assertIn("Stop", s["hooks"])
        backup = f.with_name("settings.json.bak-kingdom")
        self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), mine, "the copy is the original")

    def test_uninstall_restores_the_backup(self):
        f, mine = self.write_settings()
        self.init()
        buf = io.StringIO()
        with mock.patch.object(kingdom, "ROOT", self.root), contextlib.redirect_stdout(buf):
            self.assertEqual(kingdom.run_command(["uninstall"]), 0)
        self.assertEqual(json.loads(f.read_text(encoding="utf-8")), mine)
        self.assertFalse(f.with_name("settings.json.bak-kingdom").exists())
        self.assertIn("Restored", buf.getvalue())
        self.assertFalse((self.root / ".claude" / "agents" / "king.md").exists(), "the kingdom's roles are removed")

    def test_uninstall_without_backup_only_drops_the_brake(self):
        cfg, _ = self.init()
        lines = wizard.uninstall(self.root, cfg)
        self.assertIn("there was no copy", lines[0])
        s = json.loads((self.root / ".claude" / "settings.json").read_text(encoding="utf-8"))
        self.assertNotIn("hooks", s)

    # 3) agents with a role's name
    def test_own_agent_with_a_roles_name_is_kept_and_role_is_prefixed(self):
        agents = self.root / ".claude" / "agents"
        agents.mkdir(parents=True)
        (agents / "king.md").write_text("---\nname: king\n---\nmine\n", encoding="utf-8")
        cfg, out = self.init()
        self.assertEqual((agents / "king.md").read_text(encoding="utf-8"), "---\nname: king\n---\nmine\n")
        self.assertIn("kingdom-king", cfg["roles"])
        self.assertNotIn("king", cfg["roles"])
        self.assertEqual(json.loads((self.root / "kingdom.json").read_text(encoding="utf-8"))["roles"]["kingdom-king"]
                         ["key"], "king")
        self.assertIn("name: kingdom-king\n", (agents / "kingdom-king.md").read_text(encoding="utf-8"))
        self.assertEqual(roles.id_for(cfg, "king"), "kingdom-king")
        self.assertTrue(any("kingdom-king.md" in o for o in out))
        self.assertEqual(health.role_files(None, cfg, self.root, {}, None), [], "health does not rebuild it")
        cfg2, _ = self.init(redo=True)
        self.assertIn("kingdom-king", cfg2["roles"], "redo keeps the prefixed name")
        self.assertEqual((agents / "king.md").read_text(encoding="utf-8"), "---\nname: king\n---\nmine\n")
        wizard.uninstall(self.root, cfg2)
        self.assertTrue((agents / "king.md").exists(), "uninstall never deletes your agent")
        self.assertFalse((agents / "kingdom-king.md").exists())

    def test_kingdoms_own_file_is_rewritten_not_prefixed(self):
        self.init()
        cfg, _ = self.init(redo=True)
        self.assertIn("king", cfg["roles"])
        self.assertNotIn("kingdom-king", cfg["roles"])


if __name__ == "__main__":
    unittest.main()
