# Tasks: Register Size Ripple to Module

Status: Approved
Implements: `design.md` in this directory

Order is test-first throughout: each task writes its failing test, then the minimal change.
Pause after every task for review and commit. FR numbers refer to `requirements.md`.
Tasks 2 to 5 fix the stale module (design part 1) and gate its cost before anything is
built on it; tasks 6 to 11 make `add_field` transactional (design part 2); tasks 12 to 16
pin behaviour, docs and the final gate.

- [x] 1. **Spike: baseline cost and layout assumptions** (design risks 1, 2). No production
      change. Time the largest existing integration fixture and a synthetic 500-register
      incremental build (add module, add registers, add fields) on the current code; count
      `Module.review_size_change` calls for that build. Also confirm with a probe that a
      middle register pinned by `fixedAddress`, and one with an alignment constraint, leave
      the module end following the last register. Record the numbers and result under
      design.md "Open questions / risks" 1 and 2. Keep the probe script in the scratchpad,
      not the repo.
- [x] 2. `ElementList.discard(key, element)` (`core/elements/base/_element.py`). Unit tests first in
      `tests/ci/unit/core/elements/base/`: removes the element and the owner-side
      subscriptions the list added for it (size notifier, constraints address notifier);
      tolerant of an absent observer or key; removes only an entry that is the given element
      (identity guard, a duplicate-name rejection must not delete the existing element);
      observer-count unchanged after add-then-discard.
      (Divergence: signature takes `element` for the identity guard; see design.md.)
- [x] 3. `observe_last_address` flag on `ElementList`. Unit tests first: with the flag,
      owner is notified when the last element's own `address_change_notifier` fires and not
      when a middle element's does; subscription moves to the new last element on append;
      `discard` of the last element re-points to the previous one; subscription is made only
      after `previous_element` assignment and the first address review; without the flag
      (RegisterMap's modules list) behaviour is unchanged.
      `discard` of a non-last element raises and changes nothing (amended 2026-12-03).
- [x] 4. Enable the flag in `RegistersParameter` (`core/elements/module/_parameters.py`).
      Integration test first (`tests/ci/integration/test_register_size_ripple.py`, created
      here): the reproduced scenario, `r.add_field("wide", (8, 15))` on a register in `m0`
      followed by `r2` and module `m1`: span 3, end 2, `m1.base_address` 3, live equals
      reload. (FR-1, FR-2, FR-3, FR-9)
      Built together with task 6 in one commit, so no commit has the flag on while rollback
      still uses `del` (amended 2026-12-03, user decision).
- [x] 5. **Cost gate** (the only cost-bearing change has landed): repeat the task 1
      measurements on the changed code. Pass when the 500-register incremental build is at
      most 1.25 times baseline and module review count does not exceed the design formula
      (at most 1 + registers whose address changed, per operation, per module). Record both sets of numbers in
      design.md risk 1. If over, stop and surface to the user with the proposed mitigation
      (skip review while the owner is mid-review, or track last end address) before
      building further; tasks 7 onward do not start until this passes (task 6 lands with task 4, ahead of this gate).
      The 1.25 bound applies to every 500-register row of the baseline table, including the
      growth build (amended 2026-12-03).
- [x] 6. `Module.__discard_added_register` uses `ElementList.discard`
      (`core/elements/module/_module.py`). Existing
      `tests/ci/integration/test_module_add_register_atomic.py` cases stay green; add a case
      where the failing add happens after the last-element subscription exists (the
      subscription is restored to the previous last register).
      `discard` raises for a non-last entry; the rollback relies on the discarded register being
      last, so that this never replaces the original exception.
- [x] 7. Guard flag on `Register.review_size_change` (returns early while set) and removal of
      `__size_change_made` (`core/elements/register/_register.py`). Existing tests stay
      green (first planned as a pure refactor; see the divergence note). Unit tests first: guard blocks a size review while set and
      is cleared after success and after failure; a first field at (8, 15) on a fresh
      register, and an existing field re-mapped from (0, 7) to (8, 15), keep
      `size_bits == 16` (no final size review).
      (Divergence: not behaviour neutral. A growing re-map now keeps 16 bits, so the
      size part of the task 10 integration test already holds and its RED must come
      from rollback; a failed growing add is no longer resynced by the next add until
      tasks 8 to 10 land. See design.md risk 10.)
- [x] 8. `add_field` transaction for the **new local field** path. Unit tests first
      (`tests/ci/unit/core/elements/register/`): a raising size observer leaves `size_bits`,
      `next_field_index` and its `RegisterData` mirror, the global counter, field set, fields
      dict, bit map and field subscription unchanged with the original exception
      propagating; retry of the same name works; `map_bits` forced to raise after the
      ripple restores size.
      (Divergence: one `try/except` instead of `notify_or_restore`, and a best-effort
      re-notify, needed so a module-constraint rejection moves the next register back. The
      new global path shares the code, so only its global counter is left for task 9. For a
      new local field the task 11 rejections (FR-6, FR-7, FR-8) already hold, so those
      tests will be characterization; FR-6 has its regression test now. See design.md.)
- [x] 8a. Reject nested `add_field` (added 2026-12-07, user decision; design.md risk 11).
      Unit tests first: `add_field` on a register whose `add_field` is still running (called
      from a size observer) raises `ConfigurationError` and changes nothing; the outer add
      rolls back when the observer lets it propagate; the register accepts `add_field`
      afterwards. (Done. Rollback asserted for the new local path only; global counter is
      task 9, link paths task 10. Nested adds on other registers: see design.md risk 11,
      which constrains how task 9 restores the global counter.)
- [x] 9. Transaction for the **new global field** path. Unit tests first: same assertions
      as task 8 plus `set_collection.next_module_global_field_index` restored, but only if it
      still holds the value this add's allocation left (design.md risk 11). Also (added
      2026-12-07, user decision): re-check the global name after the ripple and before `map_bits`; if a global
      field of that name now exists, raise `ConfigurationError` and roll back.
      (Done. The rest of the transaction was already shared with task 8, so the repeated
      task 8 assertions are characterization. See design.md task 9 divergences.)
