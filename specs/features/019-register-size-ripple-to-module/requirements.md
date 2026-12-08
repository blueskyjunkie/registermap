# Requirements: Register Size Ripple to Module

Status: Approved
<!-- amended 2026-10-13 with user agreement after design review: FR-8 reworded (premise was false), FR-10 added (re-map path in scope), cost NFR gated on measurement -->
Author: Russell Smiley
Date: 2026-10-13
Related spec(s): `specs/system/001-domain-model-and-propagation/` (FR-3, FR-4, FR-6 and the second acceptance criterion already require this behaviour; 019 corrects a defect against them), `specs/system/002-constraints/` (FR-4 exception when content exceeds a fixed size, FR-2 `fixedAddress`, FR-5 self re-validation, and the `ConstraintError` non-functional requirement apply to the corrected span), `specs/constitution.md` §1, §2, §3, §4, §6, §8, §9

## Problem statement

`specs/system/001-domain-model-and-propagation/` already requires that growing a register
grows its module and shifts every subsequent register and module (001 FR-4, FR-6, and its
second acceptance criterion). That does not hold when a register grows after it was added to
a module. This is a defect against 001, not a new capability.

Reproduced on the current tree (8-bit memory unit, 16 address bits; module `m0` holding
1-unit registers `r` and `r2`, followed by module `m1` holding one 1-unit register):

1. `m0["registers"]["r"].add_field("wide", (8, 15))` makes register `r` 16 bits (2 units).
2. Register `r2` moves correctly, from address 1 to 2.
3. `m0.span_memory_units` stays 2 (should be 3) and `m0.end_address` stays 1 (should be 2).
4. `m1.base_address` stays 2 (should be 3).
5. Saving the map and loading it back produces the correct values (3, 2 and 3), so the
   in-memory map and its own saved form disagree.

The module's span and the addresses that follow it are correct when the register is added to
the module, and when the module's own constraints change, but not when a register that is
already in the module changes size afterwards.

A related case on the same path: mapping an *existing* field into an additional bit
range, `r.add_field("f", (8, 15), (8, 15))` where `f` already occupies bits 0..7, maps the
bits and grows the field but leaves the register at 8 bits, so neither the register's
following neighbours nor the module move. After save and reload the register is 16 bits.

Who hits this: anyone building a map in Python incrementally (add a register, then add
fields to it later), and any code that reads addresses from the live object rather than from
a saved-and-reloaded file.

## Goals

1. After a field is added to a register that already belongs to a module, the module's span,
   the module's end address, the addresses of the registers that follow, and the base
   addresses of the modules that follow all reflect the register's new size, whether the
   field is new or an existing field gains a further bit range.
2. For the construction orders listed in FR-5, the in-memory map and the map produced by
   saving and reloading it agree on every address and size.
3. A growth that cannot be accepted (for example because it would break a
   `fixedSizeMemoryUnits` or `fixedAddress` constraint) is rejected atomically, in line with
   the rollback behaviour introduced for the memory, constraint, field and `add_register`
   setters.

## Non-goals

1. Changing how a register's size is derived from its fields' bit intervals.
2. Changing the on-disk YAML format (constitution §6).
3. Introducing any new constraint type or changing what an existing constraint means.
4. Changing what `Field["size"]` means. Today `f["size"] = 16` on a field mapped to bits
   0..7 sets the field's own size to 16 and leaves the register at 8 bits, because the
   register is sized from the bit interval a field is mapped to. Whether that is a defect is
   a separate decision (document it, reject a disagreeing size, or re-map the interval); it
   is out of scope here and should be its own spec if pursued.
5. Shrinking a register. No public API removes a field or a register, so no shrink path
   exists to correct; constraint relaxation (deleting a size constraint) is not changed.

## User-facing behaviour

Before:

```python
from registermap.core import RegisterMap

reg_map = RegisterMap()
reg_map.memory.memory_unit_bits = 8
reg_map.memory.address_bits = 16
m0 = reg_map.add_module("m0")
r = m0.add_register("r")
r.add_field("f", (0, 7))
r2 = m0.add_register("r2")
r2.add_field("g", (0, 7))
m1 = reg_map.add_module("m1")
m1.add_register("q").add_field("h", (0, 7))

r.add_field("wide", (8, 15))
r2.start_address  # 2, correct
m0.span_memory_units  # 2, stale (3 after save and reload)
m1.base_address  # 2, stale (3 after save and reload)
```

After: `m0.span_memory_units == 3` and `m1.base_address == 3`, matching what a save and
reload give.

`export-map` loads from YAML, which builds registers with their fields before placing the
module, so it already reads correct values; no change to exported output is expected.

## Functional requirements

- FR-1: Adding a field to a register that already belongs to a module, where the field grows
  the register, updates that module's `span_memory_units` and `end_address`.
- FR-2: The same change updates the `start_address`/`end_address` of every register that
  follows the grown register in the same module. (Already holds today; kept as a regression
  guard so the fix does not break it.)
- FR-3: The same change updates the `base_address` and `end_address` of every module that
  follows, and the `start_address`/`end_address` of those modules' registers.
- FR-4: FR-1 to FR-3 hold when the module has `instances > 1`: every instance footprint and
  the modules that follow are recomputed.
