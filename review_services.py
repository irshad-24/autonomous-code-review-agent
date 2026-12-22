"""Run one allowlisted MCP service per child process."""
import ast
import re
import sys
from mcp.server.fastmcp import FastMCP


def check_extrema(lines: dict) -> dict:
    """Flag simple extrema wrappers whose names contradict the returned builtin."""
    findings = []
    pairs = sorted((int(n), code) for n, code in lines.items())
    for (start, header), (end, statement) in zip(pairs, pairs[1:]):
        if end != start + 1 or not header.lstrip().startswith("def "):
            continue
        try:
            fn = ast.parse(header.strip()+"\n    "+statement.strip()).body[0]
        except (SyntaxError, IndexError, RecursionError, ValueError):
            continue
        if not isinstance(fn, ast.FunctionDef) or len(fn.body)!=1 or not isinstance(fn.body[0],ast.Return):
            continue
        call = fn.body[0].value
        if not isinstance(call,ast.Call) or not isinstance(call.func,ast.Name):
            continue
        expected = {"maximum":"max","minimum":"min","max":"max","min":"min"}.get(fn.name.split("_")[-1])
        actual = call.func.id
        if expected and actual in ("min","max") and actual != expected and len(call.args)==1 and not call.keywords and isinstance(call.args[0],ast.Name):
            findings.append(dict(line=end, evidence=statement.strip(), severity="medium",
                message=f"{fn.name} returns {actual}(). Check whether {expected}() was intended."))
    return {"findings":findings}


def category(message):
    msg = message.lower()
    if re.search(r"mutable default|default mutable|shared (state|across calls)",msg):
        return "mutable-default"
    return " ".join(msg.split())


def consolidate(findings: list[dict]) -> dict:
    """Group equivalent messages on the same line and retain all original evidence."""
    groups = {}
    for item in findings:
        key = (item["file"],item["line"],category(item["message"]))
        if key not in groups:
            groups[key] = dict(item)
        else:
            groups[key].setdefault("related",[]).append(item)
    return {"findings":list(groups.values()),"merged":len(findings)-len(groups)}


def make(role):
    app = FastMCP(role)
    if role == "github":
        from server import get_pull_request
        app.tool()(get_pull_request)
    elif role == "python":
        from server import review_python
        app.tool()(review_python)
        app.tool()(check_extrema)
    elif role == "report":
        app.tool()(consolidate)
    else:
        raise ValueError(role)
    return app


if __name__ == "__main__":
    make(sys.argv[1]).run(transport="stdio")
