# Design: CMSIS-SVD Import/Export

Status: Draft
Implements: `requirements.md` in this directory

## Summary

Add a new top-level `registermap/svd/` package, a peer of `export/`, that holds SVD-specific
code in both directions:

- **Import** parses an SVD file with the stdlib `xml.etree.ElementTree`, resolves CMSIS-SVD's
  default-inheritance chain (device → peripheral → register → field) into concrete values, and
  validates the result's shape against a small pydantic model (`registermap/svd/model.py`) that
  exists purely to catch structurally-invalid SVD before anything is built. It then drives the
  existing public Python API (`RegisterMap.add_module`, `Module.addRegister`,
  `Register.addField`, `element['constraints'][...]`) to construct a normal `RegisterMap`,
  translating SVD's explicit addresses into `FixedAddress`/`FixedSizeMemoryUnits` constraints.
  No new persistent state is introduced — SVD's shape is a transient input format, not a new
  thing `registermap` itself needs to remember, so it doesn't go in `core/io_model/`
  (constitution §4 governs *registermap's own* data model, not a third-party wire format being
  translated into that model).
- **Export** adds `svd` as a third target alongside `c`/`c++` in `export-map`, following the
  same `LanguageParser`/`OutputInterface` contract those already implement
  ([[003-export-pipeline]]), but builds an `xml.etree.ElementTree` document from the resolved
  domain model (via `export/base/*` view classes, unmodified) instead of rendering a Jinja2
  template — XML's escaping rules are easy to get wrong in a text template and easy to get free
  from `ElementTree`, so this one generator writes XML directly rather than through
  `TemplateBase`.

No new runtime dependency is added: the stdlib's `xml.etree.ElementTree` is used for both
reading and writing SVD, and structural validation on import uses `pydantic` (already a
dependency). This does not do full CMSIS-SVD XSD validation — see Alternatives considered.

## Affected components

| Component | Change |
|---|---|
| `registermap/svd/model.py` | New. Pydantic models for the *subset* of the SVD document shape this feature reads: `Device`, `Peripheral`, `Register`, `Field`, plus the enums (`Access`) and default-inheritance resolution logic. |
| `registermap/svd/parse.py` | New. `parse(path) -> Device`: reads XML via `ElementTree`, converts it to the shape `model.py` validates, raises `ParseError` (existing `registermap.exceptions.ParseError`) with an element-identifying message on structural failure (FR-11). |
| `registermap/svd/importer.py` | New. `build_register_map(device: model.Device) -> tuple[RegisterMap, list[str]]`: walks the resolved `Device` and drives the public `structure/elements/` API to construct a `RegisterMap`, returning accumulated warnings (FR-12). |
| `registermap/svd/cli.py` | New. `entry()` for a new `import-svd` console script: parses args (input SVD path, output YAML path), calls `parse` + `build_register_map`, prints warnings to stderr, saves the result via the existing `RegisterMap.save`. |
| `registermap/svd/output/registerMap.py` (or similarly under `registermap/svd/output/`) | New. `Output(OutputBase)` implementing `OutputInterface.generate`, building and writing the `ElementTree` document (FR-8, FR-9, FR-10). |
| `registermap/svd/arguments.py` | New. `SvdArgumentParser(LanguageParser)`, registered in `export/exporters.py`'s `exporters` dict as `"svd"`. |
| `registermap/export/exporters.py` | Add `"svd": SvdArgumentParser` to the `exporters` dict. |
| `registermap/export/arguments.py` | `languages` list gains `"svd"` (cosmetic — the dict drives behaviour already). |
| `pyproject.toml` | New `[project.scripts]` entry: `import-svd = "registermap.svd.cli:entry"`. |
| `tests/ci/unit/svd/` | New. Unit tests for `model.py` (validation, default resolution), `parse.py`, `importer.py`, `output/`. |
| `tests/ci/integration/svd/` | New. Full-file import/export round-trip tests. |

## Domain model changes

None to `core/io_model/` or `structure/elements/` — this feature is entirely a new
input/output format built on top of the existing domain model and its existing public API. See
Summary for why SVD's own shape doesn't belong in `core/io_model/`.

