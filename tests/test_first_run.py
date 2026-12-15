"""Fixes from the first real run with claude: commit signature, «no commit» = not met, the king reads verdicts,
`tasks` shows the last ones even when everything is done."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import doctor
import guards
import kingdom
import lessons
import wizard
from tests import TempKingdom, git_repo


def bare_repo(path):
    """A git repo with one commit and no signature of its own (the commit itself is signed through env vars)."""
    path.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "GIT_AUTHOR_NAME": "x", "GIT_AUTHOR_EMAIL": "x@x", "GIT_COMMITTER_NAME": "x",
           "GIT_COMMITTER_EMAIL": "x@x"}
    subprocess.run(["git", "-C", str(path), "init", "-q"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(path), "commit", "-q", "--allow-empty", "-m", "start"], check=True,
                   capture_output=True, env=env)
    return path


def local(repo, key):
    return subprocess.run(["git", "-C", str(repo), "config", "--local", key], capture_output=True,
                          text=True).stdout.strip()


class NoGlobalGit(unittest.TestCase):
    """Every test runs as a new user would: no global or system git signature."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kingdom-first-"))
        empty = self.tmp / "gitconfig"
        empty.write_text("", encoding="utf-8")
        self.env = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1"})
        self.env.start()
        for key in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
            os.environ.pop(key, None)
        self.empty = empty

    def tearDown(self):
        self.env.stop()
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)


class IdentityTest(NoGlobalGit):
    """1) Without user.name/user.email every commit fails: doctor explains it, init sets it, the worker signs."""

    def test_doctor_detects_and_explains_it(self):
        repo = bare_repo(self.tmp / "app")
        self.assertIsNone(doctor.identity(repo))
        cfg = {"buildings": {"app": {"path": str(repo)}}}
        msgs = doctor.missing_identity(cfg, self.tmp, "es")
        self.assertEqual(len(msgs), 1)
        self.assertIn("firmar los commits", msgs[0])
        self.assertIn("init --rehacer", msgs[0])
        error = subprocess.run(["git", "-C", str(repo), "commit", "--allow-empty", "-m", "x"], capture_output=True,
                               text=True).stderr
        self.assertIn("Author identity unknown", doctor.explain(RuntimeError(error), "en") + error)
        self.assertIn("signs the commits", doctor.explain(RuntimeError(error), "en"))
        self.assertEqual(doctor.parse_identity("Ana <ana@x.com>"), ("Ana", "ana@x.com"))
        with self.assertRaises(ValueError):
            doctor.parse_identity("Ana")

    def test_init_sets_it_in_each_building_not_globally(self):
        app, mine = bare_repo(self.tmp / "app"), git_repo(self.tmp / "mine")  # `mine` already has its own
        root = self.tmp / "k"
        root.mkdir()
        import shutil
        from tests import ROOT
        for name in ("brakes", "templates"):
            shutil.copytree(ROOT / name, root / name)
        out = []
        cfg = wizard.run(root, answers={"language": "es", "buildings": [{"name": "app", "path": str(app)},
                                                                        {"name": "mine", "path": str(mine)}]},
                         out=out.append)
        self.assertEqual(cfg["git"], {"name": "Kingdom", "email": "kingdom@localhost"})
        self.assertEqual((local(app, "user.name"), local(app, "user.email")), ("Kingdom", "kingdom@localhost"))
        self.assertEqual(local(mine, "user.email"), "test@example.com", "a repo's own signature is kept")
        self.assertEqual(self.empty.read_text(encoding="utf-8"), "", "the global git config is never touched")
        self.assertTrue(any("kingdom@localhost" in o for o in out))
        subprocess.run(["git", "-C", str(app), "commit", "-q", "--allow-empty", "-m", "ok"], check=True)

    def test_easy_mode_asks_for_it(self):
        root = self.tmp / "k"
        root.mkdir()
        import shutil
        from tests import ROOT
        for name in ("brakes", "templates"):
            shutil.copytree(ROOT / name, root / name)
        answers = iter(["es", "a", "", "Taller", "1", "15", "nada", "Ana <ana@correo.com>"])
        prompts = []
        cfg = wizard.run(root, ask=lambda p: prompts.append(p) or next(answers), out=lambda *a: None)
        self.assertEqual(cfg["git"], {"name": "Ana", "email": "ana@correo.com"})
        self.assertIn("Kingdom <kingdom@localhost>", prompts[-1], "the default is shown")

    def test_worker_signs_with_the_kingdoms_identity(self):
        with TempKingdom(git={"name": "Reino", "email": "reino@localhost"}) as k:
            repo = bare_repo(k.tmp / "bare")
            cfg = k.config()
            c = kingdom.connect(k.root)
            tid = kingdom.add_task(c, cfg, "app", "programador", "arregla suma y haz un commit pequeño")
            task = c.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
            env = kingdom.commit_identity(c, cfg, task, repo)
            self.assertEqual(env["GIT_AUTHOR_EMAIL"], "reino@localhost")
            self.assertEqual(env["GIT_COMMITTER_NAME"], "Reino")
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "--allow-empty", "-m", "x"], check=True,
                           env={**os.environ, **env})
            self.assertEqual(local(repo, "user.email"), "", "no config is written for a task")
            self.assertTrue(c.execute("SELECT 1 FROM events WHERE text LIKE '%reino@localhost%'").fetchone())
            self.assertEqual(kingdom.commit_identity(c, cfg, task, k.app), {}, "the repo has its own signature")
            other = kingdom.add_task(c, cfg, "app", "programador", "lee y resume")
            self.assertEqual(kingdom.commit_identity(
                c, cfg, c.execute("SELECT * FROM tasks WHERE id=?", (other,)).fetchone(), repo), {}, "no commit")
            c.close()


