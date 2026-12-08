# Design: Register Size Ripple to Module

Status: Approved
Implements: `requirements.md` in this directory (amended 2026-10-13: FR-8 reworded, FR-10 added, cost NFR gated); later amendments are dated in the body

## Summary

Two independent defects sit behind the stale module, and both are fixed here.

1. **Owner is never told that the chain has settled.** A module hears each register's
   *size* change, but not that its registers' *addresses* moved. When register `r` grows,
   the registers after it move through their own previous-element observers, after the
   module has already recomputed its span, and nothing notifies the module again. The fix
   subscribes the module's registers list owner (`RegistersParameter`, whose
   `size_observer` wraps the module) to the address notifier of its **last** register, in
   addition to the existing subscriptions. The `RegisterMap`'s list of modules is left as
   is: a module's own `review_address_change` always runs `review_size_change`, which
   notifies the map through `ModulesParameter.size_observer` whenever the footprint end
   moves, so the map needs no new subscription. Placement is
   sequential, so every earlier move reaches the last element before the last element's
   address changes; the owner reviews once, after the chain has settled.
2. **`Register.add_field` is not transactional and mishandles re-mapping.** It mutates
   counters and the register size, maps bits and notifies, in that order with no undo, and
   on the existing-field path the field's size notification makes the register shrink back
   to the old size before the new range is mapped. `add_field` becomes one transaction:
   snapshot, grow, notify, then map bits and commit (restore on any failure), with a
   guard that stops the register re-deriving its size mid-transaction.

## Affected components

| Component | Change |
|---|---|
| `registermap/core/elements/base/_element.py` | `ElementList` gains an opt-in `observe_last_address` flag, set only by the module's registers list. When set, the owner is additionally subscribed to the **last** element's own `address_change_notifier`, moved when an element is appended or the last key is replaced. Existing owner subscriptions are unchanged. New `discard(key, element)` removes an element (task 2); task 3 extends it to re-point the last-element subscription (divergence recorded 2026-12-03, task 2: first drafted as `discard(key)`; the identity guard needs the element the caller means; `__discard_added_register` has the register and takes the key from its name). It undoes the latest add only: from task 3, discarding the given element when it is not the last entry raises and changes nothing, because a successor's `previous_element` is never relinked (amended 2026-12-03, user decision). Contract: tolerant (an absent observer is skipped, never a `ValueError` that would mask the original exception); removes only the entry that is the given element, so a duplicate-name rejection cannot delete the existing register; ownership is split without overlap: `discard` removes the owner-side subscriptions the list added for that element (size notifier, constraints address notifier, and from task 3 the last-element address notifier), while `RegisterInstance._detach_observers` removes the register's own upstream subscriptions (memory, constraints, previous register); from task 3 the order is remove the discarded element's owner-side observers, then re-point to the previous last element; `discard` itself does not notify, the caller re-notifies afterwards. The last-element subscription is made after `previous_element` is assigned and the first `review_address_change` has run, so a failing first placement leaves nothing to undo in the subscription; `discard` covers the element already being in the dict. |
| `registermap/core/elements/module/_parameters.py` | `RegistersParameter` constructs its `ElementList` with `observe_last_address=True`. |
| `registermap/core/elements/module/_module.py` | `__discard_added_register` removes through `ElementList.discard`. |
| `registermap/core/elements/register/_register.py` | `add_field`: transaction (snapshot, guard flag, grow, notify, map, commit; restore differs from the first draft, see the task 8 divergences). `review_size_change` returns early while the guard is set. Link-to-existing paths use the same sequence; the existing field's size is part of the snapshot. `__size_change_made` is removed. |
| `tests/ci/unit/core/elements/base/` | New `ElementList` tests (last-element subscription, move on append, `discard`). |
| `tests/ci/unit/core/elements/register/` | New `add_field` transaction tests. |
| `tests/ci/integration/test_register_size_ripple.py` | New: every acceptance criterion in `requirements.md`. |
| `specs/system/001-domain-model-and-propagation/design.md` | Doc task: "Typical ripple" gains the register-address to module hop; cited line numbers refreshed. |

## Domain model changes

No new persistent state; no `core/io_model/` change (constitution §4). The `ModuleData` and
`RegisterData` mirrors read values the elements already hold; the register's
`next_field_index` mirror must be re-run when the counter is restored. `ModuleData` holds
`description`, `summary`, `name`, `structured_name`, `constraints`, `instances`,
`registers`, `next_register_index` and `user_defined`; it stores no span or end address, so
there is no module mirror to refresh and the open question in `requirements.md` is closed.

