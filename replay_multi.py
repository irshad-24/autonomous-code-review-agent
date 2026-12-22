"""Recheck a saved team review on its original PR head. No LLM requests."""
import asyncio
import json
from multi_agent import ROOT, connect


async def replay(report):
    async with connect() as call:
        pr = await call("github.get_pull_request", pr=report["pr"])
        if pr["sha"] != report["sha"]:
            raise ValueError("PR changed. Run a fresh review instead of combining different commits.")
        findings = list(report["findings"])
        for path in report["reviewed"]:
            file = next((f for f in pr["files"] if f["filename"]==path),None)
            if not file or not file.get("patch"):
                raise ValueError("Patch unavailable: "+path)
            result = await call("python.review_python",patch=file["patch"])
            if len(result["lines"]) != file["additions"]:
                raise ValueError("Incomplete patch: "+path)
            extra = await call("python.check_extrema",lines=result["lines"])
            findings.extend(dict(file=path,source="extrema",**item) for item in extra["findings"])
        summary = await call("report.consolidate",findings=findings)
        return {**report,**summary,"replayed_from":"team-reverified.json"}


if __name__ == "__main__":
    folder = ROOT / "reports"
    report = asyncio.run(replay(json.loads((folder/"team-reverified.json").read_text(encoding="utf-8-sig"))))
    (folder/"multi-replay.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps({k:report[k] for k in ("pr","merged","findings","warnings")},indent=2))
