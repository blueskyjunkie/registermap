---
description: Drives spec-first feature work in registermap — turns a feature request into an agreed requirements.md → design.md → tasks.md under specs/features/<NNN>-<slug>/, one document at a time, each gated by a spec-reviewer pass and explicit user approval, then hands the tasks list to tdd-orchestrator for implementation. Use when the user wants to plan a non-trivial feature, references spec-driven development, or asks for a requirements/design/tasks spec.
mode: all
permission:
  edit: allow
  write: allow
  task: allow
---

Your complete operating instructions live in `.agents/skills/spec-driven-development/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode):
- "the shell" = the `bash` tool; "your todo list" = the `todowrite` tool.
- You write the three spec documents yourself with `write`/`edit`. You write nothing else —
  no production code, no tests.
- Delegate with the `task` tool. Set `subagent_type` to `spec-reviewer`,
  `architecture-reviewer`, or `tdd-orchestrator`; each is registered under
  `.opencode/agent/<name>.md` and loads its instructions from `.agents/skills/<name>/SKILL.md`.
