"""The three pillars, one test class each: SELF-CUSTOMIZING, SELF-TEACHING and AUTONOMOUS."""
import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from types import SimpleNamespace

import kingdom
import learning
import lessons
import night
import proposals
from tests import TempKingdom


class Base(unittest.TestCase):
    def setUp(self):
        self.k = TempKingdom().__enter__()
        self.cfg = self.k.config()
        self.c = kingdom.connect(self.k.root)

    def tearDown(self):
        self.c.close()
        self.k.__exit__()

    def finished(self, role, cost, faults=0, when=None, status="done"):
        """A finished task of `role` at `when` with `faults` faults."""
        when = (when or datetime.now()).isoformat(timespec="seconds")
        tid = self.c.execute("INSERT INTO tasks (created, building, role, brief, status, finished, cost) "
                             "VALUES (?,?,?,?,?,?,?)", (when, "app", role, "x", status, when, cost)).lastrowid
        for _ in range(faults):
            self.c.execute("INSERT INTO faults (date, role, task, type, detail, origin) VALUES (?,?,?,?,?,?)",
                           (when, role, tid, "review", "x", "guard"))
        return tid


class SelfCustomizingTest(Base):
    """The king proposes changes; the owner answers yes; they are applied and logged."""

    def test_observe_proposes_and_a_yes_applies_and_logs(self):
        for _ in range(3):
            self.finished("tester", 0.1, faults=1)  # tester runs on Haiku in the template
        new = proposals.observe(self.c, self.cfg, self.k.root)
        kinds = {p["kind"]: p for p in proposals.pending(self.c)}
        self.assertIn("set_model", kinds)
        self.assertEqual(kinds["set_model"]["payload"], {"role": "tester", "model": "sonnet"})
        self.assertEqual(proposals.observe(self.c, self.cfg, self.k.root), [], "no duplicates")
        change = proposals.decide(self.c, self.k.root, kinds["set_model"]["id"], True)
        cfg = self.k.config()
        self.assertEqual(cfg["roles"]["tester"]["model"], "sonnet")
        agent = (self.k.root / ".claude" / "agents" / "tester.md").read_text(encoding="utf-8")
        self.assertIn("\nmodel: sonnet\n", agent)
        row = self.c.execute("SELECT * FROM changes WHERE id=?", (change,)).fetchone()
        self.assertEqual(json.loads(row["undo"]), ["set_model", {"role": "tester", "model": "haiku"}])
        self.assertTrue(new)

    def test_no_keeps_everything_and_is_not_asked_again(self):
        pid = proposals.propose(self.c, self.cfg, "set_workers", {"workers": 4}, "more speed")
        proposals.decide(self.c, self.k.root, pid, False)
        self.assertEqual(self.k.config()["workers"], 1)
        self.assertIsNone(proposals.propose(self.c, self.cfg, "set_workers", {"workers": 4}, "again"))

    def test_add_retire_adopt_and_budget(self):
        root = self.k.root
        cfg = self.k.config()
        proposals.apply(root, cfg, "add_role", {"key": "writer"})
        self.assertTrue((root / ".claude" / "agents" / "redactor.md").exists())
        lessons.add(root / ".claude" / "agents" / "redactor.md", "review", 1, "Frases cortas.")
        proposals.apply(root, cfg, "retire_role", {"role": "redactor"})
        self.assertNotIn("redactor", self.k.config()["roles"])
        proposals.apply(root, cfg, "add_role", {"key": "writer"})  # coming back keeps its lessons
        self.assertEqual(len(lessons.read(root / ".claude" / "agents" / "redactor.md")), 1)
        with self.assertRaises(ValueError):
            proposals.apply(root, cfg, "retire_role", {"role": "rey"})
        with self.assertRaises(ValueError):
            proposals.apply(root, cfg, "set_budget", {"task_usd": 999})
        proposals.apply(root, cfg, "set_budget", {"task_usd": 1.5})
        proposals.apply(root, cfg, "adopt", {"name": "web", "path": str(self.k.app)})
        cfg = self.k.config()
        self.assertEqual(cfg["budget"]["task_usd"], 1.5)
        self.assertIn("web", cfg["buildings"])

    def test_cli_propose_asks_and_applies_with_a_yes(self):
        proposals.propose(self.c, self.cfg, "set_workers", {"workers": 3}, "more speed")
        a = SimpleNamespace(new=None, why=None, yes=None, no=None)
        old = kingdom.ROOT
        kingdom.ROOT = self.k.root
        try:
            with redirect_stdout(io.StringIO()) as out:
                kingdom.cli_proposals(self.c, self.cfg, a, ask=lambda prompt: "s")
        finally:
            kingdom.ROOT = old
        self.assertEqual(self.k.config()["workers"], 3)
        self.assertIn("Aplicado", out.getvalue())


