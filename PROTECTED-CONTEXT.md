# Protected context (optional, research candidate)

Semantic similarity can miss a required approval or previously completed task, even when source hashes are preserved. For workflows where the owner or a verified producer records a single authoritative item for each required role, declare those roles before checkout. The tool refuses a missing, duplicate, superseded, wrong-scope, or over-budget required item. It does not infer approval from free text, and metadata is not proof that an asserted fact is true. Do not accept untrusted tags as approvals.

Use the standard context CLI to add owner-reviewed records with explicit kind values (for example approved-decision and verified-completion) in the intended project and non-local audience. Create a stack with grounded:true on the intended stage. Then:

    python protected_tool.py --stack-db stacks.db --context-db context.db --run RUN --stage STAGE --require-role approved-decision --require-role verified-completion --output stage.input.json

The source role is independent of the underlying domain; use your own role names. Use a new run rather than overwriting a pinned checkout. Source revisions and project/audience checks remain in force. The CLI returns only required content; the existing optional semantic path is unchanged.