If addresses/sizes are affected: they are, but only through the *existing* mechanisms. Calling
`element['constraints']['fixedAddress'] = value` (as `docs/constraints.rst` documents) drives
the same `ConstraintTable`/`Observable` propagation any other constraint use does — the importer
adds no new observer relationships of its own. See Constraint interactions.

## Constraint interactions

For each SVD `<peripheral>`, the importer sets `module['constraints']['fixedAddress'] =
baseAddress` (converted to the map's `memory_unit_bits`) immediately after creating the module
via `add_module` and before adding any of its registers, so every register the module then
gets is positioned relative to a base address that's already pinned (FR-1).

For each SVD `<register>`, the importer sets both:

- `register['constraints']['fixedAddress'] = addressOffset` (converted, relative to the
  *module's* base — `ConstraintTable`'s `fixedAddress` for a register is already
  module-relative, matching how `Module`/`Register` addressing works today per
  [[001-domain-model-and-propagation]]), and
- `register['constraints']['fixedSizeMemoryUnits'] = size_in_memory_units` (converted from
  SVD's bit `size`), so a register's declared width is preserved even if fewer fields are
  defined than the width implies (e.g. reserved bits with no `<field>`).

Both constraints self-validate against the memory space exactly as they do for any
user-authored map (constitution §3) — the importer does nothing constraint-specific beyond
setting these two dict entries per element; no new constraint type is introduced.

Modules/registers are added to their parent in ascending `addressOffset`/`baseAddress` order
(sorting the parsed SVD elements first, if the source file isn't already ordered), so
`FixedAddress` doesn't contradict insertion order (constitution §1, requirements.md
"Constitution compliance").

## API surface

### Python

```python
from registermap.svd import parse, importer

device = parse.parse("stm32f4.svd")  # -> svd.model.Device
registermap, warnings = importer.build_register_map(device)
for message in warnings:
    log.warning(message)
registermap.save(registermap, "stm32f4.yaml")
```

### CLI

New `import-svd` script:

```bash
import-svd stm32f4.svd stm32f4.yaml [--registermap-name NAME]
```

`export-map` gains `svd` as a third language, matching `c`/`c++`'s existing shape (a required
`output` positional naming a directory, since `OutputBase` already requires and validates a
directory — see `registermap/export/c/arguments.py:29` for the precedent):

```bash
export-map stm32f4.yaml svd output_dir/
# writes output_dir/stm32f4.svd (registermap-name.svd)
```

No YAML format change (requirements.md non-functional requirements, constitution §6).

## Alternatives considered

**Full CMSIS-SVD XSD schema validation via `lxml` + the vendored official XSD**, instead of a
hand-written pydantic structural model, was considered for FR-11/Goal 5. Rejected for v1: it
adds a new runtime dependency the project doesn't otherwise need (`pyproject.toml` currently
lists only `jinja2`, `pydantic`, `pyyaml`), and requires vendoring and tracking ARM's XSD file
as a versioned artifact. The pydantic model in `svd/model.py` catches the same practical class
of error (missing required attribute, wrong type, invalid enum value) for the subset of SVD
this feature supports, with a message that names the offending element — it is not a claim of
full XSD conformance, and `model.py`'s docstring should say so explicitly so nobody mistakes a
pydantic-valid file for a schema-valid one.

**Rendering SVD through a Jinja2 template**, matching `c`/`c++`'s `TemplateBase` pattern
exactly, was considered for consistency with the existing export pipeline. Rejected: XML
attribute/text escaping (`&`, `<`, `>`, `"` in descriptions especially — SVD `description`
fields are free text and vendor SVDs are not shy about mixed content) is easy to get wrong in a
hand-written template and is exactly the kind of correctness risk `ElementTree`'s writer exists
to remove. The `export/base/*` view-class layer (`RegisterMapBase`, `ModuleBase`, `RegisterBase`,
`FieldBase`) is still reused unmodified to read the resolved domain model — only the final
rendering step (template text vs. tree-building) differs from `c`/`c++`.

