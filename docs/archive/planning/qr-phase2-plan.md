# QR Phase 2 – Memory Architecture & Buffer Strategy

## Goals
- Keep the DMG V3 pipeline functional while table/descriptor work from Phase 1 lands.
- Map out how descriptors, RAM overlays, and tooling must evolve so V5/V11 can slot in later.
- Capture concrete follow-ups for the four Phase 1 open questions so implementation can proceed unblocked.

## Decisions On Phase 1 Open Questions

### Display placement metadata
- We will move the tilemap origin into the per-version descriptor, with optional overrides for DMG vs CGB builds. Runtime code can still fall back to centering when the descriptor stores `$FF`.
- Reasoning: the current V3 layout is intentionally shifted (row 6, col 8) to leave space for the “SCAN TO SHARE!” text, so a purely formulaic global centre would regress V3 and may not suit future UI layouts. V5 (5×5 tiles) and tooling-only V11 (16×16 tiles) will also want different copy blocks.
- Action items: extend the descriptor schema with `tilemap_origin_row` / `_col`, default them to `$FF`, and teach the display routine to compute `(SCREEN_HEIGHT - tile_height) / 2` and `(SCREEN_WIDTH - tile_width) / 2` only when overrides are absent. Document the chosen coordinates in the descriptor table and in developer docs.

### Alignment data structure
- Store alignment pattern coordinates via a pointer to a shared centre list. Each list is encoded as `db count, coord0, coord1, ...` so routines can form the Cartesian product while skipping finder overlaps.
- Reasoning: keeping variable-length centre data out of the fixed-size descriptor keeps the structure compact, lets Python tooling emit the tables verbatim, and mirrors the QR spec (single axis list). Packed `x,y` pairs would duplicate coordinates and make skipping duplicates harder.
- Action items: generate `AlignmentCenters_V3`, `_V5`, `_V11` tables during tooling runs, add pointer + count fields to the descriptor, and teach `qr_matrix.asm` to dereference the pointer and iterate dynamically.

### Non-V3 generator polynomials
- Keep all Level L generator polynomials in `data/qr/qr_ecc_tables.asm`, but gate the pointer table with build-time version flags so DMG-only builds strip unused entries.
- Reasoning: the extra 75 B of polynomial data is negligible, but trimming pointer metadata for versions we do not ship keeps the DMG binary tidy and makes future “tooling-only” builds explicit. CGB/dev builds can enable the full list by defining `QR_ENABLE_EXTENDED_VERSIONS`.
- Action items: introduce a bitmask (e.g., `QR_SUPPORTED_VERSION_MASK`) set from build defines, wrap the pointer/length/version arrays in `REPT` macros that emit entries conditionally, and ensure the tooling regenerators stay in sync. Document how to enable the additional versions.

### WRAM overlay constraints
- The existing `wTileMapBackup` union now fits the V3 layout in 239 B by relying on a single-tile streaming buffer (leaving the rest of the union free), but naive scaling for larger versions would exceed the available 480 B window:

| Version | URL buffer (B) | Codewords (B) | Packed matrix (B) | Tile buffer (B) | Total overlay (B) |
|---------|----------------|---------------|-------------------|-----------------|-------------------|
| V3      | 47             | 70            | 106               | 16 (+4 scratch) | 243 |
| V5      | 81             | 134           | 172               | 400             | 791 |
| V11     | 162            | 404           | 466               | 4096            | 5132 |

- Implications: V5+ cannot coexist with `wTileMapBackup` without a streaming tile pipeline or relocating data to CGB-only, banked WRAM sections and staging tile uploads via CGB VRAM features. The V3 DMG path now keeps only a 16-byte staging buffer plus 4 bytes of scratch (243 B total), leaving ample headroom but relying on streaming logic.
- Action items: update the union comment with measured sizes, prototype tile streaming so the tile buffer can be reclaimed (reducing V5 to 391 B), and audit alternative WRAM unions (e.g., `wOverworldMap`) for CGB builds. Plan for V5/V11 to compile into banked WRAM overlays guarded by `IF DEF(_CGB)` and confirm VRAM staging paths (e.g., `rVBK` double-buffering) in tooling builds. Record any bank-switch requirements discovered during this audit.

## Implementation Outline
- Descriptor & tooling
  - Extend `data/qr/qr_versions.asm` schema with tilemap origin, alignment pointer/count, and RAM footprint metadata.
  - Update Python generators to emit alignment centre tables, descriptor rows, and gated polynomial pointer blocks.
  - Regenerate fixtures once new tables exist, but keep V5/V11 fixtures disabled until Phase 3.