class SelfTeachingTest(Base):
    """Faults -> lessons, what worked -> playbook, and every change is measured and undone if it got worse."""

    def test_guard_ok_with_a_trick_goes_to_the_playbook(self):
        orig = kingdom.add_task(self.c, self.cfg, "app", "programador", "Haz algo")
        guard = kingdom.add_task(self.c, self.cfg, "app", "guardia", "revisa", reviews=orig)
        self.c.execute("UPDATE tasks SET status='done', report=? WHERE id=?",
                       ("Todo bien.\nVEREDICTO: OK: escribir la prueba antes del cambio", guard))
        row = dict(self.c.execute("SELECT * FROM tasks WHERE id=?", (guard,)).fetchone())
        kingdom.after_task(self.c, self.cfg, row, self.k.root)
        playbook = (self.k.root / "PLAYBOOK.md").read_text(encoding="utf-8")
        self.assertIn("## Lo que funcionó", playbook)
        self.assertIn("- escribir la prueba antes del cambio", playbook)

    def test_measure_before_and_after(self):
        t0 = datetime.now() - timedelta(days=2)
        for i in range(3):
            self.finished("programador", 0.10, faults=0, when=t0 - timedelta(hours=i + 1))
            self.finished("programador", 0.30, faults=1, when=t0 + timedelta(hours=i + 1))
        m = learning.measure(self.c, "programador", t0)
        self.assertEqual(m["before"], {"tasks": 3, "cost": 0.1, "faults": 0.0})
        self.assertEqual(m["after"], {"tasks": 3, "cost": 0.3, "faults": 1.0})
        self.assertTrue(learning.worse(m)[0])

    def test_auditor_undoes_a_change_that_made_things_worse(self):
        t0 = datetime.now() - timedelta(days=2)
        for i in range(3):
            self.finished("programador", 0.10, when=t0 - timedelta(hours=i + 1))
        cfg = self.k.config()
        undo = proposals.apply(self.k.root, cfg, "set_model", {"role": "programador", "model": "haiku"})
        bad = proposals.record(self.c, "set_model", {"role": "programador", "model": "haiku"}, undo, when=t0)
        for i in range(3):
            self.finished("programador", 0.10, faults=2, when=t0 + timedelta(hours=i + 1))
        told = []
        out = learning.review_changes(self.c, self.k.config(), self.k.root, told.append)
        self.assertEqual(out[0][:2], (bad, "reverted"))
        self.assertEqual(self.k.config()["roles"]["programador"]["model"], "sonnet")
        self.assertTrue(told)

    def test_a_change_that_helped_is_kept(self):
        t0 = datetime.now() - timedelta(days=2)
        for i in range(3):
            self.finished("tester", 0.10, faults=1, when=t0 - timedelta(hours=i + 1))
        undo = proposals.apply(self.k.root, self.k.config(), "set_model", {"role": "tester", "model": "sonnet"})
        ch = proposals.record(self.c, "set_model", {"role": "tester", "model": "sonnet"}, undo, when=t0)
        for i in range(3):
            self.finished("tester", 0.12, when=t0 + timedelta(hours=i + 1))
        self.assertEqual(learning.review_changes(self.c, self.k.config(), self.k.root)[0][:2], (ch, "kept"))
        self.assertEqual(self.k.config()["roles"]["tester"]["model"], "sonnet")

    def test_playbook_change_is_undone_too(self):
        cfg = self.k.config()
        undo = proposals.apply(self.k.root, cfg, "playbook", {"add": "Lee dos veces el encargo."})
        self.assertIn("Lee dos veces", (self.k.root / "PLAYBOOK.md").read_text(encoding="utf-8"))
        proposals.undo_change(self.k.root, cfg, *undo)
        self.assertNotIn("Lee dos veces", (self.k.root / "PLAYBOOK.md").read_text(encoding="utf-8"))


class AutonomousTest(Base):
    """The king refills the queue by itself, respects the caps, and night mode leaves a morning summary."""

    def test_king_refills_the_queue_but_not_over_the_limit(self):
        tid = kingdom.director_tick(self.c, self.cfg)
        self.assertIsNotNone(tid, "first turn: the king plans without being asked")
        self.c.execute("UPDATE tasks SET status='done', finished=?, cost=50 WHERE id=?", (kingdom.now(), tid))
        self.finished("programador", 0)
        self.assertIsNone(kingdom.director_tick(self.c, self.cfg), "weekly limit reached: the king stops")

    def test_night_cap_stops_work_and_king(self):
        since = kingdom.now()
        kingdom.meta_set(self.c, "night_since", since)
        kingdom.meta_set(self.c, "night_cap", 0.5)
        kingdom.add_task(self.c, self.cfg, "app", "programador", "Haz algo")
        self.assertIsNotNone(kingdom.claim(self.c, self.cfg))
        self.finished("programador", 0.6)
        kingdom.add_task(self.c, self.cfg, "app", "programador", "Otra")
        self.assertIsNone(kingdom.claim(self.c, self.cfg), "tonight's cap is spent")
        self.assertTrue(night.over(self.c, kingdom.meta_get))

    def test_end_time_and_cap(self):
        self.assertEqual(night.end_time("08:00", datetime(2026, 1, 5, 23, 0)), datetime(2026, 1, 6, 8, 0))
        self.assertEqual(night.end_time("08:00", datetime(2026, 1, 5, 5, 0)), datetime(2026, 1, 5, 8, 0))
        self.assertEqual(night.night_cap(10, {"night": {"share": .5}}), 5)
        self.assertEqual(night.night_cap(2, {}, cap=3), 2, "never more than what is left this week")

    def test_simulated_night_works_and_writes_the_morning_summary(self):
        kingdom.add_task(self.c, self.cfg, "app", "programador", "Arregla el login [falla]")
        proposals.propose(self.c, self.cfg, "set_workers", {"workers": 2}, "cola larga")
        with redirect_stdout(io.StringIO()):
            f = kingdom.run_night(self.k.root, "08:00", cap=1, simulated=True, web=False, exit_when_idle=True)
        text = f.read_text(encoding="utf-8")
        self.assertIn("# Resumen de la noche · Test", text)
        self.assertIn("Arregla el login", text)
        self.assertIn("Esperan tu sí o tu no", text)
        self.assertIn("set_workers", text)
        self.assertIsNone(kingdom.meta_get(self.c, "night_cap"), "night mode is over")
        kings = self.c.execute("SELECT COUNT(*) FROM tasks WHERE role='rey'").fetchone()[0]
        self.assertGreaterEqual(kings, 1, "the king planned on its own during the night")


if __name__ == "__main__":
    unittest.main()
