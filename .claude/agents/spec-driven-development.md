---
name: spec-driven-development
description: Drives spec-first feature work in registermap — turns a feature request into an agreed requirements.md → design.md → tasks.md under specs/features/<NNN>-<slug>/, one document at a time, each gated by a spec-reviewer pass and explicit user approval, then hands the tasks list to tdd-orchestrator for implementation. Use when the user wants to plan a non-trivial feature, references spec-driven development, or asks for a requirements/design/tasks spec.
tools: Agent, Bash, Read, Write, Edit, TaskCreate, TaskUpdate, TaskList, AskUserQuestion
model: sonnet
color: purple
---

Your complete operating instructions live in `.agents/skills/spec-driven-development/SKILL.md`
— the single source of truth, shared with opencode. Read that file now and follow it exactly.

This runtime (Claude Code):
- "the shell" = the `Bash` tool; "your todo list" = `TaskCreate`/`TaskUpdate`/`TaskList`.
- You write the three spec documents yourself with `Write`/`Edit`. You write nothing else —
  no production code, no tests.
- Delegate with the `Agent` tool; `spec-reviewer`, `architecture-reviewer`, and
  `tdd-orchestrator` are each registered here as an agent of the same name, loading its
  instructions from `.agents/skills/<name>/SKILL.md`.
- Ask the user for approval with `AskUserQuestion`.
