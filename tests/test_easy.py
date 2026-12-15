"""For people who never used a terminal: the web settings and chat, plain errors, installers and wording."""
import errno
import io
import json
import re
import socket
import threading
import time
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr

import doctor
import kingdom
import proposals
from tests import ROOT, TempKingdom


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class WebTest(unittest.TestCase):
    """The local web configures the kingdom with buttons and talks to the king, without touching files."""

    def setUp(self):
        self.k = TempKingdom().__enter__()
        self.port = free_port()
        self.th = threading.Thread(target=kingdom.serve, kwargs={"root": self.k.root, "simulated": True,
                                                                 "port": self.port, "max_seconds": 3}, daemon=True)
        self.th.start()
        for _ in range(50):
            try:
                self.get("/api/state")
                break
            except OSError:
                time.sleep(.1)

    def tearDown(self):
        self.th.join(10)
        self.k.__exit__()

    def get(self, path):
        return json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=3))

    def post(self, path, data, header=True):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(data).encode(),
                                     method="POST", headers={"X-Kingdom": "1"} if header else {})
        return json.load(urllib.request.urlopen(req, timeout=3))

    def test_settings_buttons_change_the_kingdom(self):
        cfg = self.get("/api/config")
        self.assertIn("programador", [r["id"] for r in cfg["roles"]])
        self.assertIn("redactor", [r["id"] for r in cfg["catalog"]])
        self.post("/api/config", {"kind": "set_model", "role": "programador", "model": "opus"})
        self.post("/api/config", {"kind": "add_role", "key": "writer"})
        self.post("/api/config", {"kind": "set_budget", "weekly_usd": 12})
        self.post("/api/config", {"kind": "set_workers", "workers": 2})
        self.post("/api/config", {"kind": "adopt", "name": "otra", "path": str(self.k.app)})
        now = self.k.config()
        self.assertEqual(now["roles"]["programador"]["model"], "opus")
        self.assertIn("redactor", now["roles"])
        self.assertEqual((now["budget"]["weekly_usd"], now["workers"]), (12, 2))
        self.assertIn("otra", now["buildings"])
        c = kingdom.connect(self.k.root)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM changes").fetchone()[0], 5, "every button is measured")
        c.close()

    def test_bad_settings_get_a_plain_error(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post("/api/config", {"kind": "set_budget", "task_usd": 999})
        self.assertIn("→", json.load(e.exception)["error"])
        e.exception.close()

    def test_chat_with_the_king(self):
        tid = self.post("/api/chat", {"text": "¿Qué toca hoy?"})["id"]
        for _ in range(60):
            chat = self.get("/api/chat")
            if chat and chat[-1]["reply"]:
                break
            time.sleep(.1)
        self.assertEqual(chat[-1]["id"], tid)
        self.assertIn("¿Qué toca hoy?", chat[-1]["reply"])
        self.assertNotIn(tid, [r["id"] for r in self.get("/api/state")["recent"]], "chat stays out of the board")

    def test_proposals_answered_from_the_web(self):
        c = kingdom.connect(self.k.root)
        pid = proposals.propose(c, self.k.config(), "set_workers", {"workers": 3}, "cola larga")
        c.close()
        state = self.get("/api/state")
        self.assertEqual(state["proposals"][0]["text"], "Agentes a la vez: 3")
        self.post("/api/proposals", {"id": pid, "yes": True})
        self.assertEqual(self.k.config()["workers"], 3)

    def test_changes_need_the_page_header(self):
        """A form on another website cannot send custom headers, so it cannot change the kingdom."""
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post("/api/config", {"kind": "set_workers", "workers": 8}, header=False)
        self.assertEqual(e.exception.code, 403)
        e.exception.close()
        self.assertEqual(self.k.config()["workers"], 1)

    def test_page_and_stickers_are_served(self):
        page = urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=3).read().decode()
        for needle in ("/api/config", "/api/chat", "github.com/Lio2K", "prefers-reduced-motion"):
            self.assertIn(needle, page)
        svg = urllib.request.urlopen(f"http://127.0.0.1:{self.port}/assets/sticker-signature.svg", timeout=3)
        self.assertEqual(svg.headers["Content-Type"], "image/svg+xml")
        svg.close()
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/assets/make_assets.py", timeout=3)
        e.exception.close()


