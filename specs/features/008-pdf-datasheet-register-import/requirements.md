# Requirements: PDF Datasheet Register Import

Status: Draft
Author: Russell Smiley
Date: 2026-08-08
Related spec(s): `specs/features/015-cmsis-svd-import/` (sibling import feature, split from the
same original combined spec, `specs/features/007-cmsis-svd-import-export/`, now retired; this
spec's importer should reuse its SVD-address-to-constraint translation logic where practical —
see Open questions), `specs/constitution.md` §1, §4, §5, §6, §8

## Problem statement

Not every part a `registermap` user works with ships a CMSIS-SVD file (`015`) — many, especially
smaller/older/non-ARM/FPGA-adjacent parts, only have a PDF datasheet with register tables in
prose/tabular form. Today, turning such a datasheet into a `registermap` YAML file is entirely
manual: read the PDF, transcribe every register's address, size, reset value, access mode, and
field layout by hand. For a datasheet with dozens of registers this is slow and error-prone in
the same way un-tooled SVD transcription is, but without SVD's structured-format advantage —
there is no fixed schema to parse against, only vendor-specific prose and tables that vary
wildly in layout and wording.

## Goals

1. Given a PDF datasheet, produce a best-effort draft `registermap` YAML register map covering
   whatever register/field structure can be identified in it.
2. Alongside the draft YAML, produce a human-readable report identifying what was extracted
   confidently, what was ambiguous or guessed, and what could not be parsed at all — so a human
   reviewer knows exactly where to look before trusting the output.
3. Perform extraction using a locally-run model (via Ollama), so a confidential/NDA'd
   datasheet's content never leaves the user's machine and the tool works without a network
   connection or a paid API key.
4. Keep the extraction backend pluggable, so the specific local model/interface used is a
   configuration choice, not hard-wired into `registermap`'s core.