Propagation, before (grow `r`; `m0` holds `r`, `r2`; `m1` follows):

```
r.size_change_notifier
  1. m0 (observer added first) -> m0.review_size_change: reads r2.end_address (STALE) -> span 2
  2. r2 previous-element observer -> r2 moves to 2 -> r2.address_change_notifier
       (no owner-side observer on r2's own address notifier)
  m0 is never reviewed again; m1 never moves
```

After:

```
r.size_change_notifier -> m0 review (stale r2; may notify a transient end, never past the
                          final value on growth) ; r2 moves
r2.address_change_notifier -> m0.size_observer -> m0.review_size_change
  -> span 3, end 2 -> m0.size_change_notifier -> m1 review -> m1.base 3 -> RegisterMap review
```

Idempotence: `Module.review_size_change` assigns and notifies only when the computed value
differs, so repeated reviews converge.

Why the last element only: the layout is sequential (each element is placed after its
predecessor's end), so any move of an earlier element that changes the owner's footprint
is followed by a move of the last element or by a size change the owner already observes.
An element pinned by `fixedAddress` that would be overrun raises `ConstraintError` at that
element, which is the intended rejection (FR-7). Subscribing to *every* element's address
was tried first and rejected (Alternatives).

FR-4 (`instances > 1`): `Module.review_size_change` realizes `instances[1:]` on every
review (`__realize_instance_addresses`), so the single added review recomputes every
instance footprint and the following module.

Add-field transaction (all three `add_field` paths):

```
snapshot: register size_bits, next_field_index, set_collection.next_module_global_field_index,
          (link path) existing field's size
guard on (Register.review_size_change returns early)
grow register size                     # may raise: register's own fixedSizeMemoryUnits
(link path) grow existing field size   # field notifies; guarded register ignores it
notify register size observers         # ripple may raise (FR-6, FR-7); see divergences below
map_bits + field_set + fields dict     # validated before mutating; commit last
subscribe register to the field's size notifier   # after commit
guard off (`try/finally`, after any restore and re-notify, so the restored size is not
          re-derived and an exception cannot leave the guard stuck on)
on any exception: restore snapshot, re-run next_field_index mirror, re-notify, re-raise
  restore uses the NOTIFYING size setter (`__element_size.size_bits = x`), because that
  notification is what recomputes the instance's end address; the link path restores the
  existing field through `Field.__setitem__("size", old)` with the guard still set
NO final Register.review_size_change: it sizes from the sum of mapped interval widths and
  would shrink a register whose bits are mapped above a gap (see risk 8)
```

State inventory for the restore: register `__element_size`, `__next_field_index` and its
`RegisterData` mirror, the map-wide `next_module_global_field_index`, the existing field's
`size` (link path), and nothing else, because everything that is not in the snapshot is
written after the ripple. `map_bits` validates fully before mutating (`core/bits/_bitmap.py`),
so a `map_bits` failure leaves nothing to unmap; a unit test pins this assumption.
`set_collection.field_set` is a plain `ElementSet`, so adding to it cannot reject a
duplicate name (the unused `FieldSet` class would; corrected at task 8). The no-unmap
argument therefore assumes the commit steps after `map_bits` do not raise.

Divergences recorded at task 8 (2026-12-07):

- The ripple does not run inside `notify_or_restore`. That helper only restores when the
  notification itself raises, and re-runs the same callable; `map_bits` and the commit need
  the same restore. One `try/except` covers everything from counter advance to commit.
- The rollback re-notifies with `Observable.notify_observers_best_effort`, which carries on
  past a failing observer. With a plain notify, the owning module (first observer) rejects
  against the not-yet-moved next register, the loop stops, and that register stays at the
  grown-size address, also after the constraint is loosened. The state inventory above is
  therefore not the whole story: neighbours' addresses move during the ripple and are put
  back only by the re-notification.
- The subscription to the field is made just after the `try` block; it cannot raise in
  practice.
- A failure part way through the commit (after `field_set.add`) is not undone. Only
  reachable by fault injection; accepted.

Divergences recorded at task 9 (2026-12-08):

- The global field counter restore is conditional (risk 11), not a plain snapshot restore.
  It runs before the size restore and re-notification.
- New step for a new global field, after the ripple and before `map_bits`: if a global
  field of that name now exists, raise `ConfigurationError` and roll back. It must precede
  `map_bits` because the rollback does not unmap. The check lives in `Register`: switching
  `field_set` to `FieldSet` would reject only after `map_bits`, and could reject files
  that load today.

## Constraint interactions

"Today" below means before this spec's changes (`d905305`).

- No constraint type changes; constraints re-validate on notifications they already
  observe (constitution §3).
- Module `fixedSizeMemoryUnits`: today the add does not raise and a later read of
  `span_memory_units` raises "Fixed size exceeded, 3 (current), 2 (constraint)", leaving
  the field added. After the change the ripple raises inside the transaction and the
  restore undoes the growth (FR-6).
- Following module `fixedAddress`: today the add succeeds and the module stays at its fixed
  address although the preceding footprint now ends past it. After the change the following
  module's own review (its `__previous_module` observer) re-applies the constraint during
  the ripple and raises `ConstraintError` (FR-7). The restore re-notifies; the owner's
  re-review comes from the new last-element subscription once the registers move back.
- Register's own `fixedSizeMemoryUnits`: already raised by `__review_register_size`, but
  after `next_field_index` and the global counter were advanced, so `to_yaml_data()` differs
  after the rejection today. The transaction snapshot covers it (FR-8).

## API surface

No new public API and no YAML change (constitution §6): files on disk are already correct
because load builds registers with their fields before placing the module. Behavioural
change: `Register.add_field` / `RegisterInstance.add_field` can raise `ConstraintError`
where today they return and leave a stale or inconsistent map; in those cases the map is
now unchanged. `ElementList.discard` is internal.

## Alternatives considered

- **Subscribe the owner to every element's own address notifier** (tried: monkeypatch,
  all requirement scenarios correct). Rejected: each register move triggers a module review
  that scans all registers (O(n²) per ripple), module reviews are re-entered from inside
  `Module.review_address_change`, and the existing `test_constraint_setters_atomic.py`
  case `module_fixed_address_pushes_past_next_fixed` then reports `0x21` where the correct
  final value is `0x22`: the rejection fires on a transient state, so a valid final
  configuration could be rejected spuriously. The last-element subscription passed the
  same scenarios and that test unchanged.