- Runtime work
  - Add a DMG-only memory manifest (`engine/qr/dmg/memory.asm`) that asserts the 479 B footprint remains within the wTileMapBackup union.
  - Teach `qr_display.asm` to read tilemap origin overrides and fall back to centring logic.
  - Introduce a streaming conversion prototype that converts one row of modules into tiles and copies directly to VRAM, guarded by a feature flag for experimentation.
  - Add assertions or compile-time `ASSERT`s ensuring selected version buffers fit within the active WRAM overlay.
  - Scope out a follow-up “tree-shake” pass that strips unused helpers from the V3 DMG pipeline so it can fit back under 480 B without relying on banked WRAM.
- Documentation & tracking
  - Refresh `docs/qr-phase1-migration.md` with the resolved decisions.
  - Note the new build flags and memory constraints in `docs/qr-phase2-plan.md` (this file) and link it from `qr-complex-TODO.md`.

## Validation Checklist
- Assemble V3 on DMG with descriptors enabled; confirm RAM labels align by running `rgbasm` symbol dump or `RGBLINK -m`.
- Run `pytest tests/qr/ -k v3` after regenerating descriptor tables to ensure tooling stays in sync.
- For the streaming experiment, add a temporary ROM smoke test that renders a QR and checks VRAM tile indices.
- Update `make compare` expectations if ROM layout shifts due to descriptor data movement.

## Risks & Follow-Ups
- Streaming tiles may extend frame time; budget VBlank usage and consider double-buffer strategies.
- Banked WRAM access (for CGB) requires guarding all routines with `IF DEF(_CGB)` to avoid DMG regressions and documenting tile copy requirements for CGB VRAM banks.
- Alignment centre tables must stay consistent with the descriptor enum; tooling should emit both to prevent drift.
- Generator polynomial gating must keep pointer order stable for tooling vs ROM builds; add unit tests covering the pointer table when extended versions are enabled.

## Bank-Macro Audit (Completed)
Phase 2 includes a comprehensive audit of bank-switching infrastructure to ensure descriptor/tooling work doesn't require additional helpers and to prepare for CGB WRAM banking when V5/V11 arrive.

### Findings Summary
1. **Existing ROM helpers** (macros/farcall.asm):
   - ✅ farcall/farjp: Cross-bank calls/jumps
   - ✅ homecall: Bank save/restore for nested calls
   - ✅ dba/dab: Data bank+address helpers
   - ✅ lb bc, BANK(foo): Graphics loading pattern (20+ uses)
   - **Conclusion**: Existing ROM banking macros are sufficient for QR pipeline

2. **QR code bank usage**:
   - ❌ No BANK() calls in engine/qr/** (no cross-bank dependencies)
   - ✅ New SECTION directives added to data/qr/qr_ecc_tables.asm and qr_versions.asm
   - ✅ Size assertions ensure tables stay within 16KB bank limits
   - Current sizes: ECC tables ~853B, descriptors ~141B (both <1% of limits)

3. **WRAM banking gaps** (for future CGB builds):
   - ❌ No WRAMX sections exist in current codebase (all WRAM0)
   - ❌ No WRAM bank switch macros (CGB needs rSVBK register control)
   - ✅ Created macros/qr.asm with CGB banking stubs for Phase 4+

### Deliverables
- **Assertions added**:
  - data/qr/qr_ecc_tables.asm: 16KB bank limit check
  - data/qr/qr_versions.asm: 8KB descriptor budget check
  - engine/qr/dmg/memory.asm: Enhanced with CGB banking notes
- **Macro stubs created** (macros/qr.asm):
  - switch_wram_bank / restore_wram_bank (CGB-only)
  - switch_vram_bank / restore_vram_bank (CGB-only)
  - All guarded by IF DEF(_CGB) to prevent DMG usage
- **Documentation**: This section added to qr-phase2-plan.md

### Phase 4+ Requirements
When extended V5/V11 buffers are implemented:
1. Define WRAMX sections for extended buffers (V5: 791B, V11: 5132B)
2. Guard all banked WRAM access with IF DEF(_CGB)
3. Use switch_wram_bank before accessing extended buffers
4. Document VRAM double-buffering strategy for CGB tile uploads

## Deferred / Later Goals
- After Phase 2 stabilises, tree-shake the V3 DMG-only pipeline so the combined URL/codeword/matrix/tile buffers and helpers shrink under the 480 B overlay ceiling without CGB banking.
- Prototype CGB-only V5/V11 builds that relocate large buffers into banked WRAM and leverage CGB VRAM features for tile uploads, keeping the DMG binary lean.
