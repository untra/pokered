; QR Version Descriptor Table (Level L Targets)
; =============================================

SECTION "QR Version Descriptors", ROMX

;
; Each descriptor entry is a fixed-size struct so engine code can index
; version-specific metadata at runtime.
;
; Descriptor layout (offsets in bytes):
;   0  - version_id                (enum)
;   1  - module_count              (modules per side)
;   2  - quiet_zone_modules        (spec requires 4)
;   3  - matrix_bytes              (word, packed bits)
;   5  - total_data_bytes          (word)
;   7  - total_ecc_bytes           (word)
;   9  - total_codewords           (word)
;   11 - charcount_bits            (alphanumeric mode)
;   12 - max_payload_chars         (word, alphanumeric)
;   14 - tile_width                (tiles across target canvas)
;   15 - tile_height               (tiles down target canvas)
;   16 - tile_buffer_bytes         (word, WRAM requirement)
;   18 - tilemap_origin_row        (tilemap override row or $FF)
;   19 - tilemap_origin_col        (tilemap override column or $FF)
;   20 - block_count               (number of RS blocks)
;   21 - RS block pairs            (4 × {data_bytes, ecc_bytes})
;   29 - alignment_table_pointer   (word pointer; first byte = count)
;   31 - descriptor_flags          (runtime/tooling capability bits)
;   32 - ram_footprint_pointer     (word pointer to per-version WRAM sizes)
;
; Descriptor size: 34 bytes.


; ------------------------------------------------------------
; Version enumeration
; ------------------------------------------------------------
QR_VERSION_ID_V3  EQU 0
QR_VERSION_ID_V5  EQU 1
QR_VERSION_ID_V11 EQU 2
QR_VERSION_COUNT  EQU 3

QR_VERSION_MASK_V3  EQU (1 << QR_VERSION_ID_V3)
QR_VERSION_MASK_V5  EQU (1 << QR_VERSION_ID_V5)
QR_VERSION_MASK_V11 EQU (1 << QR_VERSION_ID_V11)


; ------------------------------------------------------------
; Descriptor field offsets
; ------------------------------------------------------------
QR_VERSION_DESCRIPTOR_SIZE         EQU 34
QR_VERSION_FIELD_VERSION_ID        EQU 0
QR_VERSION_FIELD_MODULE_COUNT      EQU 1
QR_VERSION_FIELD_QUIET_ZONE        EQU 2
QR_VERSION_FIELD_MATRIX_BYTES      EQU 3
QR_VERSION_FIELD_TOTAL_DATA        EQU 5
QR_VERSION_FIELD_TOTAL_ECC         EQU 7
QR_VERSION_FIELD_TOTAL_CODEWORDS   EQU 9
QR_VERSION_FIELD_CHARCOUNT_BITS    EQU 11
QR_VERSION_FIELD_MAX_CHARS         EQU 12
QR_VERSION_FIELD_TILE_WIDTH        EQU 14
QR_VERSION_FIELD_TILE_HEIGHT       EQU 15
QR_VERSION_FIELD_TILE_BUFFER_BYTES EQU 16
QR_VERSION_FIELD_TILEMAP_ROW       EQU 18
QR_VERSION_FIELD_TILEMAP_COL       EQU 19
QR_VERSION_FIELD_BLOCK_COUNT       EQU 20
QR_VERSION_FIELD_BLOCK_DATA_0      EQU 21  ; data/ecc pairs follow
QR_VERSION_FIELD_ALIGNMENT_PTR     EQU 29
QR_VERSION_FIELD_FLAGS             EQU 31
QR_VERSION_FIELD_RAM_PTR           EQU 32


; ------------------------------------------------------------
; Descriptor flags
; ------------------------------------------------------------
QR_VERSION_FLAG_RUNTIME EQU %00000001  ; Supported in-game
QR_VERSION_FLAG_DMG     EQU %00000010  ; DMG-safe buffers/timing
QR_VERSION_FLAG_CGB     EQU %00000100  ; Requires/targets CGB features
QR_VERSION_FLAG_TOOLING EQU %00001000  ; Tooling-only workflow