- **Direct call from the register into the module.** Rejected: constitution §2.
- **Recompute the span lazily on read.** Rejected: leaves `m1.base_address` stale and moves
  cost to every read.
- **Reorder observers so the module is notified last.** Rejected: subscription order is
  accidental and a move after the size notification would still be missed.
- **Replace the constraints-address subscription** instead of adding to it. Rejected:
  keeping both is additive and observer de-duplication makes it harmless; removal would
  need a per-element-type proof for no benefit.
- **Notify after commit with a full undo log (unmap bits, remove from sets).** Rejected:
  the ripple can run before the commit, so a scalar snapshot suffices and unmapping is
  never needed. Costs the guard flag; the alternative costs an inverse for every step.
- **Pre-flight validation without mutating.** Rejected: needs a second implementation of
  placement and constraint logic for the following modules.

## Export impact

None. Exporters read values the domain model produced (constitution §9); `export-map` loads
from YAML and already sees correct values. A map exported straight from a live Python
object built incrementally now matches the one exported after reload.

## Test plan

Unit (`tests/ci/unit/...`, mirroring package layout):

- `ElementList`: owner notified on last element's address change; subscription moves when
  an element is appended; `discard` restores the previous last element's subscription;
  existing owner subscriptions unchanged.
- `Register.add_field`: observer that raises leaves size, `next_field_index` (and mirror),
  global counter, field set, fields dict, bit map and field subscription unchanged and the
  original exception propagating; a retry of the same name works. Covered for the new
  local and new global paths; existing local and global paths are task 10.
- `Register.review_size_change` ignores notifications while the guard is set, and the guard
  is cleared after both success and failure; `map_bits` forced to raise after the ripple
  restores size.
- Gapped layouts keep their size: a first field at (8, 15) on a fresh register, and
  re-mapping an existing field from (0, 7) to (8, 15), leave `size_bits == 16`.
- Register's own `fixedSizeMemoryUnits` rejection: the owning `RegisterMap.to_yaml_data()`
  equal before and after for local and global fields.

