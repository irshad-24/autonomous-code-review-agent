import asyncio
import json
import unittest
from unittest.mock import patch
import unified
import unified_hook


def response(model,prompt):
    data = {"findings":[]}
    if "definite mismatch" in prompt:
        data = dict(findings=[dict(ref=0,line=4,evidence="return quote_total(200, 20)",message="Use a fraction")])
    if "zero-based IDs" in prompt:
        assert "fraction from 0 to 1" in prompt
        data = dict(keep=[0])
    return dict(response=json.dumps(data))


class Integration(unittest.TestCase):
    @patch("team.request",side_effect=response)
    def test_team_context(self,request):
        result = asyncio.run(unified.review("rag-demo","mock"))
        self.assertEqual(result["warnings"],[])
        self.assertEqual(result["requests"],6)
        self.assertEqual(result["findings"][0]["reference"],0)

    @patch("team.request",side_effect=response)
    def test_no_contract(self,request):
        result = unified.assess({"1":"x = 2"},[],"mock")
        self.assertEqual(request.call_count,4)
        self.assertFalse(result["findings"])

    @patch("team.request",side_effect=response)
    def test_rejected(self,request):
        def reject(model,prompt):
            if "zero-based IDs" in prompt:
                return dict(response='{"keep":[]}')
            return response(model,prompt)
        request.side_effect = reject
        result = unified.assess({"4":"return quote_total(200, 20)"},[dict(caller=4)],"mock")
        self.assertFalse(result["findings"])
        self.assertEqual(result["events"][-1]["candidates"][0]["role"],"contract")

    def test_hook(self):
        asyncio.run(unified_hook.smoke())
