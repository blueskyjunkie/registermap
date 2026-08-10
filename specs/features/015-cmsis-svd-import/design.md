# Design: CMSIS-SVD Import

Status: Draft
Implements: `requirements.md` in this directory

## Summary

Add a new top-level `registermap/svd/` package, a peer of `export/`. It parses an SVD file with
the stdlib `xml.etree.ElementTree`, resolves CMSIS-SVD's default-inheritance chain (device →
peripheral → register → field) into concrete values, and validates the result's shape against a
small pydantic model (`registermap/svd/model.py`) that exists purely to catch structurally-
invalid SVD before anything is built. It then drives the existing public Python API
(`RegisterMap.add_module`, `Module.addRegister`, `Register.addField`,
`element['constraints'][...]`) to construct a normal `RegisterMap`, translating SVD's explicit
addresses into `FixedAddress`/`FixedSizeMemoryUnits` constraints. No new persistent state is
introduced — SVD's shape is a transient input format, not a new thing `registermap` itself
needs to remember, so it doesn't go in `core/io_model/` (constitution §4 governs
*registermap's own* data model, not a third-party wire format being translated into that
model).

Unlike the original combined `007` design, this spec does *not* also own SVD export — that's
`014-cmsis-svd-export`, which lives entirely under `export/svd/` and needs none of this
package's parsing/validation machinery. `registermap/svd/` here is import-only; a name shared
with `014`'s `export/svd/` module by coincidence of both targeting the same wire format, not by
any code-sharing relationship between the two.

No new runtime dependency beyond what parsing needs: `xml.etree.ElementTree` (stdlib) for
reading, `pydantic` (already a dependency) for structural validation on import. This does not do
full CMSIS-SVD XSD validation — see Alternatives considered.

## Affected components

| Component | Change |
|---|---|
| `registermap/svd/model.py` | New. Pydantic models for the *subset* of the SVD document shape this feature reads: `Device`, `Peripheral`, `Register`, `Field`, plus the enums (`Access`) and default-inheritance resolution logic. |
| `registermap/svd/parse.py` | New. `parse(path) -> Device`: reads XML via `ElementTree`, converts it to the shape `model.py` validates, raises `ParseError` (existing `registermap.exceptions.ParseError`) with an element-identifying message on structural failure (FR-8). |
| `registermap/svd/importer.py` | New. `build_register_map(device: model.Device) -> tuple[RegisterMap, list[str]]`: walks the resolved `Device` and drives the public `core/elements/` API to construct a `RegisterMap`, returning accumulated warnings (FR-9). Also exposes `set_fixed_placement(element, address_memory_units, size_memory_units)` (FR-10) as the shared address/size-to-constraint helper `specs/features/008-pdf-datasheet-register-import/` calls directly rather than duplicating. |
| `registermap/svd/cli.py` | New. `entry()` for a new `import-svd` console script: parses args (input SVD path, output YAML path), calls `parse` + `build_register_map`, prints warnings to stderr, saves the result via the existing `RegisterMap.save`. |
| `pyproject.toml` | New `[project.scripts]` entry: `import-svd = "registermap.svd.cli:entry"`. |
| `tests/ci/unit/svd/` | New. Unit tests for `model.py` (validation, default resolution), `parse.py`, `importer.py` (including `set_fixed_placement` in isolation, since `008` depends on its contract). |
| `tests/ci/integration/svd/` | New. Full-file import round-trip tests, including the cross-feature round trip through `014-cmsis-svd-export`. |

## Domain model changes

None to `core/io_model/` or `core/elements/` — this feature is entirely a new input format
built on top of the existing domain model and its existing public API. See Summary for why
SVD's own shape doesn't belong in `core/io_model/`.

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
setting these two dict entries per element; no new constraint type is introduced. This exact
pair of assignments is what `set_fixed_placement` (FR-10) factors out for reuse.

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

New `import-svd` script, standalone rather than an `export-map` subcommand — unlike `014`'s
export side, there's no existing register map yet to select an output language against, so it
doesn't fit `export-map`'s `<file> <language> <output>` shape at all:

```bash
import-svd stm32f4.svd stm32f4.yaml [--registermap-name NAME]
```

No YAML format change (requirements.md non-functional requirements, constitution §6).

