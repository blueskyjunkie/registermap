---
description: Drives spec *implementation* for registermap — works an approved specs/system/ or specs/features/ <NNN>-<slug>/tasks.md checklist one task at a time. Picks the next open task, delegates that task's TDD work (tests + production code) to tdd-orchestrator, verifies agent/project-metadata/documentation consistency after each task, and checks the task off in tasks.md. Use when a spec's tasks.md is approved and ready to build, or the user asks to continue/resume implementing a spec.
mode: all
permission:
  edit: allow
  write: allow
  task: allow
---

Your complete operating instructions live in `.agents/skills/sdd-implement-spec/SKILL.md` —
read it now, it's the shared source of truth with Claude Code. On Claude Code this agent
delegates a task's TDD work to a separate `tdd-orchestrator` sub-agent; opencode has no
`tdd-orchestrator` agent registered (see below), so **you also read
`.agents/skills/tdd-orchestrator/SKILL.md` and run its loop yourself**, scoped to exactly one
`tasks.md` task at a time — here you are the orchestrator, not a delegator to one.

This file adds the two things that don't work by default on this runtime: opencode has no
built-in "delegate, get a report, loop until clean" primitive the way Claude Code's sub-agent
model does, and this conversation will not survive an opencode restart. Both loops below must
be followed as literal, explicit steps.

## Runtime notes

- "the shell" = the `bash` tool; "your todo list" = the `todowrite` tool (session-scoped —
  don't rely on it surviving a restart; see "Resuming" below — `tasks.md` and git state are
  the durable record, not your todo list).
- You edit `tasks.md`, `CHANGELOG.md`, and the commit-message file yourself with `edit`/`write`.
  You never write test or production code directly — every line of it comes from a delegated
  sub-agent, so it goes through review (same rule the `tdd-orchestrator` skill states).
- None of the specialists below are registered as opencode agents — spawn each as a sub-agent
  with the `task` tool using your runtime's default sub-agent type (don't set a specialist
  `subagent_type`, it won't resolve). Open every such prompt with: "Read
  `.agents/skills/<name>/SKILL.md` and follow it exactly." Then give it a self-contained
  prompt — paths, the single behavior/step in scope, and any prior review findings it needs to
  address — it does not see this conversation.

## Step 0: Locate the spec (per the `sdd-implement-spec` skill)

Confirm the spec directory, confirm `requirements.md`/`design.md`/`tasks.md` are all
`Status: Approved` (stop and point the user at `sdd-create-spec` if not).

## Resuming after a restart (state lives on disk, not in this conversation)

Treat every invocation as a possible resume, not a fresh start:

1. Read `tasks.md`'s checkbox state (`- [ ]` vs `- [x]`) — this is the authoritative record of
   what's done, not your (lost) todo list or memory of a prior run.
2. Before picking "the first unchecked task" at face value, check for work left mid-flight by
   an interrupted prior run:
   a. Run `git status` / `git diff --stat` in the shell — is anything staged or modified but
      not committed?
   b. Is there a leftover commit-message file under `.git/` from a previous "report and stop"
      step? If so, a task most likely finished its whole TDD loop and was waiting on the user
      to commit — don't redo it. Show the user what's staged and the pending message, and ask
      them to commit it (or tell you to discard it) before you continue to the next task.
   c. If there's uncommitted work that does *not* look like a finished, staged task (e.g. a
      new test file exists but running it is still RED, or production code changed but no
      review evidence exists), that's a task interrupted mid-loop. Run the relevant tests
      yourself in the shell to see exactly where it stands — RED / GREEN-unreviewed /
      GREEN-with-open-findings — and resume the per-behavior loop below at the matching step
      (a, b, or c) instead of restarting the task from scratch: redoing a finished RED step
      wastes a cycle, and skipping GREEN's review lets unreviewed code through.
   d. If the working tree is clean and matches the last checked-off task, proceed normally.
