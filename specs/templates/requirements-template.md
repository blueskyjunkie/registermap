# Requirements: <Feature Name>

Status: Draft | Reviewed | Approved
Author:
Date:
Related spec(s): <links to other specs/ directories this depends on or affects>

## Problem statement

What is broken, missing, or awkward today? Who hits this, and in what situation? Avoid
naming the solution here — describe the problem as it exists independent of any fix.

## Goals

Numbered, testable statements of what the feature must achieve.

1. ...
2. ...

## Non-goals

Things this feature explicitly will NOT do, especially anything a reader might otherwise
assume is in scope. Just as important as the goals.

1. ...

## User-facing behaviour

Describe the feature from the point of view of someone using the Python API, editing a YAML
register map, or running `export-map` — whichever surfaces apply. Include short before/after
examples where practical (see `docs/getting-started-using-python.rst` and
`docs/constraints.rst` for the style used elsewhere in this project).

## Functional requirements

Numbered and independently testable. Each should be phrased so it maps to one or more
acceptance criteria below, e.g.:

- FR-1: ...
- FR-2: ...

## Non-functional requirements

Performance, backward compatibility (see constitution.md §6 on YAML compatibility),
error-handling/validation behaviour, coverage expectations, etc. Only include what's actually
relevant — don't pad this section.

## Acceptance criteria

Concrete, checkable conditions that determine when this feature is done. Prefer
Given/When/Then or plain assertions in the style of the existing docs, e.g.:

- Given a module with constraint `fixedSizeMemoryUnits = 6`, when a register is added that
  would exceed that size, then an exception is raised.

## Constitution compliance

Call out which `constitution.md` principles are relevant and confirm the requirements as
stated don't conflict with them. If one must be violated, say so explicitly and why.

## Open questions

Anything still undecided that design.md will need to resolve before implementation starts.
