# Evidence — developer preview

These are bounded synthetic, local experiments conducted by the project, not independent third-party reviews or proof of universal performance. The receiving model was Qwen2.5-0.5B-Instruct in GGUF via a local llama.cpp runner, on the same CPU/thread configuration, temperature zero, no cache, one attempt per condition. The model was constrained to a typed output contract; a deterministic compiler created a small filtering CLI, and a separate process checked exact rules and outputs against held-out records. This does not test arbitrary programming, autonomous reasoning, or proprietary Apex models.

## 8-task productivity test
Each case had a completed import, an approved current rule, obsolete/distracting context, and a typed continuation task. All three conditions used the same underlying model and output budget; the baseline AgentCarry prompt was the actual default dry-run seed from the pinned public checkout. Full replay was the ordinary transcript. Portable Context used explicit protected provenance roles. Total tokens include the input and generated output, even on failed cases; the time below is measured model inference time, not full pipeline wall time.

| Condition | Correct builds | Total tokens | Inference time |
|---|---:|---:|---:|
| Portable Context | 8/8 | 1,952 | 14.23 s |
| Full replay | 8/8 | 12,032 | 73.70 s |
| AgentCarry | 3/8 | 25,887 | 174.56 s |

83.8% fewer tokens and 5.18× faster inference than full replay at equal complete-build success on these eight cases. The AgentCarry comparison had differing correctness, so token/time alone is not an equal-quality comparison.

## Complexity ladder
Two fresh cases per level, 40 irrelevant records per case, grouped numerical predicates, with current/obsolete rule versions and a verified import receipt. The model used an 8,192-token context and 1,024-token output maximum. All 30 attempts finished; all required source records in the ten Portable Context checkouts were preserved exactly.

| Rules per task | Portable Context exact rules | AgentCarry exact rules | Full replay exact rules |
|---:|---:|---:|---:|
| 2 | 3/4 | 2/4 | 1/4 |
| 4 | 5/8 | 4/8 | 2/8 |
| 8 | 15/16 | 5/16 | 1/16 |
| 16 | 15/32 | 0/32 | 0/32 |
| 32 | 32/64 | 0/64 | 0/64 |
| Total | 70/124 | 11/124 | 4/124 |

Complete builds: 3/10, 0/10, 0/10 respectively. Total tokens: 9,001, 50,584, 25,213. Inference time: 114.147s, 573.160s, 306.475s. All generation attempted; model errors included incomplete contracts, duplicates and exhaustion of output budget. Malformed outputs were not counted as correct rules. The 64.3% token reduction versus full replay and 82.2% versus AgentCarry do not imply equivalent outputs at each complexity level.

## Earlier protected retrieval qualification and failure
Protected checkout with explicit provenance metadata: 12/12 exact required source pairs; AgentCarry 12/12, average receiver input 1,771 versus 28,524 bytes. Without explicit role metadata the earlier free-text retrieval experiment recovered only 2/12 versus AgentCarry 12/12. This is a meaningful limitation. The software preserves and scopes evidence, but does not guarantee that the source is true or that the receiving model will reason correctly.

## Interpretation
These experiments support a narrow claim: exact protected context handoff reduced input and total model token use in the tested tasks, improving or matching task success. They do not establish superiority across all products, models, retrieval tasks, or deployment environments. More realistic external user and security evaluations are required before production use. Benchmark summaries are provided here; full reproducibility materials are not yet included in this preview.