5. Never treat extraction output as authoritative — the produced YAML and report are always a
   draft requiring explicit human review before being relied on (this is not a "fully automated,
   trust the output" feature; see Non-goals).

## Non-goals

1. Fully automated, review-free extraction. Every run's output is a draft; there is no mode
   that claims or guarantees a correct register map without a human checking it against the
   source datasheet.
2. OCR support for scanned/image-only PDFs. This feature targets datasheets with extractable
   text (the common case for current vendor documentation); a scanned datasheet with no text
   layer is reported as unparseable, not silently skipped (Goal 2), but making it work is out
   of scope for v1.
3. Guaranteed accuracy for any specific vendor's datasheet convention. This is a general,
   best-effort tool, not a parser tuned to one vendor's table format.
4. Support for any SaaS/hosted LLM provider as part of this feature's default path (Goal 3)
   — the pluggable interface (Goal 4) doesn't forbid a user wiring one up themselves, but
   `registermap` ships and documents only the local-model path.
5. A GUI or interactive review tool. The report is a static file a human reads and acts on
   manually; there is no in-tool review/approve workflow.
6. Any "export to PDF" direction — datasheets are a read-only source for this feature, not an
   output format.

## User-facing behaviour

```bash
import-datasheet chip_datasheet.pdf -o chip_draft.yaml
```

produces, alongside `chip_draft.yaml`:

```
chip_draft.yaml           # best-effort registermap YAML — a normal, valid registermap file
chip_draft.report.md      # what was found, confidence, ambiguities, unparsed pages/sections
```

`chip_draft.yaml` is exactly a normal `registermap` YAML file — no new top-level "this is a
draft" field is added to the YAML schema (constitution §6); draftness/confidence lives entirely
in the sidecar report, which the user reads and acts on before trusting or committing the YAML.
Re-running against an existing output path requires explicit confirmation rather than silently
overwriting (FR-5) — a previous run's file may already carry a human's manual corrections.

## Functional requirements

- FR-1: `import-datasheet <datasheet.pdf> -o <output.yaml>` extracts text (and tables, where
  the source PDF has them) from the datasheet and produces a best-effort `RegisterMap`,
  covering module/register/field name, address, size, access mode, and reset value wherever
  identifiable.
- FR-2: A sidecar report is always produced alongside the YAML, itemizing: each
  register/field found with a confidence indicator, any page/section that couldn't be parsed at
  all, and any value that had to be flagged as ambiguous or left unset rather than guessed
  outright (Goal 2).
- FR-3: Extraction runs against a local model via Ollama's API by default. The extraction
  backend is accessed through an interface internal to this feature (not hard-imported
  provider-specific code scattered through the importer), so a different local backend can be
  substituted without changing the import/report-generation logic.
- FR-4: No datasheet content is transmitted anywhere over the network by this feature's default
  path — extraction runs entirely against the local Ollama instance. The rest of `registermap`
  (YAML load/save, `export-map`, SVD import/export) remains fully offline as it is today; this
  feature doesn't change that for any other code path.
- FR-5: If the output path already exists, `import-datasheet` refuses to overwrite it unless
  the user passes an explicit confirmation flag (e.g. `--force`), so a re-run can't silently
  clobber a file the user has since hand-corrected.
- FR-6: Extracted addresses/sizes/access modes/reset values are translated into the same
  domain-model constructs SVD import uses — `FixedAddress`/`FixedSizeMemoryUnits` constraints
  and `Modes` — reusing that translation logic (`015`'s importer) rather than a second,
  independently-maintained mapping.
- FR-7: When the extractor can't determine a required value with reasonable confidence (e.g.
  reset value not stated, ambiguous bit range), the importer leaves it clearly flagged/omitted
  rather than fabricating a plausible-looking value, and the report explains why.
- FR-8: The report references page numbers (and table/section identifiers where available) in
  the source PDF for every item it flags, so a reviewer can go check the original quickly.
- FR-9: Extracted module/register/field names are sanitized and de-duplicated as needed to
  satisfy `registermap`'s naming/uniqueness scoping (constitution §5) before being used to
  construct the map — PDF-extracted text is noisy (footnote markers, inconsistent casing,
  repeated names across sections) in a way a structured format like SVD isn't.

## Non-functional requirements

- Determinism: local-model-based extraction is not guaranteed to produce identical output
  across runs or across model versions. This is acceptable given Goal 5 (mandatory human
  review) but must be reflected in the test strategy (constitution §8) — tests exercise the
  FR-3 extraction interface with a stubbed/fixed backend for reproducible CI, not the live
  model.
- Local resource requirements: running a local model via Ollama needs the model to be
  pulled/available and needs meaningful local compute (RAM/GPU) — this is a real, user-visible
  precondition (not a hidden dependency), and `import-datasheet` must fail with a clear,
  actionable error if Ollama isn't reachable or the configured model isn't available, not a
  generic exception.
- New dependencies: this feature needs a PDF text/table extraction library and an Ollama client,
  neither of which `registermap` currently depends on (`pyproject.toml` lists only `jinja2`,
  `pydantic`, `pyyaml`). Given this feature's dependencies are meaningfully heavier than the
  rest of the package (and irrelevant to users who never touch datasheet import), design.md
  should consider whether they belong in an optional dependency group rather than the base
  install.
- Coverage floor (constitution §8): unit tests under `tests/ci/unit/` for extraction-result
  parsing, name sanitization, and the constraint-translation reuse from `015`; integration
  tests under `tests/ci/integration/` for the CLI end-to-end using a stubbed extraction backend.

## Acceptance criteria

- Given a text-based PDF datasheet with a clearly formatted register table, when imported,
  then the resulting draft YAML contains a module/register/field structure matching the table,
  and the report marks those entries high-confidence with page references.
- Given a datasheet page with no extractable text (e.g. a scanned image), when imported, then
  the report explicitly lists that page as unparsed, and import otherwise succeeds for the rest
  of the document.
- Given conflicting information for the same register across two mentions in the datasheet
  (e.g. two different stated reset values), when imported, then the report flags the specific
  conflict by page reference and the YAML leaves the value unset/flagged rather than picking
  one silently.
- Given an output path that already has a file at it, when `import-datasheet` is run without
  `--force`, then it refuses to overwrite and tells the user how to proceed (FR-5).
- Given Ollama is not running or the configured model isn't pulled, when `import-datasheet` is
  run, then it fails immediately with a message identifying the actual problem, not a stack
  trace from deep inside the extraction call.

## Constitution compliance

- §1 (order defines address): extracted addresses become `FixedAddress` constraints exactly as
  in `015`'s SVD import — never encoded via insertion order.
- §4 (pydantic-first): no new field is added to `core/io_model/` (the datasheet's structure is
  a transient extraction input, not new state `registermap` itself persists — same reasoning as
  `015`). The extraction backend's expected response shape should still be a pydantic model
  (mirroring `svd/model.py`'s role) so a malformed/unexpected model response is caught with a
  clear validation error rather than propagating garbage into the importer.
- §5 (names unique): FR-9 exists specifically to satisfy this — PDF extraction is a noisier
  source than SVD's structured tags, so this needs explicit handling rather than an assumption
  that extracted names are already well-formed.
- §6 (YAML compatibility): no change to `registermap`'s YAML schema; draft/confidence
  information lives only in the sidecar report file (User-facing behaviour).
- §8 (tests are not optional): the non-determinism of local-model extraction (Non-functional
  requirements) means the test suite must exercise this feature against a stubbed backend
  behind the FR-3 interface, not the live model, to keep CI reproducible and within the
  coverage floor.

## Open questions

- Which PDF text/table extraction library to use before handing content to the model (e.g.
  `pdfplumber`, `PyMuPDF`/`fitz`, `camelot` for table-heavy layouts) — needs a design.md
  decision and a call on whether it lands in an optional dependency group (Non-functional
  requirements).
- Default Ollama model choice/recommendation, and how the model name/host is configured
  (CLI flag, env var, config file) — and what `import-datasheet` should assume vs. require the
  user to specify explicitly.
- Chunking strategy for long datasheets (hundreds of pages won't fit one prompt) — per-section,
  per-table, or sliding-window chunking, and how partial-document context affects
  cross-reference cases (e.g. a register table on one page whose reset-value footnote is on
  another).
- Exact sidecar report format: Markdown (human-first) vs. structured JSON/YAML (tool-consumable)
  vs. both.
- Where the shared SVD/datasheet constraint-translation logic (FR-6) should live so both
  importers call one implementation instead of two — likely a new `registermap/importers/`
  shared module, but this needs to be coordinated with `015`'s implementation so the refactor
  doesn't land as a disruptive follow-up change to already-shipped SVD import code.
- Whether `import-datasheet` should attempt any structural cross-check against a resulting
  map's own internal consistency (e.g. overlapping field bit ranges within a register) before
  writing output, beyond what `registermap`'s existing validation already catches when the map
  is constructed via the normal public API.
