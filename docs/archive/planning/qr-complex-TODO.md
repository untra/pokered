# QR Code Expansion Plan (V3/V5/V11, Error Level L)

## Objectives
- Deliver a robust V3 (Level L) QR pipeline that runs on DMG hardware.
- Defer V5/V11 runtime work; limit scope to documentation and tooling hooks while V3 stabilises.
- Generalise buffers, tables, and pipelines so future multi-version support can plug in cleanly.
- Produce automated tooling (Python fixtures, ROM harnesses, CI jobs) to keep V3 regression-free during iteration.
- Establish a developer-friendly iteration workflow (fixture regeneration, PyBoy validation, ROM smoke tests).

---

## [x] Phase 0 – Consolidate Requirements & Research
1. Align on QR spec inputs:
   - Confirmed module counts, alignment pattern tables, and RS block layouts for V3/V5/V11 at Level L.
   - Locked error level to L for all versions.
   - Captured findings in `docs/qr-phase0-requirements.md` (spec snapshot, memory budgets, platform notes).
2. Produce memory budget report:
   - Quantified WRAM/VRAM requirements for spec-aligned and tooling-target canvases.
   - Documented DMG limitations and CGB advantages; noted V5/V11 require CGB/tooling stubs for now.
3. Identify feasibility concerns and blockers
   - V3 remains DMG runtime target; V5/V11 flagged as CGB/tooling-only pending future work.
   - Latency budgets established (V5 ≤ 3 s, V11 ≤ 6 s).
   - Persistence strategy for large payloads (e.g., Hall of Fame exports) deferred for later research.
4. Update documentation
   - Added Phase 0 findings to `docs/qr-phase0-requirements.md`; future doc updates will reference this plan.

Deliverables: Spec snapshot and memory analysis complete; outstanding persistence research remains.

---

## [x] Phase 1 – Core Data & Table Refactor (V3-first)
**Goal:** Prepare shared descriptors and regenerate Level L math tables with V3 usable immediately.

Tasks:
- Ideate test setup for math tables in Python to match expected output with ASM tests.
- Define preprocessor macros/flags for DMG V3 vs CGB (future V5/V11) values.
- Generate normalized descriptor table (e.g., `data/qr/qr_versions.asm`) listing for each version:
  - module size, quiet zone pixels, alignment positions (from QR PATTERN_POSITION_TABLE),
  - data/ecc codeword counts and RS block layout,
  - tiles per axis and expected buffer footprints.
- Regenerate GF(256) tables + generator polynomials for Level L using Python tooling.
- Store per-version RS metadata (block counts, offsets) consumable by assembly.
- Introduce parameter IDs/enums for version selection across assembly and tests.

Dependencies: Phase 0 outputs.

---

## [x] Phase 2 – Memory Architecture & Buffer Strategy (V3 focus)
**Goal:** Ensure V3 fits cleanly; document V5/V11 considerations without full implementation.

Reference: `qr-phase2-plan.md` for detailed tasks, decisions, and validation checklist.

Tasks:
- Audit and document available WRAM unions; keep V3 within `wTileMapBackup` union (DMG safe).
  - DMG guard: `engine/qr/dmg/memory.asm` asserts the current 479 B footprint stays under the 480 B limit. DMG builds now include this module to enforce budget adherence while higher-version descriptors remain unused.
- Document DMG-specific implementation path (`engine/qr/dmg/`) for test builds; extended version descriptors and tooling stubs stay in source but are excluded from DMG assembly until Phase 4+ reintroduces multi-version support.
- Note CGB/tooling considerations for V5/V11 but defer work (only write design notes).
- Prototype streaming tile pipeline: generate matrix rows, immediately emit VRAM tiles to avoid large intermediates.
  - DMG path now streams one tile at a time via `qr_display.asm`, converting packed matrix bits into staging bytes before VBlank VRAM writes.
- Update RAM definitions (`ram/wram.asm`) with conditional layouts keyed by version flags.
- Ensure bank switching macros support new ROM sections if larger tables exceed current bank.

Deliverables: Memory layout spec, branch-ready WRAM changes guarded by feature flags.

