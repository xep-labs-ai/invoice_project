# Claude project configuration bundle

Included files:

- `CLAUDE.md`
- `.claude/agents/test-runner.md`
- `.claude/settings.json`

Notes:

- `CLAUDE.md` tells Claude to inspect project structure first, ask only when something is genuinely unclear, then continue without repeated confirmations.
- The project subagent `test-runner` uses `haiku` for cheaper test execution and log triage.
- `.claude/settings.json` allows common local read/edit/test commands while still denying obvious sensitive or destructive operations.

Recommended repo locations:

- `CLAUDE.md` -> repository root
- `.claude/agents/test-runner.md` -> `.claude/agents/test-runner.md`
- `.claude/settings.json` -> `.claude/settings.json`
