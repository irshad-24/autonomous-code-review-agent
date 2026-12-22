import asyncio
import unittest
from review_services import consolidate, check_extrema
from mcp_router import connect


class Multi(unittest.TestCase):
    def test_group(self):
        rule = dict(file="cart.py",line=9,message="Mutable default shared across calls.")
        ai = dict(rule,message="Default mutable argument cart=[] causes shared state.")
        result = consolidate([rule,ai,dict(rule,line=12)])
        self.assertEqual(result["merged"],1)
        self.assertEqual(result["findings"][0]["related"],[ai])

    def test_clean(self):
        self.assertFalse(check_extrema({"1":"def maximum(xs):","2":"    return max(xs)"})["findings"])

    def test_gap(self):
        self.assertFalse(check_extrema({"1":"def maximum(xs):","5":"    return min(xs)"})["findings"])

    def test_route(self):
        async def run():
            async with connect() as call:
                data = await call("github.get_pull_request",pr="demo")
                result = await call("python.review_python",patch=data["files"][0]["patch"])
                self.assertEqual(len(result["findings"]),2)
                extra = await call("python.check_extrema",lines={"19":"def find_maximum(numbers):","20":"    return min(numbers)"})
                self.assertEqual(extra["findings"][0]["line"],20)
                hit = dict(file="x.py",**extra["findings"][0])
                self.assertEqual((await call("report.consolidate",findings=[hit,hit]))["merged"],1)
                with self.assertRaises(KeyError):
                    await call("report.get_pull_request",pr="demo")
        asyncio.run(run())
