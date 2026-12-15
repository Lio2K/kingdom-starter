import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from brakes import brake
from tests import ROOT

TASK = {"KINGDOM_TASK": "7", "KINGDOM_ROLE": "programador", "KINGDOM_ROUTES": json.dumps(["docs", "src/app.py"])}


def bash(cmd, env=None, cwd="/srv/app", root=None):
    return brake.check({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": cwd},
                       env if env is not None else {}, root or tempfile.gettempdir())


def tool(name, env=None, cwd="/srv/app", **inp):
    return brake.check({"tool_name": name, "tool_input": inp, "cwd": cwd}, env if env is not None else {})


class AddAll(unittest.TestCase):
    def test_blocks_every_spelling(self):
        for cmd in ("git add -A", "git add .", "git add --all", "git add -u", "git add *.py", "git add :/",
                    "cd x && git add -A && git commit -m x", "git -C repo add .", "FOO=1 git add -A"):
            self.assertEqual(bash(cmd)[0], "add_all", cmd)

    def test_allows_paths_one_by_one(self):
        self.assertIsNone(bash("git add docs/a.md src/app.py"))
        self.assertIsNone(bash("echo 'no hagas git add -A'"), "a quoted mention is not a command")


class Routes(unittest.TestCase):
    def test_add_and_commit_inside_routes(self):
        self.assertIsNone(bash("git add docs/a.md src/app.py", TASK))
        self.assertIsNone(bash('git commit -m "x" -- docs/a.md src/app.py', TASK))
        self.assertIsNone(bash("git add /srv/app/docs/a.md", TASK), "absolute path under the task folder")

    def test_outside_routes(self):
        self.assertEqual(bash("git add README.md", TASK)[0], "out_of_routes")
        self.assertEqual(bash('git commit -m "x" -- README.md', TASK)[0], "out_of_routes")
        self.assertEqual(bash("git add docs/../README.md", TASK)[0], "out_of_routes")
        self.assertEqual(bash("git add docsx/a.md", TASK)[0], "out_of_routes", "prefix of a name is not a folder")

    def test_commit_needs_paths_and_no_all(self):
        self.assertEqual(bash('git commit -m "x"', TASK)[0], "commit_no_paths")
        self.assertEqual(bash('git commit -am "x"')[0], "commit_all")
        self.assertEqual(bash('git commit -a -m "x"')[0], "commit_all")
        self.assertIsNone(bash('git commit -m "x"'), "outside a task (owner's session) a plain commit is fine")

    def test_variables_are_not_resolved(self):
        self.assertEqual(bash("git add $F", TASK)[0], "variable")
        self.assertEqual(bash('git commit -m x -- "$DOCS/a.md"', TASK)[0], "variable")

    def test_edit_outside_routes(self):
        self.assertIsNone(tool("Write", TASK, file_path="/srv/app/docs/new.md"))
        self.assertIsNone(tool("Edit", TASK, file_path="src/app.py"))
        self.assertIsNone(tool("Write", TASK, file_path=str(Path(tempfile.gettempdir()) / "scratch.txt")))
        self.assertEqual(tool("Write", TASK, file_path="/srv/app/README.md")[0], "out_of_routes")
        self.assertIsNone(tool("Write", {}, file_path="/srv/app/README.md"), "no task, no routes")


class Secrets(unittest.TestCase):
    def test_every_spelling_of_home(self):
        for cmd in ("cat .env", "cat ~/.env", "cat $HOME/.env", "cat ${HOME}/.env", "cat /srv/app/.env",
                    "cat .env.local", "less ~/.ssh/id_rsa", "cat $HOME/.ssh/config", "cp server.pem /tmp/x",
                    "grep TOKEN .env", "cat ~/.aws/credentials", "head credentials.json", "type ~/.netrc"):
            self.assertEqual(bash(cmd)[0], "secret", cmd)

    def test_file_tools(self):
        self.assertEqual(tool("Read", file_path="/srv/app/.env")[0], "secret")
        self.assertEqual(tool("Read", file_path="~/.ssh/id_ed25519")[0], "secret")
        self.assertEqual(tool("Grep", pattern="KEY", path=".env")[0], "secret")
        self.assertEqual(tool("Glob", pattern="**/*.pem")[0], "secret")

    def test_not_secrets(self):
        for cmd in ("cat .env.example", "ls -la", "cat environment.md", "echo usa .env para la config",
                    "python3 -m unittest", "cat docs/keyboard.md"):
            self.assertIsNone(bash(cmd), cmd)
        self.assertIsNone(tool("Read", file_path="/srv/app/src/envelope.py"))


class Branches(unittest.TestCase):
    def test_blocks_switching(self):
        for cmd in ("git checkout -b nueva", "git checkout main", "git switch dev", "git switch -c x",
                    "git branch -m otra", "git checkout --orphan x"):
            self.assertEqual(bash(cmd)[0], "branch", cmd)

    def test_allows_restoring_files(self):
        self.assertIsNone(bash("git checkout -- src/app.py"))
        self.assertIsNone(bash("git restore src/app.py"))
        self.assertIsNone(bash("git branch"))


class PublishAndSpend(unittest.TestCase):
    def test_nothing_public_without_ok(self):
        with tempfile.TemporaryDirectory() as root:
            for cmd in ("git push", "git push origin main", "gh repo create x --public", "npm publish",
                        "gh release create v1", "gh pr merge 3", "twine upload dist/*"):
                self.assertEqual(bash(cmd, root=root)[0], "publish", cmd)
            (Path(root) / "state").mkdir()
            ok = Path(root) / "state" / "publish_ok"
            ok.write_text((datetime.now() + timedelta(minutes=5)).isoformat())
            self.assertIsNone(bash("git push", root=root))
            ok.write_text((datetime.now() - timedelta(minutes=5)).isoformat())
            self.assertEqual(bash("git push", root=root)[0], "publish", "an expired OK is no OK")

    def test_no_nested_claude_inside_a_task(self):
        self.assertEqual(bash('claude -p "hazlo"', TASK)[0], "nested_claude")
        self.assertIsNone(bash('claude -p "hazlo"'), "the owner may call claude")


class Hook(unittest.TestCase):
    def test_exit_code_and_fault_log(self):
        with tempfile.TemporaryDirectory() as root:
            data = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git add -A"}})
            p = subprocess.run([sys.executable, str(ROOT / "brakes" / "brake.py")], input=data, text=True,
                               capture_output=True, env={"KINGDOM_ROOT": root, "KINGDOM_LANG": "es", "PATH": ""})
            self.assertEqual(p.returncode, 2)
            self.assertIn("una a una", p.stderr)
            row = json.loads((Path(root) / "state" / "faults.jsonl").read_text().splitlines()[0])
            self.assertEqual(row["rule"], "add_all")
            ok = subprocess.run([sys.executable, str(ROOT / "brakes" / "brake.py")], text=True, capture_output=True,
                                input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}}),
                                env={"KINGDOM_ROOT": root, "PATH": ""})
            self.assertEqual(ok.returncode, 0)


if __name__ == "__main__":
    unittest.main()
