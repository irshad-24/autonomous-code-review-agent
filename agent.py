"""MCP host and local review pipeline."""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent


from grounding import infer, validate
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")


async def review(pr="demo", model=None, debug=False, team=False):
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "server.py")],
                                  env={"GITHUB_TOKEN": os.getenv("GITHUB_TOKEN", "")})
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        tools = [t.name for t in (await session.list_tools()).tools]
        print("MCP tools:", ", ".join(tools))

        async def call(name, **args):
            result = await session.call_tool(name, args)
            if result.isError:
                raise RuntimeError(result.content[0].text)
            return result.structuredContent or json.loads(result.content[0].text)

        data = await call("get_pull_request", pr=pr)
        report = dict(pr=pr, sha=data["sha"], model=model, reviewed=[], findings=[], warnings=[], audit=[])
        warnings = report["warnings"]
        if data["total"] > len(data["files"]):
            warnings.append("Only the first 100 files were fetched.")
        for file in data["files"]:
            path, patch = file["filename"], file.get("patch")
            if not path.endswith(".py") or not patch or len(patch) > 60000:
                warnings.append(f"Skipped {path} (unsupported, missing or large patch)")
                continue
            result = await call("review_python", patch=patch)
            lines = result["lines"]
            if len(lines) != file["additions"]:
                warnings.append(f"Incomplete patch for {path}")
            report["reviewed"].append(path)
            for item in result["findings"]:
                report["findings"].append(dict(file=path, source="rule", **item))
            if model and lines:
                if len(json.dumps(lines)) > 3000:
                    warnings.append(f"Skipped AI for large diff in {path}")
                    continue
                try:
                    if team:
                        from team import run
                        outcome = await asyncio.to_thread(run, lines, model)
                        report["audit"].extend(dict(file=path, **e) for e in outcome["events"])
                        warnings.extend(path + ": " + w for w in outcome["warnings"])
                        for hit in outcome["findings"]:
                            report["findings"].append(dict(file=path, source="team", **hit))
                        continue
                    events = []
                    findings = infer(lines, model, events, debug)
                    report["audit"].extend(dict(file=path, **e) for e in events)
                    for item in findings:
                        report["findings"].append(dict(file=path, source="groq" if model.startswith("groq:") else "ollama", **item))
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
                    warnings.append(f"AI failed for {path}: {type(error).__name__}")
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pr", nargs="?", default="demo")
    parser.add_argument("--model", help="Ollama tag or groq:MODEL (sends code to Groq)")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--team", action="store_true", help="Run four LangGraph specialists and optional verifier")
    args = parser.parse_args()
    if args.team and not args.model:
        parser.error("--team needs --model")
    report = asyncio.run(review(args.pr, args.model, args.debug, args.team))
    print(json.dumps(report, indent=2))
    print("Reviewed:", len(report["reviewed"]), "Findings:", len(report["findings"]), "Audit events:", len(report["audit"]))
    folder = ROOT / "reports"
    folder.mkdir(exist_ok=True)
    (folder / ("team.json" if args.team else "latest.json")).write_text(json.dumps(report, indent=2), encoding="utf8")
