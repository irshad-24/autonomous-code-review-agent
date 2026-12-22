"""Container entry points. Bind only to loopback when testing outside Compose."""
import os
import secrets
import sys
from pathlib import Path


def worker():
    import uvicorn
    from starlette.responses import JSONResponse
    from unified_hook import ROOT, create
    secret = os.getenv("WEBHOOK_SECRET")
    configured = bool(secret)
    model = os.getenv("REVIEW_MODEL") or None
    if model and model.startswith("groq:") and not os.getenv("GROQ_API_KEY"):
        raise SystemExit("Set GROQ_API_KEY for Groq or clear REVIEW_MODEL.")
    app = create(secret or secrets.token_hex(32),os.getenv("REVIEW_REPO","irshad-24/mcp-review-sandbox"),
                 ROOT/"reports"/"unified-hooks",model)

    async def health(request):
        return JSONResponse(dict(ok=True,webhook_configured=configured,
            queued=app.state.jobs.qsize(),model=model or "static"))

    app.add_route("/health",health,methods=["GET"])
    if not configured:
        print("Local checks only. Set WEBHOOK_SECRET before using GitHub deliveries.")
    uvicorn.run(app,host=os.getenv("APP_BIND","127.0.0.1"),port=8765)


if __name__=="__main__":
    if sys.argv[1]=="dashboard":
        from dashboard import ThreadingHTTPServer, Handler
        with ThreadingHTTPServer((os.getenv("APP_BIND","127.0.0.1"),8787),Handler) as server:
            server.serve_forever()
    else:
        worker()
