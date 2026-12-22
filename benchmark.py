"""Compare grounded line matches on fixed synthetic samples only."""
import argparse
import json
import os
import time
from pathlib import Path
import httpx
from grounding import infer

CASES = [
    ("multiply(a, b)", "a + b", "a * b"),
    ("is_even(n)", "n % 2 == 1", "n % 2 == 0"),
    ("find_maximum(nonempty_numbers)", "min(nonempty_numbers)", "max(nonempty_numbers)"),
    ("average_or_none(numbers)", "sum(numbers) / len(numbers)", "sum(numbers) / len(numbers) if numbers else None"),
    ("divide_or_none(a, b)", "a / b", "a / b if b != 0 else None"),
]


def run(model, ask=infer):
    rows = []
    for signature, bad, good in CASES:
        for expected, expression in [(True,bad),(False,good)]:
            lines = {"1": "def " + signature + ":", "2": "    return " + expression}
            row = dict(code=lines, expected_line=2 if expected else None, audit=[])
            start = time.perf_counter()
            try:
                hits = ask(lines, model, row["audit"])
                row["findings"] = hits
                event = row["audit"][0] if row["audit"] else {}
                if event.get("status") != "assessment" or event.get("verdict") == "uncertain":
                    status = "unscored"
                elif event.get("verdict") == "bug" and not hits:
                    status = "rejected"
                elif expected:
                    status = "line_hit" if any(h["line"] == 2 for h in hits) else "miss"
                else:
                    status = "flagged_clean" if hits else "clean"
            except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
                status = "error"
                row["error"] = str(exc.response.status_code) if isinstance(exc,httpx.HTTPStatusError) else type(exc).__name__
            row.update(status=status, seconds=round(time.perf_counter()-start,3))
            rows.append(row)
            print(model, signature, "buggy" if expected else "control", status, row.get("error",""), flush=True)
            if row.get("error") in ("401","403","404","429","400","ConnectError"):
                break
        else:
            continue
        break
    summary = {k:sum(r["status"]==k for r in rows) for k in
               ("line_hit","miss","flagged_clean","clean","unscored","rejected","error")}
    summary.update(skipped=10-len(rows),seconds=round(sum(r["seconds"] for r in rows),2))
    print(summary)
    return dict(model=model,summary=summary,rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--groq",action="store_true",help="Also send 10 synthetic snippets to Groq")
    args = parser.parse_args()
    models = ["qwen2.5-coder:3b"]
    if args.groq:
        if not os.getenv("GROQ_API_KEY"):
            parser.error("Set GROQ_API_KEY first")
        models.append("groq:"+os.getenv("GROQ_MODEL","openai/gpt-oss-20b"))
    folder = Path(__file__).resolve().parent / "reports"
    folder.mkdir(exist_ok=True)
    output = []
    for model in models:
        output.append(run(model))
        (folder/"benchmark.json").write_text(json.dumps(output,indent=2),encoding="utf8")
