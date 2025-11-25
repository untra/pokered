; SECTION "QR Version Accessors Debug", ROMX

; =============================================================================
; QR Version Accessors - Debug Instrumentation
; =============================================================================
; This file contains debug-only instrumentation for version descriptor access.
; It is conditionally compiled when QR_ENABLE_DEBUG_BUFFER is defined.
;
; Debug Features:
; - Capture descriptor pointer values during LoadCurrentVersion
;
; All functions preserve ALL registers (AF, BC, DE, HL) using push/pop.
; =============================================================================


; Debug wrapper for LoadCurrentVersion
; Captures HL values before and after saving to wCurrentQRVersionPtr
; Input: none (called within LoadCurrentVersion)
; Output: Debug markers at $C606-$C609
; Preserves: ALL registers
Debug_LoadCurrentVersionCapture::
	; This function is called WITHIN LoadCurrentVersion
	; to capture the HL register values before/after pointer save
	; Stack: HL should contain descriptor address

	; Store the HL value before saving to wCurrentQRVersionPtr
	push af
	push hl

	; HL already contains QRVersionDescriptor_V3 address
	ld a, l
	ld [$C606], a  ; Debug: LOW byte of HL
	ld a, h
	ld [$C607], a  ; Debug: HIGH byte of HL

	pop hl
	pop af
	ret


; Debug verification after LoadCurrentVersion
; Reads back what was written to wCurrentQRVersionPtr
; Input: none (called after pointer save)
; Output: Debug markers at $C608-$C609
; Preserves: ALL registers
Debug_LoadCurrentVersionVerify::
	push af

	; Verify what was actually written
	ld a, [wCurrentQRVersionPtr]
	ld [$C608], a  ; Debug: LOW byte read back
	ld a, [wCurrentQRVersionPtr + 1]
	ld [$C609], a  ; Debug: HIGH byte read back

	pop af
	ret
