# Design: Constraints

Status: Approved (retroactive)
Implements: `requirements.md` in this directory

## Summary

Constraints are small, self-contained objects that override one aspect (address or size) of a
module's/register's default derivation. They plug into the same Observer/Observable
propagation mechanism used for ordinary address/size derivation
([[001-domain-model-and-propagation]]), by observing the memory space's notifiers and
re-validating themselves whenever a dependency changes.

## Affected components

| Component | Role |
|---|---|
| `registermap/core/constraints/constraints.py` | `AbstractConstraint` (abstract base), `ConstraintObserver`, `AlignmentMemoryUnits`, `FixedAddress`, `FixedSizeMemoryUnits` |
| `registermap/core/constraints/constraint_table.py` | `ConstraintTable` — collection of constraints attached to an element, applied during that element's `review_address_change`/`review_size_change` |
| `registermap/exceptions.py` | `ConstraintError`, `ParseError` raised on violation/malformed constraint data |
| `structure/elements/module/`, `structure/elements/register/` | Call `apply_address_constraints`/`apply_size_constraints` via their `ConstraintTable` as part of derivation |

## Domain model changes

Constraints are stored per-element via the legacy `Parameter` dict (`element['constraints']
['alignmentMemoryUnits'] = ...`, etc.) and round-trip through `yaml.Import`/`yaml.Export`
mixins already implemented on `AlignmentMemoryUnits` (`constraints.py:67`). No `io_model`
pydantic model exists yet for constraints as of this writing — see [[004-io-model-migration]]
for the general migration pattern a future constraint-model port would follow.

## Constraint interactions (the mechanism itself)

`AbstractConstraint` (`constraints.py:31`) defines the shape every constraint implements:
`value` (get/set), `calculate(value)` (given an unconstrained candidate, produce the
constrained result), and `validate(value)` (raise if a value violates the constraint).

`ConstraintObserver` (`constraints.py:53`) is the piece that makes a constraint reactive: it
is attached, as an `Observer`, to whatever `Observable` the constraint's validity depends on
(typically the memory space's address/size notifiers). Its `update()` re-sets the owning
constraint's `value` to itself, which — because setting `value` runs through the same
setter that validates — forces re-validation. This means a constraint doesn't need a
separate "recheck me" entry point; it reuses its own setter as the recheck path, and a `None`
value (constraint not yet set by the user) is treated as "not yet active" and skipped
(`constraints.py:58-64`).

`ConstraintTable` (`constraint_table.py:39`) holds the constraints attached to one element,
keyed by `AbstractConstraint.constraint_types` (`size` / `address`). An element with a
`ConstraintTable` calls into it from its own `review_address_change()`/`review_size_change()`
(the same methods that drive ordinary derivation per [[001-domain-model-and-propagation]]), so
constrained and unconstrained elements go through one recompute path — the constraint table
just clamps/overrides the candidate value before it's committed.

Concretely, for the three shipped constraint types:

- **`AlignmentMemoryUnits`** (`constraints.py:67`): `calculate()` rounds a candidate address up
  to the next multiple of the alignment value.
- **`FixedAddress`** (`constraints.py:154`): `calculate()` ignores the candidate and returns
  the fixed value; `validate()` is effectively a no-op since any address is "valid" once fixed.
- **`FixedSizeMemoryUnits`** (`constraints.py:244`): `calculate()` returns the fixed size;
  `validate()` raises `ConstraintError` if actual allocated content (fields/registers) would
  exceed it.

## API surface

`element['constraints'][<name>] = <value>` for `alignmentMemoryUnits`, `fixedAddress`,
`fixedSizeMemoryUnits` on `Module` and `Register` — unchanged, stable, documented in
`docs/constraints.rst`.

## Alternatives considered

**Re-validating all constraints in a single map-wide pass after every mutation** was not
chosen, for the same reason a global recompute pass was rejected in
[[001-domain-model-and-propagation]]: it doesn't scale with map size and breaks the "trace via
`add_observer`" debuggability the rest of the propagation mechanism relies on. Making each
constraint its own `Observer` keeps constraint re-validation local and consistent with how
every other kind of address/size dependency is expressed in this codebase.

## Export impact

None directly — constraints affect the address/size values the domain model produces; export
reads those resolved values same as any other element (see [[003-export-pipeline]] and
constitution.md §9).

## Test plan

Covered by `tests/ci/unit/core/constraints/` (`constraints.py`, `constraint_table.py` behaviour) and
constraint round-trip / cross-element interaction cases in `tests/ci/integration/`.

## Open questions / risks

None outstanding.
