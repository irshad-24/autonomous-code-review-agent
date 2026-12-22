"""Resume a Batch 4 report using the matching GitHub head. Never edit team.json."""
import json
import os
from pathlib import Path
from dotenv import load_dotenv
from server import get_pull_request, added
from team import verify

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def resume(report):
    pending = [e for e in report["audit"] if e.get("status") == "verification"
               and e["file"] + ": Verification incomplete. Inspect withheld candidates in audit."
               in report["warnings"]]
    if not pending:
        raise ValueError("No incomplete verification in reports/team.json")
    data = get_pull_request(report["pr"])
    if data["sha"] != report["sha"]:
        raise ValueError("PR head changed. Run a fresh team review instead.")
    patches = {f["filename"]: f.get("patch") for f in data["files"]}
    for event in pending:
        path = event["file"]
        lines = {str(n):s for n,s in added(patches.get(path) or "")}
        candidates = event["candidates"]
        if not candidates or any(not c["evidence"].strip() or
                lines.get(str(c["line"]), "").strip()!=c["evidence"].strip() for c in candidates):
            raise ValueError("Missing or changed source evidence. Run a fresh review.")
        model = report["model"]
        if model.startswith("groq:") and not os.getenv("GROQ_API_KEY"):
            raise ValueError("Set GROQ_API_KEY in .env")
        result = verify(dict(events=[],warnings=[],model=model,lines=lines,candidates=candidates))
        report["audit"].extend(dict(file=path,resumed=True,**e) for e in result["events"])
        if not result["warnings"]:
            report["warnings"].remove(path+": Verification incomplete. Inspect withheld candidates in audit.")
            report["findings"].extend(dict(file=path,source="team",**x) for x in result["findings"])
    return report


if __name__ == "__main__":
    source = ROOT / "reports" / "team.json"
    report = json.loads(source.read_text(encoding="utf-8-sig"))
    print("Checking", report["pr"], report["sha"])
    resume(report)
    target = source.with_name("team-reverified.json")
    target.write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps(dict(findings=report["findings"],warnings=report["warnings"],
                          retry=[x for x in report["audit"] if x.get("resumed") and x.get("role")]),indent=2))
    print("Saved",target)
