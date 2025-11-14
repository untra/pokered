SECTION "QR Matrix Data Placement", ROMX

; Places the 70 data/ECC codeword bytes into the QR matrix using the QR spec's
; bottom-right zigzag traversal. Relies on fixed patterns already being drawn.
PlaceDataModules::
	ld a, [wQRModuleCount]
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [wQRDebugModuleCount], a
ENDC
	push af

	xor a
	ld [wQRByteIndex], a

	ld hl, wQRCodewords
	ld a, [hl]
	ld [wQRCurrentByte], a

	ld a, $80
	ld [wQRBitPosition], a

	xor a
	ld [wQRTempBank], a

	pop af
	dec a
	ld c, a
	ld [wQRDataTempCol], a

	inc a
	ld [wQRModuleCount], a

	ld [wQRPairCount], a

.column_pair_loop:
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld a, [wQRDebugStripCounter]
	inc a
	ld [wQRDebugStripCounter], a
	ld a, c
	ld [wQRDebugLastStripColumn], a
ENDC
	ld a, c
	cp 6
	jr nz, .start_strip
	dec c

.start_strip:
	ld a, c
	ld [wQRDataTempCol], a

	ld a, [wQRPairCount]
	ld e, a
	ld d, 0

.row_index_loop:
	ld a, [wQRTempBank]
	or a
	jr z, .going_up

.going_down:
	ld a, d
	ld b, a
	jr .row_calculated

.going_up:
	; Use cached module count so unexpected writes to wQRModuleCount can't shorten strips
	ld a, [wQRPairCount]
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [$C7FD], a  ; DEBUG: capture cached module count value
ENDC
	dec a
	sub d
	ld b, a

.row_calculated:
	push af
	ld a, b
	cp 29
	jr c, .row_valid
	ld a, b
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [$C7FF], a
ENDC
.halt_bad_row:
	jr .halt_bad_row

.row_valid:
	pop af

	ld a, [wQRDataTempCol]
	ld c, a

	push af
	ld a, c
	cp 29
	jr c, .col_valid
	ld a, c
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [$C7FE], a
ENDC
.halt_bad_col:
	jr .halt_bad_col

.col_valid:
	pop af

	push de
	call .try_place_bit
	pop de
	ret c

	ld a, [wQRDataTempCol]
	dec a
	ld c, a
	bit 7, c
	jr nz, .skip_left_col

	push de
	call .try_place_bit
	pop de
	ret c

.skip_left_col:
	inc d

	ld a, d
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [wQRDebugRowIterationCount], a
ENDC
	push bc
	ld b, a
	ld a, [wQRPairCount]
	ld c, a
	ld a, b
	cp c
	pop bc
	jp nz, .row_index_loop

	ld a, [wQRTempBank]
	xor 1
	ld [wQRTempBank], a

	ld a, [wQRDataTempCol]
	sub 2
	ld c, a
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [wQRDebugColumnAfterSub], a
ENDC

	bit 7, c
	jr nz, .underflow_exit
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	xor a
	ld [wQRDebugUnderflowDetected], a
ENDC

	jp .column_pair_loop

.underflow_exit:
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld a, $FF
	ld [wQRDebugUnderflowDetected], a
ENDC
.done:
	ret


; Loads the next codeword byte into wQRCurrentByte and resets the bit mask.
; Carry set when no codewords remain.
; Preserves DE to avoid corrupting caller's module_count cache.
.fetch_next_byte:
	ld a, [wQRByteIndex]
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [$C7F4], a  ; DEBUG: Save original value
ENDC
	inc a
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [$C7F5], a  ; DEBUG: Save incremented value
ENDC
	ld [wQRByteIndex], a

	push de

	ld b, 0
	ld a, [wQRTotalCodewords]
	ld c, a

	ld h, 0
	ld a, [wQRByteIndex]
	ld l, a

	; Compare wQRByteIndex (hl) with wQRTotalCodewords (bc)
	; We want to check if hl >= bc (no more data available)
	; Since h and b are both 0, we only need to compare l with c
	; DEBUG: Capture comparison values
	ld a, l
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [$C7F6], a  ; Save byte_index for debugging
ENDC
	ld a, c
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [$C7F7], a  ; Save total_codewords for debugging
ENDC
	ld a, l
	cp c
	jr nc, .no_data_available  ; If hl >= bc, no data available

	; Load byte at wQRCodewords[byte_index]
	; byte_index was already incremented and now holds the index we want
	push hl
	ld hl, wQRCodewords
	pop de
	add hl, de
	ld a, [hl]
	ld [wQRCurrentByte], a

	pop de

	ld a, $80
	ld [wQRBitPosition], a

	xor a
	ret

.no_data_available:
	pop de
	scf
	ret


; Attempts to emit one data bit at (b,c).
; Inputs: B = row (0-28), C = col (0-28)
; Outputs: carry=0 success, carry=1 data exhausted
.try_place_bit:
	; DIAGNOSTIC: Store coordinates being checked
	push af
	ld a, b
	ld [$D020], a  ; Row being checked
	ld a, c
	ld [$D021], a  ; Col being checked
	pop af

	; DIAGNOSTIC: Validate wQRModuleCount
	push af
	ld a, [wQRModuleCount]
	ld [$D023], a  ; Should always be 29 (0x1D)
	pop af

	call .guard_finder_zone
	jr nc, .check_reserved

	; Finder zones should never receive data bits
	ld a, 1
	ld [$D022], a  ; Mark as reserved for diagnostics
	jp .skip_module

.check_reserved:
	push bc
	call IsModuleReserved
	pop bc

	; DIAGNOSTIC: Store IsModuleReserved result
	push af
	ld a, 0
	jr nc, .not_reserved_diag
	ld a, 1
.not_reserved_diag:
	ld [$D022], a  ; 1 if reserved, 0 if not
	pop af

	jp c, .skip_module

	push bc
	push hl
	push de

	ld a, [wQRCurrentByte]
	ld d, a
	ld a, [wQRBitPosition]
	and d

	ld e, 0
	jr z, .bit_is_zero
	ld e, 1
.bit_is_zero:

	ld a, e

	pop de
	pop hl
	pop bc

	or a
	jr z, .set_light

	call SetModuleDark
	jr .advance_bitstream

.set_light:
	call SetModuleLight

.advance_bitstream:
	ld a, [wQRBitPosition]
	srl a
	ld [wQRBitPosition], a

	jr nz, .done_advance

	call .fetch_next_byte

	ret c

.done_advance:
	xor a
	ret

.skip_module:
	xor a
	ret

.guard_finder_zone:
	; Carry set when (b, c) lands inside any finder bounding box
	ld a, b
	cp 9
	jr nc, .check_top_right_guard
	ld a, c
	cp 9
	jr nc, .check_top_right_guard
	scf
	ret

.check_top_right_guard:
	ld a, b
	cp 9
	jr nc, .check_bottom_left_guard
	ld a, [wQRModuleCount]
	sub 8
	ld d, a
	ld a, c
	cp d
	jr c, .check_bottom_left_guard
	scf
	ret

.check_bottom_left_guard:
	ld a, [wQRModuleCount]
	sub 8
	ld d, a
	ld a, b
	cp d
	jr c, .not_guarded
	ld a, c
	cp 9
	jr nc, .not_guarded
	scf
	ret

.not_guarded:
	and a
	ret
