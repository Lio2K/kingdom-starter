"""`integrar`: modules a la carte. The plan recommends against what you already have, only the chosen modules
are installed, OFF modules never run, and `quitar` undoes exactly what was installed."""
import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import kingdom
import lessons
import modules
from tests import ROOT, TempKingdom, git_repo

OWN_HOOK = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
                                                                   "command": "python3 my_guard.py"}]}]}}


class Integrate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kingdom-integ-"))
        self.root = self.tmp / "k"
        self.root.mkdir()
        for name in ("brakes", "templates"):
            shutil.copytree(ROOT / name, self.root / name)
        self.app = git_repo(self.tmp / "boss")  # the boss's own setup: hooks, agents, CLAUDE.md
        (self.app / ".claude" / "agents").mkdir(parents=True)
        (self.app / ".claude" / "settings.json").write_text(json.dumps(OWN_HOOK, indent=4), encoding="utf-8")
        for a in ("code-reviewer", "planner", "writer"):
            (self.app / ".claude" / "agents" / f"{a}.md").write_text(f"---\nname: {a}\n---\nmine\n", encoding="utf-8")
        (self.app / "CLAUDE.md").write_text("Rules. Lessons learned go here.\n", encoding="utf-8")
        self.before = {p: p.read_bytes() for p in self.app.rglob("*") if p.is_file() and ".git" not in p.parts}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def unchanged(self, but=()):
        for p, data in self.before.items():
            if p not in but:
                self.assertEqual(p.read_bytes(), data, p)

    def test_plan_for_an_existing_setup_recommends_well(self):
        items = {m["module"]: m for m in modules.plan(self.app, self.root, "en")}
        self.assertEqual(list(items), list(modules.ORDER))
        self.assertTrue(items["brakes"]["recommended"])
        self.assertIn("my_guard.py", " ".join(items["brakes"]["you_have"]))
        for k in ("queue", "king", "guards", "lessons", "night", "web", "proposals", "notify"):
            self.assertFalse(items[k]["recommended"], k)
        self.assertIn("code-reviewer", " ".join(items["guards"]["you_have"]))
        self.assertIn("planner", " ".join(items["king"]["you_have"]))
        self.assertTrue(items["doctor"]["recommended"])
        self.assertTrue(all(m["question"] and m["recommendation"] for m in items.values()))
        # An empty folder: the queue and what depends on it are recommended.
        empty = self.tmp / "empty"
        empty.mkdir()
        bare = {m["module"]: m for m in modules.plan(empty, self.root, "es")}
        self.assertTrue(bare["queue"]["recommended"] and bare["guards"]["recommended"])
        self.assertIn("No tienes hooks", " ".join(bare["brakes"]["you_have"]))

    def test_plan_mode_prints_json_and_markdown_and_writes_nothing(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(kingdom, "ROOT", self.root):
            self.assertEqual(kingdom.run_command(["integrate", str(self.app), "--plan"]), 0)
        text = out.getvalue()
        data = json.loads(text.split("```json\n", 1)[1].split("\n```", 1)[0])
        self.assertEqual(len(data["modules"]), 10)
        self.assertIn("## 1.", text)
        self.unchanged()
        self.assertFalse((self.root / "kingdom.json").exists() or (self.root / "state").exists())

    def test_only_brakes_does_not_create_the_queue(self):
        modules.install(self.root, self.app, ["frenos"], "es")
        pre = json.loads((self.app / ".claude" / "settings.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        self.assertEqual(len(pre), 2)
        self.assertIn("my_guard.py", json.dumps(pre[0]))
        self.assertIn("brake.py", json.dumps(pre[1]))
        self.assertFalse((self.root / "kingdom.json").exists())
        self.assertFalse((self.root / "state" / "kingdom.db").exists())
        self.assertFalse((self.root / ".claude").exists())
        self.unchanged(but={self.app / ".claude" / "settings.json"})

    def test_questions_install_only_what_was_chosen_plus_dependencies(self):
        answers = iter(["e", "n", "s", "n", "y", "n", "n", "n", "n", "n", "n", "s"])  # explain, then king + brakes
        out = []
        final = modules.cli(self.root, self.app, "en", ask=lambda _: next(answers), out=out.append)
        self.assertEqual(final, ["queue", "king", "brakes"])
        self.assertTrue(any("Adding what they need: queue" in line for line in out))
        cfg = json.loads((self.root / "kingdom.json").read_text(encoding="utf-8"))
        self.assertEqual(set(cfg["roles"]), {"developer", "king"})
        self.assertFalse(cfg["modules"]["guards"])
        self.assertTrue((self.root / "state" / "kingdom.db").exists())
        self.assertFalse((self.root / ".claude" / "agents" / "guard.md").exists())

    def test_saying_no_at_the_end_installs_nothing(self):
        answers = iter(["s"] * 10 + ["n"])
        self.assertEqual(modules.cli(self.root, self.app, "es", ask=lambda _: next(answers), out=lambda *_: None), [])
        self.assertFalse((self.root / "state").exists() or (self.root / "kingdom.json").exists())
        self.unchanged()

    def test_path_a_from_scratch_leaves_every_module_on(self):
        import wizard
        empty = self.tmp / "empty"
        empty.mkdir()
        answers = iter(["es", "a", "", "Taller", "1", "15", ""])
        cfg = wizard.run(self.root, ask=lambda _: next(answers), out=lambda *_: None, here=empty)
        saved = json.loads((self.root / "kingdom.json").read_text(encoding="utf-8"))
        for k in modules.ORDER:
            self.assertTrue(modules.on(cfg, k) and modules.on(saved, k), k)

    def test_path_b_installs_nothing_without_a_yes(self):
        import wizard
        prompts = []
        answers = iter(["es", "b", str(self.app)] + ["s"] * 10 + ["n"])  # yes to all, then no at the end
        self.assertIsNone(wizard.run(self.root, ask=lambda p: prompts.append(p) or next(answers),
                                     out=lambda *_: None, here=self.tmp))
        self.assertTrue(any("¿Empiezas de cero" in p for p in prompts))
        self.assertFalse((self.root / "state").exists() or (self.root / "kingdom.json").exists())
        self.assertFalse((self.root / ".claude").exists())
        self.unchanged()

    def test_an_existing_setup_here_recommends_b(self):
        import wizard
        self.assertEqual(len(wizard.own_setup(self.app, self.root)), 3)  # hooks, agents, CLAUDE.md
        self.assertEqual(wizard.own_setup(ROOT, self.root), [], "the starter's own CLAUDE.md is not the user's")
        said, prompts = [], []
        answers = iter(["en", "", ""] + ["n"] * 10)  # Enter takes the recommendation and the folder shown
        wizard.run(self.root, ask=lambda p: prompts.append(p) or next(answers), out=said.append, here=self.app)
        self.assertIn("I recommend b", "\n".join(map(str, said)))
        self.assertIn("[b]", prompts[1])
        self.assertIn(str(self.app.resolve()), prompts[2])
        self.assertFalse((self.root / "kingdom.json").exists())
        self.unchanged()

    def test_uninstall_undoes_only_what_was_installed(self):
        own_root_agent = self.root / ".claude" / "agents" / "mine.md"
        own_root_agent.parent.mkdir(parents=True)
        own_root_agent.write_text("---\nname: mine\n---\n", encoding="utf-8")
        modules.install(self.root, self.app, ["brakes", "guards"], "en")
        self.assertTrue((self.root / ".claude" / "agents" / "guard.md").exists())
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(kingdom, "ROOT", self.root):
            self.assertEqual(kingdom.run_command(["uninstall"]), 0)
        self.unchanged()  # the boss's settings.json back byte by byte; agents and CLAUDE.md untouched
        self.assertFalse((self.app / ".claude" / "settings.json.bak-kingdom").exists())
        self.assertTrue(own_root_agent.exists())
        for f in ("guard.md", "developer.md"):
            self.assertFalse((self.root / ".claude" / "agents" / f).exists(), f)
        self.assertFalse((self.root / "kingdom.json").exists())
        self.assertFalse((self.root / ".claude" / "settings.json").exists())
        self.assertFalse((self.root / modules.MANIFEST).exists())


class OffModulesDoNotRun(unittest.TestCase):
    def setUp(self):
        self.k = TempKingdom().__enter__()
        cfg = self.k.config()
        cfg["modules"] = {"rey": False, "guardia": False, "lecciones": False, "avisos": False, "web": False,
                          "noche": False, "propuestas": False, "doctor": False}
        cfg["notify"]["ntfy_topic"] = "topic"
        (self.k.root / "kingdom.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.cfg = cfg
        self.c = kingdom.connect(self.k.root)

    def tearDown(self):
        self.c.close()
        self.k.__exit__()

    def test_default_is_all_on(self):
        self.assertTrue(all(modules.on({}, k) for k in modules.ORDER))
        self.assertFalse(modules.on(self.cfg, "guards"))

    def test_off_modules_are_skipped(self):
        tid = kingdom.add_task(self.c, self.cfg, "app", "programador", "Haz algo")
        kingdom.finish(self.c, tid, "done", "hecho", 0.1, None)
        task = dict(self.c.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone())
        kingdom.after_task(self.c, self.cfg, task, self.k.root, simulated=True)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 1, "no guard review queued")
        self.assertIsNone(kingdom.director_tick(self.c, self.cfg), "king off")
        kingdom.add_fault(self.c, self.cfg, self.k.root, "programador", tid, "x", "detail", "mechanical")
        self.assertEqual(lessons.read(kingdom.role_file(self.k.root, "programador")), [], "lessons off")
        with mock.patch.dict("os.environ", {"KINGDOM_NO_NOTIFY": ""}), \
                mock.patch("urllib.request.urlopen") as url:
            self.assertFalse(kingdom.notify(self.c, self.cfg, "t", "x"))
            url.assert_not_called()
        with mock.patch.object(kingdom, "start_web") as web, mock.patch.object(kingdom.health, "run_all") as h:
            kingdom.serve(self.k.root, simulated=True, exit_when_idle=True, max_seconds=3)
            web.assert_not_called()
            h.assert_not_called()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(kingdom.run_night(self.k.root, simulated=True, web=False, exit_when_idle=True))
        self.assertIsNone(kingdom.auditor_tick(self.c, self.cfg, self.k.root, force=True))

    def test_brakes_off_means_no_hook(self):
        import wizard
        cfg = dict(self.cfg, modules={"brakes": False})
        (self.k.root / ".claude" / "settings.json").unlink()
        wizard.write(self.k.root, cfg)
        self.assertNotIn("brake.py", (self.k.root / ".claude" / "settings.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
