# Project Constitution

Non-negotiable principles for `registermap`. Every spec in `system/` and `features/` is
expected to comply with these; a design that needs to violate one must say so explicitly and
explain why, in its `design.md`, rather than doing so silently.

## 1. Order defines address, not the other way around

The register map's headline behaviour is that a module/register/field's position in its
parent's ordered list — combined with its own and its neighbours' sizes and any constraints —
*derives* its address. Addresses are never assigned directly by a spec or by user code except
through the `FixedAddress` constraint. A spec that needs a specific address should reach for
that constraint, not invent a new direct-assignment path.

## 2. Propagation goes through Observer/Observable, not direct calls

When one element's address or size can affect another's, the connection must be made with
`registermap/core/observable.py`'s `Observable` / `add_observer` mechanism (see
`core/observer/`), so a change ripples via `review_address_change()` / `review_size_change()`
rather than one element reaching into another and mutating it directly. New relationships that
need "when X changes, Y must react" should add an observer, not a callback bolted on elsewhere.

## 3. Constraints validate themselves against the memory space

A constraint (`registermap/core/constraints/constraints.py`) is responsible for re-checking itself
whenever the value it constrains might change — it does this by attaching a `ConstraintObserver`
to the memory space's notifiers, not by being re-run from some central validation pass. New
constraint types must follow this self-observing pattern via `ConstraintTable`.

## 4. New persistent data models are pydantic, wrapped for compatibility

`registermap/core/io_model/` is the pydantic-based source of truth for the eventual data model.
New structural or memory/constraint-related fields should get a corresponding pydantic model in
`core/io_model/` (or extend an existing one) rather than adding new hand-rolled YAML parsing to
the legacy `Parameter`/`from_yamlData`/`to_yamlData` path in `structure/elements/`. Where a
legacy `structure/elements/` class still needs to exist, it wraps the pydantic model (see
`core/memory/_configuration.py` wrapping `io_model.MemoryConfiguration`) and keeps exposing its
existing property API, so callers don't need to change.

## 5. Names are unique, scoped, and hierarchical

- Module names are unique within the register map.
- Register names are unique within their module.
- Local field names are scoped to their register.
- Global field names are unique across the *entire* register map, and share a single
  namespace with module names (fields are searched before modules — see
  `docs/canonical-names.rst`).

A spec introducing a new named element type must state which of these scopes it uses and
ensure `core/set/` (`SetCollection`/`ElementSet`/`FieldSet`) enforces it.

## 6. Backward compatibility of the YAML format is a compatibility surface

The primary source format of a register map is YAML. A field or structure removed or renamed
in YAML is a breaking change for every user's saved register map, not just an internal
refactor. Specs that change what gets serialized must call out compatibility impact
explicitly (migration needed? old field silently dropped? new field optional with a default?).

## 7. Match the surrounding code's convention

As of `016`, the PEP-8 cleanup is complete: `core/`, `constraints/`, and `export/` (which
replaced the long-removed `structure/`) are all snake_case with full type annotations, and
there are no legacy camelCase directories left to treat as a different style. The only
non-snake_case spellings that remain are individual conveniences — mostly the PascalCase
`RegisterType`/`FieldType`/`ModuleType` class-reference parameters and the camelCase Jinja2
template-context kwargs (see CLAUDE.md, "Mixed naming/style conventions"). A spec's design
should say which convention its implementation will follow, and it should be whichever
convention already governs the file/directory being changed — not a "cleanup" import of the
other style into unrelated code.

The project is gradually being changed towards PEP-8 compliance. Any new names must comply 
with PEP-8. Legacy names should only be changed to PEP-8 where there is no impact to users.

## 8. Tests are not optional, and coverage is a floor, not a target

`pytest.ini`/`pyproject.toml` enforces a 90% coverage floor (`fail_under`, kept in sync with
`.gitlab-ci.yml` and `.pre-commit-config.yaml`). A `tasks.md` for a feature must include tasks
for unit tests under `tests/ci/unit/` (mirroring the package layout) and, if the feature
touches whole-map load/save, the exporter, or cross-element constraint behaviour, integration
tests under `tests/ci/integration/`.

## 9. The exporter is a consumer of the domain model, not a second source of truth

`export/` renders `RegisterMap`/`Module`/`Register`/`Field` state to C/C++ via view classes
(`export/base/*`) and Jinja2 templates (`export/c/`, `export/cpp/`, shared logic in
`export/common_cpp_c/`). It must not duplicate address/size computation — it reads the values the
propagation mechanism already produced. A spec that needs new exported information should add
it to the domain model / view classes, not compute it freshly in a template.