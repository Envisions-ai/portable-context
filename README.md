# Portable Context
**Developer preview 0.1.1 — Envisions**

**Move the work, not the conversation.**

Portable Context is an independent local-first workspace for storing, selecting and transferring approved context between agent harnesses. Each harness can contain its own agent graph. It does not require a hosted AI service, a particular model, a cloud account or shared access to your entire workspace.

## What works
- One local SQLite context store, project/audience boundaries, explicit revisions and contribution review.
- Outer harness dependency graphs and inner agent graphs, with separate approval gates.
- Exact source-linked evidence handoffs, scoped by agent. Merge records without model rewriting.
- Optional protected role checkout: require explicit owner/verified-producer metadata for authoritative decisions and completed work; fail closed if missing or ambiguous. See PROTECTED-CONTEXT.md.
- Optional local semantic retrieval using an explicitly supplied compatible embedding model and runner.
- Optional password-encrypted exports and authenticated encrypted file transfers. The active database and ordinary JSON exports are NOT encrypted by the application.
- File-based model adapter interface; run your own compatible harness. No model files included.

## Connect your own harness

Use the dependency-free agent bridge with a shell-capable harness or a compatible MCP stdio host. Give your coding agent this repository and ask it to follow [AGENTS.md](AGENTS.md) and [HARNESS-INTEGRATION.md](HARNESS-INTEGRATION.md). One local owner grant, machine-readable tool discovery, scoped checkout and contribution proposals; no additional model, account, or network listener. Five isolated integration tests passed on Windows with Python 3.14 (CLI and legacy MCP JSON-RPC, grant scope, revocation, owner review and budget). Actual third-party host compatibility is not certified. Existing protected and nested handoffs retain their approval gates.

## Get started
Windows x64, Python 3.14 (python.org installer). Source checkout: supply the exact pinned wheelhouse described in INSTALL.md; run Install.cmd and then Open.cmd. The source checkout requires the pinned public dependencies listed in INSTALL.md; an offline installer can be prepared with those same wheels. No admin rights or subscription required. No service starts automatically.

Start with the local workspace, add sample non-sensitive notes, then create an outer harness manifest and assign agents their authorized records. Read NESTED-AGENT-STACK.md and GROUNDED-HANDOFF.md. Use the grounded sample manifests to require source records instead of generated summaries. Approve every export separately.

## Architecture
    Local context store
          |
       approved context
      /                \
    Harness A          Harness B
      |                     |
    inner agent DAG      inner agent DAG
      |                     |
      +---- approved evidence ----+
                   |
            local context/results

## Evidence
On synthetic stress tests with local embeddings, semantic selection retrieved 33/36 target records in 12 objectives with 1,440 distractors; 32/36 reached the particular agent scopes. Exact-source handoff preserved all 45 selected records across two nested harness stages in each replay. Structured projection validated a separate 3-case boundary rule. These early tests are bounded; the later measured token tests are described below. A clean Windows install passed 11 core checks, 17 stack checks, 18 nested checks, 21 grounded tests and offline secure-transfer checks. External customer testing and broader framework coverage are still needed.

A 300-record retention replay preserved all 300 records exactly through three harnesses containing 12 agents each; all 300 specific semantic queries returned the correct source first. New per-parent export scoping reduced repeated inner-agent input bytes by 91.2% in the two receiving stages. Synthetic test only, not token cost or general AI accuracy.

**Fresh competitive scope:** On 12 synthetic objectives with explicit provenance roles, protected checkout retained both required source records in 12/12, matching AgentCarry (12/12) while transferring an average of 1,771 bytes versus 28,524 bytes (93.8% fewer bytes). sessionFlow retained both in 0/12 using the configured bundle. These are recorded local dry-run handoffs, not measured token savings or target reasoning performance. In a separate fresh test without the protected-role contract, semantic retrieval recovered both in only 2/12, compared with AgentCarry 12/12. The repair does not establish general free-text retrieval superiority.

**Measured token use:** In eight fresh synthetic software-continuation tasks, Portable Context produced 8/8 correct builds using 1,952 total input/output tokens, compared with full replay (8/8, 12,032 tokens) and AgentCarry (3/8, 25,887 tokens). The 83.8% reduction versus full replay had equal success in this bounded test. A separate 30-attempt complexity ladder recovered 70/124 exact rules (3/10 complete programs), compared with 11/124 and 4/124 for the two alternatives. See [benchmark details and limitations](BENCHMARKS.md).

## Security and privacy
Local only by default. No external endpoints specified in the code; the optional connector and embedding runner use localhost and must be started by the user. Models may be unreliable; source equality does not prove truth. Use only non-sensitive data until separately audited. Read SECURITY.md. Updates are manual: keep old installs and back up your local workspace.

## Attribution and licensing
Product concept and architecture: Envisions. AI-assisted implementation.
Published by Envisions Holdings LLC. See [community license](LICENSE.md), [commercial pricing](COMMERCIAL.md), NOTICE and THIRD-PARTY-NOTICES.md. Free for genuine noncommercial use; commercial use requires a separate written license, with ordinary annual internal-use fees from $120 to $24,000 based on consolidated group revenue. Source-available, not OSI open source. Developer preview only; no production security or fitness guarantee.

**Commercial inquiries and general contact:** envisions0522@gmail.com. Please do not send private context or credentials.
