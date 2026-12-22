"""Wait for the actual scrape, provisioned dashboard and Grafana data source."""
import time
import json
from urllib.request import build_opener, ProxyHandler
from urllib.parse import urlencode
from dashboard import snapshot, ROOT

client=build_opener(ProxyHandler({}))


def get(url):
    with client.open(url,timeout=4) as response:
        return json.load(response)


def query(base,expr):
    return float(get(base+"/api/v1/query?"+urlencode({"query":expr}))["data"]["result"][0]["value"][1])


if __name__=="__main__":
    prom="http://127.0.0.1:9095"
    graf="http://127.0.0.1:3010"
    for attempt in range(30):
        try:
            if query(prom,'up{job="mcp-review"}')!=1:
                raise ValueError("Exporter down")
            count=query(prom,"mcp_review_snapshots")
            expected=len(snapshot(ROOT/"reports")["rows"])
            if count!=expected:
                raise ValueError(f"Prometheus has {count:g} snapshots, local reports have {expected}")
            dash=get(graf+"/api/dashboards/uid/mcp-review")["dashboard"]
            if len(dash["panels"])!=12:
                raise ValueError("Dashboard incomplete")
            if query(graf+"/api/datasources/proxy/uid/review-prom","mcp_review_snapshots")!=count:
                raise ValueError("Grafana data mismatch")
            print(f"PASS: exporter up, {expected} snapshots, 12 Grafana panels")
            print(graf+"/d/mcp-review/mcp-review-monitor")
            break
        except (OSError,KeyError,ValueError,IndexError) as error:
            if attempt==29:
                raise SystemExit(f"Check failed: {error}. Run docker compose -f compose.monitor.yml logs --tail 30")
            time.sleep(3)
