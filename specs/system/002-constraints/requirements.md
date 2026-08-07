# Requirements: Constraints

Status: Approved (retroactive — documents existing, shipped behaviour)
Related spec(s): [[001-domain-model-and-propagation]]

## Problem statement

Default address/size derivation (order + minimum span, see
[[001-domain-model-and-propagation]]) is right most of the time, but not always: a peripheral
may require a register at a fixed hardware address, a block may need to start on a word/page
boundary, or a module may need to reserve a fixed span for future growth even if its current
registers don't fill it. Without a way to express these, users would have to fall back to
manual address assignment, defeating the purpose of automatic derivation.

## Goals

1. A user can override default address placement for a specific module or register without
   giving up automatic derivation for everything else in the map.
2. A user can reserve a fixed size for a module or register, independent of its current
   contents.
3. Constraint violations are caught with a clear exception at the point they occur, not
   silently accepted or discovered later at export time.

## Non-goals

1. Constraints on individual `Field` bit ranges beyond the field's own register are not
   covered here (field bit-range validation is part of [[001-domain-model-and-propagation]]).
2. Arbitrary user-scriptable/programmable constraints are out of scope — only the three fixed
   constraint types below are supported.

## User-facing behaviour

See `docs/constraints.rst` for the authoritative examples; summarized:

```python
module1["constraints"]["alignmentMemoryUnits"] = (
    4  # base address aligned to a 4-unit boundary
)
module1["constraints"]["fixedAddress"] = 0x2000  # base address pinned to 0x2000
module1["constraints"]["fixedSizeMemoryUnits"] = (
    6  # module always spans exactly 6 units
)
```

## Functional requirements

- FR-1: **Alignment constraint** (`alignmentMemoryUnits`) rounds a module's/register's base
  address up to the next integer multiple of the specified number of memory units, regardless
  of the memory space's own base address.
- FR-2: **Fixed address constraint** (`fixedAddress`) pins a module's/register's base address
  to a user-specified value, independent of the memory space's base address or preceding
  elements' sizes.
- FR-3: **Fixed size constraint** (`fixedSizeMemoryUnits`) pins a module's/register's size to
  a user-specified number of memory units, independent of how many registers/fields are
  currently allocated within it.
- FR-4: If content allocated within a fixed-size element (fields within a fixed-size register,
  registers within a fixed-size module) would exceed the fixed size, an exception is raised at
  the point the allocation is attempted.
- FR-5: A constraint re-validates itself whenever a value it depends on changes (e.g. the
  memory space's base address, for a fixed-address constraint's downstream effects), rather
  than only at the moment it's first set.
- FR-6: Constraints round-trip through YAML alongside the element they're attached to.

## Non-functional requirements

- Constraint validation failures must raise a `ConstraintError` (see
  `registermap/exceptions.py`) that identifies which constraint and element failed, not a
  generic/opaque error.
- Backward compatibility of YAML `constraints` keys per constitution.md §6.

## Acceptance criteria

(Verbatim from `docs/constraints.rst`, restated as acceptance criteria)

- Given `memory.base_address = 0x1` and `module1["constraints"]["alignmentMemoryUnits"] = 4`,
  then `module1.base_address == 0x4` while `memory.base_address` remains `0x1`.
- Given default `memory.base_address = 0x0` and
  `module1["constraints"]["fixedAddress"] = 0x2000`, then `module1.base_address == 0x2000`
  while `memory.base_address` remains `0x0`.
- Given `module1["constraints"]["fixedSizeMemoryUnits"] = 6` and a second module `module2`
  added after it, then `module2.base_address == module1.base_address + 6` regardless of how
  many registers `module1` actually contains.
- Given a fixed-size module/register, when fields/registers are added that would exceed the
  fixed size, then an exception is raised rather than silently growing past the fixed size.

## Constitution compliance

Source of constitution.md §3 (constraints self-validate via `ConstraintObserver` against the
memory space's notifiers, not a central validation pass).

## Open questions

None outstanding — retroactive spec for shipped, tested behaviour.