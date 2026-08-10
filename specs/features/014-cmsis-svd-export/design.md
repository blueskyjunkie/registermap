# Design: CMSIS-SVD Export

Status: Draft
Implements: `requirements.md` in this directory

## Summary

Add `svd` as a third `export-map` language target, alongside `c`/`c++`, following the exact
same `LanguageParser`/`OutputInterface` contract those already implement
([[003-export-pipeline]]). Unlike `c`/`c++`, which render Jinja2 templates via `TemplateBase`,
SVD export builds an `xml.etree.ElementTree` document directly and writes it — XML
attribute/text escaping is easy to get wrong in a hand-written template and easy to get for free
from `ElementTree`'s writer, so this generator skips `TemplateBase` entirely. It reuses
`export/base/*` view classes (`RegisterMapBase`, `ModuleBase`, `RegisterBase`, `FieldBase`)
unmodified to read the resolved domain model, exactly as `c`/`c++` do.

No new runtime dependency: `xml.etree.ElementTree` is stdlib.

This is deliberately scoped smaller than the original combined `007` design: it lives entirely
under `export/svd/`, a peer of `export/c/`/`export/cpp/`, not a new top-level
`registermap/svd/` package. Export has no need for SVD's own parsing/validation model
(`Device`/`Peripheral`/`Register`/`Field` pydantic classes) — that machinery exists to make
*untrusted external input* safe to build a register map from, which is exclusively an import
concern ([[015-cmsis-svd-import]]). Export only ever *writes* SVD from an already-valid,
already-resolved `RegisterMap`, so it fits the existing `export/` shape directly, the same way
adding a fourth output language (e.g. [[009-rust-export]]) would.

## Affected components

| Component | Change |
|---|---|
| `registermap/export/svd/output.py` | New. `Output(OutputBase)` implementing `OutputInterface.generate`: builds the `ElementTree` document from `RegisterMapBase`/`ModuleBase`/`RegisterBase`/`FieldBase` and writes it (FR-1–FR-8). |
| `registermap/export/svd/arguments.py` | New. `SvdArgumentParser(LanguageParser)`, registered in `export/exporters.py`'s `exporters` dict as `"svd"` — same shape as `export/c/arguments.py`/`export/cpp/arguments.py`. |
| `registermap/export/exporters.py` | Add `"svd": SvdArgumentParser` to the `exporters` dict. |
| `registermap/export/arguments.py` | `languages` list gains `"svd"` (cosmetic — the `exporters` dict drives behaviour already, per the existing `c`/`c++` precedent). |
| `tests/ci/unit/export/svd/` | New. Unit tests for the domain-model-to-XML mapping. |
| `tests/ci/integration/` | New test(s) for full-map SVD generation end to end. |

## Domain model changes

None. This feature only reads the existing domain model through `export/base/*` view classes
that already exist for `c`/`c++`; it introduces no new persistent state, so nothing goes in
`core/io_model/` (constitution §4 governs `registermap`'s own data model, not a generated output
format's shape — there's no "SVD document" pydantic model here at all, unlike `015`'s import
side, since export never has to *validate* SVD, only produce it).

## Constraint interactions

None directly. By the time export runs, every address/size has already been resolved through
the normal `ConstraintTable`/`Observable` propagation ([[001-domain-model-and-propagation]]);
export reads `RegisterBase.address`/`.offset`/`ModuleBase`'s equivalents, exactly as `c`/`c++`
already do, and applies no constraint logic of its own.

## API surface

### CLI

`export-map` gains `svd` as a third language, matching `c`/`c++`'s existing shape (a required
`output` positional naming a directory, since `OutputBase` already requires and validates a
directory — see `registermap/export/c/arguments.py:29` for the precedent):

```bash
export-map mymap.yaml svd output_dir/
# writes output_dir/mymap.svd (registermap-name.svd)
```

No new Python API beyond what's already available by constructing/driving the existing export
machinery — consistent with `c`/`c++` not having one either.

No YAML format change (requirements.md Non-functional requirements, constitution §6).

## Alternatives considered

