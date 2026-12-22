# Autonomous GitHub Code Review Agent

[![Review pipeline](https://github.com/irshad-24/autonomous-code-review-agent/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/irshad-24/autonomous-code-review-agent/actions/workflows/tests.yml)
[**v1.0.0**](https://github.com/irshad-24/autonomous-code-review-agent/tree/v1.0.0) · Python 3.13 · MCP · LangGraph · Docker Compose

A Python pull request reviewer that follows imports across files, checks proposed findings against changed lines, and lets a human choose which comments appear on GitHub.

**[See three published inline comments](https://github.com/irshad-24/mcp-review-sandbox/pull/1/files)** · [Read the review](https://github.com/irshad-24/mcp-review-sandbox/pull/1#pullrequestreview-6462091711) · [Architecture](docs/ARCHITECTURE.md) · [Demo guide](docs/DEMO.md)

## A bug hidden in another file

A developer changes one line in `checkout.py`. The call is valid Python, but the second argument has the wrong unit.

```diff
- return quote_total(200, 20)
+ return quote_total(200, 0.20)
```

How does the reviewer know? It resolves the import and retrieves the definition of `quote_total` from `pricing.py` at the same commit. The helper expects a discount between 0 and 1. The contract reviewer can now explain why passing 20 raises an exception and point to the changed call on line 4.

The bundled `rag-demo` and `rag-clean` examples let you compare both versions.

## Try it without an API key

From PowerShell with Git and Python 3.13 installed, run these commands.

```powershell
git clone https://github.com/irshad-24/autonomous-code-review-agent.git
cd autonomous-code-review-agent
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python unified_hook.py --smoke
python unified.py rag-demo
```

The smoke test sends a signed local event through the queue and four MCP servers. It deliberately tests an invalid signature and a duplicate delivery. Look for the final `PASS` line.

Open `reports/unified-rag-demo.json` to inspect the retrieved helper. Without a model, the CLI runs static analysis and retrieval only. An empty findings list is expected for this example.

### Add model inference

**Local with Ollama** — Start Ollama, then run the following.

```powershell
ollama pull qwen2.5-coder:3b
python unified.py rag-demo --model qwen2.5-coder:3b
```

**Cloud with Groq** — Set `GROQ_API_KEY` in a local `.env` file using [the example](.env.example) as a template. Only use code you are authorized to send to the provider. The model receives added lines and selected helper definitions.

```powershell
python unified.py rag-demo --model groq:openai/gpt-oss-20b
python unified.py rag-clean --model groq:openai/gpt-oss-20b
python inline_review.py reports/unified-rag-demo-ai.json
```

The last command previews comments locally. Only real PR reports are eligible for publication. The publisher checks the repository, current commit and changed lines, then asks for explicit confirmation. See [human approval and GitHub permissions](docs/INLINE.md).

## How a review works

```mermaid
flowchart TD
    A[Signed GitHub webhook] --> B[Validate and queue]
    B --> C[Unified review host]
    D[CLI] --> C
    C --> E[Fetch PR and check commit]
    E --> F[Static Python checks]
    E --> G[Resolve imported helpers]
    E --> H[Four LangGraph reviewers]
    G --> I[Contract review when context exists]
    I --> J[Verify AI findings]
    H --> J
    F --> K[Consolidate report]
    J --> K
    K --> L[Dashboard and metrics]
    K --> M[Human selects comments]
    M --> N[GitHub inline review]
```

The host starts four **Model Context Protocol (MCP)** servers over stdio. It discovers each server's tools and checks them against an allowlist before routing calls.

| MCP server | Tools | Responsibility |
| --- | --- | --- |
| GitHub | `get_pull_request`, `read_python` | Retrieve changed files and source at the PR commit |
| Python | `review_python`, `check_extrema` | Map added lines and run AST-based checks |
| Context | `resolve_calls`, `definition` | Follow direct imports and retrieve helper definitions |
| Report | `consolidate` | Group duplicate findings while retaining supporting evidence |

LangGraph runs logic, quality, performance and defensive reviewers with up to two active at once. A verifier evaluates AI candidates against the code. Static checks remain independent. If verification fails, the report retains candidates in the audit trail for inspection.

## Evaluation

**71 automated tests** passed for v1.0.0. [GitHub Actions](https://github.com/irshad-24/autonomous-code-review-agent/actions) runs the test suite and validates the Compose configuration.

```powershell
python -m unittest discover -s tests
```

The following results come from one single-reviewer benchmark with five intentionally buggy functions and five corrected controls.

| Model | Expected lines flagged | Clean controls | F1 | Total time |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5-Coder 3B via Ollama | 3/5 | 5/5 | 75% | 27.55 s |
| GPT-OSS 20B via Groq | 5/5 | 5/5 | 100% | 13.07 s |

A hit means the reviewer flagged the expected line. The score does not measure explanation quality. An earlier Groq run flagged one clean control. [Evaluation notes](docs/EVALUATION.md) cover the benchmark limitations and the separate live webhook run.

## Run the five-service stack

Start Docker Desktop in Linux container mode. Free ports 8765 and 8787 if you previously ran the worker or dashboard manually.

```powershell
docker compose -f compose.monitor.yml -f compose.app.yml up -d --build --wait
python check_stack.py
```

| Service | Local access |
| --- | --- |
| Review worker | [Health and configuration](http://127.0.0.1:8765/health) |
| Interactive dashboard | [Review findings and model calls](http://127.0.0.1:8787) |
| Prometheus | [Scrape targets](http://127.0.0.1:9095/targets) |
| Grafana | [12-panel dashboard](http://127.0.0.1:3010/d/mcp-review/mcp-review-monitor) |
| Metrics exporter | Internal Docker network only |

### Connect a sandbox repository

1. Set `REVIEW_REPO` to the exact `owner/repository` and configure a random `WEBHOOK_SECRET` of at least 32 characters. Set `REVIEW_MODEL` for AI inference. Restart the worker after changing its environment.
2. Configure GitHub to send **Pull requests** events as JSON to an HTTPS endpoint ending in `/github`. Use the same secret and keep TLS verification enabled. Keep monitoring endpoints private.
3. Open, update or reopen a pull request. HTTP 202 means the worker queued the event. Check `reports/unified-hooks/` for the completed report and review its warnings.
4. Preview selected findings locally. Only the separate interactive publisher uses a write token. It submits a comment review and leaves merge decisions to the developer.

## Scope and limitations

- The service parses submitted Python without executing it. Retrieval follows one level of direct imports. Dynamic dispatch, shadowed names and complex package layouts can defeat resolution.
- The unified workflow reviews up to five eligible Python files from the first 100 PR files. Context lookups are bounded. Check the report for skipped work.
- The development queue is in memory. Restarting the worker can drop pending jobs.
- A source quote can establish a location while the explanation is still wrong. Review generated text before publication. Keep credentials and generated reports private.

## Documentation

[Architecture and limits](docs/ARCHITECTURE.md) · [Docker setup](docs/DOCKER.md) · [Monitoring](docs/MONITORING.md) · [Inline reviews](docs/INLINE.md) · [Evaluation](docs/EVALUATION.md) · [Demo walkthrough](docs/DEMO.md)
