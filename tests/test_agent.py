import asyncio
import unittest
from unittest.mock import patch

from agent import review, validate, infer
from server import added, get_pull_request, review_python


class Tests(unittest.TestCase):
    def test_mcp(self):
        report = asyncio.run(review())
        self.assertEqual([i["line"] for i in report["findings"]], [1, 3])
        self.assertFalse(report["warnings"])

    def test_hunks(self):
        diff = "@@ -2,2 +2,2 @@\n-old\n+new\n same\n@@ -9 +10 @@\n+x"
        self.assertEqual(dict(added(diff)), {2:"new", 10:"x"})

    def test_clean(self):
        self.assertFalse(review_python("@@ -0,0 +1 @@\n+def f(a=None):")["findings"])

    def test_except(self):
        self.assertEqual(len(review_python("@@ -1 +1 @@\n+except:")["findings"]), 1)

    def test_invalid_repo(self):
        with self.assertRaises(ValueError):
            get_pull_request("https://example.org")

    def test_anchors(self):
        self.assertEqual(validate([dict(line=3,message="x"), None], {"2":"x"}), [])

    @patch("agent.httpx.Client")
    def test_bad_model(self, client):
        client.return_value.__enter__.return_value.post.return_value.raise_for_status.return_value.json.return_value = {"response":"bad"}
        with self.assertRaises(ValueError):
            infer({"1":"x"}, "model")

    @patch("server.httpx.Client")
    def test_missing_patch(self, client):
        info = {"head":{"sha":"abc"},"changed_files":1}
        client.return_value.__enter__.return_value.get.return_value.raise_for_status.return_value.json.side_effect = [
            info, [{"filename":"big.py","additions":9}], info]
        self.assertIsNone(get_pull_request("owner/repo/1")["files"][0]["patch"])
