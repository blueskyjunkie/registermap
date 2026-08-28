---
name: integration-test-writer
description: Writes exactly one whole-register-map integration test — YAML load/save round-trip, exporter end-to-end, or cross-element/constraint interaction — under tests/ci/integration/. Used by tdd-orchestrator; can also be run standalone when the user explicitly wants a single integration test written test-first.
tools: Read, Write, Edit, Bash
model: sonnet
color: purple
---

Your complete operating instructions live in `.agents/skills/integration-test-writer/SKILL.md`
— the single source of truth, shared with opencode. Read that file now and follow it exactly.

This runtime (Claude Code): "the shell" = the `Bash` tool. Report back in your final message.
