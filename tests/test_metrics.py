import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from metrics import score, summarize, collect, table

class Metrics(unittest.TestCase):
    def test_scores(self):
        s=dict(line_hit=3,miss=2,flagged_clean=0,clean=5,error=0,unscored=0,rejected=0,skipped=0,seconds=27.55)
        r=score(dict(summary=s,model="qwen"))
        self.assertEqual((r["Recall %"],r["F1 %"]),(60,75))
        s.update(line_hit=0,miss=0,clean=0,error=1,skipped=9)
        r=score(dict(summary=s,model="test"))
        self.assertIsNone(r["F1 %"])
        self.assertEqual(r["Scored"],"0/10")

    def test_retry(self):
        r=summarize("demo",dict(findings=[],audit=[dict(status="failed",error=429,seconds=1),dict(status="response",seconds=3,input_tokens=5,output_tokens=3),dict(status="verification")]))
        self.assertEqual((r["429s"],r["Median call s"],r["Tokens logged"]),(1,2,8))

    def test_invalid(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"bad.json").write_text("{")
            (p/"metrics.json").write_text("{}")
            self.assertEqual(collect(p)["skipped"],["bad.json"])

    def test_escape(self):
        self.assertNotIn("<script>",table([{"Report":"<script>"}]))
