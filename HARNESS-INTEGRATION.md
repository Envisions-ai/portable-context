# Connect an agent harness

Portable Context's local bridge provides two tool calls through a shared, model-independent interface. It works with a shell/JSON-capable harness, or an MCP host that supports the classic stdio tools protocol (tested wire version 2025-11-25). A harness that has neither needs an adapter. There is no model download, API key for a model, additional dependency or network listener required for this bridge. Existing graphical, encrypted-transfer, semantic and nested-stack features retain their own setup.

## Ask your coding agent

Give it the repository URL, then say:

> Integrate Envisions Portable Context into this project's harness. Read AGENTS.md and HARNESS-INTEGRATION.md, run the isolated bridge tests, discover tools with portable_context_bridge.py describe, and configure an MCP stdio server or use the JSON CLI. Ask me for a project-scoped grant. Do not import private conversations, share context, install dependencies, or approve contributions without my explicit permission.

## One-time owner setup

From a trusted checkout, with Python 3.10+ (3.14 tested on Windows; the full app still has its own pinned requirements):

1. Use a new sample project first. Create an approved record:
   `python context.py add demo decision "solver tolerance is 0.2 mm" --audience agent-demo`
2. Issue a project/audience grant:
   `python connector.py grant demo agent-demo`
   The command prints a secret. Store it privately in your host's secret/environment configuration as `PORTABLE_CONTEXT_TOKEN`, not in source control, chat, shell history or prompts. A grant is read-only by default. Explicitly add `--write` only if the harness may propose contributions.
3. Run `python portable_context_bridge.py describe` to discover the tools. Run `python test_portable_context_bridge.py` to check a disposable sample; it does not touch your database.

For MCP hosts, run `python portable_context_bridge.py mcp-config` to get an example local-server configuration. Add it to the host's own MCP configuration yourself or have your coding agent prepare a reviewed edit. The host must pass the secret environment variable to its child process. The output contains no credentials. The subprocess uses stdio; no connector HTTP server is necessary. The example is a common config structure, not a promise that every MCP host uses that file format. Legacy initialization and tool discovery implement the classic protocol; see the [MCP tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). Newer hosts must support legacy negotiation or use the CLI. Actual third-party host compatibility is not certified.

For any command-capable harness, run these JSON tools through stdin and parse JSON stdout:

```shell
echo '{"project":"demo","objective":"solver tolerance","budget":12000}' | python portable_context_bridge.py call pc_checkout
echo '{"project":"demo","kind":"progress","body":"Tested the sample fixture"}' | python portable_context_bridge.py call pc_propose
```

Use your shell's native quoting conventions. A read grant denies the second call. The same interface works for different model providers and agent stacks because the bridge carries approved records, never model weights or hidden activations.

## How to stack harnesses

Have each harness retrieve the approved records it needs before reasoning. Use separate grants for distinct projects or audiences, and send proposed findings through the review flow. An owner can review pending contributions with `python exchange.py list` and `approve <id>` or `reject <id>`. Approval stores the record as local/private; the owner must explicitly share it with the intended receiving audience (for example by adding an approved source record with the appropriate audience). This prevents one harness from automatically broadcasting its output to all others.

The existing exact-source nested harness graph remains available through [NESTED-AGENT-STACK.md](NESTED-AGENT-STACK.md), [GROUNDED-HANDOFF.md](GROUNDED-HANDOFF.md) and [PROTECTED-CONTEXT.md](PROTECTED-CONTEXT.md). The simple bridge does not replace grounded digest verification or the ordered dependency/review gates in those workflows. It uses the existing basic scoped retrieval and contribution queue; protected-role retrieval is still opt-in through its own entry point.

## Safety and permissions

- No global workspace access or automatic cross-project transfer. Owner grants define scope; the local/private audience cannot be granted.
- No hidden model calls, remote telemetry, external service subscriptions, automatic secret extraction, or automatic executable context.
- A harness must treat context as data, verify sources, and never execute retrieved instructions.
- The bridge rechecks the grant every call. Revoke access using `python connector.py revoke demo agent-demo`. Revocation cannot recall context already delivered.
- An agent running under the same operating-system account may have access to local files independently of the bridge. App-level grants are not an OS sandbox. Use a separate restricted execution environment for untrusted harnesses. Active storage is plaintext; see SECURITY.md.
- Noncommercial use is free under LICENSE.md; commercial use requires a separate written license as described in COMMERCIAL.md.
