import unittest

import guards


class GuardsTest(unittest.TestCase):
    def test_mechanical_clean_task(self):
        self.assertEqual(guards.mechanical("ok", ["docs/a.md", "docs/b.py"], [], [], ["docs"], 0.5, 2), [])

    def test_mechanical_faults(self):
        faults = dict(guards.mechanical("\n".join(["x"] * 12), ["src/a.py", "README.md"], ["old.txt"],
                                        ["old.txt", "src/b.py"], ["src"], 3, 2))
        self.assertIn("README.md", faults["out_of_routes"])
        self.assertIn("src/b.py", faults["uncommitted"])
        self.assertNotIn("old.txt", faults["uncommitted"], "dirty before the task is not the task's fault")
        self.assertIn("long_report", faults)
        self.assertIn("spend", faults)

    def test_code_without_doc(self):
        self.assertEqual(guards.mechanical("", ["src/a.py"], [], [], ["src"], 0, 2)[0][0], "undocumented")

    def test_asks_commit_ignores_negated_mentions(self):
        self.assertTrue(guards.asks_commit("Arregla el bug y haz un commit"))
        self.assertTrue(guards.asks_commit("No dudes, commitea solo tus rutas"))
        self.assertFalse(guards.asks_commit("No modifiques nada ni hagas commits"))
        self.assertFalse(guards.asks_commit("Never commit anything. Report only."))
        self.assertFalse(guards.asks_commit("Revisa el código sin commitear"))
        self.assertEqual(guards.mechanical("", [], [], [], [], 0, 2, "es", "No modifiques nada ni hagas commits", False), [])

    def test_pick_model_differs_from_author(self):
        self.assertEqual(guards.pick_model("sonnet", ["sonnet", "haiku"]), "haiku")
        self.assertEqual(guards.pick_model("haiku", ["haiku", "sonnet"]), "sonnet")
        self.assertEqual(guards.pick_model("opus", None), "haiku")
        self.assertEqual(guards.pick_model("haiku", ["haiku"]), "haiku")

    def test_parse_verdict(self):
        self.assertEqual(guards.parse_verdict("bla\nVEREDICTO: OK"), ("ok", ""))
        self.assertEqual(guards.parse_verdict("`VERDICT: FAIL: run the tests`"), ("fail", "run the tests"))
        self.assertEqual(guards.parse_verdict("VEREDICTO: FALLA: comprueba\n"), ("fail", "comprueba"))
        self.assertEqual(guards.parse_verdict("VERDICT: FAIL: x\nVERDICT: OK"), ("ok", ""), "the last one wins")
        self.assertEqual(guards.parse_verdict("no verdict here"), (None, ""))

    def test_review_prompt_has_the_brief(self):
        task = {"id": 4, "role": "tester", "building": "app", "brief": "Prueba el login", "routes": "[]"}
        self.assertIn("Prueba el login", guards.review_prompt(task, "hecho", "", "es"))
        self.assertIn("VERDICT", guards.review_prompt(task, "done", "", "en"))


if __name__ == "__main__":
    unittest.main()
