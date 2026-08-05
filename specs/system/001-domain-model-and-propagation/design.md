# Design: Domain Model and Address/Size Propagation

Status: Approved (retroactive)
Implements: `requirements.md` in this directory

## Summary

`RegisterMap` (`registermap/registermap.py`) owns a `MemoryConfiguration` (memory space) and
an ordered collection of `Module` objects (`structure/elements/module/`). Each `Module` owns
an ordered collection of `Register`/`RegisterInstance` objects
(`structure/elements/register/`), and each `Register` owns a collection of `Field` objects
(`structure/elements/field/`). Every element stores its attributes in a `Parameter`-object
dict (`structure/elements/base/parameter.py`) accessed via `__getitem__`/`__setitem__`, and
round-trips to YAML via `from_yamlData`/`to_yamlData`.

Address/size derivation is not computed by a top-down pass. Instead, each element observes
the elements it depends on (its predecessor in an ordered list, its parent's memory space,
its constraints) and reacts to their notifications, recomputing and re-notifying its own
observers in turn. This keeps the cost of a change local to the elements actually affected.

## Affected components

| Component | Role |
|---|---|
| `registermap/registermap.py` | `RegisterMap` — top-level container, owns memory space + modules |
| `registermap/structure/elements/module/module.py` | `Module` — ordered register container |
| `registermap/structure/elements/register/register.py`, `instance.py` | `Register`/`RegisterInstance` — ordered field container |
| `registermap/structure/elements/field/field.py` | `Field` — leaf element, bit range within register(s) |
| `registermap/structure/elements/base/observable.py` | Base mixin declaring `review_size_change()`/`review_address_change()` |
| `registermap/core/observable.py` | `Observable` — generic subject side of the pattern |
| `registermap/core/observer/_address.py`, `_size.py`, `_interface.py` | `AddressChangeObserver`, `SizeChangeObserver`, generic `Observer` interface |
| `registermap/core/memory/` | `MemoryConfiguration`, `AddressableMemoryElement`, `BitsMemoryElement` — low-level address/size primitives every element is built on |
| `registermap/structure/set/` | `SetCollection`/`ElementSet`/`FieldSet` — name-uniqueness enforcement (FR-7) |

## Domain model changes

N/A — this spec documents existing structure; see [[004-io-model-migration]] for the pydantic
migration of the underlying data.

## Propagation mechanism

Every addressable/sizeable element exposes two `Observable` instances:
`address_change_notifier` and `size_change_notifier` (`core/observable.py`). An element that
depends on a neighbour's address or size registers an `AddressChangeObserver`/
`SizeChangeObserver` adapter (`core/observer/`) on that neighbour's corresponding notifier.
The adapter's `update()` calls back into the *owning* element's `review_address_change()` /
`review_size_change()` (`structure/elements/base/observable.py` declares these; concrete
elements — `module.py:241,263`, `register.py:103`, `field.py:169`, `instance.py:81,110` —
implement them).

Typical ripple, e.g. a field grows past its register's current span:

1. `Field.review_size_change()` recomputes the field's own size and fires its
   `size_change_notifier`.
2. The owning `Register`'s `SizeChangeObserver` on that field fires
   `Register.review_size_change()`, which recomputes the register's minimum span, and — if it
   changed — fires the register's own `size_change_notifier` *and* triggers
   `review_address_change()` on itself and, via its observers, on everything positioned after
   it (`register.py:103`, `instance.py:81,199`).
3. The owning `Module`'s observers on that register repeat the same recompute-and-renotify
   step at the module level (`module.py:178,206,241,263,278`).
4. `RegisterMap`'s `ModulesParameter`/`ElementsParameter` observers do the same at the
   top level.

No element ever reaches into another and mutates its address/size directly — every mutation
happens inside the mutated element's own `review_*_change()`, triggered by a notification.
This is constitution.md §2, and is the mechanism, not just a preference: `structure/elements/
base/element.py:62` shows the same `review_address_change()` call pattern used generically
across element types.

## Constraint interactions

Constraints (see [[002-constraints]]) plug into the *same* notifiers — a constraint attaches a
`ConstraintObserver` to the memory space's notifiers so it re-validates itself as part of the
same propagation pass, rather than as a separate validation step.

## API surface

Existing, stable Python API: `RegisterMap()`, `.addModule(name)`, `Module.addRegister(name)`,
`Register.addField(name, register_bits, field_bits=None, isGlobal=False)`, and dict-style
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

Covered by `tests/ci/unit/structure/elements/{module,register,field}/` (including the shared
mixins in `tests/ci/unit/structure/elements/register/common/*.py`) and
`tests/ci/unit/core/observer/`, `tests/ci/unit/utility/observer/`. Cross-element propagation
and whole-map round-trip behaviour is covered by `tests/ci/integration/`.

## Open questions / risks

None outstanding.