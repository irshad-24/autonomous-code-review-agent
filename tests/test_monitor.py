import json
import tempfile
import unittest
from pathlib import Path
from monitoring.exporter import expose


class Monitoring(unittest.TestCase):
    def test_empty(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIn("mcp_review_latest_tokens NaN",expose(Path(t)))

    def test_redaction(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            (p/"private.json").write_text(json.dumps(dict(findings=[dict(message="private",severity="high")],
                audit=[dict(status="failed",error=429)])))
            text=expose(p)
            self.assertNotIn("private",text)
            self.assertIn("mcp_review_latest_rate_limits 1",text)
            self.assertIn("mcp_review_latest_high 1",text)

    def test_panels(self):
        path=Path(__file__).resolve().parents[1]/"monitoring"/"review.json"
        panels=json.loads(path.read_text(encoding="utf8"))["panels"]
        self.assertEqual(len(panels),12)
        with tempfile.TemporaryDirectory() as t:
            metrics=expose(Path(t))
            for panel in panels[1:]:
                self.assertIn(panel["targets"][0]["expr"].split()[-1],metrics)