- [ ] 10. Transaction for the **link-to-existing field** path (re-map, FR-10), local and
      global. Unit tests first: existing field's `size` is in the snapshot and restored on
      failure through `Field.__setitem__("size", old)` with the guard set (this is the
      RED); integration test, characterization since task 7 (it already passes):
      `r.add_field("f", (8, 15), (8, 15))` grows the register to 16 bits, `r2` start 2, span
      3, end 2, `m1.base_address` 3, live equals reload. A link rejected by a module
      `fixedSizeMemoryUnits` or following-module `fixedAddress` leaves `to_yaml_data()`
      equal before and after.
- [ ] 11. Rejection cases. Unit tests first: register's own `fixedSizeMemoryUnits` rejection
      leaves the owning `RegisterMap.to_yaml_data()` equal before and after, for local and
      global fields (FR-8).
      Integration (`test_register_size_ripple.py`): module `fixedSizeMemoryUnits` (FR-6),
      following module `fixedAddress` (FR-7) and register's own `fixedSizeMemoryUnits`
      (FR-8, local and global fields) reject with `ConstraintError`, whole-map state
      unchanged (snapshot, `to_yaml_data()`, save/load round-trip), and the same `add_field`
      succeeds afterwards on a valid configuration.
- [ ] 11a. Constraint setter rollback moves neighbours back (added 2026-12-07, user
      decision; design.md risk 12). Integration test first: module `fixedSizeMemoryUnits = 2`
      holding `r`, `r2`; setting `r["constraints"]["fixedSizeMemoryUnits"] = 2` raises
      `ConstraintError`, `r2` returns to address 1, `to_yaml_data()` is equal before and
      after. The fix is in the `ConstraintTable` rollback.
- [ ] 12. Remaining acceptance criteria, layout side (`test_register_size_ripple.py`):
      `instances = 2` (span 6, end 5, `m1.base_address` 6), no following module (span 3,
      end 2), last register of the module (regression guard, FR-5 d), global field in a
      second register (r2 start 2, span 3, end 2, `m1` 3), FR-5 orders parametrized live
      versus reloaded.
- [ ] 13. Remaining acceptance criteria, interaction side: shared global field rejected by
      the adding register's module chain (unchanged state; gapped sharers outside the
      guarantee, pin observed behaviour per design risk 4); middle register with
      `fixedAddress`/alignment (module review count at most 1 + registers whose address
      changed); module move with `instances > 1` and alignment; `RegisterMap.add_module`
      first placement.
- [ ] 14. Remove the "Register.add_field growth does not ripple to the module (separate
      known bug)" baseline workaround in
      `tests/ci/integration/test_constraint_setters_atomic.py` and
      `tests/ci/integration/test_field_setters_atomic.py`: compare against the live
      `to_yaml_data()` now that it equals the reloaded one. Behaviour assertions unchanged.
- [ ] 15. Update `specs/system/001-domain-model-and-propagation/design.md`: "Typical
      ripple" gains the register-address to module hop; refresh the cited line numbers
      (e.g. `_element.py:65`). Update `AGENTS.md` only if a claim there is made false.
      `docs/*.rst`: N/A, bug fix, no documented behaviour changes (verify with a grep for
      `add_field` and "span" in `docs/` before ticking).
- [ ] 16. `uv run ruff format` / `uv run ruff check` / `uv run mypy registermap` clean;
      `uv run pytest --cov=registermap --cov-report=term-missing tests/ci/unit` above the
      90% floor, plus `uv run pytest tests/ci/integration`; all five harnesses together
      (`make -C tests/ci/export/{c,cpp,rust,yaml,svd} all`); re-run the task 5 measurement
      once more on the final code. `CHANGELOG.md` `### Fixed` entry is added by
      `sdd-implement-spec` after the last task, not here.