**Phase 2 Extensions Completed:**
- **Phase 2.5 (Runtime Descriptor Integration)**: Refactored engine to consume descriptor fields instead of hard-coded V3 constants
  - Created `engine/qr/qr_version.asm` with descriptor accessor helpers
  - Added `wCurrentQRVersionPtr:: ds 2` to `ram/wram.asm`
  - Refactored `engine/qr/qr_encode.asm`, `engine/qr/qr_matrix.asm`, `engine/qr/qr_display.asm` to use descriptors
- **Phase 2.6 (Python Descriptor Generator)**: Established Python as single source of truth
  - Created `tools/qr_gen_descriptors.py` to generate `data/qr/qr_versions.asm`
  - Added Makefile rule: `data/qr/qr_versions.asm` regenerates when Python metadata changes
  - Fixed V3 alignment table: changed from `(6, 22)` to `(20,)` for single alignment pattern at center

---

## [~] Phase 3 – Tooling & Test Harness Overhaul
**Goal:** Upgrade Python and ROM tooling to support multi-version validation.

Tasks:
- Extend Python reference implementations (`tests/qr/*`) to accept a `version` parameter, generate Level L outputs for V3/V5/V11, and update fixtures.
- Enhance fixture generators (`tools/qr_gen_*`) to produce per-version codeword, matrix, and tile expectations.
- Split `qr_test_rom.asm` into modular harnesses (e.g., `qr_test_rom_v3.asm`, `qr_test_rom_v5.asm`, `qr_test_rom_v11.asm`) or parameterise via build flags.
- Implement automated iteration script (e.g., `tools/qr_dev_loop.py`) rebuilding fixtures, assembling ROMs, running PyBoy comparisons, and reporting regressions.

Dependencies: Phase 1 descriptors.

---

## [ ] Phase 4 – Engine Refactor for Versioned Pipelines (V3 delivery)
**Goal:** Parameterise the pipeline with V3 operational; add hooks for later versions.

Tasks:
- Update `GenerateQRCode` to accept/select version descriptor; provide debugging hook to override default.
- Modify encoder (`engine/qr/qr_encode.asm`) to consume character-count bit widths and codeword targets from descriptor.
- Refactor ECC routine (`engine/qr/qr_ecc.asm`) to iterate over block definitions and apply version-specific generator polynomials.
- Rework matrix generator (`engine/qr/qr_matrix.asm`) to use alignment tables, mask loops sized by matrix dimension, and descriptor-driven format bit masks.
- Expand tile conversion/display (`engine/qr/qr_display.asm`) to emit 4×4, 5×5, 16×16 grids (or streaming variant). Handle centering for each size.
- iterate through the steps defined in the github actions workflow and verify it runs locally. Prepare to commit to make a new pipeline.

Milestones:
1. V3 upgraded to Level L (regression-free).
2. V5/V11 documented and tooling hooks prepared (no runtime commitment yet).

---

## [ ] Phase 5 – Integration & UI/UX Enhancements
**Goal:** Surface new capabilities safely.

Tasks:
- Update Pokédex or developer debug menu to expose version toggles (dev-only).
- Gate V5/V11 generation behind feature flags or build defines to avoid user confusion.
- Keep startup sanity check optional (`qr_startup_test.asm`) and version-aware.
- Document workflow for selecting versions in AGENTS.md/README.

---

## [ ] Phase 6 – Validation & Performance Certification
**Goal:** Ensure quality across stacks.

Tasks:
- Run automated suites for all fixtures (Python, PyBoy, ROM harness). Store artifacts/screenshots for reference.
- Measure cycle counts and wall-clock times per version; verify generation fits VBlank budget or design around it (e.g., double-buffer updates).
- Collect QR scans (smartphone) for each test ROM/version; archive as evidence.
- Finalise regression checklist (what to run before PR/merge).

---

## [ ] Phase 7 – Retrospective & Cleanup
**Goal:** Close loop and tidy project.

Tasks:
- Deprecate superseded docs (`qr-routine-TODO.md`, `qr-routine-midway-TODO.md`) and point to this plan plus living references.
- Identify stretch goals (e.g., Hall of Fame payload spec, compression strategies).
- Summarise lessons learned and update onboarding materials.

---

## Outstanding Items
- Define developer workflow for selecting QR version (build flag vs tooling CLI) without impacting V3 release.
- Investigate persistence strategy for large payload exports (Hall of Fame, PC data) in tooling workflow.
