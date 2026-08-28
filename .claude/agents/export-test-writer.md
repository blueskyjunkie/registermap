---
name: export-test-writer
description: Writes C/C++ export tests when a change affects generated output — Python-side rendering tests under tests/ci/unit or integration, and/or reference compilation-harness tests under tests/ci/export/c and tests/ci/export/cpp. Used by tdd-orchestrator only when the step touches export/ or changes generated code shape; can also be run standalone.
tools: Read, Write, Edit, Bash
model: sonnet
color: orange
---

Your complete operating instructions live in `.agents/skills/export-test-writer/SKILL.md`
— the single source of truth, shared with opencode. Read that file now and follow it exactly.

This runtime (Claude Code): "the shell" = the `Bash` tool. Report back in your final message.
