import unittest
import tempfile
import json
from pathlib import Path
import httpx
from webhook import create, sign


class Hook(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.secret = "a"*64
        self.app = create(self.secret, "sample/repo", Path(tmp.name))
        self.payload = dict(action="opened",number=12,repository=dict(full_name="sample/repo"),
                            pull_request=dict(head=dict(sha="f"*40)))

    async def post(self,event="pull_request",valid=True):
        raw = json.dumps(self.payload).encode()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://local") as c:
            return await c.post("/github",content=raw, headers={"X-GitHub-Event":event,
                "X-Hub-Signature-256": sign(self.secret if valid else "wrong",raw)})

    async def test_ping(self):
        self.assertEqual((await self.post("ping")).json(),"pong")

    async def test_unsigned(self):
        self.assertEqual((await self.post(valid=False)).status_code,401)

    async def test_other_repo(self):
        self.payload["repository"]["full_name"]="sample/other"
        self.assertEqual((await self.post()).status_code,403)

    async def test_closed(self):
        self.payload["action"]="closed"
        self.assertEqual((await self.post()).json(),"ignored")

    async def test_duplicate(self):
        self.assertEqual((await self.post()).status_code,202)
        self.assertEqual((await self.post()).json(),"duplicate")
        self.payload["pull_request"]["head"]["sha"]="e"*40
        self.assertEqual((await self.post()).status_code,202)

    async def test_invalid_number(self):
        self.payload["number"]=True
        self.assertEqual((await self.post()).status_code,400)
