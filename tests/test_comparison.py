import unittest
from unittest.mock import patch
import json
from grounding import infer, units
from server import get_pull_request, added


class Comparison(unittest.TestCase):
    def test_both(self):
        for name in ("calculator","clean"):
            lines = {str(k):v for k,v in added(get_pull_request(name)["files"][0]["patch"])}
            parts = units(lines)
            self.assertEqual(len(parts),3)
            self.assertEqual({k:v for part in parts for k,v in part.items()},lines)

    def test_partial(self):
        lines = {"8":"    return value"}
        self.assertEqual(units(lines), [lines])

    @patch("grounding.httpx.Client")
    def test_replay(self, client):
        response = client.return_value.__enter__.return_value.post.return_value.raise_for_status.return_value
        response.json.side_effect = [{"response":json.dumps(x)} for x in [
            {"findings":[]},
            dict(verdict="bug",test="2 -> False",findings=[dict(line=5,evidence="return x%2==1",message="inverted")])]]
        events = []
        result = infer({"5":"def f():","6":"    pass","7":"def is_even(x):","8":"    return x%2==1"}, "mock", events)
        self.assertEqual(result[0]["line"],8)
        self.assertEqual(events[0]["status"],"invalid assessment")