**A shared top-level `registermap/svd/` package for both import and export**, matching the
original combined `007` design, was considered — and is in fact still the right shape for
*import* ([[015-cmsis-svd-import]]'s own design.md). Rejected for export specifically: export
has no SVD-shaped data to validate or parse, so the only thing it would share with import under
one package is the *name* "svd," not any actual code — `export/base/*` view classes are what it
actually reuses, and those already live under `export/`. Keeping export under `export/svd/`
matches how `export/c/`/`export/cpp/` are themselves organized (peers under `export/`, not a
shared `registermap/c/`), and keeps this feature's blast radius to exactly the existing
export-pipeline extension point every other language already uses.

**Rendering SVD through a Jinja2 template**, matching `c`/`c++`'s `TemplateBase` pattern
exactly, was considered for consistency with the existing export pipeline. Rejected: XML
attribute/text escaping (`&`, `<`, `>`, `"` in descriptions especially — SVD `description`
fields are free text) is easy to get wrong in a hand-written template and is exactly the kind of
correctness risk `ElementTree`'s writer exists to remove (FR-8/Goal 3). The `export/base/*`
view-class layer is still reused unmodified — only the final rendering step (template text vs.
tree-building) differs from `c`/`c++`.

**Not emitting `access` at all** (matching the original combined `007` spec's functional
requirements exactly, which never specified an export-side `access` attribute) was considered,
to keep this split as a pure like-for-like carve-out with no new scope. Rejected: an SVD file
with no `access` information omits something any real consumer (IDE register view, debugger)
expects, and `registermap` already has everything needed (`Modes`) to supply it — leaving it out
would ship a feature that's technically an "SVD exporter" but produces files noticeably less
useful than what the format is for. Added as FR-3, called out explicitly as new scope beyond
the original spec's stated requirements, not silently assumed.

## Export impact

This *is* the export-side addition. It reuses `export/base/*` view classes unchanged, so it
inherits constitution §9 automatically: `RegisterMapBase`/`ModuleBase`/`RegisterBase`/
`FieldBase` already expose only resolved values (`address`, `offset`, `size_bits`, ...), and
`export/svd/output.py` reads those same properties rather than recomputing anything (FR-6).
`RegisterBase.address`/`.offset` and `FieldBase`'s underlying `bitMap` (via
`RegisterContiguousFieldIntervals`-style access, or directly off `_element` — to be confirmed
during implementation) supply FR-2/FR-4 directly. `Modes` (already read for the C/C++ mode
comment/access-macro generation) supplies FR-3.

## Test plan

Unit tests (`tests/ci/unit/export/svd/`):

- `output.py`: module → `<peripheral baseAddress>`, register → `<register addressOffset
  access>` (module-relative address; all three `Modes` values map to the correct `access`
  string), field → `<field bitOffset bitWidth>` from the field's *source* range, ascending
  address-order emission (FR-7) regardless of construction order, XML-unsafe characters in
  descriptions round-trip correctly through a real XML parser (the concrete case the Jinja2
  alternative was rejected over).

Integration tests (`tests/ci/integration/`):

- End-to-end `export-map ... svd` on a hand-built `RegisterMap` with constraints, asserting the
  written `.svd` file parses back with `ElementTree` and has the expected structure
  (peripherals/registers/fields/addresses/sizes/access).
- A register map with modules/registers added out of address order, confirming emission order
  still matches resolved address order (FR-7).

No round-trip (SVD → `registermap` → SVD) test here — that requires import
([[015-cmsis-svd-import]]) to exist and is owned by that spec's test plan once it ships.

## Open questions / risks

- Target CMSIS-SVD schema version: this design needs to pick and record one before
  implementation (requirements.md's Open questions) — affects attribute names/required-vs-
  optional shape for `<peripheral>`/`<register>`/`<field>`. Whatever is chosen here is what
  `015`'s import side targets too, so this decision shouldn't be deferred past this spec's own
  `tasks.md`.
- `RegisterBase`/`FieldBase`'s exact attribute names for pulling a field's source bit range
  need confirming against `export/base/register.py`/`field.py` during implementation —
  `RegisterContiguousFieldIntervals` shows the shape (`field.bitMap.destination_intervals`) but
  the SVD writer needs the field's range in *register* (source) terms, not destination terms;
  double-check `BitMap`'s public accessors on the live domain model before implementing
  `export/svd/output.py`.
- Whether a module with multiple `instances` (per Non-goal 4) should be rejected outright,
  silently export only the first instance, or export each instance as its own numbered
  `<peripheral>` — leaning the last (most information-preserving, no silent data loss) but not
  pinned down; needs a decision before `tasks.md`.