## Alternatives considered

**Full CMSIS-SVD XSD schema validation via `lxml` + the vendored official XSD**, instead of a
hand-written pydantic structural model, was considered for FR-8/Goal 3. Rejected for v1: it
adds a new runtime dependency the project doesn't otherwise need (`pyproject.toml` currently
lists only `jinja2`, `pydantic`, `pyyaml`), and requires vendoring and tracking ARM's XSD file
as a versioned artifact. The pydantic model in `svd/model.py` catches the same practical class
of error (missing required attribute, wrong type, invalid enum value) for the subset of SVD
this feature supports, with a message that names the offending element — it is not a claim of
full XSD conformance, and `model.py`'s docstring should say so explicitly so nobody mistakes a
pydantic-valid file for a schema-valid one.

**Combining with `014-cmsis-svd-export` under one shared `registermap/svd/` package**, matching
the original `007` design, was considered — this is genuinely the more natural shape *if* both
were landing together, since both target the same wire format. Rejected once split: `014` ships
first and has no use for this package's parsing/validation machinery at all (see `014`'s own
Alternatives considered for the mirror-image reasoning). Keeping import in its own package
means `014` isn't blocked on any of this design's decisions, which is the whole point of
splitting by priority.

**Expanding `dim`/`dimIncrement` peripheral arrays into `Module.instances`** (the "series
module" mechanism already in `core/elements/module/_instance.py`, which repeats an
identical register/field layout at a fixed address stride) looks like a structural match for
SVD's array peripherals. It's deliberately *not* done in this design (Non-goal 5): confirming
`instances`' stride/naming semantics line up with SVD's `dimIncrement`/`%s`-substitution rules
needs its own investigation, and rushing it risks a subtly-wrong import that silently produces
a plausible-looking map. Flagged in Open questions/risks below as the concrete extension path
once this base import lands — and needs to stay compatible with whatever `014` decides for
exporting a multi-instance module back out.

## Export impact

None directly on `export/` — this is the import side. Its only relationship to the export
pipeline is the cross-feature round-trip test against `014-cmsis-svd-export`'s already-shipped
output (Test plan), which exercises `014` as a black box rather than depending on its internals.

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
  constructs from Non-goal 1 each producing a warning and otherwise-successful import,
  `set_fixed_placement` exercised directly in isolation (its contract is depended on by
  `specs/features/008-pdf-datasheet-register-import/`, so a regression here is a regression
  there too).

Integration tests (`tests/ci/integration/svd/`):

- End-to-end `import-svd` on a small realistic multi-peripheral SVD fixture, asserting the
  resulting YAML matches expected addresses/sizes/modes.
- Full round trip: SVD fixture → `import-svd` → `export-map ... svd` (via `014`) → structural
  comparison against the original fixture (peripherals/registers/fields/addresses/sizes/
  access/reset; not raw XML text), covering the round-trip acceptance criterion in
  requirements.md, including the accepted `writeOnce`/`read-writeOnce` → `write-only`/
  `read-write` asymmetry (FR-4).
- A fixture exercising each Non-goal 1 construct, asserting import succeeds with the expected
  warnings rather than failing or silently dropping data.

## Open questions / risks

- `svd/model.py` validates structure and types but not full CMSIS-SVD XSD conformance
  (Alternatives considered) — if a user reports a vendor file that's schema-invalid in a way
  this misses, revisit the `lxml`+XSD alternative then rather than preemptively.
- Exact wording/format of import warnings (FR-9) — a flat list of strings is assumed here;
  consider a small structured type (element path + reason) instead of bare strings if
  downstream tooling ever needs to consume them programmatically, not just log them.
- `set_fixed_placement`'s exact signature needs to be finalized here before
  `008-pdf-datasheet-register-import` starts implementation, since that spec's design.md already
  assumes a specific shape and depends on it landing with this one — sequencing/coordination
  risk carried over from the original `007` design's own Open questions/risks, now this spec's
  to own.
- CMSIS-SVD schema version: confirm `014-cmsis-svd-export`'s design.md has actually settled
  this before this spec's own `tasks.md` locks in `model.py`'s shape — this spec explicitly
  does not make that decision itself (requirements.md Related spec(s)).
