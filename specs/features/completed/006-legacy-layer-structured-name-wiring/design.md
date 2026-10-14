# Design: Legacy Layer `structured_name` Wiring

Status: Complete
Implements: `requirements.md` in this directory

**Correction (post-implementation, spec-reviewer audit): this design predates
`specs/system/004-io-model-migration/`'s RM5-RM7 completion and describes a mechanism RM7 later
replaced.** `structured_name` *was* implemented per this spec's intent (see `_field.py:96`
`__structured_name`, `:294` `_assign_structured_name`; `_module.py:336`
`self.__base.structured_name = value`), but the plumbing below is stale in two ways:
1. `Module`/`Field` no longer have `to_yaml_data`/`from_yaml_data`/`__decode_module` at all —
   RM7 deleted them. Both classes now hold a private `__base: ModuleData`/`FieldData` (a real
   `004`-style wrap) with a `from_data(model)` classmethod, contradicting this design's central
   "deliberately not a full wrap" framing (Domain model changes, Alternatives #1) — the full wrap
   happened anyway, just later and for reasons independent of this spec.
2. `core/bits/_bitmap.py` no longer has a `to_yaml_data` method or a `destinationId`/
   `canonical_id` string literal at all — bit-map YAML representation now goes through
   `io_model.BitMapData` (see `specs/features/completed/005-structured-name-vs-canonical-id/design.md`'s
   `BitMapData.create`), not the one-line value swap the Affected components table describes.

The "Affected components"/"Domain model changes"/"Alternatives considered" sections below are
left as originally written — they're the historical record of what was decided and why — rather
than rewritten to match the mechanism that actually shipped, which would need its own design
pass to describe accurately. Treat every `to_yaml_data`/`from_yaml_data`/`__decode_module`
reference below as describing the pre-RM7 mechanism this spec was implemented against, not
current code. Likewise, every `addRegister`/`addField`/`addModule` (camelCase) method name below
predates `specs/features/completed/013-structure-to-core-elements-migration/`'s PEP-8 cleanup — current
names are `add_register`/`add_field`/`add_module`.

## Summary

Give `Module`, `Register` (not `RegisterInstance` — see below), and `Field` a `structured_name`,
assigned once at creation through the legacy public API, and thread the counter state each
needs through the classes that already exist to do it. This is deliberately **not** a full
`004`-style wrap of these classes around `ModuleData`/`RegisterData`/`FieldData` — investigation
below shows those pydantic models require fields (`constraints`, `registers`, `instances`,
`bit_map`, ...) that the legacy classes hold as live Observer-driven objects with no `io_model`
equivalent yet, so constructing a real `ModuleData`/`RegisterData`/`FieldData` at this point
would mean fabricating data these classes don't actually have in `io_model` shape. Instead, each
class gains a single new typed private field — a `StructuredName` — assigned via the same
pure counter primitives (`core/io_model/_names.py`'s `StructuredName.next_module_global_field`/
`next_register`/`next_field`) `ModuleData.create`/etc. already wrap, without instantiating those
factories or the models they belong to. This keeps the change proportional to what `requirements.md`
Goal 1 actually needs (a value plus a counter), consistent with `004`'s incremental philosophy
taken one step further: per-field, not just per-class.

## Correction to `requirements.md` FR-1–FR-4 wording

FR-1–FR-4 say `structured_name` assignment happens "by constructing (or delegating to)" the
`io_model` `*Data.create` factories. Having now read those factories'
signatures (`core/io_model/module.py:34-59`, `register.py`, `field.py`), `ModuleData.create`
requires `constraints`/`instances`/`registers`, `RegisterData.create` requires `constraints`/
`bit_fields`/`bit_map`/`mode`, `FieldData.create_local`/`create_global` require `reset_value`/
`size` — none of which the legacy classes have in `io_model`-typed form today. This design
calls the lower-level `StructuredName.next_*` staticmethods directly instead (same primitives,
same assignment rules — `005` design.md confirms they're pure functions over the caller's
counter value, "not a stateful generator... per the correctness reasoning"). FR-1–FR-4's intent
(assignment rules, counter scoping) is unchanged; only the mechanism is narrower than originally
worded. `005` design.md made an analogous correction to its own load-path plan without
rewriting `requirements.md`, and this design follows the same precedent.

## Affected components

| Component | Change |
|---|---|
| `registermap/core/set/__init__.py` (`SetCollection`) | New `next_module_global_field_index: int = 0` attribute — the shared module/global-field counter (`005` FR-1/FR-2). Chosen as the home for this counter because `SetCollection` is already threaded to every place that needs it (`RegisterMap.set_collection`, `Module.__init__`'s `set_collection` param, `Register`/`RegisterInstance`'s `set_collection` param) — see Alternatives. |
| `registermap/core/elements/module/_module.py` | New private `__structured_name: typing.Optional[StructuredName]`, read-only `structured_name` property, assign-once setter/method used only by `RegisterMap.add_module` and `Module.from_yaml_data`. New `__next_register_index: int` counter (Module-scoped, backs `Register.structured_name`'s `.r<N>` component). `to_yaml_data`/`from_yaml_data`/`__decode_module` (`_module.py:438-520,553-569`) gain a `structuredName`/`nextRegisterIndex` key pair, optional on read (absence = pre-`006` file). |
| `registermap/core/elements/register/_register.py` | Same shape as `Module`: private `__structured_name`, read-only property, assign-once setter, new `__next_field_index: int` counter (Register-scoped, local fields only). `structured_name` lives here, not on `RegisterInstance` — see "Why `Register`, not `RegisterInstance`" below. |
| `registermap/core/elements/register/_instance.py` | New `structured_name` property delegating to `self.__register.structured_name`, matching the existing `canonical_id` delegation at `_instance.py:191-192`. No counter of its own. |
| `registermap/core/elements/field/_field.py` | Private `__structured_name`, read-only property, assign-once setter. Assignment call added in `_register.py`'s `create_new_field()` (`_register.py:269-312`, the only place a new `Field()`/`Field(parent=self)` is actually constructed — `link_to_existing_global_field`/`link_to_existing_local_field` reuse an existing `Field` and must NOT reassign its `structured_name`). `to_yaml_data`'s existing `parameter("parent", self.__parent_register.canonical_id)` (`_field.py:365-369`) changes to use the parent register's `structured_name` once the parent `Register` is itself migrated (FR-7) — see Open questions for sequencing. |
| `registermap/core/bits/_bitmap.py` | `to_yaml_data`'s `"destinationId": destination_data["destination"].canonical_id` changes to the destination's `structured_name` (FR-7), once whichever element type it references is migrated. This is a one-line value swap in the existing method, not a `BitMap`-wraps-`io_model.BitMapData` migration — `BitMap` itself gains no new state. |
| `registermap/core/_registermap.py` | `add_module` (`:190`) assigns each new `Module`'s `structured_name` via `StructuredName.next_module_global_field(self.set_collection.next_module_global_field_index)`, storing the returned counter back onto `self.set_collection`. `to_yaml_data`/`from_yaml_data` (`:330`/`:341` — these two, unlike `Module`'s, still exist post-RM7) persist/restore `self.set_collection.next_module_global_field_index` as a new top-level key, optional on read. |
| `registermap/core/elements/module/_module.py` (`addRegister`) | `:197-217` assigns the new register's `structured_name` via `StructuredName.next_register(self.structured_name, self.__next_register_index)`, incrementing `__next_register_index`. |
| `registermap/core/elements/register/_register.py` (`addField`'s `create_new_field`) | Local field: `StructuredName.next_field(self.structured_name, self.__next_field_index)`. Global field: `StructuredName.next_module_global_field(...)` against the *shared* `SetCollection` counter, same call `add_module` uses — global fields and modules interleave one sequence (`005` FR-2). Needs a path from `Register` to the owning `RegisterMap`'s `SetCollection`; already available as `self.__set_collection` (`_register.py`'s existing constructor param, used elsewhere in the same method for `field_set`/`register_set`). |
| `tests/ci/unit/core/elements/{module,register,field}/...` | New tests per class: structured_name assigned at creation, counter scoping, assign-once guard rejects a second assignment, existing suites still pass unchanged (FR-9). |
| `tests/ci/integration/` | Round-trip test: build a map through the legacy public API, save, reload, confirm `structured_name` values and counters survive; legacy-file (no `structuredName` keys) load-and-backfill test. |

## Domain model changes

No new `io_model` fields — `005` already added everything `core/io_model/` needs
(`structured_name`, the three counter fields, `StructuredName.next_*`). This spec only wires
existing `core/io_model` primitives into the legacy classes' own state, per constitution.md §4's
"where a legacy class still needs to exist, it wraps the pydantic model" — here the "wrap" is
intentionally partial: a `StructuredName` value plus a plain `int` counter, not a full model
instance, because (per the Summary) the rest of `ModuleData`/`RegisterData`/`FieldData`'s
required fields have no legacy counterpart to source them from yet.

`structured_name` sits outside `__core_data`/`__user_data` (the `Parameter`-dict surface), as a
dedicated typed attribute — not a `Parameter` subclass. Two reasons: (1) `__core_data`/
`__user_data`'s `to_yaml_data`/`__setitem__` round-trip is designed for free-typed, user-settable
values (`acquire_user_defined_parameters` in `_module.py:494-503` explicitly passes unknown YAML
keys through as untyped `Parameter`s), which is the wrong shape for a strictly-validated,
assign-once identity; (2) this exactly matches the precedent `BitRange` already set for a
non-`Parameter` typed value living on a `yaml.Export`/`yaml.Import` class outside the
`Parameter`-dict machinery (`core/bits/_bitrange.py:48-49`, `137-156`).

`__core_data` itself (the `Parameter`-dict holding `constraints`/`registers`/`instances`/`name`/
etc. on `Module`, and its counterparts on `Register`/`Field`) is not something this spec treats
as permanent scaffolding to keep working around indefinitely. Per `004`'s stated direction, the
intended eventual end state is `__core_data` being replaced entirely by composition of the
equivalent `io_model` classes — `Module` holding a real `ModuleData`-derived `__base` the way
`MemoryConfiguration` already holds `MemoryConfigurationBase`, with `constraints`/`registers`/
`instances`/`name` becoming properties delegating to it, per Alternative 1 below. `structured_name`
landing as a standalone typed field outside `__core_data` now is this spec's deliberately narrow
slice of that end state, not a competing permanent design — it and `__core_data`'s surviving
fields are expected to converge into one `__base` instance once a future spec migrates the rest
of each class's data (its `constraints`/`registers`/`instances`/`bit_map`/etc.) into `io_model`
shape.

No Observer/Observable participation — `structured_name` never changes after assignment (no
rename exists to trigger a change, per requirements.md Non-goal 1), so it needs no
`address_change_notifier`/`size_change_notifier` wiring.

## Constraint interactions

None. `structured_name` is pure identity/reference plumbing; it is never a constrained value
and never participates in `ConstraintTable`/`apply_address_constraints`/
`apply_size_constraints`.

## API surface

New read-only properties: `Module.structured_name`, `Register.structured_name`,
`RegisterInstance.structured_name` (delegates), `Field.structured_name`. Each backed by an
assign-once setter/method (name TBD in tasks.md — e.g. `__assign_structured_name`, called only
by the owning container right after construction) that raises `ConfigurationError` if
`structured_name` is already set, enforcing `005` FR-5's immutability even though no rename
exists yet to test it against.

**Naming-convention update from `013`**: the single-underscore `_assign_structured_name` this
section originally suggested predates `013`'s confirmed finding (tasks 9/15) that this
codebase's actual private-method convention is double-underscore-mangled
(`__decode_module`-style), not single-underscore — corrected above. `013`'s design.md has the
full precedent survey (`core/memory/_configuration.py`, `core/bits/_bitmap.py`, etc.).

New YAML keys (all optional on read, so pre-`006` files still load per constitution.md §6):
- `registermap.nextModuleGlobalFieldIndex` (int)
- `module.structuredName`, `module.nextRegisterIndex`
- `register.structuredName`, `register.nextFieldIndex`
- `field.structuredName`
- `field.parent` (existing key, `_field.py:365-369`) changes from the parent's `canonical_id` to its
  `structured_name`, once `Register` migration lands
- `register.fields[].destinationId` (existing key in bit map entries, `core/bits/_bitmap.py`)
  changes from `canonical_id` to `structured_name`, once the referenced element type migrates

Backfill for legacy files with none of the above: **each legacy class backfills independently**,
in its own `from_yaml_data`, reusing the same `StructuredName.next_*` staticmethods that
`RegisterMap.add_module`/`Module.addRegister`/`Register.addField` already call directly at
creation time (tasks 3/6/10) — not `core.io_model.RegisterMap.load`. See task 14's resolution
below (this section originally proposed routing through `io_model.RegisterMap.load` instead; a
prototype disproved that before `tasks.md` locked it in — see Open questions).

## Why `Register`, not `RegisterInstance`

`RegisterInstance` wraps a `Register` and delegates almost everything to it already
(`canonical_id` at `_instance.py:177`, `addField` at `:225-238`, `to_yaml_data` at `:273`
literally returns `self.__register.to_yaml_data()`). Its own docstring: "Multiple
`RegisterInstance` objects may refer to the same `Register` object" (`_instance.py:48`) — so
`structured_name` identity belongs to the template (`Register`), not each positional instance,
matching how `canonical_id` is already placed. `RegisterInstance.structured_name` is a one-line
delegating property, not a second independent assignment.

## Alternatives considered

1. **Full wrap**: give `Module`/`Register`/`Field` a private `__base: ModuleData`/`RegisterData`/
   `FieldData` instance, per `core/memory/_configuration.py`'s pattern exactly, with `__core_data`
   retired in favour of properties delegating to `__base`. This is not rejected as a direction —
   per the Domain model changes note above, it's the actual intended end state `004` is working
   towards, and `structured_name`-as-a-standalone-field (this spec's approach) is expected to
   fold into it later. Deferred out of *this* spec's scope because, as the Summary/Correction
   sections show, doing it now forces fabricating `constraints`/`registers`/`instances`/
   `bit_map`/`mode`/`reset_value` values these classes don't hold in `io_model` shape yet — a much
   larger migration (effectively completing `004` for these three classes in one spec) than
   "wire in `structured_name`" calls for. A future spec picks this up once there's reason to
   migrate the rest of each class's data too.

   That future spec has its own blocking prerequisite, found while evaluating this alternative:
   `Module`/`Register`/`Field` each support arbitrary user-defined YAML parameters today
   (`__user_data`, `docs/user-defined-parameters.rst` — any non-`_`-prefixed key that isn't a
   recognized core parameter round-trips verbatim), but none of `ModuleData`/`RegisterData`/
   `FieldData` declare `extra="allow"` or any equivalent — pydantic v2's default `extra="ignore"`
   means an unrecognized key is silently dropped on `model_validate` and never reappears in
   `model_dump()`. A full wrap as sketched above would silently discard every register map's
   user-defined parameters on the next load/save round-trip, a constitution.md §6 backward-
   compatibility break, not just a gap. Checked `core/_registermap.py`/`core/memory/
   _configuration.py` (the two classes `004` has already fully wrapped): neither has a
   `__user_data` equivalent at all, so this is confirmed scoped to `Module`/`Register`/`Field`
   only, and doesn't affect anything already migrated. Does not block `006` itself —
   `structured_name` lives outside `__core_data`/`__user_data` entirely (see Domain model changes)
   — but is a real prerequisite for whichever spec attempts this alternative. Tracked as
   `specs/features/completed/012-io-model-user-defined-parameters/`.
2. **Store `structured_name` as another `__core_data` `Parameter`.** Rejected — see Domain model
   changes; wrong shape for an assign-once, strictly-validated, non-user-editable identity.
3. **Thread a new `RegisterMap`/counter reference through every constructor** (`Module`,
   `RegisterInstance`, `Register`, `Field` would each take an explicit
   `next_module_global_field_index` provider). Rejected in favour of reusing `SetCollection`,
   which is already threaded everywhere this counter is needed (`RegisterMap.set_collection`,
   and the same `set_collection` parameter `Module`/`Register`/`RegisterInstance` already accept)
   — avoids a constructor-signature ripple across four classes for state that has no other
   reason to be class-specific.

## Export impact

None directly (`005` design.md's guardrail reasoning still applies). `export/base/*` view
classes read `self._element["name"]`, not any `io_model`/`structured_name` value
(`005` task 14's finding). This spec is exactly the point flagged in that finding as
"the moment this stops holding automatically" — once `Module` (the first class migrated, see
Open questions) has a reachable `structured_name`, the exporter regression test `005` task 14
described but didn't add (render through `export/c`/`export/cpp`, assert no `m\d+(\.r\d+)?
(\.f\d+)?`-shaped token appears in generated source) becomes meaningful and should be added as
part of that first class's migration task, not deferred further.

## Test plan

- Unit: per class (`Module`, `Register`, `Field`), structured_name assignment at creation
  (`m<N>`/`m<N>.r<N>`/`m<N>.r<N>.f<N>` shapes), shared module/global-field counter interleaving
  (a module then a global field then another module → `m0`, `m1`, `m2`), assign-once guard
  raises on a second assignment attempt, `RegisterInstance.structured_name` delegates correctly.
- Unit: `link_to_existing_global_field`/`link_to_existing_local_field` paths in `Register.addField`
  do NOT mint a new `structured_name` — the returned `Field` keeps the one from its original
  creation.
- Unit: existing `tests/ci/unit/core/elements/...` suites for `Module`/`Register`/
  `RegisterInstance`/`Field` pass unchanged (FR-9).
- Integration: build a register map entirely through the legacy public API, save to YAML, assert
  every module/register/field has a `structuredName` key and the counters are present; reload,
  add a new module/register/field, assert its index doesn't collide with anything already used.
- Integration: hand-written pre-`006` YAML fixture (no `structuredName`/counter keys at all)
  loads successfully and every element receives a valid, non-colliding `structured_name`
  (mirrors `005`'s own backward-compatibility test, one layer up).
- Exporter regression test (see Export impact) added alongside whichever class migrates first.

## Open questions / risks

- **Backfill wiring mechanics — RESOLVED (task 14)**: whether legacy `from_yaml_data` should
  run the whole `yaml_data` dict through `core.io_model.RegisterMap.load` once up front, or
  backfill per-class as each one's own `from_yaml_data` runs. **Decision: backfill per-class,
  independently.** A prototype (task 14) tried the first option directly: constructed a legacy
  `RegisterMap`, saved it via `to_yaml_data()`, and fed the result straight to
  `core.io_model.registermap.RegisterMap.load()`. It failed with a pydantic `ValidationError`
  (`bit_fields`/`bit_map` fields required, not present) — because the real on-disk legacy shape
  and `io_model`'s pydantic field names are different formats, not the same data under different
  Python objects: legacy uses camelCase keys the hand-rolled `core/elements/*` encoders invented
  independently of `io_model` (`bitFields`, `resetValue`, `structuredName`, `nextRegisterIndex`,
  `nextFieldIndex`, `bitmap`/`destinationId`), while `io_model.RegisterMap.load`'s existing
  `005`-task-12 walk indexes the *pydantic* model's own snake_case field names
  (`bit_fields`, `reset_value`, `structured_name`, `next_register_index`, `next_field_index`,
  `bit_map`) via plain dict lookups with no aliasing in between (confirmed by reading
  `io_model/module.py`/`register.py`/`field.py` — no `pydantic.Field(alias=...)` on any of
  these, unlike `io_model.ConstraintCollection`'s deliberate legacy-alias technique, `9c0985a`).
  `005`'s own "legacy_data" test fixtures (`tests/ci/unit/core/io_model/test_registermap.py`)
  are themselves already in `io_model`'s snake_case shape, not real on-disk legacy YAML — a
  naming coincidence that made the mismatch easy to miss without actually running the
  prototype. Routing real legacy `yaml_data` through `io_model.RegisterMap.load` would require
  building a full key-name/shape translation layer between the two formats first (itself a
  chunk of the "full wrap" work Alternative 1 already deferred, pending `012`'s
  `extra="allow"` prerequisite) — out of proportion for what task 15 needs. Backfilling
  per-class instead requires no new machinery: each class's `from_yaml_data` already parses its
  own key namespace (task 13) in the same file-encounter order the legacy loader already walks
  (`Module` before its `registers` list, `Register` before its `bitFields` list), and can call
  the same `StructuredName.next_*` staticmethods `RegisterMap.add_module`/
  `Module.addRegister`/`Register.addField` already call directly at creation time — just
  conditioned on `structuredName` being absent from the decoded data instead of always running.
- **`parent`/`destinationId` cutover timing** (`005` requirements.md's Open Question 2,
  restated concretely): `_field.py:365-369`'s `parent` key can switch to `structured_name` as soon as
  `Register` has one (since `Module`, then `Register`, migrate before `Field` per the chosen
  order). `_bitmap.py`'s `destinationId` references whichever element type the bitmap points at
  (register or field per `docs/getting-started-using-yaml.rst`) — it can only switch once *that*
  referenced type has migrated, which for a field-referencing bitmap means waiting for `Field`,
  the last class in the order. This suggests `destinationId`'s cutover happens at the very end of
  this spec's work, after `Field` migrates, not incrementally alongside `Module`/`Register`.
- **Migration order confirmed**: `Module` → `Register` → `Field`, per `requirements.md`'s lean
  and the dependency chain above (`Register.structured_name` needs `Module.structured_name` to
  exist first; `Field`'s local-field case needs `Register.structured_name`; `Field`'s global case
  only needs the shared `SetCollection` counter, so it has no hard dependency on `Register` —
  but shipping it with `Field` rather than earlier keeps one PR per class simple, per `004`).
- **Assign-once guard's exact shape** (raise vs. silently no-op vs. assert) — left to
  implementation; leaning raise `ConfigurationError` to match this codebase's existing validation
  style (`_module.py`'s `__validate_added_register`, `_register.py`'s `addField` uniqueness checks).
