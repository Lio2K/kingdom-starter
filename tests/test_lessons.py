import tempfile
import unittest
from datetime import date
from pathlib import Path

import lessons
import roles


class LessonsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name) / "programador.md"
        cfg = {"language": "es", "name": "R", "king": "K", "purpose": "code"}
        self.file.write_text(roles.render("developer", "es", "sonnet", cfg), encoding="utf-8")

    def tearDown(self):
        self.dir.cleanup()

    def test_add_keeps_the_body_and_numbers_lines(self):
        self.assertTrue(lessons.add(self.file, "review", 3, "Prueba antes de informar.", today=date(2026, 1, 2)))
        text = self.file.read_text(encoding="utf-8")
        self.assertIn("## Reglas", text)
        self.assertIn("1. (review, #3, 2026-01-02) Prueba antes de informar.", text)

    def test_dedupe_ignores_metadata_and_case(self):
        lessons.add(self.file, "review", 3, "Prueba antes de informar.")
        self.assertFalse(lessons.add(self.file, "brake", 9, "prueba antes de informar."))
        self.assertEqual(len(lessons.read(self.file)), 1)

    def test_fifo_cap(self):
        for i in range(8):
            lessons.add(self.file, "review", i, f"Lección {i}")
        current = lessons.read(self.file)
        self.assertEqual(len(current), lessons.MAX_LESSONS)
        self.assertTrue(current[0].endswith("Lección 3"))
        self.assertTrue(current[-1].endswith("Lección 7"))

    def test_prune_drops_stale_unless_repeated_and_keeps_handwritten(self):
        lessons.add(self.file, "review", 1, "Vieja", today=date(2026, 1, 1))
        lessons.add(self.file, "brake", 2, "Vieja pero repetida", today=date(2026, 1, 1))
        lessons.add(self.file, "review", 3, "Nueva", today=date(2026, 3, 1))
        lessons.write(self.file, lessons.read(self.file) + ["Escrita a mano"])
        removed = lessons.prune(self.file, recent_types={"brake"}, stale_days=30, today=date(2026, 3, 5))
        self.assertEqual(len(removed), 1)
        self.assertIn("Vieja", removed[0])
        left = lessons.read(self.file)
        self.assertEqual(len(left), 3)
        self.assertIn("Escrita a mano", left)

    def test_missing_file_is_ignored(self):
        self.assertFalse(lessons.add(Path(self.dir.name) / "nope.md", "x", 1, "y"))


if __name__ == "__main__":
    unittest.main()
