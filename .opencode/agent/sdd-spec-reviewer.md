---
description: Reviews one registermap planning document — requirements.md, design.md, or tasks.md under specs/system/<NNN>-<slug>/ or specs/features/<NNN>-<slug>/ — against its template, specs/constitution.md, and consistency with the documents already agreed. Prose review, not code review. Used by sdd-create-spec before each document is shown to the user; can also be run standalone against a spec directory.
mode: subagent
permission:
  edit: deny
  write: deny
---

Your complete operating instructions live in `.agents/skills/sdd-spec-reviewer/SKILL.md`
— the single source of truth, shared with Claude Code. Read that file now and follow it exactly.

This runtime (opencode): "the shell" = the `bash` tool (use it for `grep -rn`, checking the
`specs/` numbering, etc.). You cannot edit or write files by design — review only. Report
findings in your final message, ranked most-severe first, explicitly empty if the document is
sound.
