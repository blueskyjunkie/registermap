# Requirements: `io_model` Pydantic Migration

Status: Approved (retroactive — documents an in-progress, ongoing migration)
Related spec(s): [[001-domain-model-and-propagation]]

## Problem statement

The original data model (`structure/elements/*` + `Parameter` dict + hand-rolled
`from_yamlData`/`to_yamlData`) has no schema validation, sparse type annotations, and
duplicates parsing/serialization logic per element type. Every new field or constraint needs
its own hand-written YAML parsing, and there's no single place that defines "what does a
valid register map document look like" independent of the runtime object graph. This makes
correctness (particularly YAML compatibility, constitution.md §6) hard to guarantee as the
model grows.

## Goals

1. Establish `core/io_model/` as a pydantic-based schema that is the single source of truth
   for what a register map document contains and how it validates, independent of the runtime
   `structure/elements/` object graph.
2. Migrate incrementally: legacy `structure/elements/` classes keep their existing property
   API and continue to work unmodified for existing callers, while internally delegating to a
   wrapped pydantic model.
3. Once a given legacy class's `from_yamlData`/`to_yamlData` are made fully redundant by its
   pydantic wrapper, mark them obsolete in place (not deleted immediately) so the migration's
   progress is visible and reversible.

## Non-goals

1. A "big bang" rewrite that replaces all of `structure/elements/` at once is explicitly not
   the approach — see Goal 2.
2. Changing the on-disk YAML schema as a side effect of the migration is out of scope; the
   pydantic models must produce/accept the same YAML shape the legacy path did, unless a
   separate spec explicitly proposes a schema change.

## User-facing behaviour

None directly — this is an internal architectural migration. The Python API
(`RegisterMap()`, `.addModule()`, etc.) and the YAML format are unaffected; only the
implementation backing them changes, class by class.

## Functional requirements

- FR-1: `core/io_model/` provides pydantic `BaseModel` classes for the core document shape —
  `RegisterMap`, `MemoryConfiguration`, `ModuleEncapsulation`, `Register`, `Field`, `BitMap`,
  and related types — that can validate and (de)serialize a register map document
  independent of `structure/elements/`.
- FR-2: A migrated `structure/elements/`-side class (e.g. `core/memory/_configuration.py`'s
  `MemoryConfiguration`) holds an instance of the corresponding `io_model` model as its
  private, real source of truth (see `_configuration.py`'s `__base:
  MemoryConfigurationBase`), and every existing public property reads from/writes to it.
- FR-3: A migrated class's own legacy `from_yamlData`/`to_yamlData`, where superseded by the
  pydantic model's own (de)serialization, are explicitly marked (in a code comment at minimum)
  as obsolete once the transition for that class is complete — see the existing markers in
  `core/memory/_configuration.py:311,321`.
- FR-4: Before adding a new memory/constraint/structural field anywhere in the legacy path,
  check whether `core/io_model/` already has (or should get) the corresponding pydantic field,
  and add it there rather than hand-rolling new YAML parsing in `structure/elements/`.
- FR-5: Migration of one class must not require simultaneously migrating its callers —
  `structure/elements/` classes wrapping an `io_model` model keep the same external property
  API before and after.

## Non-functional requirements

- No observable behaviour change (including error types/messages, to the extent already
  covered by tests) for callers of a class as a result of it being migrated — migration is a
  refactor, not a functional change, unless a bug fix is explicitly bundled and called out.
- Backward compatibility of YAML per constitution.md §6 — the pydantic model's
  serialization must match the legacy format's shape for any already-migrated class.

## Acceptance criteria

- Given `core/memory/_configuration.py`'s `MemoryConfiguration`, its public properties
  (`address_bits`, etc.) read/write through to the wrapped `io_model.MemoryConfiguration`
  instance, and existing `structure/elements/` callers of `MemoryConfiguration` require no
  changes.
- Given a register map YAML document valid under the legacy format, loading and re-saving it
  through a migrated class produces an equivalent document (round-trip fidelity).
- Given a new field is being added to memory configuration or a constraint, a corresponding
  field exists (or is added) in `core/io_model/` before any parsing code is added to
  `structure/elements/`.

## Constitution compliance

Source of constitution.md §4 (new persistent data models are pydantic, wrapped for
compatibility).

## Open questions

- Which `structure/elements/` classes beyond `core/memory/_configuration.py` (Field, Register,
  Module, RegisterMap themselves) are migrated vs. still legacy is a moving target — check
  current code state rather than assuming this document enumerates it exhaustively; update
  this spec's design.md "migration status" as classes move.