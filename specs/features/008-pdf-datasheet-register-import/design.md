# Design: PDF Datasheet Register Import

Status: Draft
Implements: `requirements.md` in this directory

## Summary

Add a new top-level `registermap/datasheet/` package, a peer of `registermap/svd/` and
`registermap/export/`. A PDF is split into page-range chunks with `pdfplumber` (new dependency,
kept in an optional `datasheet` dependency group so the base install stays as light as today);
each chunk's text/tables are sent to a local Ollama model via a small stdlib-`urllib`-based HTTP
client, asked to return JSON matching a pydantic "candidate register" schema. Every response is
pydantic-validated before use; anything that fails to parse, fails validation, or the model
itself flags as unsure is recorded as a report entry rather than guessed into the map. Validated
candidates are sanitized/de-duplicated for `registermap` naming rules and then built into a
`RegisterMap` using the same `FixedAddress`/`FixedSizeMemoryUnits`-constraint translation
`007`'s SVD importer uses — via one function `007` exposes for this purpose, not a
reimplementation. Output is a normal `registermap` YAML file plus a sidecar report (canonical
JSON + a generated Markdown view) — no registermap YAML schema change.

The extraction backend is a small interface (`ExtractionBackend`) so the default Ollama
implementation isn't hard-wired into the chunking/reporting/import logic; a different local
backend can be substituted by implementing the same interface.

## Affected components

| Component | Change |
|---|---|
| `registermap/datasheet/model.py` | New. Pydantic schema for a single extracted register candidate (`name`, `address`, `size_bits`, `access`, `reset_value`, `fields`, `confidence`, `source_pages`) — this is both the shape validated on every model response and the JSON-schema hint sent to Ollama. |
| `registermap/datasheet/chunk.py` | New. `iter_chunks(pdf_path) -> Iterator[PdfChunk]`: uses `pdfplumber` to split the document into page-range chunks (register-table-sized units) and extract each chunk's text + any detected tables. |
| `registermap/datasheet/backend.py` | New. `ExtractionBackend` ABC (`extract(chunk: PdfChunk) -> list[RegisterCandidate]` or raises `ExtractionError`); `OllamaBackend(ExtractionBackend)` default implementation. |
| `registermap/datasheet/importer.py` | New. `build_register_map(candidates, report) -> RegisterMap`: sanitizes/de-duplicates names (FR-9), calls `registermap.svd.importer.set_fixed_placement` (see API surface) to translate each candidate's address/size into constraints, appends report entries for anything skipped/flagged. |
| `registermap/datasheet/report.py` | New. `Report` pydantic model + `entries` list; `to_json()`/`to_markdown()`; `write(base_path)` writes both `<base>.report.json` and `<base>.report.md`. |
| `registermap/datasheet/cli.py` | New. `entry()` for the `import-datasheet` console script. |
| `registermap/svd/importer.py` | Small addition (coordinate with `007`): extract the existing per-element `FixedAddress`/`FixedSizeMemoryUnits`-setting logic into a standalone function, `set_fixed_placement(element, address_memory_units, size_memory_units)`, so this feature can call the same code instead of duplicating it (FR-6). See Alternatives considered for why this isn't a new shared package instead. |
| `pyproject.toml` | New `[project.scripts]` entry `import-datasheet = "registermap.datasheet.cli:entry"`; new optional dependency group `datasheet = ["pdfplumber>=...>"]` (Ollama itself is an external local service, not a Python dependency — only its REST API is used, over stdlib `urllib`). |
| `tests/ci/unit/datasheet/` | New. Unit tests for `model.py`, `chunk.py`, `backend.py` (against a stubbed backend), `importer.py`, `report.py`. |
| `tests/ci/integration/datasheet/` | New. CLI end-to-end tests using a stub `ExtractionBackend`, never the live Ollama service. |

## Domain model changes

