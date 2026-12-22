"""Aggregate gauges from saved reports. Never export filenames or source."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dashboard import snapshot


def expose(folder):
    data = snapshot(folder)
    rows = data["rows"]
    last = rows[0] if rows else {}
    stats = last.get("stats", {})
    values = {
        "snapshots":len(rows),
        "skipped_files":len(data["skipped"]),
        "snapshots_with_warnings":sum(bool(x["warnings"]) for x in rows),
        "latest_saved_timestamp_seconds":last.get("modified"),
        "latest_findings":stats.get("Findings"),
        "latest_high":stats.get("High"),
        "latest_attempts":stats.get("Attempts logged"),
        "latest_failed":stats.get("Failed"),
        "latest_rate_limits":stats.get("429s"),
        "latest_tokens":stats.get("Tokens logged"),
        "latest_median_call_seconds":stats.get("Median call s")
    }
    lines = []
    for name,value in values.items():
        key = "mcp_review_"+name
        lines.extend([f"# TYPE {key} gauge", f"{key} {value if value is not None else 'NaN'}"])
    return "\n".join(lines)+"\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!="/metrics":
            return self.send_error(404)
        body=expose(Path(__file__).resolve().parents[1]/"reports").encode()
        self.send_response(200)
        self.send_header("Content-Type","text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,*args):
        pass


if __name__=="__main__":
    ThreadingHTTPServer(("0.0.0.0",9107),Handler).serve_forever()
