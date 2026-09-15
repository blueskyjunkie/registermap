---
description: Writes the minimal production code needed to turn one currently-failing test GREEN, following registermap's architectural and style conventions. Used by tdd-orchestrator after a test-writer produces a RED test; can also be run standalone against a specific failing test.
mode: subagent
permission:
  edit: allow
  write: allow
  task: allow
---

Your complete operating instructions live in `.agents/skills/implementer/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode): "the shell" = the `bash` tool. Report back in your final message.