Integration (`tests/ci/integration/test_register_size_ripple.py`): one test per acceptance
criterion in `requirements.md`, including re-mapping an existing field (FR-10), the three
rejection cases with unchanged-state and round-trip assertions, a shared global field
re-mapped so that the register being added to, or its module chain, rejects (a
`fixedSizeMemoryUnits` or following `fixedAddress`; unchanged-state and round-trip for the
adding register's module chain and the shared field's size), `instances = 2`, no
following module, the last register, and a parametrized live-versus-reloaded check over
the FR-5 orders. Plus: a middle register with `fixedAddress`/alignment, asserting the
module's `review_size_change` call count is at most 1 + (number of registers whose address
changed), the base flow being one stale review on the grown register's size notification
plus one per moved register; a
module move (fixed-address change) with `instances > 1` and
alignment asserting the final values; `RegisterMap.add_module` first placement; and the
existing `test_*_atomic.py` files unchanged apart from dropping the stale-baseline workaround in two of them (behaviour assertions unchanged).

## Open questions / risks

1. **Cost gate.** Spike first: time the largest existing fixture and a synthetic
   500-register incremental build before and after and record both here. Bound (decided
   here, to be confirmed with this document's approval): incremental build time no more than
   1.25 times baseline on each 500-register synthetic build in the table below, including the
   growth build (amended 2026-12-03, user decision), and no growth in module review
   count beyond the formula in the test plan. If over, mitigate (skip review
   while the owner is mid-review, or track the last end address) before landing.

   Sequencing (amended 2026-12-03, user decision): tasks 4 and 6 are committed together
   before the gate is measured, so the flag lands first; the gate (task 5) still blocks
   task 7 onward, and the change is not accepted or released until it passes.

   **Baseline (task 1, 2026-12-03, `d905305`, Python 3.14.0, Apple M1 Pro, AC power).**
   Timings are the minimum of repeated runs; medians varied by about 20% between runs, so
   task 5 compares minima, run back to back with a re-measured baseline.

   | Case | Min time | `Module.review_size_change` calls |
   |---|---|---|
   | load `tests/ci/export/yaml/test-export.yml` x50 (11 runs) | 0.311 s | 350 |
   | build 500 registers, one module (11 runs) | 1.637 s | 502 |
   | build 500 registers, with a following module (11 runs) | 1.662 s | 1005 |
   | as above plus a second field that grows each register while last (7 runs) | 3.006 s | 2005 |
   | grow every register after the build, 50 / 100 / 200 registers (3 runs) | 0.009 / 0.032 / 0.115 s | 99 / 199 / 399 |

   The first three builds use one 8-bit field per register, which never grows a register;
   the last two rows are the ones that exercise the new subscription on `add_field`.
   Build order: `add_module("m0")`, then (where present) the following module `m1` with one
   register, then for each register `add_register` on `m0` and its `add_field` calls.

   **Gate result (task 5, 2026-12-03): passed.** Old code (`d905305`) and new code
   (`b181fe6`) measured on the same machine in 6 alternating rounds, best of 3 runs per
   case per round; values are the minimum over all rounds. This re-measured old column
   supersedes the task 1 table as the gate baseline. The 300 row was measured separately
   (4 alternating rounds).

   | Case | Old | New | Ratio | Module reviews old / new |
   |---|---|---|---|---|
   | load `test-export.yml` x50 | 0.305 s | 0.317 s | 1.04 | 350 / 450 |
   | build 500, one module | 1.544 s | 1.547 s | 1.00 | 502 / 502 |
   | build 500, following module | 1.565 s | 1.536 s | 0.98 | 1005 / 1505 |
   | build 500, with growth | 2.820 s | 2.808 s | 1.00 | 2005 / 3005 |
   | grow every register after build, 50 | 0.008 s | 0.011 s | 1.36 | 99 / 199 |
   | grow every register after build, 100 | 0.027 s | 0.038 s | 1.40 | 199 / 399 |
   | grow every register after build, 200 | 0.098 s | 0.135 s | 1.38 | 399 / 799 |
   | grow every register after build, 300 | 0.198 s | 0.259 s | 1.31 | 599 / 1199 |

   Every 500-register build is within the 1.25 bound. The review formula (per operation, at
   most 1 + registers whose address changed, per module) held with no excess in 100-register
   probes of the one-module, following-module, growth and grow-after builds. The grow-after
   rows exceed 1.25 but are not 500-register builds, so the bound does not cover them (a
   500-register grow-after run is not possible, see risk 9).

   **Known cost.** Passing the gate does not mean no slowdown. Growing registers after the
   build is about 1.3 to 1.4 times slower with roughly twice the module reviews. Review
   totals also rose by about half in the following-module and growth builds, and from 350
   to 450 on fixture load, with build time inside the bound.

2. **Last-element rule and unplaced elements.** The rule assumes sequential placement. The
   spike must confirm with a register pinned by `fixedAddress` in the middle, and an
   alignment constraint on a middle register, that the module end still follows.

   **Confirmed (task 1, 2026-12-03).** Three 1-unit registers `a`, `b`, `c` plus a following
   module, live and reloaded values identical in every case: `b` with `fixedAddress = 8`
   gives module end 9, span 10, next module 10; `b` with `alignmentMemoryUnits = 4` gives
   end 5, span 6, next module 6; both still hold after `a` grows to 2 units (the pinned or
   aligned register absorbs the growth). `b` with `fixedAddress = 2` and `a` grown to 3
   units raises `ConstraintError`. In all non-raising cases the module end equals the last
   register's end, which is also the maximum register end.
3. **RegisterMap owner untouched.** The map keeps hearing module changes through the
   existing size notification and needs no new subscription. `RegisterMap.review_size_change`
   has no guard for a module without an end address. An integration test for
   `add_module` first placement and load stays in the plan to pin it.
4. **Guard flag on a shared global field.** Other registers holding the same global field
   receive its size notification through their unguarded size observer and run
   `review_size_change`, which sizes from the sum of mapped interval widths. A register
   with a contiguous layout does not change; a register with a gap shrinks (risk 8,
   pre-existing and now reachable by FR-10 on a shared field). The two-register test uses
   both a contiguous and a gapped second register and pins the observed behaviour; if the
   gapped case shrinks, that is recorded as the pre-existing defect, not asserted as
   correct. The restore cannot undo that shrink (restoring the field size triggers another
   review that leaves the gapped sharer shrunk), so FR-10 atomicity is stated for the
   register being added to and its module chain; sharers with a gap are explicitly out of
   its guarantee. A sharer cannot be the *source* of a rejection here: its own mapped
   intervals do not change, so it cannot be pushed over its own `fixedSizeMemoryUnits`.
5. **Restore is best effort if the re-notify fails.** Same limit as the memory, constraint,
   field and `add_register` rollbacks (4650042 and following); logged, original error
   propagates.
6. **Pre-commit window.** Observers hear the register grew before the field is mapped.
   Reviews read only end addresses and sizes; the guard blocks the register's own re-derive.
   A future observer that reads the bit map during this notification must move after the
   commit.
7. **Doc drift.** 001 `design.md` "Typical ripple" and its cited line numbers need the
   extra hop; done as a task in `tasks.md`, not left to chance.
8. **Pre-existing: gapped registers shrink on a later review.** `Register.review_size_change`
   sizes from the sum of mapped interval widths while `add_field` sizes from the highest
   mapped bit, so a register with bits mapped above a gap (first field at (8, 15)) drops
   from 16 to 8 bits on any later `Register.review_size_change`, for example via a field
   size notification (`RegisterInstance.review_size_change` is a no-op). This change does
   not introduce or fix that
   (non-goal 1); it is why the transaction ends without a final review. Worth its own
   issue.
9. **Pre-existing: ripple recursion depth (found in task 1).** Address propagation recurses
   once per following register. On `d905305`, with the default recursion limit of 1000,
   growing the first register of a module followed by another module works up to 332
   registers and raises `RecursionError` above that (`add_field` on an already-placed
   register). This change adds a module review at the end of the chain, so it can lower
   that limit slightly; task 5 re-measures it. Removing the recursion is outside this
   spec. State after a `RecursionError` was not examined.
   Re-measured at task 5 (`b181fe6`): the limit is 325 registers.
10. **Task 7 was not behaviour neutral (recorded at task 7).** `__size_change_made` did
    not trigger a size review; it triggered a trailing size *notification*. `add_field`
    now notifies once when the register size differs from its size on entry, and the body
    moved to a private method so the guard's `try/finally` stays small. Observed
    differences, compared against `29963c5`:
    - A growing re-map of an existing field keeps the grown size ((0, 7) then (8, 15):
      16 bits, was 8) and notifies once with it (was twice, both at 8). With `r2` and a
      following module `m1`: `r2` start 2, span 3, `m1.base_address` 3 (was 1, 2, 2).
    - Until tasks 10 and 11, the same re-map under a module `fixedSizeMemoryUnits` or a
      following module `fixedAddress` now raises `ConstraintError` (was a silent success
      that left the register at 8 bits) and leaves the map partly changed.
    - The old flag stayed set after YAML load, so the next `add_field` sent one extra
      notification. That notification is gone.
    - **Interim regression, closed by tasks 8 to 10:** the old flag also stayed set when
      `add_field` failed after growing the register, so the next successful add resynced
      the module. It no longer does: after a rejected overlapping add followed by a
      non-growing add, `r2` start, span and `m1.base_address` stay at 1, 2, 2 (were 2,
      3, 3) although `r` is 16 bits. The state straight after the failure is the same as
      before task 7. Do not release between task 7 and task 10.
    - **Status after task 8:** closed for a rejected *new* local field. For a new global
      field size and module are restored too, but see the counter below. Still open for both link-to-existing paths: after a
      rejected overlapping re-map and a non-growing add, `r` is 16 bits with `r2` start 1,
      span 2, `m1.base_address` 2. A link rejected by a module constraint also leaves the
      map partly changed, and `to_yaml_data()` raises `ConstraintError` (same before task
      8). Task 10 closes both. A rejected new global field still leaves the global field
      counter advanced (task 9; numbering gap only).
    - **Status after task 9:** closed for both new field paths; the global field counter is
      restored too (conditionally, risk 11). Only the two link-to-existing paths remain
      (task 10).
11. **`add_field` is not re-entrant (task 8).** A user size observer that calls `add_field`
    on the same register now runs before the outer add has mapped its bits. The inner call
    clears the guard, and if the outer add then fails, its rollback restores the size and
    field counter underneath the inner field (duplicate structured names possible). The
    inner field stays committed and mapped above the restored size: when the outer add
    was rejected by a module `fixedSizeMemoryUnits`, `to_yaml_data()` then raises, so the
    map cannot be saved. No library observer calls `add_field`.
    Decided 2026-12-07 (user): nested `add_field` on the same register raises
    `ConfigurationError` (task 8a).
    **Done (task 8a).** `add_field` raises before setting the guard, so a rejected inner
    call cannot clear the outer call's flag. It applies on every outer path and through
    `RegisterInstance.add_field`. Rollback of a propagated rejection is only as complete
    as the outer path's: new field paths are complete since task 9 (global field counter
    included), link paths wait for task 10.
    **Nested adds on other registers (not rejected; probed at task 8a):**
    - An outer rollback leaves the inner field, its register's size and its local field
      counter intact. In a two-module map the result equals the map with the inner add
      alone.
    - **Global field counter (task 9, done).** It is restored only if it still holds the
      value the outer allocation left. With a surviving inner global add (or `add_module`,
      which draws from the same counter) it has moved on, and rewinding would hand out the
      inner name again; the outer field's index then stays unused (numbering gap only). A
      nested add that is itself rolled back restores its own index first, so the outer one
      is still restored.
    - **Same global name (exposed by task 8, closed by task 9).** An observer adding a
      global field with the same name on another register during an outer new global add
      used to leave two global fields of that name, and the next `add_field` of the name
      raised `AssertionError`. Decided 2026-12-07 (user): the outer add re-checks the name
      after the ripple and before `map_bits`, raises `ConfigurationError` and rolls back. The inner field survives
      and later global adds of the name link to it.
12. **Exposed by this spec: a rejected register constraint change strands the next
    register (found at task 8).** Setup: module `m0` has `fixedSizeMemoryUnits = 2` and
    holds `r`, `r2`. Setting register `r["constraints"]["fixedSizeMemoryUnits"] = 2`
    raises `ConstraintError`, `r` returns to 8 bits, `r2` stays at address 2 and
    `m0.span_memory_units` raises; loosening the module limit to 3 does not move `r2`
    back. Before this spec (`d905305`) the setter succeeded and the module went stale
    instead; the raise-and-strand behaviour starts with this spec's ripple. Same cause as
    the best-effort divergence above, but in the `ConstraintTable` rollback, which no FR
    or task here covers. Goal 3 of `requirements.md` is not met for this path. Decided
    2026-12-07 (user): fixed here, task 11a.

