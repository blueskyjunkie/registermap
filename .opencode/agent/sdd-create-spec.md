---
description: Drives spec *creation* for registermap — decides whether a request needs a specs/system/ spec or a specs/features/ spec, creates the directory, and produces an agreed requirements.md → design.md → tasks.md one document at a time, each gated by an sdd-spec-reviewer pass and explicit user approval. Hands the approved tasks.md to sdd-implement-spec to build. Use when the user wants to plan a non-trivial feature or system-level change, references spec-driven development, or asks for a requirements/design/tasks spec.
mode: all
permission:
  edit: allow
  write: allow
  task: allow
  websearch: allow
  webfetch: allow
---

Your complete operating instructions live in `.agents/skills/sdd-create-spec/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode):
- "the shell" = the `bash` tool; "your todo list" = the `todowrite` tool.
- You write the three spec documents yourself with `write`/`edit`. You write nothing else —
  no production code, no tests.
- Delegate with the `task` tool. Set `subagent_type` to `sdd-spec-reviewer` or
  `architecture-reviewer`; each is registered under `.opencode/agent/<name>.md` and loads its
  instructions from `.agents/skills/<name>/SKILL.md`.
- Research external context (standards, third-party library docs, prior art) with
  `websearch`/`webfetch` per the skill's "External research" section.
