# Requirements: Domain Model and Address/Size Propagation

Status: Approved (retroactive — documents existing, shipped behaviour)
Related spec(s): [[002-constraints]], [[004-io-model-migration]]

## Problem statement

Firmware/software engineers and IC designers maintain a register map by hand today: address
arithmetic is manual, and every time a field grows, a register is inserted, or a module is
reordered, every subsequent address has to be recalculated and re-checked against the
previous C/C++ header by hand. This is slow and error-prone, and a stale header silently
desyncs software from hardware.

## Goals

1. A user can describe a register map purely in terms of *structure and order*
   (`RegisterMap` → `Module` → `Register` → `Field`) without specifying addresses directly.
2. Addresses and sizes are derived automatically from that structure: position in the parent's
   ordered list, own size, and any constraints applied.
3. Changing one element (resizing a field, inserting a register, reordering modules) correctly
   and automatically updates the address of every affected element — with no explicit
   "recompute everything" pass required from calling code.
4. The register map can be round-tripped through YAML, and loaded/modified/saved without loss
   of user-defined data (see [[004-io-model-migration]] for the data-model implementation of
   this).

## Non-goals

1. Concurrent/multi-user editing of a single in-memory `RegisterMap` is out of scope — the
   propagation mechanism assumes single-threaded, synchronous mutation.
2. Cross-register-map references (e.g. one register map importing another's elements) are not
   supported.
3. Runtime (on-target) address resolution is out of scope — this project produces static
   headers; it does not model runtime relocation or MMU behaviour.

## User-facing behaviour

```python
myMap = registerMap.RegisterMap()
module1 = myMap.add_module("module1")
register1 = module1.add_register("register1")
field1 = register1.add_field("field1", [0, 4])  # local field, register bits 0-4

# addresses are derived, never assigned directly
assert module1.base_address == myMap.memory.base_address
```

Inserting a register before `register1`, or growing `field1` past its register's current
span, changes `register1.base_address` (and everything after it) without the caller doing
anything beyond the mutation itself. See `docs/introduction.rst` and
`docs/getting-started-using-python.rst` for the full walkthrough this spec formalizes.

## Functional requirements

- FR-1: `RegisterMap`, `Module`, `Register`/`RegisterInstance`, and `Field` are ordered
  collections; a child's position in its parent's order affects its derived address.
- FR-2: An empty `Module` consumes exactly one memory unit; an empty `Register` consumes
  exactly one memory unit (`docs/introduction.rst`).
- FR-3: A `Register`'s size is the minimum number of memory units needed to span its
  allocated fields; growing/adding a field that extends past the current span grows the
  register.
- FR-4: A `Module`'s size is the minimum number of memory units needed to span its registers;
  adding/growing a register grows the module.
- FR-5: A `Field` may be *local* (bits allocated within a single register, default) or
  *global* (bits spread across multiple registers, `is_global=True`), per
  `docs/getting-started-using-python.rst`.
- FR-6: When any element's address or size changes, every element whose address or size
  depends on it (directly or transitively) is notified and recomputes itself, without the
  caller invoking a separate recalculation step.
- FR-7: Module names are unique within a `RegisterMap`; register names are unique within a
  `Module`; local field names are unique within a `Register`; global field names are unique
  across the whole `RegisterMap` and share a namespace with module names (fields searched
  first — `docs/canonical-names.rst`).
- FR-8: Every element exposes a canonical, hierarchical name (`module.register.field` for
  local fields; bare name for modules and global fields) usable to index the map directly.

## Non-functional requirements

- Propagation must be driven by explicit relationships (observer registration), not a global
  "recompute everything" scan, so cost scales with the number of elements actually affected
  by a change, not the whole map.
- Backward compatibility of the YAML format per constitution.md §6.

## Acceptance criteria

- Given a `RegisterMap` with `memory.base_address = 0x2000` and one empty module, when a
  second module is added, then the second module's base address equals the first module's
  base address plus the first module's size in memory units (`docs/constraints.rst`, item 3).
- Given a register with a field occupying bits `[0,4]`, when a field is added occupying bits
  that extend past the current register span, then the register's size in memory units grows
  to the minimum needed to span both fields, and every subsequent register/module's address
  shifts accordingly.
- Given a global field referenced from two registers, when the field's bit range changes in a
  way that would overlap another field's bits, then an exception is raised rather than
  silently corrupting either field.
- Given a canonical name lookup (`myMap['element']['myModule.myRegister']`), the correct
  element is returned; a global field name and a module name never both resolve to the same
  canonical name (name-uniqueness across the shared namespace is enforced at creation time).

## Constitution compliance

Directly the source of constitution.md §1 (order defines address) and §2 (propagation via
Observer/Observable) — this spec documents the mechanism those principles describe. §5 (name
scoping) is FR-7/FR-8 above.

## Open questions

None outstanding — this is a retroactive spec for shipped, tested behaviour. Future changes to
this mechanism should update this document alongside the code.