import json
import os
import unittest
from unittest.mock import patch
import httpx
from benchmark import run
from groq_review import complete
from grounding import infer

class ProviderTests(unittest.TestCase):
    @patch.dict(os.environ, {"GROQ_API_KEY":""})
    def test_missing(self):
        with self.assertRaises(ValueError):
            complete(None,"groq:x","test")

    @patch.dict(os.environ, {"GROQ_API_KEY":"dummy"})
    @patch("grounding.httpx.Client")
    def test_cloud(self, client):
        post = client.return_value.__enter__.return_value.post
        msg = dict(test="3*4 should be 12", verdict="bug",
                   findings=[dict(line=1,evidence="return a+b",message="wrong operation")])
        post.return_value = httpx.Response(200,request=httpx.Request("POST","https://example.org"),
              json={"choices":[{"message":{"content":json.dumps(msg)}}]})
        self.assertEqual(infer({"2":"return a+b"},"groq:x")[0]["line"],2)
        self.assertEqual(post.call_args.kwargs["json"]["model"],"x")

    def test_scores(self):
        def clean(lines,model,audit):
            audit.append(dict(status="assessment",verdict="clean"))
            return []
        summary = run("mock",clean)["summary"]
        self.assertEqual((summary["miss"],summary["clean"]),(5,5))

    def test_abstain(self):
        self.assertEqual(run("mock",lambda *args:[])["summary"]["unscored"],10)
