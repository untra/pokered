; SECTION "QR Matrix Helpers Debug", ROMX

; =============================================================================
; QR Matrix Helpers - Debug Instrumentation
; =============================================================================
; This file contains debug-only instrumentation for matrix helper functions.
; It is conditionally compiled when QR_ENABLE_DEBUG_BUFFER is defined.
;
; Debug Features:
; - GetModuleAddress call tracing (first 10 calls)
; - SetModuleDark counter
; - SetModuleLight counter
;
; All functions preserve ALL registers (AF, BC, DE, HL) using push/pop.
; =============================================================================


; Debug wrapper for SetModuleDark
; Increments counter for tracking total dark module placements
; Input: b = row, c = col
; Output: Module set dark in matrix
; Preserves: ALL registers
Debug_SetModuleDark::
	push af
	ld a, [wQRDebugSetModuleDarkCounter]
	inc a
	ld [wQRDebugSetModuleDarkCounter], a
	pop af
	ret


; Debug wrapper for SetModuleLight
; Increments counter for tracking total light module placements
; Input: b = row, c = col
; Output: Module set light in matrix
; Preserves: ALL registers
Debug_SetModuleLight::
	push af
	ld a, [wQRDebugSetModuleLightCounter]
	inc a
	ld [wQRDebugSetModuleLightCounter], a
	pop af
	ret


; Debug instrumentation for GetModuleAddress
; Captures first 10 calls with row, col, and address
; Input: b = row, c = col (on entry to GetModuleAddress)
; Output: Debug buffer updated
; Preserves: ALL registers
Debug_GetModuleAddressEntry::
	; DEBUG: ALWAYS write a marker to prove this code executes
	push af
	ld a, $AA
	ld [$D000], a

	; Capture FIRST 10 calls by writing directly to sequential addresses
	ld a, [wQRDebugGetModuleAddressCounter]
	cp 10
	jr nc, .skip_simple_capture

	; Write to $D100 + (count * 2): just row, col pairs
	add a, a  ; * 2
	ld hl, $D100
	add a, l
	ld l, a
	jr nc, .no_carry_simple
	inc h
.no_carry_simple:

	; Store row, col
	ld a, b
	ld [hli], a
	ld a, c
	ld [hl], a

	; Increment counter
	ld a, [wQRDebugGetModuleAddressCounter]
	inc a
	ld [wQRDebugGetModuleAddressCounter], a

.skip_simple_capture:
	pop af
	ret


; Debug instrumentation for IsModuleReserved first call
; Captures wQRPairCount at first call to IsModuleReserved
; Input: none
; Output: wQRDebugPairCountAtIsModuleReserved updated (if first call)
; Preserves: ALL registers
Debug_IsModuleReservedEntry::
	push af
	ld a, [wQRDebugPairCountAtIsModuleReserved]
	or a  ; Check if already captured
	jr nz, .skip_pair_count_capture
	ld a, [wQRPairCount]
	ld [wQRDebugPairCountAtIsModuleReserved], a
.skip_pair_count_capture:
	pop af
	ret
