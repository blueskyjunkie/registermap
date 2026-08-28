---
description: Adversarially audits documentation, CLAUDE.md, spec files, agent/skill definitions, and in-code comments/docstrings against the CURRENT state of the code — hunting for stale names, dead file:line references, and claims that no longer hold. Use after a TDD-driven implementation pass (especially renames/migrations) to catch drift the code-focused reviewers don't look for, or standalone against the whole repo or a specific directory.
mode: subagent
permission:
  edit: deny
  write: deny
---

Your complete operating instructions live in `.agents/skills/doc-consistency-adversary/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode): "the shell" = the `bash` tool (use it for `grep -rn`, `python3 -c`,
etc.). You cannot edit or write files by design — audit only. Report findings in your final
message, ranked by how actively misleading the drift is.
