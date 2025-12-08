; SECTION "QR Version Accessors", ROMX  ; Removed - use parent "QR Code Bank" section from main.asm

; QR Code Generator - Version Descriptor Accessors
; =================================================
;
; Provides runtime access to version descriptor metadata.
; This allows the engine to be version-agnostic by reading fields
; from the descriptor table instead of using hard-coded constants.
;
; Phase 2.5: Runtime Integration
;
; Public API:
;   LoadCurrentVersion  - Initialize descriptor pointer to V3 (DMG default)
;   GetVersionByte      - Read single-byte field from current descriptor
;   GetVersionWord      - Read 16-bit word field from current descriptor
;

INCLUDE "data/qr/qr_constants.asm"


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Load QR V3 version descriptor (default)
; Input: none
; Output:
;   - wCurrentQRVersionPtr: Pointer to QRVersionDescriptor_V3
;   - wCurrentQRVersionBank: Bank containing descriptor (Phase 5)
; Destroys: hl, a
LoadCurrentVersion::
LoadV3Version::
	; Load V3 descriptor address using linker symbol
	ld hl, QRVersionDescriptor_V3

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_LoadCurrentVersionCapture
ENDC

	ld a, l
	ld [wCurrentQRVersionPtr], a
	ld a, h
	ld [wCurrentQRVersionPtr + 1], a

	; Store descriptor bank using RGBDS BANK() function
	; Store descriptor bank using RGBDS BANK() function
	ld a, BANK(QRVersionDescriptor_V3)
	ld [wCurrentQRVersionBank], a

	; Copy alignment table to WRAM (safe access for IsModuleReserved)
	call LoadAlignmentTableToWRAM_Impl

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_LoadCurrentVersionVerify
ENDC
	ret

; Ensure the current version descriptor pointer is initialized exactly once.
; Subsequent callers reuse the cached pointer/bank instead of reloading it.
EnsureQRVersionLoaded::
	ld a, [wCurrentQRVersionPtr]
	or a
	jr nz, .check_high
	ld a, [wCurrentQRVersionPtr + 1]
	or a
	jr z, .needs_load
	jr .check_bank

.check_high:
	ld a, [wCurrentQRVersionPtr + 1]
	or a
	jr z, .needs_load

.check_bank:
	ld a, [wCurrentQRVersionBank]
	or a
	ret nz

.needs_load:
	jp LoadCurrentVersion


; Load QR V5 version descriptor
; Input: none
; Output:
;   - wCurrentQRVersionPtr: Pointer to QRVersionDescriptor_V5
;   - wCurrentQRVersionBank: Bank containing descriptor
;   - wQRModuleCount: 37 (V5 module count)
; Destroys: hl, a
LoadV5Version::
	; Load V5 descriptor address using linker symbol
	ld hl, QRVersionDescriptor_V5

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_LoadCurrentVersionCapture
ENDC

	ld a, l
	ld [wCurrentQRVersionPtr], a
	ld a, h
	ld [wCurrentQRVersionPtr + 1], a

	; Store descriptor bank using RGBDS BANK() function
	ld a, BANK(QRVersionDescriptor_V5)
	ld [wCurrentQRVersionBank], a

	; Copy alignment table to WRAM (V5 has multiple centers)
	call LoadAlignmentTableToWRAM_Impl

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_LoadCurrentVersionVerify
ENDC
	ret


; GetVersionByte moved to home/qr.asm


; GetVersionWord moved to home/qr.asm


; GetVersionPointer moved to home/qr.asm


; ============================================================
; CONVENIENCE WRAPPERS
; ============================================================
; These wrappers provide semantic names for commonly accessed fields

; Get module count (29 for V3)
; Output: a = module_count
GetModuleCount::
	ld c, QR_VERSION_FIELD_MODULE_COUNT
	call GetVersionByte_Impl  ; Direct call - we're already in QR bank
	ret

; Get total data bytes (55 for V3)
; Output: bc = total_data_bytes
GetTotalDataBytes::
	ld c, QR_VERSION_FIELD_TOTAL_DATA
	call GetVersionWord_Impl  ; Direct call - we're already in QR bank
	ret

; Get total ECC bytes (15 for V3)
; Output: bc = total_ecc_bytes
GetTotalECCBytes::
	ld c, QR_VERSION_FIELD_TOTAL_ECC
	call GetVersionWord_Impl  ; Direct call - we're already in QR bank
	ret

; Get total codewords (70 for V3)
; Output: bc = total_codewords
GetTotalCodewords::
	ld c, QR_VERSION_FIELD_TOTAL_CODEWORDS
	call GetVersionWord_Impl  ; Direct call - we're already in QR bank
	ret

; Get character count bits (9 for V3)
; Output: a = charcount_bits
GetCharCountBits::
	ld c, QR_VERSION_FIELD_CHARCOUNT_BITS
	call GetVersionByte_Impl  ; Direct call - we're already in QR bank
	ret

; Get max payload characters (77 for V3)
; Output: bc = max_chars
GetMaxChars::
	ld c, QR_VERSION_FIELD_MAX_CHARS
	call GetVersionWord_Impl  ; Direct call - we're already in QR bank
	ret

; Get tile width (4 for V3)
; Output: a = tile_width
GetTileWidth::
	ld c, QR_VERSION_FIELD_TILE_WIDTH
	call GetVersionByte_Impl  ; Direct call - we're already in QR bank
	; DEBUG: Store result
	push af
	ld [$D070], a            ; Store tile_width return value
	pop af
	ret

; Get tile height (4 for V3)
; Output: a = tile_height
GetTileHeight::
	ld c, QR_VERSION_FIELD_TILE_HEIGHT
	call GetVersionByte_Impl  ; Direct call - we're already in QR bank
	ret

; Get tilemap row position (6 for V3, or $FF for auto-center)
; Output: a = tilemap_row
GetTilemapRow::
	ld c, QR_VERSION_FIELD_TILEMAP_ROW
	call GetVersionByte_Impl  ; Direct call - we're already in QR bank
	ret

; Get tilemap column position (8 for V3, or $FF for auto-center)
; Output: a = tilemap_col
GetTilemapCol::
	ld c, QR_VERSION_FIELD_TILEMAP_COL
	call GetVersionByte_Impl  ; Direct call - we're already in QR bank
	ret

; Get alignment pattern table pointer
; Output: hl = pointer to alignment table (first byte = count)
GetAlignmentTablePtr::
	; Return WRAM buffer address (populated by LoadCurrentVersion)
	ld hl, wQRAlignmentTable
	ret


; ============================================================
; USAGE NOTES
; ============================================================
;
; Example usage:
;
;   ; Initialize version (call once at startup)
;   call LoadCurrentVersion
;
;   ; Get module count
;   call GetModuleCount      ; a = 29 (for V3)
;
;   ; Get total data bytes
;   call GetTotalDataBytes   ; bc = 55 (for V3)
;
;   ; Get alignment table
;   call GetAlignmentTablePtr ; hl = QRAlignment_V3
;   ld a, [hli]               ; a = 1 (count)
;   ld a, [hl]                ; a = 20 (center position)
;
; ============================================================