; ------------------------------------------------------------
; Per-version constants (kept separate for readability)
; ------------------------------------------------------------
QR_V3_MODULE_COUNT      EQU 29
QR_V3_MATRIX_BYTES      EQU 106
QR_V3_TOTAL_DATA        EQU 44   ; Current DMG implementation target
QR_V3_TOTAL_ECC         EQU 26
QR_V3_TOTAL_CODEWORDS   EQU 70
QR_V3_CHARCOUNT_BITS    EQU 9
QR_V3_MAX_CHARS         EQU 47
QR_V3_TILE_WIDTH        EQU 4    ; 32 px target canvas
QR_V3_TILE_HEIGHT       EQU 4
QR_V3_TILE_BUFFER_BYTES EQU 256
QR_V3_TILEMAP_ROW       EQU 6    ; overrides DisplayQRCode centering
QR_V3_TILEMAP_COL       EQU 8
QR_V3_BLOCK_COUNT       EQU 1
QR_V3_URL_BUFFER_BYTES  EQU 47
QR_V3_CODEWORD_BYTES    EQU 70
QR_V3_SCRATCH_BYTES     EQU 4    ; bit position, char count, pair count, current byte

QR_V5_MODULE_COUNT      EQU 37
QR_V5_MATRIX_BYTES      EQU 172
QR_V5_TOTAL_DATA        EQU 108
QR_V5_TOTAL_ECC         EQU 26
QR_V5_TOTAL_CODEWORDS   EQU 134
QR_V5_CHARCOUNT_BITS    EQU 11
QR_V5_MAX_CHARS         EQU 81
QR_V5_TILE_WIDTH        EQU 5    ; 40 px target canvas
QR_V5_TILE_HEIGHT       EQU 5
QR_V5_TILE_BUFFER_BYTES EQU 400
QR_V5_TILEMAP_ROW       EQU $FF  ; fallback to computed centre
QR_V5_TILEMAP_COL       EQU $FF
QR_V5_BLOCK_COUNT       EQU 1
QR_V5_URL_BUFFER_BYTES  EQU 81
QR_V5_CODEWORD_BYTES    EQU 134
QR_V5_SCRATCH_BYTES     EQU 4

QR_V11_MODULE_COUNT      EQU 61
QR_V11_MATRIX_BYTES      EQU 466
QR_V11_TOTAL_DATA        EQU 324
QR_V11_TOTAL_ECC         EQU 80
QR_V11_TOTAL_CODEWORDS   EQU 404
QR_V11_CHARCOUNT_BITS    EQU 13
QR_V11_MAX_CHARS         EQU 162
QR_V11_TILE_WIDTH        EQU 16    ; 128 px tooling canvas
QR_V11_TILE_HEIGHT       EQU 16
QR_V11_TILE_BUFFER_BYTES EQU 4096
QR_V11_TILEMAP_ROW       EQU $FF
QR_V11_TILEMAP_COL       EQU $FF
QR_V11_BLOCK_COUNT       EQU 4
QR_V11_URL_BUFFER_BYTES  EQU 162
QR_V11_CODEWORD_BYTES    EQU 404
QR_V11_SCRATCH_BYTES     EQU 4


; ------------------------------------------------------------
; Alignment position tables (centers)
; Values are module coordinates as defined in QR spec.
; ------------------------------------------------------------
; Each alignment list starts with a count byte followed by centres
QRAlignment_V3::
	db 1, 20

QRAlignment_V5::
	db 2, 6, 30

QRAlignment_V11::
	db 3, 6, 30, 54


; ------------------------------------------------------------
; RAM footprint tables
; Layout:
;   0 - URL buffer bytes (word)
;   2 - codeword buffer bytes (word)
;   4 - matrix buffer bytes (word)
;   6 - tile buffer bytes (word)
;   8 - scratch bytes (word, encoder bookkeeping)
; ------------------------------------------------------------
QRV3RamFootprint::
	dw QR_V3_URL_BUFFER_BYTES
	dw QR_V3_CODEWORD_BYTES
	dw QR_V3_MATRIX_BYTES
	dw QR_V3_TILE_BUFFER_BYTES
	dw QR_V3_SCRATCH_BYTES

QRV5RamFootprint::
	dw QR_V5_URL_BUFFER_BYTES
	dw QR_V5_CODEWORD_BYTES
	dw QR_V5_MATRIX_BYTES
	dw QR_V5_TILE_BUFFER_BYTES
	dw QR_V5_SCRATCH_BYTES

QRV11RamFootprint::
	dw QR_V11_URL_BUFFER_BYTES
	dw QR_V11_CODEWORD_BYTES
	dw QR_V11_MATRIX_BYTES
	dw QR_V11_TILE_BUFFER_BYTES
	dw QR_V11_SCRATCH_BYTES


