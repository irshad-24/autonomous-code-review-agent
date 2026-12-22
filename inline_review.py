"""Preview by default. Only an interactive, selected COMMENT review can be posted."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import httpx
from dotenv import load_dotenv
from server import added, get_pull_request

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def preview(report):
    proposals, held = [], []
    for f in report["findings"]:
        msg = f["message"].strip()
        if (f.get("role") in ("quality", "performance") or
            re.search(r"magic numbers?|hard[- ]coded values|global state|debug output",msg,re.I)):
            held.append(f)
            continue
        comment = dict(path=f["file"],line=f["line"],side="RIGHT",body=msg)
        if comment not in proposals:
            proposals.append(comment)
    return proposals,held


def selected(text, choices):
    if not re.fullmatch(r"[1-9]\d*(?:,[1-9]\d*)*",text):
        raise ValueError("Select comma-separated positive IDs")
    ids = list(dict.fromkeys(map(int,text.split(","))))
    if max(ids)>len(choices) or len(ids)>20:
        raise ValueError("Unknown ID or more than 20 selections")
    return [choices[i-1] for i in ids]


def check(report, comments, live):
    if live["sha"] != report["sha"]:
        raise ValueError("PR changed. Regenerate the report.")
    patches = {f["filename"]:f.get("patch") for f in live["files"]}
    for c in comments:
        code = dict(added(patches.get(c["path"]) or "")).get(c["line"])
        if code is None:
            raise ValueError("Line missing from live additions")
        for f in report["findings"]:
            if (f["file"],f["line"],f["message"].strip())==(c["path"],c["line"],c["body"]):
                if f.get("evidence") and code.strip()!=f["evidence"].strip():
                    raise ValueError("Evidence mismatch")


def publish(report,comments,client,repo,confirm=input):
    pr = report["pr"]
    if not re.fullmatch(r"[\w-]+/[\w-][\w.-]*/[1-9]\d*",pr,re.ASCII) or pr.rsplit("/",1)[0]!=repo:
        raise ValueError("Set REVIEW_REPO to the exact sandbox owner/repository")
    if not comments or report.get("warnings") or any(c not in preview(report)[0] for c in comments):
        raise ValueError("Review warnings or selection before posting")
    url = "https://api.github.com/repos/"+repo+"/pulls/"+pr.split("/")[-1]
    digest = hashlib.sha256(json.dumps([pr,report["sha"],comments],sort_keys=True).encode()).hexdigest()
    marker = "<!-- review-agent-"+digest+" -->"
    payload = dict(event="COMMENT",commit_id=report["sha"],comments=comments,
                   body="AI-assisted review. Selected by a human reviewer.\n\n"+marker)
    check(report,comments,get_pull_request(pr))
    print("Destination:",pr)
    print(json.dumps(payload,indent=2))
    phrase = "POST "+pr
    if confirm("Type "+phrase+" to publish, or Enter to cancel: ")!=phrase:
        return "Cancelled"
    for page in range(1,11):
        reviews = client.get(url+"/reviews",params={"per_page":100,"page":page}).raise_for_status().json()
        if any(marker in (r.get("body") or "") for r in reviews):
            return "Already submitted. No new review sent."
        if len(reviews)<100:
            break
    else:
        raise ValueError("Cannot verify full review history")
    info = client.get(url).raise_for_status().json()
    if info["state"]!="open" or info["head"]["sha"]!=report["sha"]:
        raise ValueError("PR closed or changed")
    return client.post(url+"/reviews",json=payload).raise_for_status().json()["html_url"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report",type=Path)
    parser.add_argument("--publish",metavar="IDS")
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8-sig"))
    choices, held = preview(report)
    print("LOCAL PREVIEW",ascii(report["pr"]),ascii(report["sha"]))
    for i,c in enumerate(choices,1):
        print(i,json.dumps(c))
    print("Held for local review:",len(held))
    for f in held:
        print(json.dumps(f))
    print("Warnings:",json.dumps(report.get("warnings",[])))
    if not args.publish:
        print("Nothing posted.")
        return
    token = os.getenv("REVIEW_WRITE_TOKEN","").strip()
    if not token:
        raise ValueError("Missing REVIEW_WRITE_TOKEN")
    comments = selected(args.publish,choices)
    with httpx.Client(headers={"Authorization":"Bearer "+token},timeout=25,trust_env=False) as client:
        print(publish(report,comments,client,os.getenv("REVIEW_REPO","")))


if __name__=="__main__":
    try:
        main()
    except (ValueError, httpx.HTTPError, OSError, KeyError) as exc:
        raise SystemExit(str(exc))
