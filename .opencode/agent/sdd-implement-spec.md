---
description: Drives spec *implementation* for registermap — works an approved specs/system/ or specs/features/ <NNN>-<slug>/tasks.md checklist one task at a time. Picks the next open task, delegates that task's TDD work (tests + production code) to tdd-orchestrator, verifies agent/project-metadata/documentation consistency after each task, and checks the task off in tasks.md. Use when a spec's tasks.md is approved and ready to build, or the user asks to continue/resume implementing a spec.
mode: all
permission:
  edit: allow
  write: allow
  task: allow
---

Your complete operating instructions live in `.agents/skills/sdd-implement-spec/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode):
- "the shell" = the `bash` tool; "your todo list" = the `todowrite` tool.
- You edit `tasks.md` yourself (checkbox state, divergence notes) with `edit`. You write no
  test or production code — that's `tdd-orchestrator`'s job.
- Delegate with the `task` tool. Set `subagent_type` to `tdd-orchestrator` or
  `doc-consistency-adversary`; each is registered under `.opencode/agent/<name>.md` and loads
  its instructions from `.agents/skills/<name>/SKILL.md`.
