"""Read-only pull request tools. No checkout or execution of submitted code."""
import ast
import json
import os
import re
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP

server = FastMCP("PR reviewer")


def added(patch):
    line = None
    for row in patch.split("\n"):
        header = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", row)
        if header:
            line = int(header[1])
        elif line is not None and row.startswith(("+", " ")):
            if row.startswith("+"):
                yield line, row[1:]
            line += 1


@server.tool()
def get_pull_request(pr: str) -> dict:
    """Read demo or owner/repo/number. Fetch up to 100 files."""
    if pr in ("calculator", "clean"):
        return json.loads(Path(__file__).with_name(pr + ".json").read_text())
    if pr == "demo":
        return json.loads(Path(__file__).with_name("demo.json").read_text())
    if not re.fullmatch(r"[\w-]+/[\w-][\w.-]*/[1-9]\d*", pr, re.ASCII):
        raise ValueError("Expected owner/repo/number")
    repo, number = pr.rsplit("/", 1)
    url = f"https://api.github.com/repos/{repo}/pulls/{number}"
    headers = {}
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    with httpx.Client(headers=headers, timeout=20) as client:
        info = client.get(url).raise_for_status().json()
        files = client.get(url + "/files?per_page=100").raise_for_status().json()
        if client.get(url).raise_for_status().json()["head"]["sha"] != info["head"]["sha"]:
            raise ValueError("PR changed during review. Retry.")
    return dict(sha=info["head"]["sha"], total=info["changed_files"],
                files=[dict(filename=f["filename"], patch=f.get("patch"),
                            additions=f["additions"]) for f in files])


@server.tool()
def review_python(patch: str) -> dict:
    """Check individual added Python lines without executing them."""
    findings = []
    lines = dict(added(patch))
    for number, code in lines.items():
        if len(code) > 2000:
            continue
        try:
            if code.strip() == "except:":
                code = "try: pass\nexcept: pass"
            tree = ast.parse(code.strip() + (" pass" if code.rstrip().endswith(":") else ""))
        except (SyntaxError, ValueError, RecursionError):
            continue
        for node in ast.walk(tree):
            message = None
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                defaults = node.args.defaults + node.args.kw_defaults
                if any(isinstance(x, (ast.List, ast.Dict, ast.Set)) for x in defaults):
                    message = "Mutable default shared across calls. Use None and initialize inside."
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
                message = "Check for leftover debug output. Use configured logging if appropriate."
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                message = "Bare except catches interrupts too. Catch the expected exception."
            if message:
                findings.append(dict(line=number, message=message))
    return dict(lines=lines, findings=findings)


if __name__ == "__main__":
    server.run(transport="stdio")
