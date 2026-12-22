import asyncio
import unittest
from unittest.mock import patch
from context_tools import SAMPLES, definition, read_python, resolve_calls
from rag_review import review, reason


class Context(unittest.TestCase):
    def test_alias(self):
        r = resolve_calls("src/main.py","from .pricing import total as t\nt()",{"2":"t()"})
        self.assertEqual(r["refs"][0]["path"],"src/pricing.py")

    def test_module(self):
        r = resolve_calls("main.py","import pricing\npricing.total()",{"2":"pricing.total()"})
        self.assertEqual(r["refs"][0]["symbol"],"total")

    def test_unchanged(self):
        self.assertFalse(resolve_calls("checkout.py",SAMPLES["checkout.py"],{"1":"x"})["refs"])

    def test_ambiguous(self):
        self.assertFalse(definition("def f(): pass\ndef f(): pass","f"))

    def test_path(self):
        self.assertIsNone(read_python("a/b/1","a"*40,"../token.py")["code"])

    @patch("context_tools.httpx.get")
    def test_commit(self,get):
        get.return_value.status_code=404
        read_python("a/b/1","b"*40,"pricing.py")
        self.assertEqual(get.call_args.kwargs["params"]["ref"],"b"*40)

    @patch("rag_review.generate")
    def test_invalid(self,gen):
        gen.return_value={"findings":[dict(ref=1,evidence="x",message="issue",line=4),
                                      dict(ref=0,evidence="x",message="issue",line=4)]}
        self.assertFalse(reason({"4":"x"},[dict(caller=5)],"mock",[]))

    @patch("rag_review.generate")
    def test_pipeline(self,gen):
        def answer(role,model,prompt,audit):
            self.assertIn("fraction from 0 to 1",prompt)
            return {"findings":[dict(ref=0,line=4,message="wrong unit",evidence="return quote_total(200, 20)")]}
        gen.side_effect=answer
        r=asyncio.run(review("rag-demo","mock"))
        self.assertEqual(r["warnings"],[])
        self.assertEqual(r["findings"][0]["reference"],0)
        self.assertEqual(r["context"]["checkout.py"][0]["path"],"pricing.py")
