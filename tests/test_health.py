import json
import unittest
from datetime import datetime, timedelta

import health
import kingdom
import lessons
from tests import TempKingdom

OPS = {"fault": kingdom.add_fault, "notify": kingdom.notify, "import_brake": kingdom.import_brake_faults,
       "week_spend": kingdom.week_spend, "meta_get": kingdom.meta_get, "meta_set": kingdom.meta_set}


class HealthTest(unittest.TestCase):
    def setUp(self):
        self.k = TempKingdom().__enter__()
        self.cfg = self.k.config()
        self.c = kingdom.connect(self.k.root)

    def tearDown(self):
        self.c.close()
        self.k.__exit__()

    def run_one(self, fn, when=None):
        return fn(self.c, self.cfg, self.k.root, OPS, when or datetime.now())

    def test_stuck_task_goes_back_then_blocks(self):
        tid = kingdom.add_task(self.c, self.cfg, "app", "programador", "x")
        kingdom.claim(self.c, self.cfg)
        later = datetime.now() + timedelta(minutes=30)
        self.assertEqual(self.run_one(health.stuck_tasks, later), [f"#{tid} stuck -> pending"])
        self.c.execute("UPDATE tasks SET status='running', attempts=3 WHERE id=?", (tid,))
        self.assertEqual(self.run_one(health.stuck_tasks, later), [f"#{tid} stuck -> blocked"])
        self.assertEqual(self.run_one(health.stuck_tasks), [], "a fresh heartbeat is fine")

    def test_budget_pauses_and_resumes(self):
        self.c.execute("INSERT INTO tasks (building, role, brief, status, cost, finished) VALUES "
                       "('app','programador','x','done',11,?)", (kingdom.now(),))
        self.assertTrue(self.run_one(health.budget)[0].startswith("paused"))
        self.assertEqual(kingdom.meta_get(self.c, "paused"), "budget")
        self.c.execute("UPDATE tasks SET cost=1")
        self.assertEqual(self.run_one(health.budget), ["resumed: budget available"])
        kingdom.meta_set(self.c, "paused", "owner")
        self.assertEqual(self.run_one(health.budget), [], "an owner's pause is not lifted by health")

    def test_role_file_rebuilt_with_lessons(self):
        f = kingdom.role_file(self.k.root, "tester")
        lessons.add(f, "review", 2, "Repite la prueba.")
        f.write_text("roto\n\n## Lecciones\n1. (review, #2, 2026-01-01) Repite la prueba.\n", encoding="utf-8")
        self.assertEqual(self.run_one(health.role_files), ["tester.md rebuilt"])
        self.assertTrue(f.read_text(encoding="utf-8").startswith("---"))
        self.assertEqual(len(lessons.read(f)), 1)
        f.unlink()
        self.assertEqual(self.run_one(health.role_files), ["tester.md rebuilt"])

    def test_lesson_overflow_trimmed(self):
        f = kingdom.role_file(self.k.root, "tester")
        lessons.write(f, [f"a mano {i}" for i in range(9)])
        self.assertEqual(self.run_one(health.lesson_overflow), ["tester: 9 -> 5 lessons"])

    def test_tmp_leftovers_and_missing_building(self):
        (self.k.root / "state" / "tmp" / "task-99").mkdir(parents=True)
        self.assertEqual(self.run_one(health.tmp_leftovers), ["task-99 removed"])
        kingdom.add_task(self.c, self.cfg, "app", "programador", "x")
        self.cfg["buildings"]["app"]["path"] = str(self.k.tmp / "gone")
        self.assertEqual(self.run_one(health.config_sanity), ["app: folder missing, 1 tasks blocked"])

    def test_run_all_logs_and_survives_a_broken_detector(self):
        def broken(*a):
            raise RuntimeError("boom")
        health.DETECTORS.append(broken)
        try:
            out = health.run_all(self.c, self.cfg, self.k.root, OPS)
        finally:
            health.DETECTORS.remove(broken)
        self.assertTrue(any("boom" in line for line in out))
        ev = self.c.execute("SELECT text FROM events WHERE kind='health'").fetchone()
        self.assertIn("boom", json.loads(ev["text"])[-1])


if __name__ == "__main__":
    unittest.main()
