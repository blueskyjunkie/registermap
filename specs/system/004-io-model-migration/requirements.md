# Requirements: `io_model` Pydantic Migration

Status: Approved (retroactive — documents an in-progress, ongoing migration)
Related spec(s): [[001-domain-model-and-propagation]]

## Problem statement

The original data model (`core/elements/*` + `Parameter` dict + hand-rolled
`from_yaml_data`/`to_yaml_data`) has no schema validation, sparse type annotations, and
duplicates parsing/serialization logic per element type. Every new field or constraint needs
its own hand-written YAML parsing, and there's no single place that defines "what does a
valid register map document look like" independent of the runtime object graph. This makes
correctness (particularly YAML compatibility, constitution.md §6) hard to guarantee as the
model grows.

## Goals

1. Establish `core/io_model/` as a pydantic-based schema that is the single source of truth
   for what a register map document contains and how it validates, independent of the runtime
   `core/elements/` object graph.
2. Migrate incrementally: legacy `core/elements/` classes keep their existing property
   API and continue to work unmodified for existing callers, while internally delegating to a
   wrapped pydantic model.
3. Once a given legacy class's `from_yaml_data`/`to_yaml_data` are made fully redundant by its
   pydantic wrapper, mark them obsolete in place (not deleted immediately) so the migration's
   progress is visible and reversible.

## Non-goals

1. A "big bang" rewrite that replaces all of `core/elements/` at once is explicitly not
   the approach — see Goal 2.
2. Changing the on-disk YAML schema as a side effect of the migration is out of scope; the
   pydantic models must produce/accept the same YAML shape the legacy path did, unless a
   schema change is *explicitly proposed and §6 sign-off obtained*.
   **Carve-out (2026-09-10): Group UD** (`design.md` "## Remaining migration slices", slices
   UD0–UD3) is one such explicit proposal — it relocates module/register/field user-defined
   parameters from bare top-level keys in each element's YAML block to entries under a
   `userDefined:` sub-mapping. This absorbs `specs/features/012` into `004` (see the Group UD
   design bullets for the rationale). The relocation is a §6 compatibility surface: old files
   still load (an `io_model.RegisterMap.load()` upgrade sweep re-homes the keys), and the
   re-saved shape changes only when RM6 makes `model_dump` the encoder. UD0 carries a blocking
   §6 sign-off task enumerating the change. This is the only sanctioned *structural* on-disk
   change in `004` (keys moving); it is distinct from the per-slice value-level `null`→`""`
   normalizations for omitted optional `description`/`summary` already sanctioned under the
   B3/B5/B6/RN4 precedent, which leave the key set unchanged.

## User-facing behaviour

None directly — this is an internal architectural migration. The Python API
(`RegisterMap()`, `.addModule()`, etc.) is unaffected; only the implementation backing it
changes, class by class.

**One exception — Group UD (see Non-goal 2 carve-out):** a user who hand-edits or diffs a
saved register map will, after the map is next re-saved by a Group-UD-and-RM6 build, see
module/register/field user-defined parameters indented under a `userDefined:` mapping rather
than as bare keys. Key names, values, and types are unchanged; the Python access API
(`element['my-param']`) is unchanged. Old files continue to load.

## Functional requirements

- FR-1: `core/io_model/` provides pydantic `BaseModel` classes for the core document shape —
  `RegisterMap`, `MemoryConfiguration`, `ModuleEncapsulation`, `Register`, `Field`, `BitMap`,
  and related types — that can validate and (de)serialize a register map document
  independent of `core/elements/`.
- FR-2: A migrated `core/elements/`-side class (e.g. `core/memory/_configuration.py`'s
  `MemoryConfiguration`) holds an instance of the corresponding `io_model` model as its
  private, real source of truth (see `_configuration.py`'s `__base:
  MemoryConfigurationBase`), and every existing public property reads from/writes to it.
- FR-3: A migrated class's own legacy `from_yaml_data`/`to_yaml_data`, where superseded by the
  pydantic model's own (de)serialization, are explicitly marked (in a code comment at minimum)
  as obsolete once the transition for that class is complete — see the existing markers in
  `core/memory/_configuration.py:311,321`.
- FR-4: Before adding a new memory/constraint/structural field anywhere in the legacy path,
  check whether `core/io_model/` already has (or should get) the corresponding pydantic field,
  and add it there rather than hand-rolling new YAML parsing in `core/elements/`.
- FR-5: Migration of one class must not require simultaneously migrating its callers —
  `core/elements/` classes wrapping an `io_model` model keep the same external property
  API before and after.

## Non-functional requirements

- No observable behaviour change (including error types/messages, to the extent already
  covered by tests) for callers of a class as a result of it being migrated — migration is a
  refactor, not a functional change, unless a bug fix is explicitly bundled and called out.
- Backward compatibility of YAML per constitution.md §6 — the pydantic model's
  serialization must match the legacy format's shape for any already-migrated class, **with
  the single exception of the Group UD `userDefined:` relocation** (Non-goal 2 carve-out),
  which is a deliberate §6 change: backward-compatible on load (old files upgrade via the
  `load()` sweep), forward-*incompatible* only in the narrow case of an older build
  round-tripping a file that a newer build wrote with a not-yet-known declared schema key
  (that key is misfiled under `userDefined:` on the older build's next save — see the Group
  UD design bullet). Every other migrated class stays byte-identical.

## Acceptance criteria

- Given `core/memory/_configuration.py`'s `MemoryConfiguration`, its public properties
  (`address_bits`, etc.) read/write through to the wrapped `io_model.MemoryConfiguration`
  instance, and existing `core/elements/` callers of `MemoryConfiguration` require no
  changes.
- Given a register map YAML document valid under the legacy format, loading and re-saving it
  through a migrated class produces an equivalent document (round-trip fidelity).
- Given a new field is being added to memory configuration or a constraint, a corresponding
  field exists (or is added) in `core/io_model/` before any parsing code is added to
  `core/elements/`.

## Constitution compliance

Source of constitution.md §4 (new persistent data models are pydantic, wrapped for
compatibility).

§6 (YAML backward compatibility): the migration is byte-identical for every migrated class
*except* the Group UD `userDefined:` relocation (Non-goal 2 carve-out). §6 requires that
serialization change be called out explicitly with its compatibility impact — done in the
Group UD design bullets and gated by UD0's blocking §6 sign-off task (migration: automatic on
load via the `load()` sweep; old top-level key: re-homed, not dropped; new sub-member:
`userDefined:`, optional, empty-dict default).

§8 (integration tests): UD0 includes a `tests/ci/integration/` round-trip task for a
user-param-carrying map, since it touches whole-map load/save shape.

## Open questions

- Which `core/elements/` classes beyond `core/memory/_configuration.py` (Field, Register,
  Module, RegisterMap themselves) are migrated vs. still legacy is a moving target — check
  current code state rather than assuming this document enumerates it exhaustively; update
  this spec's design.md "migration status" as classes move.