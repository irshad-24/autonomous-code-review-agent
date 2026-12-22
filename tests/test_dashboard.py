import tempfile
import unittest
from pathlib import Path
from dashboard import snapshot

class Dashboard(unittest.TestCase):
    def test_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            self.assertFalse(snapshot(p)["rows"])
            (p/"one.json").write_text('{"findings":[],"secret":"private"}')
            result=snapshot(p)
            self.assertEqual(len(result["rows"]),1)
            self.assertNotIn("private",str(result))

    def test_broken(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"bad.json").write_text("{")
            self.assertEqual(snapshot(p)["skipped"],["bad.json"])

    def test_nested(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"hooks"
            p.mkdir()
            (p/"test.json").write_text('{"findings":[],"audit":[{"status":"failed","error":429}]}')
            self.assertEqual(snapshot(p.parent)["rows"][0]["stats"]["429s"],1)
