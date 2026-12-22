# Manual inline reviews

Preview reads only the local report. No GitHub or model requests.

    python -m unittest
    python inline_review.py reports/unified-rag-demo-ai.json
    python inline_review.py reports/unified-rag-clean-ai.json
    python inline_review.py reports/unified-irshad-24-mcp-review-sandbox-1.json

The two fixtures are local-only. Generate the sandbox report with python unified.py irshad-24/mcp-review-sandbox/1 first. For your own repository substitute its report and name. Quality and performance findings and selected speculative wording stay in local review. This conservative filter may hold legitimate findings. It does not change the report or correct the model. Inspect every message and destination. Check for unintended mentions, links or private information. No webhook or model can initiate publication through this CLI.

## Optional publication to your public test repository
Only proceed when ready to publish specific comments. Use a short-lived fine-grained GitHub token restricted to the sandbox with Pull requests read and write. Keep this token separate from GITHUB_TOKEN. Public reads use the existing server client. The write credential is only needed when publishing. In a dedicated PowerShell terminal:

    $env:REVIEW_REPO = "irshad-24/mcp-review-sandbox"
    $env:REVIEW_WRITE_TOKEN = [System.Net.NetworkCredential]::new('', (Read-Host 'Sandbox token' -AsSecureString)).Password

Example for ID 1 only, after inspecting that comment:

    python inline_review.py reports/unified-irshad-24-mcp-review-sandbox-1.json --publish 1
    Remove-Item Env:REVIEW_WRITE_TOKEN

Use comma-separated IDs for a group. The program displays the full payload. Press Enter to cancel. Exact confirmation sends a COMMENT review on the selected PR. That comment is visible to repository readers and may trigger notifications. It never approves, requests changes or merges. Do not share credentials or put the write token in .env.

Checks include repository match, warnings, changed lines, quoted evidence when supplied, open state, commit SHA and matching review marker. Duplicate detection covers identical ordered selections with the marker still present. Concurrent attempts and overlapping selections can duplicate comments. If delivery is uncertain, check GitHub before retrying. A stale report requires a fresh review. An earlier sandbox review was posted after explicit confirmation.
