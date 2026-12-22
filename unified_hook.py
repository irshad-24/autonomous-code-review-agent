"""Single-process, loopback-only GitHub webhook receiver for local development."""
import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from unified import ROOT, review


def sign(secret, raw):
    return "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


def create(secret, repo, folder, model=None, replay=False):
    if len(secret) < 32 or not re.fullmatch(r"[\w-]+/[\w-][\w.-]*", repo, re.ASCII):
        raise ValueError("Set WEBHOOK_SECRET (at least 32 characters) and REVIEW_REPO (owner/repo)")
    folder.mkdir(parents=True, exist_ok=True)
    jobs = asyncio.Queue(maxsize=20)
    active = set()

    async def worker():
        while True:
            key, pr, sha = await jobs.get()
            try:
                report = await review("rag-demo" if replay else pr, model, expected_sha=sha)
                if report["sha"] != sha:
                    print("Stale event, discarded", key, flush=True)
                    continue
                temp = folder / (key + ".tmp")
                temp.write_text(json.dumps(report, indent=2), encoding="utf8")
                temp.replace(folder / (key + ".json"))
                print("Saved", key, "Warnings:", len(report["warnings"]), flush=True)
            except Exception as exc:
                print("Review failed. Redeliver after checking PR access.", key, type(exc).__name__, flush=True)
            finally:
                active.discard(key)
                jobs.task_done()

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(worker())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def receive(request):
        raw = bytearray()
        async for part in request.stream():
            if len(raw) + len(part) > 2_000_000:
                return JSONResponse("too large", 413)
            raw.extend(part)
        signature = request.headers.get("x-hub-signature-256", "")
        if not hmac.compare_digest(signature.encode(), sign(secret, raw).encode()):
            return JSONResponse("invalid signature", 401)
        event = request.headers.get("x-github-event")
        if event == "ping":
            return JSONResponse("pong")
        if event != "pull_request":
            return JSONResponse("ignored")
        try:
            body = json.loads(raw)
            if body["repository"]["full_name"] != repo:
                return JSONResponse("wrong repository", 403)
            if body["action"] not in ("opened", "synchronize", "reopened"):
                return JSONResponse("ignored")
            number = body["number"]
            sha = body["pull_request"]["head"]["sha"]
            if type(number) is not int or not 0 < number < 10**12:
                raise ValueError
            if not isinstance(sha, str) or not re.fullmatch("rag-demo" if replay else "[a-f0-9]{40}", sha):
                raise ValueError
        except (KeyError, TypeError, ValueError, RecursionError):
            return JSONResponse("invalid payload", 400)
        pr = f"{repo}/{number}"
        key = hashlib.sha256(f"{pr}:{sha}:{model}".encode()).hexdigest()
        if key in active or (folder / (key + ".json")).exists():
            return JSONResponse("duplicate")
        if jobs.full():
            return JSONResponse("queue full", 503)
        active.add(key)
        jobs.put_nowait((key, pr, sha))
        return JSONResponse({"queued": key}, 202)

    app = Starlette(routes=[Route("/github", receive, methods=["POST"])], lifespan=lifespan)
    app.state.jobs = jobs
    return app


async def smoke():
    secret = secrets.token_hex(32)
    repo = "sample/project"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        app = create(secret, repo, folder, replay=True)
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://local"
        ) as client:
            raw = json.dumps(dict(repository=dict(full_name=repo), action="opened", number=1,
                                  pull_request=dict(head=dict(sha="rag-demo")))).encode()
            headers = {"X-GitHub-Event": "pull_request", "X-Hub-Signature-256": sign(secret, raw)}
            for content, expected in [(raw+b" ",401), (raw,202), (raw,200)]:
                response = await client.post("/github", content=content, headers=headers)
                print(response.status_code, response.json())
                if response.status_code != expected:
                    raise RuntimeError("Unexpected response")
            await asyncio.wait_for(app.state.jobs.join(), timeout=120)
            result = json.loads(next(folder.glob("*.json")).read_text())
            if result["reviewed"] != ["checkout.py"] or not result["context"]["checkout.py"]:
                raise RuntimeError("Unexpected review")
            print("PASS: signed replay -> queue -> MCP -> checkout.py -> report")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.smoke:
        asyncio.run(smoke())
    else:
        app = create(os.getenv("WEBHOOK_SECRET",""), os.getenv("REVIEW_REPO",""),
                     ROOT / "reports" / "unified-hooks", os.getenv("REVIEW_MODEL") or None)
        uvicorn.run(app, host="127.0.0.1", port=8765)
