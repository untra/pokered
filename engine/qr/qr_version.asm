SECTION "QR Version Accessors", ROMX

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

; Load current QR version descriptor (V3 only)
; Input: none
; Output:
;   - wCurrentQRVersionPtr: Pointer to QRVersionDescriptor_V3
;   - wCurrentQRVersionBank: Bank containing descriptor (Phase 5)
; Destroys: hl, a
LoadCurrentVersion::
	; Load V3 descriptor address using linker symbol
	ld hl, QRVersionDescriptor_V3

	; DEBUG: Store the HL value before saving to wCurrentQRVersionPtr
	ld a, l
	ld [$C606], a  ; Debug: LOW byte of HL
	ld a, h
	ld [$C607], a  ; Debug: HIGH byte of HL

	ld a, l
	ld [wCurrentQRVersionPtr], a
	ld a, h
	ld [wCurrentQRVersionPtr + 1], a

	; Store descriptor bank using RGBDS BANK() function
	ld a, BANK(QRVersionDescriptor_V3)
	ld [wCurrentQRVersionBank], a

	; DEBUG: Verify what was actually written
	ld a, [wCurrentQRVersionPtr]
	ld [$C608], a  ; Debug: LOW byte read back
	ld a, [wCurrentQRVersionPtr + 1]
	ld [$C609], a  ; Debug: HIGH byte read back
	ret


; Get single-byte field from current version descriptor
; Input:
;   - a: Field offset (use QR_VERSION_FIELD_* constants)
; Output:
;   - a: Field value (8-bit)
; Destroys: hl
GetVersionByte::
	push bc
	push de
	; Save offset in c
	ld c, a

	; Switch to descriptor bank
	ldh a, [hLoadedROMBank]
	; Save current bank in d
	ld d, a
	ld a, [wCurrentQRVersionBank]
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	; Load descriptor pointer into hl
	ld a, [wCurrentQRVersionPtr]
	ld l, a
	ld a, [wCurrentQRVersionPtr + 1]
	ld h, a

	; Add offset
	ld b, 0
	add hl, bc

	; Read byte
	ld a, [hl]
	; Save result in b
	ld b, a

	; Restore original bank
	ld a, d
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	; Return result
	ld a, b
	pop de
	pop bc
	ret


; Get 16-bit word field from current version descriptor
; Input:
;   - a: Field offset (use QR_VERSION_FIELD_* constants)
; Output:
;   - bc: Field value (16-bit, little-endian)
; Destroys: hl, a
GetVersionWord::
	push de
	; Save offset in e
	ld e, a

	; Switch to descriptor bank
	ldh a, [hLoadedROMBank]
	; Save current bank on stack
	push af

	ld a, [wCurrentQRVersionBank]
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	; Load descriptor pointer into hl
	ld a, [wCurrentQRVersionPtr]
	ld l, a
	ld a, [wCurrentQRVersionPtr + 1]
	ld h, a

	; Add offset
	ld d, 0
	add hl, de

	; Read word (little-endian)
	ld a, [hli]
	ld c, a
	ld a, [hl]
	ld b, a

	; Restore original bank
	pop af
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	pop de
	ret


; Get pointer field from current version descriptor
; Reads a 16-bit pointer stored at the given offset
; Input:
;   - a: Field offset (use QR_VERSION_FIELD_* constants)
; Output:
;   - hl: Pointer value (16-bit address)
; Destroys: a, bc
GetVersionPointer::
	push de
	; Save offset in e
	ld e, a

	; Switch to descriptor bank
	ldh a, [hLoadedROMBank]
	; Save current bank in d
	ld d, a

	ld a, [wCurrentQRVersionBank]
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	; Load descriptor pointer into bc
	ld a, [wCurrentQRVersionPtr]
	ld c, a
	ld a, [wCurrentQRVersionPtr + 1]
	ld b, a

	; Add offset to bc
	ld h, b
	ld l, c
	push de                          ; Save old bank (d) on stack
	ld d, 0
	add hl, de
	pop de                           ; Restore d (old bank)

	; Read pointer (little-endian)
	ld a, [hli]
	ld c, a
	ld a, [hl]
	ld b, a

	; Return in hl
	ld h, b
	ld l, c

	; Restore original bank
	ld a, d
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	pop de
	ret


; ============================================================
; CONVENIENCE WRAPPERS
; ============================================================
; These wrappers provide semantic names for commonly accessed fields

; Get module count (29 for V3)
; Output: a = module_count
GetModuleCount::
	ld a, QR_VERSION_FIELD_MODULE_COUNT
	call GetVersionByte
	ret

; Get total data bytes (44 for V3)
; Output: bc = total_data_bytes
GetTotalDataBytes::
	ld a, QR_VERSION_FIELD_TOTAL_DATA
	call GetVersionWord
	ret

; Get total ECC bytes (26 for V3)
; Output: bc = total_ecc_bytes
GetTotalECCBytes::
	ld a, QR_VERSION_FIELD_TOTAL_ECC
	call GetVersionWord
	ret

; Get total codewords (70 for V3)
; Output: bc = total_codewords
GetTotalCodewords::
	ld a, QR_VERSION_FIELD_TOTAL_CODEWORDS
	call GetVersionWord
	ret

; Get character count bits (9 for V3)
; Output: a = charcount_bits
GetCharCountBits::
	ld a, QR_VERSION_FIELD_CHARCOUNT_BITS
	call GetVersionByte
	ret

; Get max payload characters (77 for V3)
; Output: bc = max_chars
GetMaxChars::
	ld a, QR_VERSION_FIELD_MAX_CHARS
	call GetVersionWord
	ret

; Get tile width (4 for V3)
; Output: a = tile_width
GetTileWidth::
	ld a, QR_VERSION_FIELD_TILE_WIDTH
	call GetVersionByte
	ret

; Get tile height (4 for V3)
; Output: a = tile_height
GetTileHeight::
	ld a, QR_VERSION_FIELD_TILE_HEIGHT
	call GetVersionByte
	ret

; Get tilemap row position (6 for V3, or $FF for auto-center)
; Output: a = tilemap_row
GetTilemapRow::
	ld a, QR_VERSION_FIELD_TILEMAP_ROW
	call GetVersionByte
	ret

; Get tilemap column position (8 for V3, or $FF for auto-center)
; Output: a = tilemap_col
GetTilemapCol::
	ld a, QR_VERSION_FIELD_TILEMAP_COL
	call GetVersionByte
	ret

; Get alignment pattern table pointer
; Output: hl = pointer to alignment table (first byte = count)
GetAlignmentTablePtr::
	ld a, QR_VERSION_FIELD_ALIGNMENT_PTR
	call GetVersionPointer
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
;   call GetTotalDataBytes   ; bc = 44 (for V3)
;
;   ; Get alignment table
;   call GetAlignmentTablePtr ; hl = QRAlignment_V3
;   ld a, [hli]               ; a = 1 (count)
;   ld a, [hl]                ; a = 20 (center position)
;
; ============================================================
