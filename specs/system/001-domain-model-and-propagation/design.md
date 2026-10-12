# Design: Domain Model and Address/Size Propagation

Status: Approved (retroactive)
Implements: `requirements.md` in this directory

## Summary

`RegisterMap` (`registermap/core/_registermap.py`) owns a `MemoryConfiguration` (memory space)
and an ordered collection of `Module` objects (`core/elements/module/`). Each `Module` owns
an ordered collection of `Register`/`RegisterInstance` objects
(`core/elements/register/`), and each `Register` owns a collection of `Field` objects
(`core/elements/field/`). Every element stores its attributes in a `Parameter`-object
dict (`core/elements/base/_parameter.py`) accessed via `__getitem__`/`__setitem__`, and
round-trips to YAML via `from_yaml_data`/`to_yaml_data`.

Address/size derivation is not computed by a top-down pass. Instead, each element observes
the elements it depends on (its predecessor in an ordered list, its parent's memory space,
its constraints) and reacts to their notifications, recomputing and re-notifying its own
observers in turn. This keeps the cost of a change local to the elements actually affected.

## Affected components

| Component | Role |
|---|---|
| `registermap/core/_registermap.py` | `RegisterMap` — top-level container, owns memory space + modules |
| `registermap/core/elements/module/_module.py` | `Module` — ordered register container |
| `registermap/core/elements/register/_register.py`, `_instance.py` | `Register`/`RegisterInstance` — ordered field container |
| `registermap/core/elements/field/_field.py` | `Field` — leaf element, bit range within register(s) |
| `registermap/core/elements/base/_observable.py` | Base mixin declaring `review_size_change()`/`review_address_change()` |
| `registermap/core/_observable.py` | `Observable` — generic subject side of the pattern |
| `registermap/core/observer/_address.py`, `_size.py`, `_interface.py` | `AddressChangeObserver`, `SizeChangeObserver`, generic `Observer` interface |
| `registermap/core/memory/` | `MemoryConfiguration`, `AddressableMemoryElement`, `BitsMemoryElement` — low-level address/size primitives every element is built on |
| `registermap/core/set/` | `SetCollection`/`ElementSet`/`FieldSet` — name-uniqueness enforcement (FR-7) |

## Domain model changes

N/A — this spec documents existing structure; see [[004-io-model-migration]] for the pydantic
migration of the underlying data.

## Propagation mechanism

Every addressable/sizeable element exposes two `Observable` instances:
`address_change_notifier` and `size_change_notifier` (`core/_observable.py`). An element that
depends on a neighbour's address or size registers an `AddressChangeObserver`/
`SizeChangeObserver` adapter (`core/observer/`) on that neighbour's corresponding notifier.
The adapter's `update()` calls back into the *owning* element's `review_address_change()` /
`review_size_change()` (`core/elements/base/_observable.py` declares these; concrete
elements implement them: `_module.py:532` (`review_size_change`)/`:592`
(`review_address_change`), `_register.py:286` (`review_size_change`), `_field.py:365`
(`review_size_change`), `register/_instance.py:90` (`review_address_change`)/`:119`
(`review_size_change`)).

Typical ripple, e.g. a field grows past its register's current span:

1. `Field.review_size_change()` recomputes the field's own size and fires its
   `size_change_notifier`.
2. The owning `Register`'s `SizeChangeObserver` on that field fires
   `Register.review_size_change()`, which recomputes the register's minimum span, and — if it
   changed — fires the register's own `size_change_notifier` *and* triggers
   `review_address_change()` on itself and, via its observers, on everything positioned after
   it (`_register.py`, `register/_instance.py`).
3. The owning `Module`'s observers on that register repeat the same recompute-and-renotify
   step at the module level (`_module.py`).
4. `RegisterMap`'s `ModulesParameter`/`ElementsParameter` observers do the same at the
   top level.

No element ever reaches into another and mutates its address/size directly — every mutation
happens inside the mutated element's own `review_*_change()`, triggered by a notification.
This is constitution.md §2, and is the mechanism, not just a preference: `core/elements/
base/_element.py:65` shows the same `review_address_change()` call pattern used generically
across element types.

## Constraint interactions

Constraints (see [[002-constraints]]) plug into the *same* notifiers — a constraint attaches a
`ConstraintObserver` to the memory space's notifiers so it re-validates itself as part of the
same propagation pass, rather than as a separate validation step.

## Multi-instance module review

A `Module` with `instances > 1` is one footprint of N back-to-back instances; instance 0 is
placed from the previous module, instances `1..N-1` are derived from it
(`core/elements/module/_module.py`).

- **`review_size_change`** resizes the instance list (grow adds instances; shrinking is
  supported and drops the highest-index instances), recomputes the single-instance span, and
  *always* re-realizes the start addresses of `instances[1:]` before notifying. It fires
  `size_change_notifier` when the single-instance span changes **or** the placed footprint end
  (last instance end) moves: instance count growth/shrink, alignment spacing, or a start shift.
  The first placement (`None` -> placed) is not notified by the module itself; the owning
  container re-reviews on insertion.
- **`review_address_change`** always calls `review_size_change` (an alignment set last can move
  `instances[1:]` without moving instance 0), and fires `address_change_notifier` only if its
  own start moved.
- **Constraints on derived instances.** `fixedAddress` applies to instance 0 only: later
  instances are placed with `ConstraintTable.apply_address_constraints(...,
  derived_address=True)`, which skips `FixedAddress` but still applies alignment. Instances
  `1..N-1` also honor page-register impact.
- **Validation.** Setting `instances < 1` raises `ConfigurationError`.

## API surface

Existing, stable Python API: `RegisterMap()`, `.add_module(name)`, `Module.add_register(name)`,
`Register.add_field(name, register_bits, field_bits=None, is_global=False)`, and dict-style
attribute access (`element['constraints']['fixedAddress'] = ...`) — see
`docs/getting-started-using-python.rst`. YAML format is the primary serialization surface
(`docs/getting-started-using-yaml.rst`).

## Alternatives considered

**Global recompute-on-save pass** (walk the whole tree and reassign every address whenever
the map is read or saved) was not chosen: it would make every mutation cost O(map size)
instead of O(affected elements), and it would make "why did this address change" undebuggable
without diffing before/after full-map state. The chosen observer-based approach makes the
causal chain traceable by following `add_observer` calls, and keeps typical edits (append a
field, add a register) cheap.

## Export impact

`export/base/*` view classes read the already-resolved addresses/sizes off these domain
objects; see [[003-export-pipeline]].

## Test plan

Covered by `tests/ci/unit/core/elements/{module,register,field}/` (including the shared
mixins in `tests/ci/unit/core/elements/register/common/*.py`) and
`tests/ci/unit/core/observer/`. Cross-element propagation
and whole-map round-trip behaviour is covered by `tests/ci/integration/`.

## Open questions / risks

None outstanding.