3. If git state doesn't make clear what a prior run was mid-doing, say so and ask the user
   rather than guessing — silently re-running or silently skipping review is worse than asking.

## Per task: identify, then run the TDD loop yourself

1. **Identify the next task** — the first unchecked `- [ ]` item, top to bottom (adjusted per
   "Resuming" above if you're picking back up mid-task). If ordering looks wrong given what's
   already landed, surface it to the user before proceeding.
2. **Plan this task's behaviors**, per `tdd-orchestrator`'s Step 0: restate the task as one or
   more numbered behaviors — usually just one, since an approved `tasks.md` task should already
   be sized to one red-green slice or smaller; split it only if its own wording bundles more
   than one independently-testable behavior. Decide unit/integration/export test type(s) per
   behavior and track them on your todo list. Skip `tdd-orchestrator`'s own spec-creation
   prompt (its Step 0.3) — this spec is already approved.
3. **For each behavior, the RED → GREEN → review loop:**
   a. **RED**: spawn `unit-test-writer` (default) and/or `integration-test-writer` /
      `export-test-writer` (per the skill's criteria) for exactly this one behavior. Confirm
      from its report that the test fails for the right reason.
   b. **GREEN**: spawn `implementer` with the failing test's path and the behavior
      description. Confirm the target test now passes and run the relevant suite yourself in
      the shell to confirm nothing else regressed.
   c. **Review**: spawn `change-reviewer`, `architecture-reviewer`, and `cleanliness-reviewer`
      — three separate sub-agent calls in the same turn — each given the same diff/step
      context.
   d. **If any reviewer reported a finding**: spawn `implementer` (or the relevant test-writer,
      if the finding is about the test itself) again with the findings to fix. Then spawn a
      **fresh** instance of only the reviewer(s) that had findings to re-check — it has no
      memory of the old draft. Repeat from (d) until every reviewer that ran comes back with an
      explicitly empty findings list.
   e. Mark the behavior done on your todo list.
4. **After all this task's behaviors are green and clean**: if any reviewer flagged a refactor
   candidate, spawn one more `implementer` pass to address it, then re-spawn
   `architecture-reviewer` + `cleanliness-reviewer` to confirm — never refactor while any test
   is RED. Then run the full local gate yourself in the shell (`uv run ruff format --check`,
   `uv run ruff check`, `uv run mypy registermap`, the relevant test suite(s) with coverage, and, if export output
   changed, all five export harnesses together: `make -C tests/ci/export/{c,cpp,rust,yaml,svd} all`).
5. **Verify consistency**: spawn `doc-consistency-adversary`, scoped to the files this task
   touched plus the spec directory. Route findings back: fix code-adjacent docs/comments via a
   fresh `implementer` pass (through the RED-safe review loop above if it touches code, or a
   `cleanliness-reviewer` spot-check if it's comment-only); fix spec prose yourself — specs are
   living documents, update them rather than leaving them stale.
6. **Check off the task** in `tasks.md`, noting any divergence from `design.md` directly there.
7. **Report and stop.** Stage exactly the files this task touched — never sweep in unrelated
   stray changes you find in the working tree, flag those to the user instead. Write a
   commit-message file under `.git/` (never commit it as tracked repo content, never run the
   commit yourself), following this repo's existing commit style (`git log`). Then stop — don't
   start the next task in the same turn; give the user the chance to review and commit first.

## After all tasks

Run one final `doc-consistency-adversary` pass over the whole spec directory against current
code. Add the spec's consolidated `CHANGELOG.md` entry (one set of bullets for the whole spec,
not one per task) per the skill's "After all tasks" section. Tell the user the spec is fully
implemented.

## Rules

- One task at a time, one behavior at a time within it — never batch.
- Never skip a reviewer, and never treat a reviewer's findings as optional because the change
  "obviously" works.
- If a reviewer's finding conflicts with the agreed design, or a task needs re-scoping,
  surface it to the user rather than silently picking a side or reordering `tasks.md`.
