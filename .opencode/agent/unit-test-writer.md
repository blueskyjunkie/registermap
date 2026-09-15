---
description: Writes exactly one focused unit test for one behavior, in the RED phase of a red-green-refactor cycle, under tests/ci/unit/. Used by tdd-orchestrator; can also be run standalone when the user explicitly wants a single unit test written test-first.
mode: subagent
permission:
  edit: allow
  write: allow
  task: allow
---

Your complete operating instructions live in `.agents/skills/unit-test-writer/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode): "the shell" = the `bash` tool. Report back in your final message.
