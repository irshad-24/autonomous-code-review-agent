# Docker Desktop, Linux containers

Stop any local Python processes listening on 8765 and 8787, leaving Docker monitoring running. Keep .env private. The worker uses UID 10001 and needs write access to reports. Docker Desktop normally supplies it for a shared Windows project folder.

For a first local check in PowerShell:

    python -m unittest tests.test_stack -v
    docker compose -f compose.monitor.yml -f compose.app.yml config --quiet
    docker compose -f compose.monitor.yml -f compose.app.yml up -d --build --wait
    python check_stack.py

The check creates or refreshes reports/unified-rag-demo.json with a static sample. It uses a signed in-process webhook replay in the container. It does not test live delivery, call an LLM or post to GitHub. The original three services and Prometheus volume stay in the same Compose project. Grafana is on 3010, Prometheus 9095, the local dashboard 8787, and worker health at http://127.0.0.1:8765/health.

## Optional live mode
Compose reads shell variables first and then .env. Set REVIEW_REPO to the exact owner/repo, WEBHOOK_SECRET to the same existing GitHub webhook secret (32+ characters), and REVIEW_MODEL to the desired provider. Blank REVIEW_MODEL enables static checks and retrieval only. Without a secret the worker uses an ephemeral random secret for local testing. If the original secret is lost, generate a new secret and update GitHub to match it. Never paste credentials in logs or chat. Do not expose dashboards via tunnel. Verify the tunnel still points to 8765 and the current GitHub URL ends in /github.

Use groq:openai/gpt-oss-20b only on authorized code with GROQ_API_KEY configured. For qwen2.5-coder:3b the host Ollama server must be reachable at host.docker.internal:11434 from Docker Desktop. Host Ollama and Cloudflare remain separate. To load changed settings rerun the up command. No write token is passed. Run inline_review.py only on the host for manual approvals.

    docker compose -f compose.monitor.yml -f compose.app.yml ps
    docker compose -f compose.monitor.yml -f compose.app.yml logs --tail 40 worker dashboard
    docker compose -f compose.monitor.yml -f compose.app.yml down

The last command stops the five services and preserves the monitoring volume. Use both -f options together for subsequent stack operations.