class NoCommitTest(unittest.TestCase):
    """2) The brief asks for a commit and HEAD did not move: «sin_commit», not met, before any model."""

    def test_mechanical_rule(self):
        args = ("informe", [], [], [], ["calc.py"], 0.1, 2)
        kinds = lambda **kw: [k for k, _ in guards.mechanical(*args, **kw)]  # noqa: E731
        self.assertIn("sin_commit", kinds(lang="es", brief="arregla suma, commit pequeño", moved=False))
        self.assertIn("no_commit", kinds(lang="en", brief="Fix it and commit", moved=False))
        self.assertNotIn("sin_commit", kinds(lang="es", brief="arregla suma y commitea", moved=True))
        self.assertNotIn("sin_commit", kinds(lang="es", brief="lee y resume", moved=False))

    def test_task_without_commit_is_not_met_and_becomes_a_lesson(self):
        with TempKingdom() as k:
            cfg, c = k.config(), kingdom.connect(k.root)
            kingdom.add_task(c, cfg, "app", "programador", "arregla suma en calc.py, commit pequeño", ["calc.py"])
            kingdom.execute(c, cfg, kingdom.claim(c, cfg), k.root, simulated=True)  # the simulation commits nothing
            row = c.execute("SELECT * FROM tasks WHERE role='programador'").fetchone()
            self.assertEqual(row["verdict"], "fail")
            self.assertTrue(c.execute("SELECT 1 FROM faults WHERE type='sin_commit'").fetchone())
            self.assertTrue(any("sin_commit" in l for l in lessons.read(kingdom.role_file(k.root, "programador"))))
            self.assertFalse(c.execute("SELECT 1 FROM tasks WHERE role='guardia'").fetchone(),
                             "already not met: no tokens spent on a review")
            c.close()

    def test_task_with_commit_goes_to_the_guard_and_takes_its_verdict(self):
        with TempKingdom() as k:
            cfg, c = k.config(), kingdom.connect(k.root)
            tid = kingdom.add_task(c, cfg, "app", "programador", "arregla suma, commit pequeño", ["calc.py"])
            base = guards.head(k.app)
            (k.app / "calc.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(k.app), "add", "calc.py"], check=True)
            subprocess.run(["git", "-C", str(k.app), "commit", "-q", "-m", "suma"], check=True)
            c.execute("UPDATE tasks SET status='done', base=?, dirty='[]', report='hecho' WHERE id=?", (base, tid))
            kingdom.after_task(c, cfg, dict(c.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()), k.root)
            self.assertFalse(c.execute("SELECT 1 FROM faults WHERE type='sin_commit'").fetchone())
            guard = c.execute("SELECT * FROM tasks WHERE reviews=?", (tid,)).fetchone()
            c.execute("UPDATE tasks SET status='done', report='VEREDICTO: OK' WHERE id=?", (guard["id"],))
            kingdom.after_task(c, cfg, dict(c.execute("SELECT * FROM tasks WHERE id=?", (guard["id"],)).fetchone()),
                               k.root)
            self.assertEqual(c.execute("SELECT verdict FROM tasks WHERE id=?", (tid,)).fetchone()[0], "ok")
            c.close()


class KingReadsVerdictsTest(unittest.TestCase):
    """3) The empty-queue king gets the latest tasks with their verdict in its brief."""

    def test_director_brief_has_the_verdicts(self):
        with TempKingdom() as k:
            cfg, c = k.config(), kingdom.connect(k.root)
            bad = kingdom.add_task(c, cfg, "app", "programador", "arregla suma, commit pequeño")
            good = kingdom.add_task(c, cfg, "app", "programador", "escribe NOTAS.md")
            c.execute("UPDATE tasks SET status='done', verdict='fail' WHERE id=?", (bad,))
            c.execute("UPDATE tasks SET status='done', verdict='ok' WHERE id=?", (good,))
            brief = c.execute("SELECT brief FROM tasks WHERE id=?", (kingdom.director_tick(c, cfg),)).fetchone()[0]
            self.assertIn(f"#{bad} app/programador done · no cumplido · arregla suma", brief)
            self.assertIn(f"#{good} app/programador done · ok", brief)
            self.assertIn("tareas --todas", brief)
            c.close()


class TasksListTest(unittest.TestCase):
    """4) `tareas` with everything done shows the last 10 (plus the open ones); --todas the whole history."""

    def test_last_ten_and_all(self):
        with TempKingdom() as k:
            cfg, c = k.config(), kingdom.connect(k.root)
            ids = [kingdom.add_task(c, cfg, "app", "programador", f"tarea {i}") for i in range(12)]
            c.execute("UPDATE tasks SET status='done'")
            c.execute("UPDATE tasks SET verdict='fail' WHERE id=?", (ids[-1],))
            out = []
            self.assertEqual(kingdom.print_tasks(c, cfg, out=out.append), 10)
            self.assertIn("no cumplido", out[0])
            self.assertIn("tarea 11", out[0])
            self.assertIn("--todas", out[-1])
            old = kingdom.add_task(c, cfg, "app", "programador", "pendiente")
            c.execute("UPDATE tasks SET id=0 WHERE id=?", (old,))  # an open task older than the last ten
            out = []
            self.assertEqual(kingdom.print_tasks(c, cfg, out=out.append), 11, "open tasks always show")
            out = []
            self.assertEqual(kingdom.print_tasks(c, cfg, all_=True, out=out.append), 13)
            c.close()

    def test_cli(self):
        with TempKingdom() as k:
            cfg, c = k.config(), kingdom.connect(k.root)
            kingdom.add_task(c, cfg, "app", "programador", "hecha")
            c.execute("UPDATE tasks SET status='done'")
            c.close()
            p = subprocess.run(["python3", str(Path(kingdom.__file__)), "tareas"], capture_output=True, text=True,
                               env={**os.environ, "KINGDOM_HOME": str(k.root)})
            self.assertIn("hecha", p.stdout, p.stderr)
            self.assertIn("sin revisar", p.stdout)


class SoftwareAndCostTest(unittest.TestCase):
    """5) A software kingdom writes its tests with unittest; 6) the easy-mode king goes with haiku."""

    def test_unittest_rule_only_in_software(self):
        import roles
        self.assertIn("python3 -m unittest", roles.render("developer", "es", "sonnet", {"purpose": "software"}))
        self.assertIn("python3 -m unittest", roles.render("king", "en", "haiku", {"purpose": "software"}))
        self.assertNotIn("unittest", roles.render("developer", "es", "sonnet", {"purpose": "ideas"}))

    def test_easy_king_is_haiku_unless_chosen(self):
        with TempKingdom(mode="easy") as k:
            self.assertEqual(k.config()["roles"]["rey"]["model"], "haiku")
        with TempKingdom(mode="easy", models={"king": "sonnet"}) as k:
            self.assertEqual(k.config()["roles"]["rey"]["model"], "sonnet")
        with TempKingdom() as k:  # expert keeps the catalog's model
            self.assertEqual(k.config()["roles"]["rey"]["model"], "sonnet")


if __name__ == "__main__":
    unittest.main()
