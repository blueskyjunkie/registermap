---
description: Writes exactly one whole-register-map integration test — YAML load/save round-trip, exporter end-to-end, or cross-element/constraint interaction — under tests/ci/integration/. Used by tdd-orchestrator; can also be run standalone when the user explicitly wants a single integration test written test-first.
mode: subagent
permission:
  edit: allow
  write: allow
  task: allow
---

Your complete operating instructions live in `.agents/skills/integration-test-writer/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode): "the shell" = the `bash` tool. Report back in your final message.