**Expanding `dim`/`dimIncrement` peripheral arrays into `Module.instances`** (the "series
module" mechanism already in `structure/elements/module/instance.py`, which repeats an
identical register/field layout at a fixed address stride) looks like a structural match for
SVD's array peripherals. It's deliberately *not* done in this design (Non-goal 6): confirming
`instances`' stride/naming semantics line up with SVD's `dimIncrement`/`%s`-substitution rules
needs its own investigation, and rushing it risks a subtly-wrong import that silently produces
a plausible-looking map. Flagged in Open questions/risks below as the concrete extension path
once this base import/export lands.

## Export impact

This *is* the export-side addition (`svd` as a third `export-map` language, per Affected
components). It reuses `export/base/*` view classes unchanged, so it inherits constitution
§9 automatically: `RegisterMapBase`/`ModuleBase`/`RegisterBase`/`FieldBase` already expose only
resolved values (`address`, `offset`, `size_bits`, ...), and the new `svd/output/` code reads
those same properties rather than recomputing anything (FR-8). `RegisterBase.address`/`.offset`
and `FieldBase`'s underlying `bitMap` (via `RegisterContiguousFieldIntervals`-style access, or
directly off `_element` — to be confirmed during implementation) supply FR-9/FR-10 directly.

## Test plan

Unit tests (`tests/ci/unit/svd/`):

- `model.py`: valid/invalid document shapes, default-inheritance resolution (device →
  peripheral → register → field) for `size`/`access`/`resetValue`/`resetMask`.
- `parse.py`: well-formed and malformed XML, missing required attributes/elements, error
  messages identify the offending element.
- `importer.py`: peripheral → module (`FixedAddress`), register → register (`FixedAddress` +
  `FixedSizeMemoryUnits`), field → field (size, `BitMap` source range), a register with no
  `<fields>` importing as one full-width field, `access` mapping including `writeOnce`/
  `read-writeOnce` collapse with a warning, name-collision detection (constitution §5),
  constructs from Non-goal 1 each producing a warning and otherwise-successful import.
- `svd/output/`: module → `<peripheral baseAddress>`, register → `<register addressOffset>`
  (module-relative), field → `<field bitOffset bitWidth>`, XML-unsafe characters in
  descriptions round-trip correctly (the concrete case the Jinja2 alternative was rejected
  over).

Integration tests (`tests/ci/integration/svd/`):

- End-to-end `import-svd` on a small realistic multi-peripheral SVD fixture, asserting the
  resulting YAML matches expected addresses/sizes/modes.
- End-to-end `export-map ... svd` on a hand-built `RegisterMap` with constraints, asserting the
  written `.svd` file parses back with `ElementTree` and has the expected structure.
- Full round trip: SVD fixture → `import-svd` → `export-map ... svd` → structural comparison
  against the original fixture (peripherals/registers/fields/addresses/sizes/access/reset;
  not raw XML text), covering the round-trip acceptance criterion in requirements.md.
- A fixture exercising each Non-goal 1 construct, asserting import succeeds with the expected
  warnings rather than failing or silently dropping data.

## Open questions / risks

- `RegisterBase`/`FieldBase`'s exact attribute names for pulling a field's source bit range
  (FR-10) need confirming against `export/base/register.py`/`field.py` during implementation —
  `RegisterContiguousFieldIntervals` shows the shape (`field.bitMap.destination_intervals`) but
  the SVD writer needs the field's range in *register* (source) terms, not destination terms;
  double-check `BitMap`'s public accessors on the live domain model (not just the `io_model`
  `BitMapData` shown in requirements.md) before implementing `svd/output/`.
- `Module.instances` (`structure/elements/module/instance.py`) is a promising fit for SVD's
  `dim`/`dimIncrement` peripheral arrays (Non-goal 6) but needs its own design pass to confirm
  stride/addressing semantics actually match before it's used for that purpose — tracked as a
  fast-follow, not blocking this design.
- `svd/model.py` validates structure and types but not full CMSIS-SVD XSD conformance
  (Alternatives considered) — if a user reports a vendor file that's schema-invalid in a way
  this misses, revisit the `lxml`+XSD alternative then rather than preemptively.
- Exact wording/format of import warnings (FR-12) — a flat list of strings is assumed here;
  consider a small structured type (element path + reason) instead of bare strings if
  downstream tooling ever needs to consume them programmatically, not just log them.
