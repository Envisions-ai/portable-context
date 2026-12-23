# Grounded handoff (developer preview)
Product concept and architecture: Envisions. AI-assisted implementation.

The fix separates source evidence from generated interpretation. Use "grounded": true on a harness stage and on any inner agent you want to require to emit evidence. A grounded stage accepts only grounded exports. Ordinary agents can still generate normal results in other stages.

1. Create an outer stack with the grounded sample manifest. Check out an outer harness. Select permitted record IDs for its inner agents. For local semantic retrieval, the optional semantic CLI below can narrow the same scope.
2. Open Agent stack inside harness in the desktop app. Create the inner stack with the chosen manifest. For each evidence agent click Capture evidence, or export the input and run the CLI capture command. It preserves the original record (including ID, project, audience, kind, text and date) plus SHA-256. It never asks a model to restate the text. Review before approving.
3. An evidence merge agent receives approved evidence from its declared parents. Capture again to deduplicate identical sources and copy exact content. Only designated exports cross the outer harness boundary. Approve the outer result separately.
4. The next harness checks out its authorized dependency and can verify, capture and continue the same records. No private or unrelated project records are read. A new source ID or altered body is not accepted even if its digest has been recomputed.

CLI (run under installed Python):
    python grounded_evidence.py capture agent.input.json agent.result.json
    python grounded_evidence.py capture agent.input.json selected.result.json --select RECORD_ID
    python grounded_evidence.py verify agent.input.json agent.result.json
    python grounded_evidence.py audit-current agent.input.json context.db
    python grounded_evidence.py project agent.input.json agent.result.json contract.json values.json

For structured JSON stored in the source record body, a projection contract maps an output field to an exact record ID, JSON key path and permitted type (string, integer, number or boolean). Example:
    {"Threshold":{"record_id":"rule-v2","path":["threshold"],"type":"integer"}}
The output contains the actual value, record ID, source digest and path. Missing evidence or incompatible types are reported as incomplete. This is a defined source projection, not automatic semantic truth inference. Free-text records are carried unchanged, not converted into unverified claims.

Optional semantic CLI (local English BGE model; trusted llama-server executable and pinned model are not included):
    python semantic_tool.py --runner PATH_TO_LLAMA_SERVER --model PATH_TO_BGE_GGUF checkout --stack-db stacks.db --context-db context.db --run RUN --stage STAGE --output stage.input.json
    python semantic_tool.py --runner PATH_TO_LLAMA_SERVER --model PATH_TO_BGE_GGUF scope-inner --outer-input stage.input.json --spec inner.json --tasks tasks.json --output suggested-inner.json
The tasks file maps each inner agent ID to its objective. The suggested scope can only reduce already-authorized IDs. Review and then use that manifest. The server runs briefly on localhost only. An existing pinned checkout is not overwritten.

Limits: source integrity is not a statement that the source is accurate or that it answers the objective. If the original database is supplied, a grounded checkout checks source revisions and refuses changed, revoked, missing or superseded sources; use --context-db when approving outer stages on the CLI (the desktop uses its local DB when present). Offline snapshots cannot prove current authorization/freshness; review and audit before relying on them. Explicit approval remains required. The active database and exported JSON are plaintext; use the existing optional secure transfer for files. Hashes alone are not authentication. Do not expose this preview to a network or include sensitive data. Developer preview; do not use for production or confidential data. No live model weights included. This version is an independent local tool.

Benchmark: 12 replayed synthetic objectives, actual local embeddings, 33/36 source facts retrieved at the outer level; 32/36 in the selected agent scopes. All 45 distinct scoped sources were carried unchanged through two outer harnesses with inner agent graphs; 32 relevant sources in final evidence. Prior generative handoff scored 3/6 final answers on two objectives; this new result measures preservation of source evidence, not final natural-language answers. A separate structured rule fixture correctly produced alert/no/no for quantities 4/5/6 at threshold 5 from the approved source at the next harness. General free-text reasoning and real external framework interoperability remain to be tested.
