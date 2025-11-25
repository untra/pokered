INCLUDE "constants/hardware.inc"

SECTION "QR Home", ROM0

; ============================================================
; QR Version Accessors - ROM0 Stubs
; ============================================================
; Thin wrappers that farcall to ROMX implementations.
; This keeps ROM0 footprint minimal (~50 bytes vs ~300 bytes).
; ============================================================

; Get single-byte field from current version descriptor
; Input:
;   - a: Field offset (use QR_VERSION_FIELD_* constants)
; Output:
;   - a: Field value (8-bit)
; Destroys: hl
GetVersionByte::
	; farcall clobbers b and hl, so save the input offset in c
	; The implementation expects offset in c
	ld c, a
	farcall GetVersionByte_Impl
	ret


; Get 16-bit word field from current version descriptor
; Input:
;   - a: Field offset (use QR_VERSION_FIELD_* constants)
; Output:
;   - bc: Field value (16-bit, little-endian)
; Destroys: hl, a
GetVersionWord::
	; Save offset in c for the implementation
	ld c, a
	farcall GetVersionWord_Impl
	ret


; Get pointer field from current version descriptor
; Input:
;   - a: Field offset (use QR_VERSION_FIELD_* constants)
; Output:
;   - hl: Pointer value (16-bit address)
; Destroys: a, bc
GetVersionPointer::
	; Save offset in c for the implementation
	ld c, a
	farcall GetVersionPointer_Impl
	ret


; Load alignment table from descriptor to WRAM
; Input: none
; Output: none
; Destroys: a, bc, de, hl
LoadAlignmentTableToWRAM::
	farcall LoadAlignmentTableToWRAM_Impl
	ret