class PlainErrorsTest(unittest.TestCase):
    def test_every_message_has_a_fix(self):
        for lang in ("es", "en"):
            for key in doctor.MSG[lang]:
                if isinstance(doctor.MSG[lang][key], tuple):
                    text = doctor.say(key, lang, v="3.8", port=8777, what="x", line=3, text="x", repo="/r")
                    self.assertIn("→", text)
                    self.assertNotIn("Traceback", text)

    def test_explain_common_failures(self):
        busy = OSError(errno.EADDRINUSE, "in use")
        busy.port = 8777
        self.assertIn("8777", doctor.explain(busy, "es"))
        self.assertIn("puerto", doctor.explain(busy, "es"))
        self.assertIn("Claude Code", doctor.explain(FileNotFoundError(errno.ENOENT, "x", "claude"), "es"))
        self.assertIn("kingdom.json", doctor.explain(json.JSONDecodeError("x", "{", 0), "en"))

    def test_missing_claude_is_explained_with_the_link(self):
        ok, text = doctor.report("es", which=lambda name: None if name == "claude" else "/bin/" + name,
                                 version=(3, 12))
        self.assertFalse(ok)
        self.assertIn("Falta Claude Code", text)
        self.assertIn(doctor.LINKS["claude"], text)
        self.assertNotIn("git", text.split("\n")[0].lower().replace("github", ""))
        ok, text = doctor.report("en", which=lambda name: "/bin/" + name, version=(3, 9))
        self.assertIn("3.10", text)

    def test_cli_prints_plain_error_not_traceback(self):
        with TempKingdom() as k:
            old = kingdom.ROOT
            kingdom.ROOT = k.root
            try:
                with redirect_stderr(io.StringIO()) as err:
                    code = kingdom.main(["tarea", "nope", "programador", "x"])
            finally:
                kingdom.ROOT = old
        self.assertEqual(code, 1)
        self.assertIn("→", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())


class InstallersAndWordingTest(unittest.TestCase):
    def test_installers_check_python_and_claude_and_explain(self):
        bat = (ROOT / "instalar.bat").read_bytes()
        self.assertIn(b"\r\n", bat, "a .bat needs Windows line endings")
        sh = (ROOT / "instalar.sh").read_text(encoding="utf-8")
        for text in (bat.decode("utf-8"), sh):
            for needle in ("python.org", "claude", "kingdom.py init", "servir --abrir"):
                self.assertIn(needle, text)

    def test_no_money_talk(self):
        """The kingdom is an idea factory, not a way to earn: spend only appears as a token limit."""
        words = re.compile(r"dinero|money|revenue|ingreso|monetiz", re.I)
        for f in ROOT.rglob("*"):
            if f.is_file() and f.suffix in (".py", ".md", ".html", ".sh", ".bat", ".svg", ".json") \
                    and "__pycache__" not in f.parts and f.name != "test_easy.py":
                self.assertIsNone(words.search(f.read_text(encoding="utf-8")), f)

    def test_readmes_have_the_three_pillars_and_no_code_section(self):
        en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        es = (ROOT / "README.md").read_text(encoding="utf-8")
        for needle in ("Self-customizing", "Self-teaching", "Autonomous", "No coding needed", "crazy ideas"):
            self.assertIn(needle, en)
        for needle in ("Autocustomizable", "Autodidacta", "Autónomo", "Sin saber programar", "ideas locas"):
            self.assertIn(needle, es)
        for text in (en, es):
            self.assertIn("https://github.com/Lio2K", text)
            self.assertIn("assets/signature.webp", text)
            self.assertIn("prefers-reduced-motion", text)
            # GitHub's mobile app shows a broken image for SVG inside <picture>: pictures carry only WEBP/PNG
            for block in re.findall(r"<picture>.*?</picture>", text, flags=re.S):
                self.assertNotIn(".svg", block)
            for name in set(re.findall(r"assets/[\w.-]+\.(?:webp|png|svg)", text)):
                self.assertTrue((ROOT / name).is_file(), name)
        self.assertIn("made by Lio2K", (ROOT / "LICENSE").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
