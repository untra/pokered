; ============================================================
; QR Version Accessors - ROMX Implementation
; ============================================================
; These are the full implementations of the version accessor functions.
; Thin stubs in home/qr.asm farcall to these implementations.
;
; Note: Descriptor tables are colocated with this code in the QR Code Bank,
; so we avoid bank switching while executing from ROMX to prevent swapping out
; the currently running banked code.
; ============================================================

; SECTION "QR Version Accessors ROMX", ROMX  ; Removed - use parent "QR Code Bank" section from main.asm

; Get single-byte field from current version descriptor
; Input:
;   - c: Field offset (passed from stub via c, not a)
; Output:
;   - a: Field value (8-bit)
; Destroys: hl
; Note: Called via farcall, so we receive offset in c (a is clobbered by farcall setup)
GetVersionByte_Impl::
	; Load descriptor pointer into hl
	ld a, [wCurrentQRVersionPtr]
	ld l, a
	ld a, [wCurrentQRVersionPtr + 1]
	ld h, a

	; Add offset (c contains the field offset)
	ld b, 0
	add hl, bc

	; Read byte
	ld a, [hl]
	ret


; Get 16-bit word field from current version descriptor
; Input:
;   - c: Field offset (passed from stub via c, not a)
; Output:
;   - bc: Field value (16-bit, little-endian)
; Destroys: hl, a
; Note: Called via farcall, so we receive offset in c
GetVersionWord_Impl::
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
	ret


; Get pointer field from current version descriptor
; Input:
;   - c: Field offset (passed from stub via c, not a)
; Output:
;   - hl: Pointer value (16-bit address)
; Destroys: a, bc
; Note: Called via farcall, so we receive offset in c
GetVersionPointer_Impl::
	; Load descriptor pointer into hl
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
	ret


; Load alignment table from descriptor to WRAM
; Input: none
; Output: none
; Destroys: a, bc, de, hl
LoadAlignmentTableToWRAM_Impl::
	; Get pointer to table in ROMX
	; Use c for offset since that's what GetVersionPointer_Impl expects
	ld c, 29 ; QR_VERSION_FIELD_ALIGNMENT_PTR (hardcoded to avoid include dependency loop)
	call GetVersionPointer_Impl
	; hl = pointer to table

	; Read count
	ld a, [hl]
	ld b, a ; count

	; Copy count + centers to WRAM
	; Total bytes = 1 (count) + count
	inc b ; b = count + 1

	ld de, wQRAlignmentTable
.copy_loop:
	ld a, [hli]
	ld [de], a
	inc de
	dec b
	jr nz, .copy_loop
	ret
