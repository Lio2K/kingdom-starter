"""`kingdom.py evaluar <path>` / `assess`: says what would be adopted and what would clash, and writes nothing."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import assess
import kingdom
from tests import git_repo


def snapshot(root):
    """Every file and folder under root (also inside .git) with its size, mtime and content hash."""
    out = {}
    for dirpath, dirs, files in os.walk(root):
        for name in dirs + files:
            p = Path(dirpath) / name
            st = p.stat()
            digest = hashlib.sha1(p.read_bytes()).hexdigest() if p.is_file() else "dir"
            out[str(p.relative_to(root))] = (st.st_size, st.st_mtime_ns, digest)
    return out


class Assess(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kingdom-assess-"))
        self.signed = git_repo(self.tmp / "signed")                       # has its own user.name/email
        (self.signed / "CLAUDE.md").write_text("# mine\n", encoding="utf-8")
        (self.signed / ".claude" / "agents").mkdir(parents=True)
        (self.signed / ".claude" / "agents" / "reviewer.md").write_text("---\nname: reviewer\n---\n", encoding="utf-8")
        (self.signed / "tests").mkdir()
        self.bare = self.tmp / "bare"                                      # a repo with no signature of its own
        self.bare.mkdir()
        subprocess.run(["git", "-C", str(self.bare), "init", "-q"], check=True, capture_output=True)
        (self.tmp / "notes").mkdir()                                       # not a repo: ignored when repos exist

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def text(self, path=None, lang="en"):
        return "\n".join(assess.assess(path or self.tmp, lang))

    def test_finds_repos_and_says_how_to_adopt_them(self):
        out = self.text()
        self.assertIn("+ signed: git repo", out)
        self.assertIn("+ bare: git repo", out)
        self.assertNotIn("+ notes", out)
        line = next(l for l in out.splitlines() if l.startswith("  + signed"))
        payload = json.loads(line.split("'")[1])
        self.assertEqual(payload, {"kind": "adopt", "name": "signed", "path": str(self.signed.resolve())})

    def test_signature_clash_only_where_git_config_has_none(self):
        empty = self.tmp.parent / (self.tmp.name + "-gitconfig")  # no global signature for this test
        empty.write_text("", encoding="utf-8")
        self.addCleanup(empty.unlink)
        env = {"GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1"}
        with mock.patch.dict(os.environ, env):
            self._signature_clash()

    def test_no_signature_clash_when_the_global_one_signs(self):
        glob = self.tmp.parent / (self.tmp.name + "-gitconfig-global")
        glob.write_text("[user]\n\tname = Ana\n\temail = ana@example.com\n", encoding="utf-8")
        self.addCleanup(glob.unlink)
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(glob), "GIT_CONFIG_NOSYSTEM": "1"}):
            self.assertNotIn("! bare:", self.text())

    def _signature_clash(self):
        out = self.text()
        self.assertIn("! bare: git has no user.name/user.email", out)
        self.assertNotIn("! signed:", out)
        self.assertIn("never in the global git config", out)

    def test_own_claude_md_agents_and_tests_coexist(self):
        out = self.text()
        self.assertIn("= signed: CLAUDE.md", out)
        self.assertIn("= signed: 1 own agents in .claude/agents (reviewer)", out)
        self.assertIn("= signed: tests (tests/)", out)

    def test_home_clashes_role_names_and_hooks(self):
        home = self.tmp / "home"
        (home / ".claude" / "agents").mkdir(parents=True)
        (home / ".claude" / "agents" / "king.md").write_text("mine\n", encoding="utf-8")
        (home / ".claude" / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash"}]}}),
                                                        encoding="utf-8")
        out = self.text(home)
        self.assertIn("= .claude/agents/king.md has the same name as a kingdom role: not touched", out)
        self.assertIn("kingdom-king.md", out)
        self.assertIn("= .claude/settings.json has PreToolUse hooks: `init` would add the brake and keep yours", out)
        self.assertNotIn("would overwrite", out)
        self.assertNotIn("would replace", out)
        self.assertIn("No brakes/brake.py here", out)
        self.assertIn("folder without git", out)

    def test_writes_nothing(self):
        (self.tmp / "home" / ".claude").mkdir(parents=True)
        (self.tmp / "home" / ".claude" / "settings.json").write_text('{"hooks": {"PreToolUse": [1]}}', encoding="utf-8")
        before = snapshot(self.tmp)
        self.text()
        self.text(self.tmp / "home", "es")
        self.text(self.bare)
        self.assertEqual(before, snapshot(self.tmp))

    def test_spanish_and_missing_folder(self):
        self.assertIn("Adoptaría", self.text(lang="es"))
        self.assertIn("There is no folder", self.text(self.tmp / "nope"))  # this folder does not exist

    def test_cli_works_before_init_with_both_names(self):
        for cmd in ("evaluar", "assess"):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(kingdom.run_command([cmd, str(self.tmp)]), 0)
            self.assertIn("signed", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
