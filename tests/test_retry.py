from unittest import TestCase
from unittest.mock import patch
import httpx
import team
import retry_verifier as rv


class RetryTests(TestCase):
    @patch("team.time.sleep")
    @patch("team.request")
    def test_wait(self,request,sleep):
        request.side_effect=[httpx.HTTPStatusError("rate",request=httpx.Request("POST","https://example.org"),
            response=httpx.Response(429,headers={"retry-after":"7"})), {"response":"{}"}]
        events=[]
        team.generate("logic","local","test",events)
        sleep.assert_called_once_with(7)
        self.assertEqual(events[-1]["status"],"response")

    def setUp(self):
        self.r=dict(pr="demo",model="local",sha="a",warnings=["x.py: Verification incomplete. Inspect withheld candidates in audit."],
            audit=[dict(file="x.py",status="verification",candidates=[dict(line=1,evidence="x",message="m")])],findings=[])

    @patch("retry_verifier.get_pull_request",return_value={"sha":"b"})
    def test_stale(self,fetch):
        with self.assertRaises(ValueError):
            rv.resume(self.r)

    @patch("retry_verifier.get_pull_request",return_value=dict(sha="a",files=[dict(filename="x.py",patch="@@ -0,0 +1 @@\n+x")]))
    @patch("team.request",return_value={"response":'{"keep":[0]}'})
    def test_resume(self,request,fetch):
        rv.resume(self.r)
        self.assertFalse(self.r["warnings"])
        self.assertEqual(len(self.r["findings"]),1)
        self.assertEqual(request.call_count,1)
