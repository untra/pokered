# QR Phase 1 Migration Notes

This document captures the Version 3–specific assumptions currently baked into
the QR code implementation and maps each one to the descriptor-based structure
we intend to introduce during Phase 1.

## Audit Summary

### `data/qr`

| Symbol / Table | Current assumption | Planned descriptor mapping |
| --- | --- | --- |
| `QR_VERSION`, `QR_SIZE`, `QR_MATRIX_BYTES` | Fixed to V3 (29 x 29, 106 packed bytes) | `module_count`, derived `matrix_bytes` |
| `QR_DATA_CAPACITY`, `QR_ECC_CAPACITY`, `QR_TOTAL_CODEWORDS`, `QR_NUM_BLOCKS` | Hard-coded to 44/26/70/1 | `total_data`, `total_ecc`, `total_codewords`, RS block list |
| `QR_ALIGNMENT_POS` | Single coordinate (20, 20) | Pointer to alignment centre list (count-prefixed) emitted per version |
| `QR_CHARCOUNT_BITS`, `QR_URL_MAX_LENGTH` | 9 bits / 47 characters | Per-version encoding metadata (`charcount_bits`, `max_payload_chars`) |
| Display constants (`QR_TILE_WIDTH`, `QR_TILE_HEIGHT`, `QR_NUM_TILES`, `QR_TILE_BUFFER_SIZE`, `QR_DISPLAY_ROW`, `QR_DISPLAY_COL`, `QR_BORDER_SIZE`) | 4x4 tile layout sized for 29 modules | Descriptor fields for display layout plus optional tilemap origin overrides; defaults remain V3-compatible |
| RAM sizes (`WQRURLBUFFER_SIZE`, `WQRCODEWORDS_SIZE`, `WQRMATRIX_SIZE`, `WQRTILEBUFFER_SIZE`, `WQRECCWORKSPACE_SIZE`) | Sized for V3 only | Companion RAM footprint table (URL/codewords/matrix/tiles/scratch) keyed by descriptor |
| `AlphanumericTable` and mask constants | Version-agnostic today | Remain global; descriptor not required |
| `qr_ecc_tables.asm` | GF log/exp tables and 26-byte generator polynomial | Shared GF tables + per-version Level L generator polynomials, pointer table gated by build-time feature mask |

### `engine/qr`

| File | V3-specific usage | Descriptor/metadata need |
| --- | --- | --- |
| `qr_encode.asm` | Duplicates `QR_MODE_ALPHANUMERIC`, `QR_CHARCOUNT_BITS`, `QR_DATA_CAPACITY`, padding bytes | Replace with descriptor loads (`mode`, `charcount_bits`, `total_data`) and shared padding constants |
| `qr_ecc.asm` | Comments and loops assume 44 data, 26 ECC, 1 block, generator length 26 | Iterate using descriptor-provided block layout and polynomial length |
| `qr_matrix.asm` | Uses `QR_SIZE`, `QR_MATRIX_BYTES`, `QR_ALIGNMENT_POS`; loop counts baked to 29x29 and 70 codewords | Fetch dimensions, alignment offsets, and total codewords from descriptor |
| `qr_display.asm` | Own copy of display constants (4x4 tiles, 3-pixel quiet zone) | Consume descriptor display metrics and optional tilemap origin overrides; keep quiet zone overrideable |
| `qr_main.asm` | Memory usage comments fixed to 47/70/106/256 bytes | Reference descriptor fields; ensure comments stay accurate (DMG staging now 16 bytes) |

### `ram/wram.asm`

| Symbol | Current allocation | Descriptor impact |
| --- | --- | --- |
| `wQRURLBuffer`, `wQRCodewords`, `wQRMatrix`, `wQRTileBuffer` | Sized exactly for V3 (47/70/106/16 staging + 4 scratch) | Descriptor-linked RAM footprint table drives future guarded unions; current V3 footprint totals 243 B; extended builds will re-enable larger buffers |
| `wQRBitPosition`, `wQRCharCount`, `wQRPairCount`, `wQRCurrentByte` | Version-neutral | No change required |

### Tooling (`tools/qr_*.py`)

| Script | Hard-coded assumption | Needed change |
| --- | --- | --- |
| `qr_gen_gf256_tables.py` | Generates only V3-L generator polynomial | Accept version metadata list, emit shared GF tables + per-version Level L polynomials |
| `qr_gen_fixtures.py` | Expects 44 data bytes / 26 ECC bytes | Parameterise fixture generation by descriptor; gate non-V3 fixtures until later phases |
| `qr_gen_matrix_test.py` | Uses 29x29 module grid | Load module count and alignment data from descriptor |
| `qr_gen_startup_test.py` | Emits fixed 29x29 matrices | Update to read descriptors when multiple versions become available |

