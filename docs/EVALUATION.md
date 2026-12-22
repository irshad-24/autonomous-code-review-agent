# Evaluation record

## Single-reviewer benchmark

The saved run compared the same five synthetic buggy examples and five corrected controls. A hit means the expected line was flagged. Scoring does not establish whether every explanation was correct.

| Model | Line hits | Clean controls | F1 | Elapsed |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5-Coder 3B via Ollama | 3/5 | 5/5 | 75% | 27.55 s |
| GPT-OSS 20B via Groq | 5/5 | 5/5 | 100% | 13.07 s |

An earlier Groq run flagged one corrected control. The sample is too small to estimate general accuracy. Local and hosted timings reflect different hardware and network conditions. Run `python benchmark.py` locally or set GROQ_API_KEY in the shell and use `python benchmark.py --groq`. This measures the single-reviewer path.

## Live webhook replay

Sandbox PR 1 at commit `52cde52e88c62480d3a44cb093ba0d71811cd431` reviewed calculator.py. Four specialists and one verifier returned successfully. The verifier kept five of eleven AI candidates. Three static findings and five retained AI candidates produced seven groups after one merge. The report recorded zero processing warnings and 7,998 tokens across five calls. No eligible imported helpers were found.

The parity, multiplication and extrema errors are concrete. Debug printing is an advisory. Empty input and zero division behavior depend on the intended API. Raising ZeroDivisionError explicitly can repeat Python's existing behavior. The extrema rule was added after observing an earlier miss, so this sandbox is a regression case.

## Separate demonstrations

The cross-file demo retrieved pricing.py and flagged the incorrect discount argument. The corrected version produced a style observation that the publication filter held locally. An earlier human-approved sandbox review published three comments on lines 6, 16 and 20. The live Docker run generated a report without posting additional comments.
