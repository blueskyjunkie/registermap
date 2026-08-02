# Tasks: <Feature Name>

Implements: `design.md` in this directory

Break the design into small, independently testable steps, roughly in implementation order.
Each task should be small enough to review on its own. Check items off as they're completed;
leave the checklist in the spec as the historical record of how the feature was actually
built (update it if the plan changes mid-implementation rather than deleting history).

- [ ] 1. <task> — e.g. "Add `alignment_memory_units: int | None` to
      `core/io_model/constraints.py`"
- [ ] 2. <task> — e.g. "Wrap it in `constraints/constraints.py::AlignmentMemoryUnits` per the
      existing wrapping pattern"
- [ ] 3. Unit tests for the new/changed component(s)
- [ ] 4. Wire up observer/constraint registration (if applicable)
- [ ] 5. YAML round-trip support + compatibility check (if applicable)
- [ ] 6. Export view class + template changes (if applicable)
- [ ] 7. Integration test(s) covering the end-to-end behaviour
- [ ] 8. Update relevant `docs/*.rst` if user-facing behaviour changed
- [ ] 9. `ruff format` / `ruff check` / `mypy` clean; coverage floor maintained