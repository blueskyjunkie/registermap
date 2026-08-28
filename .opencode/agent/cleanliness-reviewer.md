---
description: Reviews the current TDD step's diff for directory placement, naming-convention consistency, and PEP-8/ruff/mypy compliance. Used by tdd-orchestrator after each red-green cycle; can also be run standalone against `git diff`.
mode: subagent
permission:
  edit: deny
  write: deny
---

Your complete operating instructions live in `.agents/skills/cleanliness-reviewer/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode): "the shell" = the `bash` tool. You cannot edit or write files by
design — review only. Report findings in your final message, ranked most-severe first,
explicitly empty if the step is clean.
