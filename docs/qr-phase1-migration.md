# QR Phase 1 Migration Notes

This document captures the Version 3–specific assumptions currently baked into
the QR code implementation and maps each one to the descriptor-based structure
we intend to introduce during Phase 1.

## Audit Summary

### `data/qr`

| Symbol / Table | Current assumption | Planned descriptor mapping |
| --- | --- | --- |
| `QR_VERSION`, `QR_SIZE`, `QR_MATRIX_BYTES` | Fixed to V3 (29 × 29, 106 packed bytes) | `module_count`, derived `matrix_bytes` |
| `QR_DATA_CAPACITY`, `QR_ECC_CAPACITY`, `QR_TOTAL_CODEWORDS`, `QR_NUM_BLOCKS` | Hard-coded to 44/26/70/1 | `total_data`, `total_ecc`, `total_codewords`, RS block list |
| `QR_ALIGNMENT_POS` | Single coordinate (20, 20) | Pointer to alignment centre list (count-prefixed) emitted per version |
| `QR_CHARCOUNT_BITS`, `QR_URL_MAX_LENGTH` | 9 bits / 47 characters | Per-version encoding metadata (`charcount_bits`, `max_payload_chars`) |
| Display constants (`QR_TILE_WIDTH`, `QR_TILE_HEIGHT`, `QR_NUM_TILES`, `QR_TILE_BUFFER_SIZE`, `QR_DISPLAY_ROW`, `QR_DISPLAY_COL`, `QR_BORDER_SIZE`) | 4×4 tile layout sized for 29 modules | Descriptor fields for display layout plus optional tilemap origin overrides; defaults remain V3-compatible |
| RAM sizes (`WQRURLBUFFER_SIZE`, `WQRCODEWORDS_SIZE`, `WQRMATRIX_SIZE`, `WQRTILEBUFFER_SIZE`, `WQRECCWORKSPACE_SIZE`) | Sized for V3 only | Companion RAM footprint table (URL/codewords/matrix/tiles/scratch) keyed by descriptor |
| `AlphanumericTable` and mask constants | Version-agnostic today | Remain global; descriptor not required |
| `qr_ecc_tables.asm` | GF log/exp tables and 26-byte generator polynomial | Shared GF tables + per-version Level L generator polynomials, pointer table gated by build-time feature mask |

### `engine/qr`

| File | V3-specific usage | Descriptor/metadata need |
| --- | --- | --- |
| `qr_encode.asm` | Duplicates `QR_MODE_ALPHANUMERIC`, `QR_CHARCOUNT_BITS`, `QR_DATA_CAPACITY`, padding bytes | Replace with descriptor loads (`mode`, `charcount_bits`, `total_data`) and shared padding constants |
| `qr_ecc.asm` | Comments and loops assume 44 data, 26 ECC, 1 block, generator length 26 | Iterate using descriptor-provided block layout and polynomial length |
| `qr_matrix.asm` | Uses `QR_SIZE`, `QR_MATRIX_BYTES`, `QR_ALIGNMENT_POS`; loop counts baked to 29×29 and 70 codewords | Fetch dimensions, alignment offsets, and total codewords from descriptor |
| `qr_display.asm` | Own copy of display constants (4×4 tiles, 3-pixel quiet zone) | Consume descriptor display metrics and optional tilemap origin overrides; keep quiet zone overrideable |
| `qr_main.asm` | Memory usage comments fixed to 47/70/106/256 bytes | Reference descriptor fields; ensure comments stay accurate (DMG staging now 16 bytes) |

### `ram/wram.asm`

| Symbol | Current allocation | Descriptor impact |
| --- | --- | --- |
| `wQRURLBuffer`, `wQRCodewords`, `wQRMatrix`, `wQRTileBuffer` | Sized exactly for V3 (47/70/106/16 staging) | Descriptor-linked RAM footprint table drives future guarded unions; current V3 footprint totals 239 B (plus shared staging/scratch); extended builds will re-enable larger buffers |
| `wQRBitPosition`, `wQRCharCount`, `wQRPairCount`, `wQRCurrentByte` | Version-neutral | No change required |

### Tooling (`tools/qr_*.py`)

| Script | Hard-coded assumption | Needed change |
| --- | --- | --- |
| `qr_gen_gf256_tables.py` | Generates only V3-L generator polynomial | Accept version metadata list, emit shared GF tables + per-version Level L polynomials |
| `qr_gen_fixtures.py` | Expects 44 data bytes / 26 ECC bytes | Parameterise fixture generation by descriptor; gate non-V3 fixtures until later phases |
| `qr_gen_matrix_test.py` | Uses 29×29 module grid | Load module count and alignment data from descriptor |
| `qr_gen_startup_test.py` | Emits fixed 29×29 matrices | Update to read descriptors when multiple versions become available |

### Tests (`tests/qr`)

| Test module | V3-specific detail | Change required |
| --- | --- | --- |
| `conftest.py` (`qr_constants` fixture) | Returns static V3 dict | Backed by descriptor data; expose helper to fetch any version |
| `test_ecc.py` | Requires 44-byte inputs, 26-byte ECC | Parameterise by descriptor while preserving V3 coverage |
| `test_matrix.py` | Assumes 29×29 placement and single alignment pattern | Use descriptor fields for dimensions/alignment |
| `test_alphanumeric.py`, `test_url.py` | Implicit 44-byte capacity constraints | Reference descriptor-provided payload limits |
| Assembly harness tests (`test_ecc_asm.py`, `test_assembly_integration.py`) | Expect 70 total codewords | Fetch lengths from descriptor-generated include |

## Descriptor Requirements

- **Version enumeration:** `QR_VERSION_ID_V3 EQU 0`, `QR_VERSION_ID_V5 EQU 1`, `QR_VERSION_ID_V11 EQU 2`.
- **Descriptor struct fields (bytes unless noted):**
  - `version_id`, `module_count`, `quiet_zone_pixels`.
  - `matrix_bytes` (word), `total_data`, `total_ecc`, `total_codewords`.
  - `charcount_bits`, `max_payload_chars` (word).
  - Tile layout (`tile_width`, `tile_height`, `tile_buffer_bytes`) and optional tilemap origin overrides.
  - RS block metadata (block count + per-block {data_count, ecc_count} tuples sized for Level L layouts).
  - Pointer/offset to alignment centre list (count-prefixed data).
  - Pointer to RAM footprint struct (URL/codewords/matrix/tiles/scratch).
- **Shared tables:** GF log/exp tables remain singular; generator polynomials stored per version in a contiguous table.
- **Access helpers:** Macros to compute descriptor offsets (e.g., `QR_VERSION_TABLE_ENTRY_SIZE`, `QR_GET_FIELD hl, field`).
- **RAM footprint table:** Optional parallel struct enumerating required buffer sizes (URL/codewords/matrix/tile) to drive future union adjustments.

## Open Questions / Follow-Up

- Phase 2 resolves the outstanding descriptor questions (display placement overrides, alignment pointer format, polynomial gating, RAM footprint tracking). See `qr-phase2-plan.md` for implementation details and follow-ups.
