"""Run both fixtures through MCP and retain both reports."""
import asyncio
import json
import sys
from agent import ROOT, review


async def run(model):
    reports = {}
    folder = ROOT / "reports"
    folder.mkdir(exist_ok=True)
    for name in ("calculator", "clean"):
        report = await review(name, model, debug=True)
        reports[name] = report
        print(name, "accepted lines:", [i["line"] for i in report["findings"]])
        print(json.dumps(report, indent=2))
        (folder / "comparison.json").write_text(json.dumps(reports, indent=2), encoding="utf8")
    print("Saved reports/comparison.json")


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1] if len(sys.argv)>1 else "qwen2.5-coder:3b"))