None to `core/io_model/` or `structure/elements/`, for the same reason as `007`: the extracted
candidate schema (`datasheet/model.py`) is a transient extraction-and-validation shape, not new
state `registermap` itself persists (constitution §4 governs `registermap`'s own data model).

If addresses/sizes are affected: yes, through the same existing mechanism `007` uses —
`set_fixed_placement` calls `element['constraints']['fixedAddress'] = ...` /
`['fixedSizeMemoryUnits'] = ...`, which drives the normal `ConstraintTable`/`Observable`
propagation ([[001-domain-model-and-propagation]]). This design adds no new observer wiring.

## Constraint interactions

Identical mechanism to `007` (constitution §3 is satisfied the same way, since it's the same
code path): each extracted register candidate becomes a `FixedAddress` +
`FixedSizeMemoryUnits` constraint via `set_fixed_placement`, applied in ascending-address order
as modules/registers are constructed (constitution §1). This design introduces no new
constraint type and no datasheet-specific constraint logic — `set_fixed_placement` is entirely
`007`'s code, reused rather than duplicated.

## API surface

### Python

```python
from registermap.datasheet import backend, chunk, importer, report

candidates = []
rep = report.Report()
extractor = backend.OllamaBackend(model="...", host="http://localhost:11434")
for pdf_chunk in chunk.iter_chunks("chip_datasheet.pdf"):
    try:
        candidates += extractor.extract(pdf_chunk)
    except backend.ExtractionError as error:
        rep.add_unparsed(pdf_chunk.pages, reason=str(error))

registermap = importer.build_register_map(candidates, rep)
registermap.save(registermap, "chip_draft.yaml")
rep.write("chip_draft")  # -> chip_draft.report.json, chip_draft.report.md
```

`registermap.svd.importer.set_fixed_placement(element, address_memory_units,
size_memory_units)` is the one function `007` exposes specifically for this feature to call
(FR-6) — a small, deliberate seam between the two importers rather than a shared package (see
Alternatives considered).

### CLI

```bash
import-datasheet chip_datasheet.pdf -o chip_draft.yaml \
    [--model MODEL_NAME] [--ollama-host URL] [--force]
```

- `--model` / `--ollama-host`: no hard-coded default model ships with `registermap` (avoids a
  surprise large download choice baked into a library); both are required or read from
  `OLLAMA_MODEL`/`OLLAMA_HOST` env vars, and the CLI's `--help` documents a suggested
  starting model without asserting it will always be available.
- `--force`: required to proceed if `-o`'s target already exists (FR-5); without it,
  `import-datasheet` exits with an error naming the existing file, before any extraction work
  runs.
- Ollama unreachable or the named model missing: `OllamaBackend` fails fast, before any chunk
  is processed, with a message distinguishing "can't reach Ollama at HOST" from "model MODEL
  not found on this Ollama instance" (the two failure modes a user actually needs to
  distinguish to fix their setup).

No `registermap` YAML schema change (User-facing behaviour in requirements.md).

## Alternatives considered

**A new shared `registermap/importers/` package holding the constraint-translation helper**,
used by both `007` and this feature, was considered for FR-6 instead of `008` calling directly
into `registermap.svd.importer`. Rejected for now: with exactly two callers, moving the helper
to a third package is indirection without benefit, and it would mean `007`'s already-planned
`svd/importer.py` module boundary changes shape for a feature (`008`) that may land later.
Exposing one public function from `svd/importer.py` gets the reuse FR-6 asks for with a much
smaller footprint on `007`. If a third importer (e.g. a future different structured format)
ever needs the same helper, promoting it to a shared package at that point is a small,
low-risk refactor — better done when there's a real third caller than speculatively now.

**Sending whole-document context to the model in one call**, instead of chunking by page range,
was considered for simplicity. Rejected: real datasheets run to hundreds of pages, which won't
fit most locally-runnable Ollama models' context windows, and a single giant call also means a
single failure (parse error, timeout) discards the whole document's extraction instead of just
one chunk's. Per-chunk extraction (`chunk.py`) isolates failures to the pages that caused them,
which is also what makes FR-8's page-referenced report entries straightforward.

