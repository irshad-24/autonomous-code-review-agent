import asyncio
import json
import unittest
from unittest.mock import patch
import httpx
import team
from agent import review

MODEL = "groq:mock"
LINES = {"8":"return number % 2 == 1"}
HIT = dict(line=5, evidence=LINES["8"],message="Parity inverted",severity="high")

def fake(model,prompt):
    body = {"keep":[0]} if "zero-based IDs" in prompt else {"findings":[HIT]}
    return {"response":json.dumps(body),"prompt_eval_count":22,"eval_count":11}

@patch.dict("os.environ", {"REVIEW_LOCAL_FALLBACK":""})
class Tests(unittest.TestCase):
    @patch("team.request",side_effect=fake)
    def test_graph_mcp(self,request):
        r = asyncio.run(review("calculator", MODEL, team=True))
        self.assertEqual([x["line"] for x in r["findings"]],[8])
        self.assertEqual(request.call_count,5)
        self.assertFalse(r["warnings"])

    @patch("team.request",return_value={"response":'{"findings":[]}'})
    def test_no_verifier(self,request):
        self.assertFalse(team.run(LINES,MODEL)["findings"])
        self.assertEqual(request.call_count,4)

    @patch("team.request",return_value={"response":"{}"})
    def test_failure(self,request):
        self.assertEqual(len(team.run(LINES,MODEL)["warnings"]),4)

    @patch("team.request",return_value={"response":'{"keep":[44]}'})
    def test_bad_id(self,request):
        r = team.verify(dict(events=[],warnings=[],candidates=[HIT],model=MODEL,lines=LINES))
        self.assertTrue(r["warnings"])
        self.assertEqual(r["findings"],[])

    @patch.dict("os.environ", {"REVIEW_LOCAL_FALLBACK":"local"})
    @patch("team.request",side_effect=[ValueError(),{"response":"{}"}])
    def test_local_fallback(self,request):
        events = []
        team.generate("logic",MODEL,"sample",events)
        self.assertEqual(events[-1]["model"],"local")

    @patch("team.time.sleep")
    @patch("team.request",side_effect=[httpx.ConnectError("offline"),{"response":"{}"}])
    def test_retry(self,request,sleep):
        events = []
        team.generate("logic","local","sample",events)
        self.assertEqual(len(events),2)
