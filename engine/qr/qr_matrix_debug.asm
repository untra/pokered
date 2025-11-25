; SECTION "QR Matrix Generator Debug", ROMX

; =============================================================================
; QR Matrix Generator - Debug Instrumentation
; =============================================================================
; This file contains debug-only instrumentation for matrix generation.
; It is conditionally compiled when QR_ENABLE_DEBUG_BUFFER is defined.
;
; Debug Features:
; - Matrix snapshots at key phases (after clear, finders, all patterns)
; - Phase markers for debugging control flow
; - Row byte captures (first 3 bytes covering rows 0-7)
; - Matrix base address recording for corruption detection
;
; All functions preserve ALL registers (AF, BC, DE, HL) using push/pop.
; =============================================================================


; Capture wQRMatrix state AFTER clear (should be all zeros)
; Input: none
; Output: wQRMatrixSnapshot2 filled with first 16 bytes
; Preserves: AF, BC, DE, HL
Debug_CaptureMatrixAfterClear::
	push af
	push bc
	push de
	push hl
	ld hl, wQRMatrix           ; Source: copy FROM matrix
	ld de, wQRMatrixSnapshot2  ; Destination: copy TO snapshot
	ld bc, 16
	call CopyData
	pop hl
	pop de
	pop bc
	pop af

	; Phase marker: after clear
	push af
	ld a, $01
	ld [wQRDebugPhaseAfterClear], a

	; Capture wQRMatrix base address
	ld hl, wQRMatrix
	ld a, h
	ld [wQRDebugMatrixBaseAddress], a
	ld a, l
	ld [wQRDebugMatrixBaseAddress + 1], a
	pop af
	ret


; Capture wQRMatrix state AFTER finders (should show finder bits)
; Input: none
; Output: wQRMatrixSnapshot3 filled, phase marker set, row 0-7 captured
; Preserves: AF, BC, DE, HL
Debug_CaptureMatrixAfterFinders::
	push af
	push bc
	push de
	push hl
	ld hl, wQRMatrix           ; Source: copy FROM matrix
	ld de, wQRMatrixSnapshot3  ; Destination: copy TO snapshot
	ld bc, 16
	call CopyData
	pop hl
	pop de
	pop bc
	pop af

	; Phase marker: after finders
	push af
	ld a, $02
	ld [wQRDebugPhaseAfterFinders], a

	; Snapshot rows 0-7 (first 3 bytes)
	push hl
	push de
	push bc
	ld hl, wQRMatrix
	ld de, wQRDebugRow0To7AfterFinders
	ld a, [hli]
	ld [de], a
	inc de
	ld a, [hli]
	ld [de], a
	inc de
	ld a, [hl]
	ld [de], a
	pop bc
	pop de
	pop hl
	pop af
	ret


; Capture matrix after data placement (before mask)
; Input: none
; Output: wQRMatrixSnapshot4 filled, phase marker set
; Preserves: AF, BC, DE, HL
Debug_CaptureMatrixAfterDataPlacement::
	push af
	push bc
	push de
	push hl
	ld hl, wQRMatrix
	ld de, wQRMatrixSnapshot4
	ld bc, 16
	call CopyData
	pop hl
	pop de
	pop bc
	pop af

	; Phase marker
	push af
	ld a, $06
	ld [wQRDebugPhaseAfterDataPlacement], a
	pop af
	ret


; Mark phase after separators
; Input: none
; Output: wQRDebugPhaseAfterSeparators set
; Preserves: AF
Debug_MarkPhaseAfterSeparators::
	push af
	ld a, $03
	ld [wQRDebugPhaseAfterSeparators], a
	pop af
	ret


; Mark phase after timing patterns
; Input: none
; Output: wQRDebugPhaseAfterTiming set
; Preserves: AF
Debug_MarkPhaseAfterTiming::
	push af
	ld a, $04
	ld [wQRDebugPhaseAfterTiming], a
	pop af
	ret


; Capture wQRMatrix state AFTER all patterns (finders+timing+alignment)
; Input: none
; Output: wQRMatrixSnapshot4 filled, phase marker set, row 0-7 captured
; Preserves: AF, BC, DE, HL
Debug_CaptureMatrixAfterAlignment::
	push af
	push bc
	push de
	push hl
	ld hl, wQRMatrix           ; Source: copy FROM matrix
	ld de, wQRMatrixSnapshot4  ; Destination: copy TO snapshot
	ld bc, 16
	call CopyData
	pop hl
	pop de
	pop bc
	pop af

	; Phase marker: after alignment
	push af
	ld a, $05
	ld [wQRDebugPhaseAfterAlignment], a

	; Snapshot rows 0-7 again (after all patterns)
	push hl
	push de
	push bc
	ld hl, wQRMatrix
	ld de, wQRDebugRow0To7AfterAll
	ld a, [hli]
	ld [de], a
	inc de
	ld a, [hli]
	ld [de], a
	inc de
	ld a, [hl]
	ld [de], a
	pop bc
	pop de
	pop hl
	pop af
	ret