; ------------------------------------------------------------
; Version descriptor table
; ------------------------------------------------------------
QRVersionTable::
QRVersionDescriptor_V3::
	; Version 3 (DMG runtime)
	db QR_VERSION_ID_V3
	db QR_V3_MODULE_COUNT
	db 4                          ; quiet zone modules
	dw QR_V3_MATRIX_BYTES
	dw QR_V3_TOTAL_DATA
	dw QR_V3_TOTAL_ECC
	dw QR_V3_TOTAL_CODEWORDS
	db QR_V3_CHARCOUNT_BITS
	dw QR_V3_MAX_CHARS
	db QR_V3_TILE_WIDTH
	db QR_V3_TILE_HEIGHT
	dw QR_V3_TILE_BUFFER_BYTES
	db QR_V3_TILEMAP_ROW
	db QR_V3_TILEMAP_COL
	db QR_V3_BLOCK_COUNT
	db 44, 26, 0, 0, 0, 0, 0, 0   ; RS blocks (data, ecc pairs ×4)
	dw QRAlignment_V3
	db QR_VERSION_FLAG_RUNTIME | QR_VERSION_FLAG_DMG
	dw QRV3RamFootprint

	; Version 5 (CGB/tooling prep)
	db QR_VERSION_ID_V5
	db QR_V5_MODULE_COUNT
	db 4
	dw QR_V5_MATRIX_BYTES
	dw QR_V5_TOTAL_DATA
	dw QR_V5_TOTAL_ECC
	dw QR_V5_TOTAL_CODEWORDS
	db QR_V5_CHARCOUNT_BITS
	dw QR_V5_MAX_CHARS
	db QR_V5_TILE_WIDTH
	db QR_V5_TILE_HEIGHT
	dw QR_V5_TILE_BUFFER_BYTES
	db QR_V5_TILEMAP_ROW
	db QR_V5_TILEMAP_COL
	db QR_V5_BLOCK_COUNT
	db 108, 26, 0, 0, 0, 0, 0, 0
	dw QRAlignment_V5
	db QR_VERSION_FLAG_TOOLING | QR_VERSION_FLAG_CGB
	dw QRV5RamFootprint

	; Version 11 (tooling-only)
	db QR_VERSION_ID_V11
	db QR_V11_MODULE_COUNT
	db 4
	dw QR_V11_MATRIX_BYTES
	dw QR_V11_TOTAL_DATA
	dw QR_V11_TOTAL_ECC
	dw QR_V11_TOTAL_CODEWORDS
	db QR_V11_CHARCOUNT_BITS
	dw QR_V11_MAX_CHARS
	db QR_V11_TILE_WIDTH
	db QR_V11_TILE_HEIGHT
	dw QR_V11_TILE_BUFFER_BYTES
	db QR_V11_TILEMAP_ROW
	db QR_V11_TILEMAP_COL
	db QR_V11_BLOCK_COUNT
	db 81, 20, 81, 20, 81, 20, 81, 20
	dw QRAlignment_V11
	db QR_VERSION_FLAG_TOOLING | QR_VERSION_FLAG_CGB
	dw QRV11RamFootprint


; Convenience alias for default DMG runtime descriptor
QR_VERSION_DEFAULT_ID EQU QR_VERSION_ID_V3


; ------------------------------------------------------------
; Helper macros
; ------------------------------------------------------------
MACRO QR_VERSION_FIELD_ADDR
	; \1 = symbol name, \2 = version id (constant), \3 = field offset
	\1 EQU QRVersionTable + (\2) * QR_VERSION_DESCRIPTOR_SIZE + \3
ENDM


; ============================================================
; Section Size Assertion
; ============================================================
; Ensure QR version descriptors + alignment tables + footprints fit
; within a reasonable ROM budget.
; Current size breakdown:
;   Alignment tables: 9 bytes (3 versions × ~3 bytes)
;   RAM footprints: 30 bytes (3 versions × 10 bytes)
;   Descriptors: 102 bytes (3 versions × 34 bytes)
;   Total: ~141 bytes (<1% of 8KB budget)

DEF QR_DESCRIPTOR_SECTION_END EQUS "@"
DEF QR_DESCRIPTOR_SECTION_SIZE EQU {QR_DESCRIPTOR_SECTION_END} - QRAlignment_V3
ASSERT QR_DESCRIPTOR_SECTION_SIZE <= $2000, "QR descriptors exceed 8KB budget ({d:QR_DESCRIPTOR_SECTION_SIZE} bytes)"