**A hosted/SaaS LLM as the default backend**, using an API key, was the default assumed in
early discussion of this feature but rejected per the confidentiality and offline requirements
this spec was scoped against (Goal 3, FR-4): a datasheet may be under NDA, and this feature
must not transmit it anywhere by default. `ExtractionBackend` doesn't forbid a user wiring up
their own SaaS-backed implementation, but `registermap` ships and documents only
`OllamaBackend`.

## Export impact

None — this feature is import-only (Non-goal 6); there is no "export to PDF" direction and no
change to `export/`.

## Test plan

Unit tests (`tests/ci/unit/datasheet/`):

- `model.py`: valid/invalid candidate shapes, confidence enum boundaries.
- `chunk.py`: page-range splitting against fixture PDFs (including one with no extractable text,
  to exercise the "unparsed page" path), table detection.
- `backend.py`: `OllamaBackend` against a stubbed HTTP layer — well-formed JSON response,
  malformed JSON, pydantic-invalid JSON, HTTP-unreachable, model-not-found — each producing the
  distinct failure `importer.py`/`report.py` need to report correctly. No test talks to a real
  Ollama instance (constitution §8's reproducibility concern, requirements.md Non-functional
  requirements).
- `importer.py`: name sanitization/de-duplication (FR-9) against deliberately messy candidate
  names (footnote markers, repeated names across chunks, case variants), correct delegation to
  `svd.importer.set_fixed_placement` for address/size translation (FR-6) — this test doubles as
  a regression check that the shared function's contract hasn't drifted between the two callers.
- `report.py`: JSON/Markdown output shape, page-reference formatting (FR-8).

Integration tests (`tests/ci/integration/datasheet/`):

- End-to-end `import-datasheet` against a small fixture PDF with a clean register table and a
  stub `ExtractionBackend` returning known candidates, asserting the produced YAML's
  addresses/sizes/access/reset values and the report's contents.
- `--force` behavior: run twice against the same output path, confirm the second run fails
  without `--force` and succeeds with it (FR-5).
- A fixture chunk that the stub backend reports as unparseable, confirming it surfaces in the
  report rather than being silently dropped (an acceptance criterion from requirements.md).

## Open questions / risks

- `set_fixed_placement`'s exact signature/return type depends on `007`'s actual implementation,
  which may not have landed yet when `008` starts — this design assumes `007` ships first or
  in parallel with an agreed function signature; if `007` is delayed, `008` may need a
  temporary local copy of the logic to unblock, to be collapsed back into the shared call once
  `007` lands (explicitly not the long-term design — a stopgap only, to avoid blocking on
  cross-feature sequencing).
- Ollama's structured/schema-constrained output support varies by installed version; this
  design assumes `OllamaBackend` prefers schema-constrained JSON output where the installed
  Ollama supports it, and falls back to prompt-instructed JSON plus pydantic validation (with
  one retry on parse failure) otherwise — exact fallback behavior needs to be pinned down
  against whichever Ollama version the project decides to test against in CI.
- No default model ships with `registermap` (API surface) — this is a deliberate choice to
  avoid baking in a specific model's size/license/quality tradeoffs, but it does mean first-run
  UX requires the user to already have Ollama and a model set up; `docs/` will need a short
  "getting started with datasheet import" page recommending a starting point.
- Chunk boundary heuristics (page-range splitting in `chunk.py`) risk splitting a single
  register's description across two chunks (e.g. a table on one page, a footnote clarifying its
  reset value on the next) — FR-2/FR-7 already require flagging low-confidence/ambiguous
  results, but the chunking strategy itself should be revisited if this turns out to be a
  frequent failure mode in practice, rather than assumed correct from this design alone.
- `pdfplumber`'s table-detection quality varies with datasheet PDF quality (some vendor PDFs
  are themselves poorly generated, with tables that don't parse as tables at all) — for those,
  this feature degrades to text-only extraction for that chunk, which should still work but
  with lower expected confidence; not treated as a blocking risk, just a known accuracy floor.