- FR-5: FR-1 to FR-3 hold for each of these orders of construction: (a) field added to a
  register after a following module exists; (b) field added after the register's module is
  the last module; (c) field added to the first register of a module with later registers;
  (d) field added to the last register of a module (already holds today; regression
  guard); (e) a global field (`is_global=True`) added to a register that is not the last in
  its module.
- FR-6: When growth would break a module's `fixedSizeMemoryUnits`, the field is not added,
  `ConstraintError` propagates, and the register, module and map are left as they were
  (sizes, addresses, `to_yaml_data()`, and save and load round trip).
- FR-7: When growth would push a following module past its `fixedAddress`, the field is not
  added, `ConstraintError` propagates, and the register, module and map are left as they
  were.
- FR-8: When growth would break the register's own `fixedSizeMemoryUnits`, the field is
  not added, `ConstraintError` propagates, and the map is left as it was, including the
  register's next-field index and, for a global field, the map-wide global-field counter
  (both leaked before this spec: `to_yaml_data()` differs after a rejected add).
- FR-9: For each map in the acceptance criteria below, `to_yaml_data()` followed by load
  yields module, register and field addresses and sizes equal to the live map's.
- FR-10: Adding a further bit range to an existing field (local, or global shared with
  another register) that extends past the register's size grows the register and ripples
  as FR-1 to FR-3, and is rejected atomically as FR-6 to FR-8 for the register being added
  to and its module chain. Other registers that share a global field and have a gap in
  their bit layout are outside the atomicity guarantee: they already shrink on any size
  review of the shared field today (see `design.md` risk 8).

## Non-functional requirements

- Backward compatibility: no change to the YAML format and no change to the result of
  loading an existing file. A map built by adding all fields before adding the register
  already produces the correct values and must produce the same values.
- No observer is left attached to an element that is rejected or discarded.
- No whole-map recalculation pass. Extra module reviews triggered by register address
  moves are measured before and after on the largest existing fixture (and a synthetic
  map of 500 registers built incrementally); the change is accepted only if the
  incremental build time grows by no more than a bound agreed in `design.md`. (Sequencing
  amended 2026-12-03: see `design.md` risk 1.)

## Acceptance criteria

- Given the map above, when `r.add_field("wide", (8, 15))` is called, then
  `r2.start_address == 2`, `m0.span_memory_units == 3`, `m0.end_address == 2`,
  `m1.base_address == 3`, and `m1`'s register `q` has `start_address == 3`. (FR-1, FR-2, FR-3)
- Given the same map, when it is saved and reloaded, then every module's `base_address`,
  `end_address`, `span_memory_units` and every register's start and end address equals the
  live map's. (FR-9)
- Given the same map with `m0` as the last module (no `m1`), when the field is added, then
  `m0.span_memory_units == 3` and `m0.end_address == 2`. (FR-5 b, FR-1)
- Given the same map, when the field is added to `r2` instead of `r`, then
  `m0.span_memory_units == 3` and `m1.base_address == 3`. (FR-5 d; already holds)
- Given `m0` with `instances = 2` and the same registers, when the field is added to `r`,
  then `m0.span_memory_units == 6`, `m0.end_address == 5` and `m1.base_address == 6`
  (the values a save and reload give). (FR-4)
- Given the same map with a global field `gl` added at bits (8, 15) to `r`, then
  `r2.start_address == 2`, `m0.span_memory_units == 3`, `m0.end_address == 2` and
  `m1.base_address == 3`. (FR-5 e)
- Given the same map, when `r.add_field("f", (8, 15), (8, 15))` is called on the existing
  field `f`, then `r.size_bits == 16`, `r2.start_address == 2`, `m0.span_memory_units == 3`,
  `m0.end_address == 2` and `m1.base_address == 3`. (FR-10)
- Given `m1` with `fixedAddress = 2`, when the field is added, then `ConstraintError` is
  raised and, compared with the values captured before the call, `r` has one field,
  `r2.start_address`, `m0.span_memory_units`, `m0.end_address`, `m1.base_address` and
  `q.start_address` are unchanged, `to_yaml_data()` is equal, and the map saves and loads.
  (FR-7)
- Given `m0` with `fixedSizeMemoryUnits = 2`, when the field is added, then
  `ConstraintError` is raised and the same unchanged-state assertions as above hold.
  (FR-6)
- Given `r` with `fixedSizeMemoryUnits = 1`, when the field is added, then
  `ConstraintError` is raised, the same unchanged-state assertions as above hold, and for
  both a local and a global field the next-field index and global-field counter are
  unchanged (observable as `to_yaml_data()` equality). (FR-8)

## Constitution compliance

- §1 (order defines address): the fix makes the headline rule hold on the live object; no
  new direct-assignment path is added.
- §2 (propagation through Observer/Observable): the module must learn of the register's
  size change through the observer mechanism, not a direct call from the register into the
  module. Design must follow this.
- §3: no constraint type changes; constraints self-validate on the notifications that now
  fire.
- §4: N/A for new persistent state. Module span is derived, not stored in a new field.
  Design must confirm whether `ModuleData` mirrors span and, if so, that the mirror is
  updated with the corrected value.
- §6: no YAML change.
- §8: unit tests per element plus integration tests for the whole-map and save/load cases.
- §9: exporters read the corrected values; no exporter change is expected.

## Open questions

None. The `ModuleData` mirror question was closed in `design.md`: it stores no span or end
address.
