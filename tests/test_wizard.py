import json
import shutil
import tempfile
import unittest
from pathlib import Path

import lessons
import roles
import wizard
from tests import ROOT, TempKingdom, git_repo


class Scripted:
    """Fake keyboard: returns the scripted answers in order and records every prompt."""

    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.answers.pop(0)


class WizardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "k"
        self.root.mkdir()
        shutil.copytree(ROOT / "templates", self.root / "templates")
        shutil.copytree(ROOT / "brakes", self.root / "brakes")
        self.app = git_repo(self.tmp / "app")
        self.out = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def interactive(self, answers):
        ask = Scripted(answers)
        cfg = wizard.run(self.root, ask=ask, out=self.out.append)
        return cfg, ask

    def test_interactive_asks_everything_and_writes_files(self):
        cfg, ask = self.interactive([
            "es", "a", "e", "Reino Prueba", "Rey Prueba", "4", "",  # language, from scratch, expert, name, king...
            str(self.app), "app", "",                              # one building, then finish
            "abc", "10",                                           # weekly: invalid, then valid
            "50", "2",                                             # task cap above weekly, then valid
            "", "3", "mi-tema", ""])                               # models, workers, ntfy, signature
        self.assertEqual(ask.answers, [])
        self.assertEqual(cfg["name"], "Reino Prueba")
        self.assertEqual(cfg["budget"], {"weekly_usd": 10.0, "task_usd": 2.0})
        self.assertEqual(cfg["workers"], 3)
        self.assertEqual(cfg["notify"]["ntfy_topic"], "mi-tema")
        self.assertEqual(set(cfg["buildings"]), {"reino", "app"})
        for rid in ("rey", "guardia", "auditor", "programador", "revisor", "tester"):
            self.assertIn(rid, cfg["roles"])
            self.assertTrue((self.root / ".claude" / "agents" / f"{rid}.md").exists(), rid)
        self.assertEqual(cfg["roles"]["guardia"]["model"], "haiku")
        self.assertEqual(cfg["roles"]["programador"]["model"], "sonnet")
        const = (self.root / "CONSTITUCION.md").read_text(encoding="utf-8")
        self.assertIn("Reino Prueba", const)
        self.assertIn("Rey Prueba", const)
        self.assertIn("**10 USD de tokens**", const)
        self.assertNotIn("{{", const)
        self.assertTrue((self.root / "PLAYBOOK.md").exists())
        hook = json.loads((self.root / ".claude" / "settings.json").read_text())["hooks"]["PreToolUse"][0]
        self.assertIn("brake.py", hook["hooks"][0]["command"])
        skill = (self.root / ".claude" / "skills" / "rey" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: rey", skill)
        self.assertIn("Rey Prueba", skill)
        self.assertTrue(any("✗" in o for o in self.out), "invalid answers must be reported")
        self.assertTrue(any("Carpeta de un proyecto" in p for p in ask.prompts))
        self.assertEqual(cfg["purpose"], "software")

    def test_custom_roles_and_models(self):
        cfg, _ = self.interactive(["en", "a", "x", "", "", "2", "1,2", "", "", "", "n",
                                   "haiku", "", "", "opus", "", "1", "", ""])
        # roles: king, guard, auditor (always) + catalog #1 and #2 of the optional list
        self.assertEqual(list(cfg["roles"]), ["king", "guard", "auditor", "developer", "reviewer"])
        self.assertEqual(cfg["roles"]["king"]["model"], "haiku")
        self.assertEqual(cfg["roles"]["developer"]["model"], "opus")
        self.assertEqual(cfg["purpose"], "study")
        self.assertTrue((self.root / "CONSTITUTION.md").exists())
        self.assertEqual(cfg["name"], "My Kingdom")

    def test_easy_mode_asks_four_questions(self):
        """Easy mode (the default for people): name, what for, weekly token limit and the commit signature.
        Everything else by default; the king goes with haiku."""
        cfg, ask = self.interactive(["es", "", "", "Taller de Ana", "1", "15", ""])
        self.assertEqual(ask.answers, [])
        questions = [p for p in ask.prompts if not p.startswith(("Idioma", "¿Empiezas de cero"))]
        self.assertEqual(len(questions), 5, questions)  # the mode question + the 4 questions
        self.assertEqual(cfg["roles"]["rey"]["model"], "haiku")
        self.assertEqual(cfg["git"], {"name": "Kingdom", "email": "kingdom@localhost"})
        self.assertEqual(cfg["mode"], "easy")
        self.assertEqual((cfg["name"], cfg["purpose"], cfg["budget"]["weekly_usd"]), ("Taller de Ana", "ideas", 15))
        self.assertEqual(cfg["budget"]["task_usd"], 2)
        self.assertEqual(cfg["king"], "Arturo")
        self.assertEqual(list(cfg["buildings"]), ["reino"])
        self.assertIn("investigador", cfg["roles"])
        self.assertTrue((self.root / "CONSTITUCION.md").exists())

    def test_plain_language_with_examples(self):
        for lang in ("es", "en"):
            for key in ("name", "king", "weekly", "task", "building", "ntfy"):
                self.assertIn("(e", wizard.Q[lang][key], f"{lang}/{key} needs an example")
            text = " ".join(wizard.Q[lang].values()).lower()
            for jargon in ("sqlite", "pretooluse", "hook", "json", "cola"):
                self.assertNotIn(jargon, text, f"{lang}: {jargon}")

    def test_templates_have_roles_and_their_constitution(self):
        self.assertEqual(set(roles.PURPOSES), {"ideas", "study", "content", "software"})
        seen = set()
        for key, p in roles.PURPOSES.items():
            root = self.tmp / key
            root.mkdir()
            shutil.copytree(ROOT / "templates", root / "templates")
            shutil.copytree(ROOT / "brakes", root / "brakes")
            cfg = wizard.run(root, answers={"purpose": key, "language": "en"}, out=self.out.append)
            self.assertTrue(set(p["roles"]) <= {r["key"] for r in cfg["roles"].values()}, key)
            const = (root / "CONSTITUTION.md").read_text(encoding="utf-8")
            self.assertIn(p["mission"]["en"], const)
            self.assertIn("idea factory that corrects itself", const)
            seen.add(tuple(sorted(p["roles"])))
        self.assertEqual(len(seen), 4, "every template has its own roles")
        self.assertEqual(roles.purpose_key("code"), "software")

    def test_refuses_to_overwrite_without_redo(self):
        wizard.run(self.root, answers={"name": "Uno"}, out=self.out.append)
        self.assertIsNone(wizard.run(self.root, answers={"name": "Dos"}, out=self.out.append))
        self.assertEqual(json.loads((self.root / "kingdom.json").read_text())["name"], "Uno")

    def test_redo_keeps_lessons_and_previous_answers(self):
        wizard.run(self.root, answers={"name": "Uno", "weekly_usd": 7, "task_usd": 1}, out=self.out.append)
        ficha = self.root / ".claude" / "agents" / "programador.md"
        lessons.add(ficha, "review", 4, "Prueba antes de informar.")
        cfg = wizard.run(self.root, redo=True, answers={"name": "Dos"}, out=self.out.append)
        self.assertEqual(cfg["name"], "Dos")
        self.assertEqual(cfg["budget"]["weekly_usd"], 7)
        self.assertEqual(len(lessons.read(ficha)), 1)
        self.assertTrue((self.root / "CONSTITUCION.md.bak").exists())

    def test_answers_reject_bad_values(self):
        with self.assertRaises(ValueError):
            wizard.run(self.root, answers={"workers": 20}, out=self.out.append)
        with self.assertRaises(ValueError):
            wizard.run(self.root, answers={"buildings": [{"path": str(self.tmp / "missing")}]}, out=self.out.append)

    def test_temp_kingdom_helper(self):
        with TempKingdom(lang="en") as k:
            self.assertIn("app", k.config()["buildings"])


if __name__ == "__main__":
    unittest.main()
