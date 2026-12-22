"""Offline review snapshots. No API calls. Run from the project directory."""
import json
from pathlib import Path
from html import escape
from statistics import median
from collections import Counter

ROOT = Path(__file__).resolve().parent


def pct(a,b):
    return round(100*a/b,1) if b else None


def score(entry):
    s = entry["summary"]
    keys = ("line_hit","miss","flagged_clean","clean","unscored","error","skipped","rejected")
    if any(type(s.get(k)) is not int or s[k]<0 for k in keys):
        raise ValueError("invalid benchmark")
    tp,fn,fp,tn = (s[k] for k in keys[:4])
    n = tp+fn+fp+tn
    total = sum(s[k] for k in keys)
    return {"Model":entry["model"],"Scored":f"{n}/{total}","Line hits":tp,"Misses":fn,
            "Flagged controls":fp,"Clean controls":tn,"Precision %":pct(tp,tp+fp),
            "Recall %":pct(tp,tp+fn),"F1 %":pct(2*tp,2*tp+fp+fn),"Seconds":s["seconds"]}


def summarize(name,report):
    events = report.get("audit",[])
    calls = [x for x in events if x.get("status") in ("failed","response","assessment","invalid assessment")]
    times = [x["seconds"] for x in calls if isinstance(x.get("seconds"),(int,float))]
    tokens = [x for x in calls if all(type(x.get(k)) is int for k in ("input_tokens","output_tokens"))]
    severity = Counter(str(f.get("severity","unknown")) for f in report["findings"])
    return {"Report":name,"Findings":len(report["findings"]),"High":severity["high"],
            "Warnings":len(report.get("warnings",[])),"Attempts logged":len(calls),
            "Failed":sum(x.get("status")=="failed" for x in calls),
            "429s":sum(str(x.get("error"))=="429" for x in calls),
            "Tokens logged":sum(x["input_tokens"]+x["output_tokens"] for x in tokens) if tokens else None,
            "Median call s":round(median(times),3) if times else None}


def collect(folder):
    result = {"benchmarks":[],"reviews":[],"skipped":[]}
    for path in sorted(folder.rglob("*.json")):
        if path.is_symlink() or path.name=="metrics.json":
            continue
        name = path.relative_to(folder).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if path.name=="benchmark.json":
                result["benchmarks"].extend([score(e) for e in data])
                continue
            reports = data.items() if path.name=="comparison.json" else [(None,data)]
            for label,report in reports:
                if isinstance(report,dict) and isinstance(report.get("findings"),list):
                    result["reviews"].append(summarize(name+(" / "+label if label else ""),report))
                else:
                    result["skipped"].append(name)
        except (ValueError,KeyError,TypeError,AttributeError,OSError):
            result["skipped"].append(name)
    return result


def table(rows):
    if not rows:
        return "<p>No matching reports found.</p>"
    def cell(x):
        return escape(str(x)) if x is not None else "—"
    head = "".join(f"<th>{cell(k)}</th>" for k in rows[0])
    body = "".join("<tr>"+"".join(f"<td>{cell(v)}</td>" for v in r.values())+"</tr>" for r in rows)
    return f"<section><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>"


def render(data):
    return """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Review metrics</title><style>
body{background:#f1f5f8;color:#132c43;font:15px/1.6 system-ui;margin:4vw}
small{letter-spacing:2px;color:#09685f;font-weight:700}h1{font-size:36px;margin:4px 0}
h2{margin:32px 0 4px}section{border-radius:12px;overflow:auto;background:white;border:1px solid #dce5ed}
table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px}th,td{padding:12px;text-align:right;border-bottom:1px solid #e3ebf1}
th{background:#17364b;color:white}td:first-child,th:first-child{text-align:left}td:first-child{color:#09685f;font-weight:600;max-width:28em;overflow:auto}
tr:nth-child(even){background:#f8fbfc}p{color:#43596a}</style>
<small>CODE REVIEW / LOCAL SNAPSHOT</small><h1>Review metrics</h1>
<h2>Model comparison</h2><p>Scores use expected line matches on scored cases only. An em dash means unavailable.</p>""" + table(data["benchmarks"]) + """
<h2>Review reports</h2><p>Replays can share earlier calls. Each row describes one saved report. Median call time includes recorded failures and excludes unmeasured calls.</p>""" + table(data["reviews"]) + "<p>Skipped files: "+escape(", ".join(data["skipped"]) or "none")+"</p></html>"


if __name__=="__main__":
    folder=ROOT/"reports"
    folder.mkdir(exist_ok=True)
    data=collect(folder)
    (folder/"metrics.json").write_text(json.dumps(data,indent=2),encoding="utf8")
    (folder/"metrics.html").write_text(render(data),encoding="utf8")
    print(json.dumps(data["benchmarks"], indent=2))
    print("Review snapshots:",len(data["reviews"]),"Skipped:",data["skipped"])
    print(folder/"metrics.html")
