# AI chat history

Every AI session used on this kata, exactly as the tool saved it. These are not summaries or conversions.

**Tool:** [Claude Code](https://claude.com/claude-code) (the Claude desktop app's Code tab), with the Claude Opus model.
Claude Code stores each session as a `.jsonl` file: one JSON object per message, tool call or tool result,
in order.

| File | Session |
|---|---|
| `claude-code/7584a067-….jsonl` | Opening design discussion: reading the brief, choosing the stack, seat locking with Redis, and the project rules written to CLAUDE.md |
| `claude-code/7584a067-….subagent.agent-a482….jsonl` | A subagent from that session that read the Hello Interview "Ticketmaster" system design breakdown |
| `claude-code/89b63974-….jsonl` | The same opening discussion, continued to the HLD and UML diagrams (docs/DESIGN.md) |
| `claude-code/ba0d3797-….jsonl` | The main build session: design, then every backend and frontend chunk test-first, AWS infrastructure and the first deploys |
| `claude-code/13afccb7-….jsonl` | Continuation of the main session: demo admin, OpenTofu stack, moving to a new AWS account, Caddy instead of CloudFront, GitHub Actions deploys, and this submission |
| `claude-code/6c26daf6-….jsonl` | The same session after it was rewound to an earlier point: README architecture diagrams, final submission checks |

Some sessions start with the same first messages: the tool saved a new file whenever a conversation
was resumed or rewound to an earlier point. Each file is kept whole.

Long sessions were sometimes auto-summarised by the tool to fit its context window. The summary
appears in the file as a message, and the messages before it stay in the same file.

## Redactions

The assessment allows only these redactions, and only these were made:
- a local-only test admin password and two throwaway smoke-test secrets, replaced with `[REDACTED-PASSWORD]` and `[REDACTED-SECRET]`;
- the author's email address, replaced with `[REDACTED-EMAIL]`;
- the Windows user folder in local file paths, replaced with `<user>`.

The demo admin login (`admin@example.com` / `Admin@12345`) is left as is: it's meant to be shared with reviewers.

`scripts/export_prompts.py` regenerates this folder from Claude Code's session store. It applies the
redactions listed in a git-ignored file, so the secrets never enter the repository.
