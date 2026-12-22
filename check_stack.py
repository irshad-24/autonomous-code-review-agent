"""Host-side checks for the five-service Docker Desktop stack."""
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent
COMPOSE=["docker","compose","-f","compose.monitor.yml","-f","compose.app.yml"]


def main():
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def get(url):
        with client.open(url,timeout=10) as result:
            return json.load(result)
    state=get("http://127.0.0.1:8765/health")
    print("Worker:",state,flush=True)
    if not state["ok"]:
        raise SystemExit("Worker unavailable")
    for cmd in (["unified_hook.py","--smoke"],["unified.py","rag-demo"]):
        subprocess.run(COMPOSE+["exec","-T","worker","python"]+cmd,cwd=ROOT,check=True)
    report=ROOT/"reports"/"unified-rag-demo.json"
    if not json.loads(report.read_text(encoding="utf8"))["context"]["checkout.py"]:
        raise SystemExit("Missing retrieved context")
    rows=get("http://127.0.0.1:8787/api/snapshot")["rows"]
    if not any(x["name"]==report.name for x in rows):
        raise SystemExit("Dashboard cannot read shared report")
    subprocess.run([sys.executable,"check_monitor.py"],cwd=ROOT,check=True)
    print("PASS: worker, MCP replay, shared reports, dashboard and monitoring")
    if not state["webhook_configured"]:
        print("Live webhook secret absent. Local checks only.")


if __name__=="__main__":
    main()
