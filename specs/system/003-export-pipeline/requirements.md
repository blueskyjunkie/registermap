# Requirements: Export Pipeline

Status: Approved (retroactive — documents existing, shipped behaviour)
Related spec(s): [[001-domain-model-and-propagation]]

## Problem statement

A register map is authored once (Python or YAML) but consumed by embedded C/C++ firmware.
Hand-writing and hand-maintaining the corresponding C/C++ headers/sources for register
addresses, bit masks, and struct layouts duplicates the same information the register map
already models, and drifts out of sync whenever the map changes.

## Goals

1. A user can convert a register map YAML file into ready-to-compile C or C++ source (extended to `rust` by 009 and `svd` by 014) that
   mirrors the domain model's resolved addresses/sizes exactly.
2. The generated output supports both "on target" (compiled for the real device) and
   "off target" (compiled for a host machine, e.g. to run unit tests) builds.
3. Multiple register maps can be exported into the same source tree without name collisions
   (via a configurable register-map name and include-path prefix).

## Non-goals

1. Languages other than C, C++, Rust and SVD are not currently supported (`registermap/export/
   exporters.py`'s `exporters` dict registers `c`, `c++`, `rust` and, since 014-cmsis-svd-export, `svd`).
2. The exporter does not perform its own address/size computation — it is a rendering layer
   over the domain model (constitution.md §9); anything it can't get from the domain model is
   out of scope for the exporter itself.

## User-facing behaviour

```bash
export-map <register map YAML file> --registermap-name <name> <c|c++|rust|svd> <output directory>
```

Produces, by default (`docs/exporter.rst`):

```
output/
├── include/<name>/{macro,memory,modules,registermap.hpp}
└── source/{memory.cpp, <name>.cpp}
```

(`.h`/`.c` instead of `.hpp`/`.cpp` for the `c` language.) An `--include-prefix` option nests
the same tree under a prefix path (both on disk and in generated `#include` directives), and
a `--pack <integer>` option enables `#pragma pack` on the generated register map struct.
Off-target builds (e.g. for host-side unit tests) are enabled with `-D OFF_TARGET_MEMORY`,
under which the register map memory space is treated as one contiguous span from its base
address to the last used address ("span") rather than assuming target-specific memory
mapping.

## Functional requirements

- FR-1: `export-map` accepts a YAML register map file, a target language (`c`, `c++`, `rust` or `svd`), and
  an output directory; the directory must already exist (a missing one raises `RuntimeError`),
  and subdirectories beneath it are created. (Corrected by 014 TASK 10; `rust` and `svd` are
  also registered.)
- FR-2: Generated addresses, sizes, and bit-field layouts exactly match the values the
  domain model resolved when the YAML was loaded — no independent recomputation.
- FR-3: `--registermap-name` controls the naming of generated files/folders/identifiers so
  multiple register maps can coexist in one source tree.
- FR-4: `--include-prefix` controls the path prefix used both in the on-disk output tree and
  in generated `#include` directives.
- FR-5: `--pack` (optional) enables `#pragma pack` with the given alignment value, applied
  only to the top-level register map struct.
- FR-6: Off-target builds (`OFF_TARGET_MEMORY` defined) treat the memory space as a
  contiguous span from base address to the last used address.
- FR-7: C++ export is a superset of C export — any structural/rendering logic that applies to
  both is shared rather than duplicated (`export/common_cpp_c/`).
- FR-8: Byte-emitting export targets (`c`, `c++`, `rust`, `svd`) require the register map's `memory_unit_bits` to be a positive integer multiple of 8, and raise `ConfigurationError` naming the target and value before writing any file otherwise (added 2026-10-12 with 014 FR-12). The core model still permits other widths for on-target-only modelling; they have no meaningful byte layout, so `YAML` export is the only target available for them. `math.ceil` padding was considered and rejected as it fabricates a layout matching no real hardware.

## Non-functional requirements

- Exercised against real compilation via `tests/ci/export/c` and `tests/ci/export/cpp` (`make -C
  tests/ci/export/c all`, `make -C tests/ci/export/cpp all`), run in CI's `c-exporter-tests`/
  `cpp-exporter-tests` stages against a packaged wheel — generated output must actually
  compile and pass the reference test harness, not just render without error.
- Backward compatibility of generated symbol names/layout is a real concern for downstream
  firmware that includes the generated headers directly, even though it isn't a YAML
  compatibility concern per se — a design changing generated output shape should call this out.

## Acceptance criteria

- Given a register map YAML file and `export-map <file> c <dir>`, the command produces the
  default `include/`/`source/` tree under `<dir>` containing headers/sources that compile
  under `tests/ci/export/c`'s harness.
- Given the same map exported with `c++`, the produced tree compiles under `tests/ci/export/cpp`'s
  harness and contains no logic duplicated from the `c` output beyond what's genuinely
  C++-specific.
- Given `--include-prefix foo/bar`, generated `#include` directives and the on-disk tree both
  reflect the prefix (`docs/exporter.rst`'s prefixed-tree diagram).
- Given two register maps exported with different `--registermap-name` values into the same
  output directory, neither's generated files/identifiers collide with the other's.

## Constitution compliance

Source of constitution.md §9 (exporter is a consumer of the domain model, not a second source
of truth for address/size computation).

## Open questions

None outstanding — retroactive spec for shipped, tested behaviour.