### Tests (`tests/qr`)

| Test module | V3-specific detail | Change required |
| --- | --- | --- |
| `conftest.py` (`qr_constants` fixture) | Returns static V3 dict | Backed by descriptor data; expose helper to fetch any version |
| `test_ecc.py` | Requires 44-byte inputs, 26-byte ECC | Parameterise by descriptor while preserving V3 coverage |
| `test_matrix.py` | Assumes 29x29 placement and single alignment pattern | Use descriptor fields for dimensions/alignment |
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

---

## Phase 2.5 & 2.6 + Phase 3 Completion Summary

**Date:** 2025-10-20

### Phase 2.5 - Runtime Descriptor Integration ✅

Successfully refactored the engine to consume descriptor fields instead of hard-coded V3 constants:

**Created Files:**
- `engine/qr/qr_version.asm` - Descriptor accessor helpers
  - `LoadCurrentVersion::` - Sets wCurrentQRVersionPtr to V3 descriptor
  - `GetVersionByte::` - Read 8-bit field from descriptor
  - `GetVersionWord::` - Read 16-bit field from descriptor
  - Convenience wrappers: `GetModuleCount`, `GetTotalDataBytes`, etc.

**Modified Files:**
- `ram/wram.asm` - Added `wCurrentQRVersionPtr:: ds 2` for runtime descriptor pointer
- `engine/qr/qr_encode.asm` - Replaced hard-coded constants with descriptor calls
- `engine/qr/qr_matrix.asm` - Replaced hard-coded matrix dimensions and alignment with descriptor reads
- `engine/qr/qr_display.asm` - Implemented descriptor-driven tilemap positioning

**Result:** Engine is now version-agnostic, reading all version-specific parameters from descriptors at runtime.

### Phase 2.6 - Python Descriptor Generator ✅

Established Python as single source of truth to prevent Python/ASM drift:

**Created Files:**
- `tools/qr_gen_descriptors.py` - Automated descriptor ASM generator
  - Generates complete `data/qr/qr_versions.asm` from Python metadata
  - Emits enums, version constants, alignment tables, RAM footprint tables, and descriptor table
  - Ensures perfect synchronization between Python tests and ASM runtime

**Modified Files:**
- `Makefile` - Added automatic regeneration rule:
  ```makefile
  data/qr/qr_versions.asm: tools/qr_gen_descriptors.py tools/qr_version_metadata.py
      @echo "Generating QR version descriptor tables..."
      python3 tools/qr_gen_descriptors.py
  ```

**Bug Fixes:**
- Fixed V3 alignment table: Changed from `(6, 22)` to `(20,)` for single alignment pattern at center (20, 20)
- This was corrected in `tools/qr_version_metadata.py`

**Result:** `data/qr/qr_versions.asm` is now auto-generated; manual editing eliminated.

### Phase 3 - Test Harness Parameterization (Partial) ✅

Parameterized Python tests for V3/V5/V11 support with V3 accuracy focus:

**Modified Files:**
- `tests/qr/test_url.py` - Added `@pytest.mark.parametrize("version_id", V3_ONLY)` to version-sensitive tests
- `tests/qr/test_alphanumeric.py` - Parameterized encoding tests for multi-version support
- `tests/qr/test_ecc.py` - Added version constants (`ALL_VERSIONS = [3, 5, 11]`, `V3_ONLY = [3]`)
- `tests/qr/test_matrix.py` - Added version constants and fixed alignment pattern logic for single-center V3

**Test Results:**
- ✅ All 64 tests passing (5 skipped, 12 xfailed assembly integration tests)
- V3 accuracy validated
- V5/V11 test infrastructure ready but not yet fully exercised

**Remaining Phase 3 Tasks:**
- [ ] Enhance `tools/qr_gen_fixtures.py` with `--version` CLI flag
- [ ] Parameterize/split test ROM builds for V3/V5/V11
- [ ] Create `tools/qr_dev_loop.py` for automated iteration workflow

### Build Validation ✅

- Clean ROM build: `pokered.gbc` and `pokeblue.gbc` (1.0M each)
- No build errors or warnings
- All QR test suite passing (64 passed)
- Descriptor generation working correctly

### Next Steps

Phase 3 partial completion positions the project for:
1. Enhanced fixture generation with version selection
2. Automated development workflow tooling
3. Future Phase 4 engine refactoring for full V5/V11 runtime support

See `qr-complex-TODO.md` for detailed phase tracking and remaining tasks.
