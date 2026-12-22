# Local monitoring
Start Docker Desktop in Linux container mode. From the project directory:

    python -m unittest tests.test_monitor
    docker compose -f compose.monitor.yml config --quiet
    docker compose -f compose.monitor.yml up -d
    python check_monitor.py

Open http://127.0.0.1:3010/d/mcp-review/mcp-review-monitor for Grafana. Prometheus targets are at http://127.0.0.1:9095/targets. The existing dashboard on 8787 is independent. Local anonymous viewers can inspect aggregate metrics. Keep these ports off public tunnels. Only the exporter mounts reports, read-only. No GitHub or Groq credentials are needed.

Prometheus samples the reports folder every ten seconds. Latest means the newest report file modification time. These are snapshot gauges. Replays can share calls, and a report overwritten between scrapes may be missed. N/A means missing measurements. Historical reports contribute to counts, but the charts begin when scraping starts. Benchmark scores remain on the original dashboard.

To test, run python unified.py calculator then wait 20 seconds and run python check_monitor.py again. Replacing an existing report updates its file time without adding to the count.

    docker compose -f compose.monitor.yml ps
    docker compose -f compose.monitor.yml logs --tail 30
    docker compose -f compose.monitor.yml down

The final command stops the stack and retains Prometheus data. This stack only containerizes monitoring.
