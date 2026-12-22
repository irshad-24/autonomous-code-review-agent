# Autonomous GitHub Code Review Agent

A Python assistant for reviewing pull requests. It checks changed lines, looks up imported functions, and prepares inline comments for a human reviewer to select. A signed GitHub webhook can start a review automatically. Publication happens in a separate, interactive command.

[Sandbox review](https://github.com/irshad-24/mcp-review-sandbox/pull/1#pullrequestreview-6462091711) · [Architecture](docs/ARCHITECTURE.md) · [Evaluation](docs/EVALUATION.md) · [Demo guide](docs/DEMO.md)

## A bug that spans two files

A checkout change passes `quote_total(200, 20)`. The pricing helper accepts a fraction between 0 and 1. The context service resolves the import and retrieves the definition at the PR commit. A contract reviewer can then suggest `0.20` and cite the call in the diff. Compare the bundled examples with and without that correction.

## Run locally

From the repository root in PowerShell with Python 3.13 installed, run the following commands.

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python -m unittest discover -s tests
    python unified_hook.py --smoke
    python unified.py calculator
    python unified.py rag-demo

These commands need no API credentials. Inspect the retrieved definition in `reports/unified-rag-demo.json`. Without a model, the CLI runs static checks and retrieval only.

For local inference with Ollama already running, use the installed model tag.

    python unified.py rag-demo --model qwen2.5-coder:3b

For Groq, copy `.env.example` to `.env` only if the latter is absent. Set GROQ_API_KEY locally. Cloud inference sends added code and selected definitions to the provider. Use only authorized code.

    python unified.py rag-demo --model groq:openai/gpt-oss-20b
    python unified.py rag-clean --model groq:openai/gpt-oss-20b
    python inline_review.py reports/unified-rag-demo-ai.json

## Run in Docker

Start Docker Desktop with Linux containers. Stop any manually started processes using ports 8765 and 8787. Use the same two Compose files for all stack operations.

    docker compose -f compose.monitor.yml -f compose.app.yml up -d --build --wait
    python check_stack.py

| Service | Local address |
| --- | --- |
| Review dashboard | http://127.0.0.1:8787 |
| Worker health | http://127.0.0.1:8765/health |
| Grafana | http://127.0.0.1:3010/d/mcp-review/mcp-review-monitor |
| Prometheus | http://127.0.0.1:9095/targets |
| Report exporter | Internal Docker network only |

For live use, set REVIEW_REPO to the exact owner/repository and set WEBHOOK_SECRET to at least 32 random characters matching the GitHub webhook. Set REVIEW_MODEL explicitly for AI review. Recreate the worker after configuration changes. Use a trusted sandbox, configure pull request events with JSON payloads and expose only the worker route through an appropriate HTTPS endpoint ending in `/github`. A 202 response means queued. Check `reports/unified-hooks` for completion.

See [Docker setup](docs/DOCKER.md), [monitoring](docs/MONITORING.md) and [inline approval](docs/INLINE.md). Keep secrets, reports and write credentials out of version control. Review messages manually before posting.

## Implementation map

| Task | Entry point |
| --- | --- |
| Unified CLI and webhook | unified.py, unified_hook.py |
| MCP process discovery and routing | rag_router.py, rag_services.py |
| Static checks and context | server.py, review_services.py, context_tools.py |
| Model orchestration | team.py, rag_review.py, grounding.py, groq_review.py |
| Read-only monitoring | dashboard.py, metrics.py, monitoring/ |
| Human approval | inline_review.py |
| Component experiments | agent.py, multi_agent.py, compare.py, benchmark.py |
| Automated checks | tests/, .github/workflows/tests.yml |

This is a development deployment. Review results can be wrong. The queue is in memory, and the sample code checks have limited coverage. The service does not execute submitted source or merge pull requests.
