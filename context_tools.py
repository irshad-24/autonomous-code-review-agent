"""Read-only, one-hop Python definition retrieval at a PR commit."""
import ast
import base64
import os
import re
from urllib.parse import quote

import httpx

SAMPLES = {
    "checkout.py": "from pricing import quote_total\n\ndef checkout():\n    return quote_total(200, 20)\n",
    "pricing.py": 'def quote_total(price, discount):\n    """discount is a fraction from 0 to 1, e.g. 0.20 for 20 percent."""\n    if not 0 <= discount <= 1:\n        raise ValueError("invalid discount")\n    return price * (1 - discount)\n'
}


def sample(pr):
    code = SAMPLES["checkout.py"].splitlines()[-1]
    if pr == "rag-clean":
        code = code.replace(", 20)", ", 0.20)")
    return dict(sha=pr, total=1, files=[dict(filename="checkout.py", additions=1,
        patch="@@ -4 +4 @@\n-    return 200\n+" + code)])


def read_python(pr: str, sha: str, path: str) -> dict:
    """Get a bounded regular Python source file at a fixed commit."""
    if pr in ("rag-demo","rag-clean") and pr == sha:
        code = SAMPLES.get(path)
        if path=="checkout.py" and pr=="rag-clean":
            code=code.replace(", 20)", ", 0.20)")
        return dict(code=code, reason="" if code else "not found")
    if not re.fullmatch(r"[\w-]+/[\w-][\w.-]*/[1-9]\d*",pr,re.ASCII) or not re.fullmatch("[0-9a-f]{40}",sha):
        raise ValueError("Invalid repository or commit")
    if not re.fullmatch(r"(?:[\w-]+/)*[\w-]+\.py",path):
        return dict(code=None,reason="unsupported path")
    repo = pr.rsplit("/",1)[0]
    headers = {}
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer "+token
    res = httpx.get(f"https://api.github.com/repos/{repo}/contents/{quote(path)}",
                    params={"ref":sha},headers=headers,timeout=15)
    if res.status_code != 200:
        return dict(code=None,reason=f"HTTP {res.status_code}")
    obj = res.json()
    if not isinstance(obj,dict) or obj.get("type")!="file" or obj.get("size",99999)>60000 or obj.get("encoding")!="base64":
        return dict(code=None,reason="unsupported or over 60 KB")
    try:
        return dict(code=base64.b64decode(obj["content"]).decode("utf-8-sig"),reason="")
    except (ValueError,KeyError):
        return dict(code=None,reason="invalid source")


def resolve_calls(path: str, code: str, lines: dict) -> dict:
    """Map simple changed calls to top-level project imports without importing code."""
    tree = ast.parse(code)
    imports = {}
    for node in tree.body:
        if isinstance(node,ast.ImportFrom) and node.module and node.level <= 1:
            base = path.split("/")[:-1] if node.level else []
            target = "/".join(base + node.module.split("."))+".py"
            for name in node.names:
                imports[name.asname or name.name] = (target,name.name)
        if isinstance(node,ast.Import):
            for name in node.names:
                if name.asname or "." not in name.name:
                    imports[name.asname or name.name] = (name.name.replace(".","/")+".py",None)
    refs = []
    for node in ast.walk(tree):
        if not isinstance(node,ast.Call) or str(node.lineno) not in lines:
            continue
        fn = node.func
        if isinstance(fn,ast.Name):
            key,attr = fn.id,None
        elif isinstance(fn,ast.Attribute) and isinstance(fn.value,ast.Name):
            key,attr = fn.value.id,fn.attr
        else:
            continue
        target,symbol = imports.get(key,(None,None))
        if target and bool(symbol)!=bool(attr):
            refs.append(dict(path=target,symbol=symbol or attr,caller=node.lineno))
    return dict(refs=refs)


def definition(code: str, symbol: str) -> dict:
    """Extract an unambiguous top-level helper and its line range."""
    matches = [n for n in ast.parse(code).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==symbol]
    if len(matches)!=1:
        return {}
    n = matches[0]
    text = "\n".join(code.splitlines()[n.lineno-1:n.end_lineno])
    return dict(start=n.lineno,end=n.end_lineno,source=text) if len(text)<=1500 else {}
