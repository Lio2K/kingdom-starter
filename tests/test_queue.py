import json
import threading
import unittest
import urllib.request
from datetime import datetime, timedelta

import kingdom
import lessons
from tests import TempKingdom


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.k = TempKingdom().__enter__()
        self.cfg = self.k.config()
        self.c = kingdom.connect(self.k.root)

    def tearDown(self):
        self.c.close()
        self.k.__exit__()

    def add(self, role="programador", brief="Haz algo", routes=(), **kw):
        return kingdom.add_task(self.c, self.cfg, "app", role, brief, routes, **kw)

    def test_add_task_validates(self):
        with self.assertRaises(ValueError):
            kingdom.add_task(self.c, self.cfg, "nope", "programador", "x")
        with self.assertRaises(ValueError):
            kingdom.add_task(self.c, self.cfg, "app", "nope", "x")
        with self.assertRaises(ValueError):
            kingdom.add_task(self.c, self.cfg, "app", "programador", "  ")
        tid = self.add(routes=["docs/", " src "])
        row = self.c.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
        self.assertEqual(json.loads(row["routes"]), ["docs", "src"])
        self.assertEqual(row["model"], "sonnet")

    def test_claim_by_priority_then_order(self):
        a, b, c = self.add(), self.add(), self.add(priority=5)
        self.assertEqual(kingdom.claim(self.c, self.cfg)["id"], c)
        self.assertEqual(kingdom.claim(self.c, self.cfg)["id"], a)
        self.assertEqual(kingdom.claim(self.c, self.cfg)["id"], b)
        self.assertIsNone(kingdom.claim(self.c, self.cfg))

    def test_claim_skips_overlapping_routes(self):
        self.add(routes=["docs"])
        clash = self.add(routes=["docs/a.md"])
        free = self.add(routes=["src"])
        self.assertIsNotNone(kingdom.claim(self.c, self.cfg))
        self.assertEqual(kingdom.claim(self.c, self.cfg)["id"], free)
        self.assertIsNone(kingdom.claim(self.c, self.cfg), f"#{clash} waits for docs")

    def test_budget_and_pause_stop_the_queue(self):
        self.add()
        self.c.execute("INSERT INTO tasks (building, role, brief, status, cost, finished) VALUES "
                       "('app','programador','x','done',10,?)", (kingdom.now(),))
        self.assertIsNone(kingdom.claim(self.c, self.cfg), "weekly limit reached")
        self.c.execute("UPDATE tasks SET cost=1")
        kingdom.meta_set(self.c, "paused", "owner")
        self.assertIsNone(kingdom.claim(self.c, self.cfg))
        kingdom.meta_set(self.c, "paused", None)
        self.assertIsNotNone(kingdom.claim(self.c, self.cfg))

    def test_week_spend_ignores_last_week(self):
        old = (kingdom.week_start() - timedelta(days=1)).isoformat()
        self.c.execute("INSERT INTO tasks (building, role, brief, status, cost, finished) VALUES "
                       "('app','programador','x','done',4,?)", (old,))
        self.assertEqual(kingdom.week_spend(self.c), 0)

    def test_simulated_task_is_reviewed_and_fault_becomes_lesson(self):
        tid = self.add(brief="Escribe el README [falla]", routes=["README.md"])
        task = kingdom.claim(self.c, self.cfg)
        kingdom.execute(self.c, self.cfg, task, self.k.root, simulated=True)
        review = self.c.execute("SELECT * FROM tasks WHERE reviews=?", (tid,)).fetchone()
        self.assertEqual(review["role"], "guardia")
        self.assertEqual(review["model"], "haiku", "the guard uses a different model from the author (sonnet)")
        kingdom.execute(self.c, self.cfg, kingdom.claim(self.c, self.cfg), self.k.root, simulated=True)
        fault = self.c.execute("SELECT * FROM faults").fetchone()
        self.assertEqual((fault["role"], fault["task"], fault["type"]), ("programador", tid, "review"))
        lines = lessons.read(kingdom.role_file(self.k.root, "programador"))
        self.assertEqual(len(lines), 1)
        self.assertIn(f"#{tid}", lines[0])

    def test_mechanical_guard_on_a_real_commit(self):
        (self.k.app / "fuera.py").write_text("x = 1\n")
        tid = self.add(routes=["docs"])
        task = kingdom.claim(self.c, self.cfg)
        self.c.execute("UPDATE tasks SET base=?, dirty='[]', status='done', report='ok' WHERE id=?",
                       (kingdom.guards.head(self.k.app), tid))
        kingdom.guards.git(self.k.app, "add", "fuera.py")
        kingdom.guards.git(self.k.app, "commit", "-qm", "x")
        row = dict(self.c.execute("SELECT * FROM tasks WHERE id=?", (task["id"],)).fetchone())
        kingdom.after_task(self.c, self.cfg, row, self.k.root)
        types = {r["type"] for r in self.c.execute("SELECT type FROM faults")}
        self.assertEqual(types, {"out_of_routes", "undocumented"})

    def test_brake_faults_are_imported_as_lessons(self):
        state = self.k.root / "state"
        (state / "faults.jsonl").write_text(json.dumps({"role": "tester", "task": 3, "rule": "add_all",
                                                        "detail": "Nada de git add -A"}) + "\n")
        self.assertEqual(kingdom.import_brake_faults(self.c, self.cfg, self.k.root), 1)
        self.assertEqual((state / "faults.jsonl").read_text(), "")
        self.assertIn("add_all", lessons.read(kingdom.role_file(self.k.root, "tester"))[0])

    def test_director_runs_when_queue_empties_and_there_is_news(self):
        first = kingdom.director_tick(self.c, self.cfg)
        self.assertIsNotNone(first)
        self.assertIsNone(kingdom.director_tick(self.c, self.cfg), "queue not empty")
        self.c.execute("UPDATE tasks SET status='done', finished=?", (kingdom.now(),))
        self.assertIsNone(kingdom.director_tick(self.c, self.cfg), "nothing new since the king's turn")
        tid = self.add()
        self.c.execute("UPDATE tasks SET status='done', finished=? WHERE id=?", (kingdom.now(), tid))
        self.assertIsNotNone(kingdom.director_tick(self.c, self.cfg))
        self.c.execute("UPDATE tasks SET status='done'")
        later = datetime.now() + timedelta(hours=7)
        self.assertIsNotNone(kingdom.director_tick(self.c, self.cfg, later), "idle timer")

    def test_auditor_prunes_and_queues(self):
        ficha = kingdom.role_file(self.k.root, "tester")
        lessons.add(ficha, "review", 1, "Vieja", today=datetime(2020, 1, 1).date())
        self.assertIsNone(kingdom.auditor_tick(self.c, self.cfg, self.k.root), "first call only starts the clock")
        tid = kingdom.auditor_tick(self.c, self.cfg, self.k.root, force=True)
        row = self.c.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
        self.assertEqual((row["role"], row["building"]), ("auditor", "reino"))
        self.assertEqual(json.loads(row["routes"]), ["PROPUESTAS.md"])
        self.assertEqual(lessons.read(ficha), [])

    def test_serve_simulated_runs_the_whole_loop_and_the_web(self):
        self.add(brief="Primera tarea")
        port = 18777
        th = threading.Thread(target=kingdom.serve, kwargs={"root": self.k.root, "simulated": True, "port": port,
                                                            "exit_when_idle": True, "max_seconds": 60})
        th.start()
        state = None
        for _ in range(50):
            try:
                state = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state", timeout=2))
                break
            except OSError:
                threading.Event().wait(0.1)
        th.join(70)
        self.assertFalse(th.is_alive())
        self.assertIsNotNone(state)
        self.assertEqual(state["name"], "Test")
        self.assertTrue(state["simulated"])
        self.assertEqual({b["name"] for b in state["buildings"]}, {"reino", "app"})
        roles_done = {r["role"] for r in self.c.execute("SELECT role FROM tasks WHERE status='done'")}
        self.assertTrue({"programador", "guardia", "rey"} <= roles_done, roles_done)
        self.assertFalse(kingdom.queue_empty(self.c) is False)


class CliTest(unittest.TestCase):
    def test_cli_task_and_lists(self):
        with TempKingdom(lang="en") as k:
            old = kingdom.ROOT
            kingdom.ROOT = k.root
            try:
                self.assertEqual(kingdom.main(["task", "app", "developer", "Do it", "--routes", "src"]), 0)
                self.assertEqual(kingdom.main(["task", "nope", "developer", "x"]), 1)
                for cmd in (["tasks", "--all"], ["spend"], ["faults"], ["lessons"], ["health"], ["pause"],
                            ["resume"], ["ok-publish", "--minutes", "1"], ["cancel", "1"]):
                    self.assertEqual(kingdom.main(cmd), 0, cmd)
                self.assertTrue((k.root / "state" / "publish_ok").exists())
            finally:
                kingdom.ROOT = old


if __name__ == "__main__":
    unittest.main()
