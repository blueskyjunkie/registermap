# Tasks: Legacy Layer `structured_name` Wiring

Implements: `design.md` in this directory

Break the design into small, independently testable steps, roughly in implementation order.
Each task should be small enough to review on its own. Check items off as they're completed;
leave the checklist in the spec as the historical record of how the feature was actually
built (update it if the plan changes mid-implementation rather than deleting history).

Order follows `design.md`'s confirmed migration order (`Module` → `Register` → `Field`): each
class's in-memory assignment logic lands with its own tests before YAML persistence is wired
for all three together, since `RegisterMap.from_yaml_data`/backfill is inherently cross-cutting.

- [x] 1. Added `next_module_global_field_index: int = 0` to `SetCollection`
      (`core/set/__init__.py`) — the shared module/global-field counter. No behaviour change yet;
      nothing reads or writes it until task 3. Verified: `ruff format`/`ruff check` clean,
      `mypy registermap` clean (123 files), `pytest tests/ci/unit tests/ci/integration` — 868
      passed, unchanged from before this task.
- [x] 2. `Module`: added private `__structured_name: typing.Optional[StructuredName]` (imported
      from `core.io_model._names`), read-only `structured_name` property, and
      `__assign_structured_name(value)` — the assign-once method design.md left TBD, finalized
      here as a double-underscore-mangled private method (matching `013`'s confirmed
      private-method convention), raising `ConfigurationError` if `__structured_name` is already
      set. Also added `__next_register_index: int = 0` alongside it, per task 6's own text
      ("the counter added alongside `structured_name` in task 2") and design.md's Affected
      components table describing both in the same `Module` row. No caller wires either up yet
      (task 3/6's job).

      Verified: `ruff format`/`ruff check` clean, `mypy registermap` clean (123 files),
      `pytest tests/ci/unit tests/ci/integration` — 868 passed, unchanged (nothing calls the new
      property/method yet).
- [ ] 3. Wire `RegisterMap.add_module` (`core/_registermap.py:105-123`) to call
      `StructuredName.next_module_global_field(self.set_collection.next_module_global_field_index)`,
      assign the result to the new `Module`, and store the returned counter back onto
      `self.set_collection`.
- [ ] 4. Unit tests for `Module`: `structured_name` assigned at creation (`m0`, second module
      gets `m1`), assign-once guard rejects a second assignment attempt, existing
      `tests/ci/unit/core/elements/module/...` suite passes unchanged (FR-9).
- [ ] 5. `Register`: add private `__structured_name`, read-only `structured_name` property,
      assign-once setter (same shape as task 2), and private `__next_field_index: int = 0`
      (Register-scoped local-field counter — not consumed until task 10).
- [ ] 6. Wire `Module.addRegister` (`_module.py:197-217`) to call
      `StructuredName.next_register(self.structured_name, self.__next_register_index)` (using the
      `__next_register_index` counter added alongside `structured_name` in task 2), assigning the
      result to the new `Register`/`RegisterInstance`.
- [ ] 7. `RegisterInstance`: add `structured_name` property delegating to
      `self.__register.structured_name` (`_instance.py`, matching the existing `canonical_id`
      delegation at `:177`). No counter of its own.
- [ ] 8. Unit tests for `Register`/`RegisterInstance`: `structured_name` shape `m<N>.r<N>`,
      counter scoped per-module (two different modules can each produce an `r0`), delegation from
      `RegisterInstance` matches its wrapped `Register`, assign-once guard, existing
      `tests/ci/unit/core/elements/register/...` suite passes unchanged.
- [ ] 9. `Field`: add private `__structured_name`, read-only `structured_name` property,
      assign-once setter (same shape as task 2).
- [ ] 10. Wire `Register.addField`'s `create_new_field()` (`_register.py:269-312`) for both branches:
      local field (`not is_global`) calls
      `StructuredName.next_field(self.structured_name, self.__next_field_index)` using the
      counter from task 5; global field (`is_global`) calls
      `StructuredName.next_module_global_field(...)` against the shared
      `self.__set_collection.next_module_global_field_index` counter, the same one `add_module`
      (task 3) uses. Confirm `link_to_existing_global_field`/`link_to_existing_local_field`
      (`_register.py:314-353`) are left untouched — they reuse an existing `Field` object and must
      not reassign its `structured_name`.
- [ ] 11. Unit tests for `Field`: local shape `m<N>.r<N>.f<N>`, global shape drawn from the shared
      counter, the two link-existing-field paths preserve the original `structured_name` (don't
      mint a new one), assign-once guard, existing `tests/ci/unit/core/elements/field/...`
      suite passes unchanged.
- [ ] 12. Cross-class interleaving regression test: module, then a global field, then another
      module, assigned `m0`/`m1`/`m2` in that order (mirrors `005`'s own cross-class test, one
      layer up, at the legacy-API level).
- [ ] 13. Persist the new state in legacy YAML, all optional on read (constitution.md §6):
      `RegisterMap.to_yaml_data`/`from_yaml_data` (`core/_registermap.py:169-238`) gain
      `nextModuleGlobalFieldIndex`; `Module.to_yaml_data`/`from_yaml_data`
      (`_module.py:438-520,553-569`) gain `structuredName`/`nextRegisterIndex`;
      `Register`'s equivalents gain `structuredName`/`nextFieldIndex`; `Field`'s equivalent gains
      `structuredName`. For a freshly-created map (not loaded from a pre-`006` file), confirm
      save → reload round-trips every value and every counter exactly.
- [ ] 14. Resolve design.md's open "backfill wiring mechanics" question with a concrete
      prototype: does legacy `RegisterMap.from_yaml_data` route the whole `yaml_data` dict
      through `core.io_model.RegisterMap.load` once up front (reusing `005` task 12's backfill
      walk as-is) and have each class's own `from_yaml_data` read the already-backfilled values
      back out, or does each class backfill independently? Record the decision and rationale in
      design.md before implementing task 15.
- [ ] 15. Implement the chosen backfill path so a pre-`006` YAML file (no `structuredName`/
      counter keys at all) loads successfully and every module/register/field receives a freshly
      assigned, non-colliding `structured_name`, with every counter left in a state consistent
      with what it just backfilled.
- [ ] 16. Backward-compatibility test: hand-written pre-`006` YAML fixture loads via
      `registermap.load` successfully; every element gets a valid `structured_name`; save →
      reload → add a new module/register/field afterward and confirm its index doesn't collide
      with anything backfilled (mirrors `005`'s own equivalent test, one layer up).
- [ ] 17. Integration test: build a register map entirely through the legacy public API
      (`RegisterMap.add_module`, `Module.addRegister`, `Register.addField`/`addField(is_global=True)`),
      save, reload, add further elements, confirm no `structured_name` collisions anywhere in the
      map (round-trip of `005` FR-8's guarantee, exercised through the legacy layer end to end).
- [ ] 18. Cut over `Field.to_yaml_data`'s `parameter("parent", self.__parent_register.canonical_id)`
      (`_field.py:365-369`) to use the parent register's `structured_name` instead (FR-7, part 1) —
      safe once tasks 5–8 (Register migration) are in place.
- [ ] 19. Cut over `BitMap.to_yaml_data`'s `"destinationId": destination_data["destination"].canonical_id`
      (`core/bits/_bitmap.py`) to use the destination's `structured_name` (FR-7, part 2) — per
      design.md's cutover-timing note, do this last, once whichever element type a given bitmap
      can reference (including `Field`, tasks 9–12) has migrated.
- [ ] 20. Integration test: a saved register map's `field.parent` and bitmap `destinationId`
      values are `structured_name` tokens (not names), and loading that file back resolves
      references correctly (confirms tasks 18–19 didn't break bit-map/field-parent resolution).
- [ ] 21. Exporter regression test (design.md "Export impact"): render a small register map
      through `export/c` and `export/cpp`, assert no `m\d+(\.r\d+)?(\.f\d+)?`-shaped token
      appears anywhere in the generated source — the guardrail `005` task 14 described but
      couldn't add yet, now meaningful since `Module` (and by the time this task runs, `Register`/
      `Field`) have a reachable `structured_name`.
- [ ] 22. Update `docs/canonical-names.rst`'s "structured_name doesn't currently appear in [the
      legacy] format" caveat (added in `005` task 15), since after this spec it does.
- [ ] 23. Full local gate: `ruff format --check`, `ruff check`, `mypy registermap`,
      `pytest --cov=registermap --cov-report=term-missing tests/ci/unit tests/ci/integration`
      green, 90% coverage floor maintained (`pyproject.toml` `[tool.coverage.report] fail_under`).
