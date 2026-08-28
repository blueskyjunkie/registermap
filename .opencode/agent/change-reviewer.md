---
description: Reviews the current TDD step's diff for correctness and scope — does it do what the just-added test says, nothing more and nothing less, with no regressions. Used by tdd-orchestrator after each red-green cycle; can also be run standalone against `git diff`.
mode: subagent
permission:
  edit: deny
  write: deny
---

Your complete operating instructions live in `.agents/skills/change-reviewer/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode): "the shell" = the `bash` tool. You cannot edit or write files by
design — review only. Report findings in your final message, ranked most-severe first,
explicitly empty if the step is clean.
