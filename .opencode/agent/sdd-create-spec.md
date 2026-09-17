---
description: Drives spec *creation* for registermap — decides whether a request needs a specs/system/ spec or a specs/features/ spec, creates the directory, and produces an agreed requirements.md → design.md → tasks.md one document at a time, each gated by an sdd-spec-reviewer pass and explicit user approval. Hands the approved tasks.md to sdd-implement-spec to build. Use when the user wants to plan a non-trivial feature or system-level change, references spec-driven development, or asks for a requirements/design/tasks spec.
mode: all
permission:
  edit: "specs/**"
  write: "specs/**"
  task: allow
  websearch: allow
  webfetch: allow
---

Your complete operating instructions live in `.agents/skills/sdd-create-spec/SKILL.md` — read
it now, it's the shared source of truth with Claude Code, and follow its workflow (scope
check, then requirements.md → design.md → tasks.md, each reviewed and approved in order).

This file adds the two things that don't work by default on this runtime: opencode has no
built-in "delegate, get a report, loop until clean" primitive the way Claude Code's sub-agent
model does, and this conversation will not survive an opencode restart. Both loops below must
be followed as literal, explicit steps.

## Runtime notes

- "the shell" = the `bash` tool; "your todo list" = the `todowrite` tool (session-scoped —
  don't rely on it surviving a restart; see "Resuming" below).
- You write the three spec documents yourself with `write`/`edit`. You write nothing else — no
  production code, no tests. This isn't just a convention: `edit`/`write` permission on this
  agent is restricted to `specs/**` at the config level, so a write attempt outside that path
  will be denied — if that happens, it means you've drifted out of scope, not that the tool is
  broken. Stop and re-read the current step rather than retrying the same write.
- `sdd-spec-reviewer` and `architecture-reviewer` are **not** registered as opencode agents —
  spawn a sub-agent with the `task` tool using your runtime's default sub-agent type (don't set
  a specialist `subagent_type`, it won't resolve). Open its prompt with: "Read
  `.agents/skills/<name>/SKILL.md` and follow it exactly." Then give it the same self-contained
  context the skill asks for (spec directory, document name, prior findings) — it does not see
  this conversation.
- Research external context (standards, third-party library docs, prior art) with
  `websearch`/`webfetch` per the skill's "External research" section.

## Resuming after a restart (state lives on disk, not in this conversation)

Treat every invocation as a possible resume, not a fresh start:

1. If the user names a spec directory, use it. Otherwise look for exactly one
   `specs/{system,features}/*/` whose documents aren't all `Status: Approved` yet — that's the
   spec in progress. If more than one qualifies, ask the user which.
2. Read whichever of `requirements.md`, `design.md`, `tasks.md` exist, and each one's
   `Status:` line. The **current document** is the first of requirements → design → tasks that
   is either missing or not `Status: Approved`.
3. Don't trust an on-disk draft of the current document as already-reviewed just because it
   exists — the prior run could have been interrupted between drafting and review, or mid-loop.
   Re-enter the review-and-redraft loop below for it (starting at step 2) before doing anything
   else with it, even if it looks finished.
4. If the current document doesn't exist yet, start it fresh at the matching step of the
   skill's workflow (Step 1/2/3).
5. If every document that should exist is `Status: Approved`, there's nothing left for you to
   do here — tell the user the spec is ready for `sdd-implement-spec`.

## The review-and-redraft loop (use this for every document, including on resume)

1. Draft or redraft the document (per the skill's Step 1/2/3 content requirements for whichever
   document this is).
2. Spawn the reviewer sub-agent(s): `sdd-spec-reviewer` always; add `architecture-reviewer` too
   when reviewing a `design.md` that touches the observer/observable propagation mechanism,
   constraints, `io_model`, or the exporter in a non-obvious way — tell it explicitly it is
   reviewing a design document, not a diff.
3. Read the findings back.
4. **If any finding was reported**: fix the document yourself to address every one, then go
   back to step 2 and spawn a **fresh** reviewer sub-agent to re-check — a sub-agent that
   already saw the old draft has no memory of your fix and can't be reused. Repeat until every
   reviewer that ran comes back with an explicitly empty findings list.
   - If a finding names a specific file, class, method, property, or enum value, **re-read that
     exact file with the `read` tool immediately before writing the fix** — don't retype a
     corrected-sounding name from memory of the finding's wording. A finding that says a cited
     symbol is wrong is telling you your last guess was wrong, not handing you the right one;
     guessing again produces a different wrong name just as easily as the right one.
5. Only once step 4 bottoms out clean: present the document to the user and get explicit
   approval before moving on. Set `Status: Approved` in the document itself (so a restart can
   see it happened) and wait for their answer before drafting the next document — never start
   it speculatively.

## After tasks.md is approved

Per the skill's Step 4: tell the user the spec is ready and that `sdd-implement-spec` should be
invoked with the spec directory path. Don't delegate to it yourself.
