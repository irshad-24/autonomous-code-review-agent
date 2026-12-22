"""Local, read-only dashboard. No model requests or GitHub writes."""
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from metrics import score, summarize

ROOT = Path(__file__).resolve().parent


def snapshot(folder):
    rows, models, skipped = [], [], []
    for path in folder.rglob("*.json"):
        name = path.relative_to(folder).as_posix()
        if path.name=="metrics.json" or path.is_symlink() or not path.resolve().is_relative_to(folder.resolve()):
            continue
        try:
            stat = path.stat()
            if stat.st_size>5000000:
                raise ValueError
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if path.name=="benchmark.json":
                models.extend([score(x) for x in data])
                continue
            records = data.items() if path.name=="comparison.json" else [(None,data)]
            for label,r in records:
                title = name if label is None else name+" / "+label
                stats = summarize(title,r)
                findings = [{k:f.get(k) for k in ("file","line","source","role","message","severity","evidence")} for f in r["findings"]]
                calls = [{k:a.get(k) for k in ("role","model","status","seconds","input_tokens","output_tokens","error")} for a in r.get("audit",[]) if a.get("status") in ("assessment","invalid assessment","failed","response")]
                rows.append(dict(name=title,pr=r.get("pr"),model=r.get("model"),sha=r.get("sha"),
                    modified=stat.st_mtime,stats=stats,findings=findings,calls=calls,warnings=r.get("warnings",[])))
        except (ValueError,KeyError,AttributeError,TypeError,OSError,RecursionError):
            skipped.append(name)
    return dict(rows=sorted(rows,key=lambda r:-r["modified"]),models=models,skipped=skipped)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        port = self.server.server_port
        if self.headers.get("Host") not in (f"127.0.0.1:{port}",f"localhost:{port}"):
            return self.send_error(403)
        if self.path=="/":
            body = (ROOT/"dashboard.html").read_bytes()
            mime = "text/html"
        elif self.path=="/api/snapshot":
            body = json.dumps(snapshot(ROOT/"reports")).encode()
            mime = "application/json"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,*args):
        pass


if __name__=="__main__":
    with ThreadingHTTPServer(("127.0.0.1",8787),Handler) as server:
        print("Dashboard running at http://127.0.0.1:8787  |  Ctrl+C to stop",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
