INCLUDE "data/qr/qr_constants.asm"
INCLUDE "constants/hardware.inc"

SECTION "QR Home", ROM0

; ============================================================
; QR Version Accessors (HOME BANK)
; ============================================================
; Moved to HOME to allow safe bank switching during version access.
; ============================================================

; Get single-byte field from current version descriptor
; Input:
;   - a: Field offset (use QR_VERSION_FIELD_* constants)
; Output:
;   - a: Field value (8-bit)
; Destroys: hl
GetVersionByte::
	push bc
	; Save offset in c
	ld c, a

	; Switch to descriptor bank
	ldh a, [hLoadedROMBank]
	push af ; Save old bank
	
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
	; Save result in b (to preserve across bank restore)
	ld b, a

	; Restore original bank
	pop af
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	; Return result
	ld a, b
	pop bc
	ret


; Get 16-bit word field from current version descriptor
; Input:
;   - a: Field offset (use QR_VERSION_FIELD_* constants)
; Output:
;   - bc: Field value (16-bit, little-endian)
; Destroys: hl, a
GetVersionWord::
	; Save offset in c
	ld c, a

	; Switch to descriptor bank
	ldh a, [hLoadedROMBank]
	push af ; Save old bank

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

	; Read word (little-endian)
	ld a, [hli]
	ld c, a
	ld a, [hl]
	ld b, a

	; Restore original bank
	pop af
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	ret


; Get pointer field from current version descriptor
; Reads a 16-bit pointer stored at the given offset
; Input:
;   - a: Field offset (use QR_VERSION_FIELD_* constants)
; Output:
;   - hl: Pointer value (16-bit address)
; Destroys: a, bc
GetVersionPointer::
	push bc ; Save BC (caller often relies on it)
	
	; Save offset in c
	ld c, a

	; Switch to descriptor bank
	ldh a, [hLoadedROMBank]
	push af ; Save old bank

	ld a, [wCurrentQRVersionBank]
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	; Load descriptor pointer into hl (use hl for pointer arithmetic)
	ld a, [wCurrentQRVersionPtr]
	ld l, a
	ld a, [wCurrentQRVersionPtr + 1]
	ld h, a

	; Add offset
	ld b, 0
	add hl, bc

	; Read pointer (little-endian)
	ld a, [hli]
	ld c, a
	ld a, [hl]
	ld b, a

	; Move result to hl
	ld h, b
	ld l, c

	; Restore original bank
	pop af
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	pop bc ; Restore BC
	ret


; Load alignment table from descriptor to WRAM
; Input: none
; Output: none
; Destroys: a, bc, de, hl
LoadAlignmentTableToWRAM::
	; Get pointer to table in ROMX
	ld a, 29 ; QR_VERSION_FIELD_ALIGNMENT_PTR (hardcoded to avoid include dependency loop)
	call GetVersionPointer
	; hl = pointer to table (in wCurrentQRVersionBank)

	; Switch to descriptor bank
	ldh a, [hLoadedROMBank]
	push af ; Save old bank
	
	ld a, [wCurrentQRVersionBank]
	ldh [hLoadedROMBank], a
	ld [rROMB], a

	; Read count
	ld a, [hl]
	ld b, a ; count
	
	; Copy count + centers to WRAM
	; Total bytes = 1 (count) + count * 2? No, format is [count] [center1] [center2]...
	; Wait. QRAlignment_V3:: db 1, 22.
	; So 1 byte for count. 1 byte for center?
	; "Each alignment list starts with a count byte followed by centres"
	; "Values are module coordinates".
	; So centers are bytes.
	; Total bytes = 1 + count.
	
	inc b ; b = count + 1
	
	ld de, wQRAlignmentTable
.copy_loop:
	ld a, [hli]
	ld [de], a
	inc de
	dec b
	jr nz, .copy_loop

	; Restore original bank
	pop af
	ldh [hLoadedROMBank], a
	ld [rROMB], a
	ret
