"""One read-only pipeline for command line and webhook reviews."""
import argparse
import asyncio
import json
from rag_review import ROOT, connect, reason
from team import run

FIXTURES = {"demo","calculator","clean"}


async def references(call, read, path, lines, warnings):
    code = await read(path)
    if code is None:
        return []
    src = code.splitlines()
    if any(not 1 <= int(n) <= len(src) or src[int(n)-1]!=s for n,s in lines.items()):
        raise ValueError("Snapshot mismatch")
    targets = (await call("context.resolve_calls",path=path,lines=lines,code=code))["refs"]
    if len(targets)>3:
        warnings.append(path+": context limited to three calls")
    refs = []
    for target in targets[:3]:
        helper = await read(target["path"])
        if helper is None:
            continue
        snippet = await call("context.definition",code=helper,symbol=target["symbol"])
        if snippet.get("source"):
            refs.append(dict(id=len(refs),**target,**snippet))
        else:
            warnings.append(path+": unresolved "+target["symbol"])
    return refs


def assess(lines, refs, model):
    seeds = []
    if refs:
        events = []
        try:
            hits = reason(lines,refs,model,events)
            for hit in hits:
                hit.pop("source",None)
                hit.update(role="contract",model=next(e["model"] for e in reversed(events) if "model" in e))
            valid = not any(e.get("status") in ("invalid reference","wrong caller") for e in events)
        except (ValueError,KeyError,TypeError):
            valid,hits = False,[]
        seeds.append(dict(role="contract",events=events,valid=valid,hits=hits))
    return run(lines,model,context=refs,seeds=seeds)


async def review(pr="rag-demo", model=None, expected_sha=None):
    async with connect() as call:
        data = await call("github.get_pull_request",pr=pr)
        if expected_sha and data["sha"] != expected_sha:
            raise ValueError("Stale webhook commit")
        report = dict(pr=pr,sha=data["sha"],model=model,reviewed=[],findings=[],audit=[],context={},warnings=[])
        warnings = report["warnings"]
        cache = {}
        async def read(path):
            if path not in cache:
                if len(cache)>=12:
                    raise ValueError("Context file limit reached")
                obj = await call("github.read_python",pr=pr,sha=data["sha"],path=path)
                cache[path] = obj.get("code")
                if cache[path] is None:
                    warnings.append(path+": "+obj["reason"])
            return cache[path]
        files = [f for f in data["files"] if f["filename"].endswith(".py") and f.get("additions")]
        if len(files)>5 or data["total"]>len(data["files"]):
            warnings.append("Partial coverage: first five eligible files on first PR page")
        for file in files[:5]:
            path, patch = file["filename"],file.get("patch")
            if not patch or len(patch)>60000:
                warnings.append(path+": missing or large patch")
                continue
            result = await call("python.review_python",patch=patch)
            lines = result["lines"]
            report["reviewed"].append(path)
            extra = await call("python.check_extrema",lines=lines)
            for source,items in [("rule",result["findings"]),("extrema",extra["findings"])]:
                report["findings"].extend(dict(file=path,source=source,**i) for i in items)
            refs = []
            if len(lines)!=file["additions"]:
                warnings.append(path+": incomplete patch, static results only")
                continue
            if pr not in FIXTURES:
                try:
                    refs = await references(call,read,path,lines,warnings)
                except (ValueError,RuntimeError) as exc:
                    warnings.append(path+": context unavailable: "+str(exc)[:150])
            report["context"][path] = refs
            if not model or not lines:
                continue
            if len(json.dumps(lines))+len(json.dumps(refs))>6000:
                warnings.append(path+": model input too large, static results only")
                continue
            outcome = await asyncio.to_thread(assess,lines,refs,model)
            report["audit"].extend(dict(file=path,**e) for e in outcome["events"])
            warnings.extend(path+": "+w for w in outcome["warnings"])
            report["findings"].extend(dict(file=path,source="team",**hit) for hit in outcome["findings"])
        report.update(await call("report.consolidate",findings=report["findings"]))
        report["requests"] = sum("attempt" in e for e in report["audit"])
        return report


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pr",nargs="?",default="rag-demo")
    parser.add_argument("--model",help="Ollama tag or groq:MODEL for remote analysis")
    args = parser.parse_args()
    result = asyncio.run(review(args.pr,args.model))
    folder = ROOT/"reports"
    folder.mkdir(exist_ok=True)
    target = folder/("unified-"+args.pr.replace("/","-")+("-ai" if args.model else "")+".json")
    target.write_text(json.dumps(result,indent=2),encoding="utf8")
    print(json.dumps({k:result[k] for k in ("reviewed","findings","warnings","requests","merged")},indent=2))
    print("Saved",target)
