"""Cloud inference is selected only by an explicit groq: model name."""
import os
import time


def complete(client, model, prompt):
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        raise ValueError("Set GROQ_API_KEY in this terminal")
    start = time.monotonic_ns()
    result = client.post("https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": "Bearer " + key},
        json={"model": model.removeprefix("groq:"), "temperature": 0,
              "messages": [{"role":"user","content":prompt}],
              "response_format":{"type":"json_object"},
              "max_completion_tokens":2048}).raise_for_status().json()
    choices = result.get("choices")
    if not choices or choices[0].get("finish_reason") == "length":
        raise ValueError("Missing or truncated response")
    usage = result.get("usage", {})
    return dict(response=choices[0]["message"]["content"],
                total_duration=time.monotonic_ns()-start,
                prompt_eval_count=usage.get("prompt_tokens"), eval_count=usage.get("completion_tokens"))
