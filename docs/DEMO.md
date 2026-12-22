# Four-minute interview walkthrough

1. **0:00 to 0:40** Open the linked sandbox review. Explain the parity error and why the reviewer controls publication.
2. **0:40 to 1:30** Run the signed smoke test. Show signature rejection, duplicate suppression and the four discovered MCP services. Explain why a 202 only means queued.
3. **1:30 to 2:30** Show the saved rag-demo and rag-clean reports. Compare the changed argument against the pricing helper. Point out the reference ID and the verifier decision. Prepare these reports before the interview.
4. **2:30 to 3:20** Show the local dashboard and Grafana. Distinguish tokens per report, per-call latency and time spent waiting for the entire review.
5. **3:20 to 4:00** Preview one report with inline_review.py. End with a failure you handled, such as a Groq 429, and explain the limits of a ten-case benchmark.

Keep the demo read-only. Close terminals containing API keys or webhook secrets. If the network is unavailable, use existing local reports and the offline smoke test.
