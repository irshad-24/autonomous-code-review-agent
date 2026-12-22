# Architecture and boundaries

```mermaid
flowchart TD
    A[Signed webhook] --> B[Validate signature and repository]
    B --> C[Queue and deduplicate]
    C --> D[Unified host]
    E[Local CLI] --> D
    D --> F[GitHub MCP]
    F --> G[Python MCP]
    G --> H[Static findings]
    G --> I[Context MCP]
    I --> J[Optional contract review]
    G --> K[Four LangGraph specialists]
    K --> L[Verify candidates]
    J --> L
    H --> M[Report MCP]
    L --> M
    M --> N[Local JSON]
    N --> O[Dashboard and monitoring]
    N --> P[Human selection]
    P --> Q[GitHub comment review]
```

The host starts four stdio subprocesses per review. It verifies each tool list before routing namespaced calls. Only the GitHub child is explicitly given the read token. The interactive publisher is outside the worker.

| Service | Tools |
| --- | --- |
| GitHub | get_pull_request, read_python |
| Python | review_python, check_extrema |
| Context | resolve_calls, definition |
| Report | consolidate |

The host checks PR metadata and retrieves files by commit SHA. Python AST analysis identifies simple direct imports on changed lines. A contract reviewer receives retrieved definitions only when references resolve. The logic, quality, defensive and performance specialists run with at most two active at once. Their evidence must match unique added lines. The verifier may reject duplicates or unsupported claims. Static rules bypass model verification. If verification fails, candidates remain in the audit.

## Operational limits

- First five eligible Python files from the first 100 PR files, 12 source reads and three direct calls per file. Dynamic dispatch, shadowed imports and complex package layouts can defeat resolution.
- The queue holds up to 20 waiting jobs. Restarting loses queued work. A stored report can suppress repeated deliveries for the same PR, head and model, even if warnings were recorded.
- Evidence matching checks location. It cannot prove a claim. A finding attached to a line may still misunderstand requirements.
- Groq is opt-in. The local fallback can be configured with REVIEW_LOCAL_FALLBACK. Cloud usage may incur charges. Use the worker only on trusted test repositories.
- Source-derived text is untrusted. Inspect messages, links and mentions before publication. The publisher checks the selected repository, commit and added lines before submitting a COMMENT review.
