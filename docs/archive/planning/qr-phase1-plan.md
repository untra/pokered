# Phase 1 Plan – Versioned Descriptors & Level L Tables

## Goals
- Replace hard-coded V3 constants with shared descriptors that cover V3, V5, and V11 (Level L).
- Regenerate Reed–Solomon tables/polynomials to match the new specifications and expose them per version.
- Update supporting tooling/tests to consume the descriptor data without altering runtime code yet.

## Task Breakdown

### 1. Audit Current Assumptions
- Files to inspect:
  - `data/qr/qr_constants.asm` – single-version constants (size, codewords, display parameters).
  - `data/qr/qr_ecc_tables.asm` – currently houses V3 log/antilog tables & polynomial.
  - Tooling scripts (`tools/qr_gen_fixtures.py`, `tools/qr_gen_gf256_tables.py`, `tools/qr_gen_matrix_test.py`) – ensure inputs/outputs are version-agnostic.
- Deliverable: checklist mapping every V3-only constant to its planned descriptor equivalent.

**Audit Notes (initial pass)**

| Source | V3-only symbol/assumption | Planned descriptor field |
|--------|---------------------------|---------------------------|
| `qr_constants.asm` | `QR_VERSION`, `QR_SIZE`, `QR_MATRIX_BYTES` | `version_id`, `module_count`, `matrix_bytes` |
| `qr_constants.asm` | `QR_DATA_CAPACITY`, `QR_ECC_CAPACITY`, `QR_TOTAL_CODEWORDS`, `QR_NUM_BLOCKS` | `total_data`, `total_ecc`, `total_codewords`, block list |
| `qr_constants.asm` | `QR_ALIGNMENT_POS` (single value) | alignment center list per version |
| `qr_constants.asm` | `QR_CHARCOUNT_BITS`, `QR_URL_MAX_LENGTH` | per-version encoding metadata (character count bits, max payload length) |
| `qr_constants.asm` | `QR_TILE_WIDTH`, `QR_TILE_HEIGHT`, `QR_NUM_TILES`, `QR_TILE_BUFFER_SIZE` | display/tile grid info per version/target canvas |
| `qr_constants.asm` | `QR_DISPLAY_ROW`, `QR_DISPLAY_COL`, `QR_BORDER_SIZE` | layout defaults (may retain V3 defaults, add per-version overrides) |
| `qr_constants.asm` | `WQRURLBUFFER_SIZE`, `WQRCODEWORDS_SIZE`, `WQRMATRIX_SIZE`, `WQRTILEBUFFER_SIZE`, `WQRECCWORKSPACE_SIZE` | RAM footprint table (DMG vs CGB flags) |
| `qr_ecc_tables.asm` | Single `GFLog`, `GFExp`, `GeneratorPolynomial` for V3-L | multi-version table sections or per-version include |
| Tooling | Hard-coded `version=3`, `ERROR_CORRECT_L` | parameterised generation (accept version list) |

### 2. Design Descriptor Layout
- Create a new assembly include (e.g., `data/qr/qr_versions.asm`) with per-version entries containing:
  - Module count, quiet zone pixels, packed matrix byte count.
  - Data/ECC totals, block definitions (count, data_count, ecc_count per block).
  - Alignment pattern coordinates.
  - Display metadata (tile grid width/height for 32/40/128 px targets).
- Define symbol naming convention (e.g., `QRVersionTable`, `QRVersion_V3`, `QRVersion_V5`, …) and access macros for engine code.
- Document how the descriptor will be selected (enum IDs, struct offsets).

**Descriptor Sketch**
```
; Each entry is a fixed-size struct so assembly can index by `ld bc, version_id * ENTRY_SIZE`.
RSBlockStruct:
  db block_count           ; number of RS blocks for this version
  db block0_data_count
  db block0_ecc_count
  ... (pad to support max blocks, e.g. 4 entries)

QRVersionDescriptor:
  db version_id            ; 3, 5, 11
  db module_count          ; 29, 37, 61
  db quiet_zone_px         ; rendering border (3 default)
  dw matrix_bytes          ; packed matrix size
  dw total_data_bytes
  dw total_ecc_bytes
  db character_count_bits  ; 9, 11, 13 for versions 3/5/11
  dw max_payload_chars     ; 47, 81, 162
  db tile_width            ; 4/5/16 (tooling target)
  db tile_height           ; 4/5/16
  dw tile_buffer_bytes     ; 256/400/4096
  RSBlockStruct            ; nested list (max 4 blocks)
  AlignmentTableOffset     ; pointer/index into shared alignment coordinate table
```
- Expose helper macros (e.g., `GET_VERSION_FIELD version, field`) to keep engine code readable.
- Alignment coordinates stored in packed lists (e.g., `AlignmentCoords_V3: db 6,22` etc.) referenced via pointer in descriptor.

### 3. Plan Table Generation Workflow
- Extend `tools/qr_gen_gf256_tables.py` to emit Level L polynomials/tables for each version:
  - Input: version + error level metadata.
  - Output: multi-version data file (either combined in `qr_ecc_tables.asm` or per-version includes).
- Update fixture generators/tests to accept version parameter and verify outputs (pytest integration).
- Define validation steps (e.g., rerun `pytest tests/qr`, compare generated assembler data with expected hashes).

**Script Strategy**
- Introduce a small metadata map inside the generator (version → {data_codewords, ecc_codewords, block_layout}).
- Produce shared GF log/exp tables once (same for all versions), but emit per-version generator polynomials sized to ECC count (15, 26, 20 for V3/V5/V11 Level L).
- Write output as:
  ```
  GFLog::        ; shared
  GFExp::        ; shared

  GeneratorPolynomials::
    QRGenPoly_V3_L::
      db ...
    QRGenPoly_V5_L::
      db ...
    QRGenPoly_V11_L::
      db ...
  ```
- Update `tests/qr/test_ecc.py` helpers to load expected ECC lengths per version and ensure comparisons still align.
- Add sanity checks in tooling (e.g., regenerate file and assert deterministic content via SHA1/test fixture).

### 4. Documentation Prep
- Note forthcoming changes in `docs/qr-phase0-requirements.md` and `AGENTS.md` so contributors understand the descriptor/table refactor.
- Outline migration guidance (what to update in engine code once descriptors land) without modifying code yet.

## Next Steps
1. Build the V3 constant checklist.
2. Draft the descriptor structure (schema + comments).
3. Prototype multi-version table generation in tooling (script skeletons, tests).
4. Once the plan is solid, proceed with implementation in subsequent phases.
- Enumerations:
  - `QR_VERSION_ID_V3 EQU 0`, `QR_VERSION_ID_V5 EQU 1`, `QR_VERSION_ID_V11 EQU 2`.
  - Table arranged so `descriptor_size` is constant; pointer retrieval via `ld hl, QRVersionTable + version_id * descriptor_size`.
- Provide companion macros (e.g., `QR_GET_FIELD hl, QR_VERSION_TILE_WIDTH`) to abstract offset maths.
