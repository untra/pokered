; SECTION "QR Matrix Data Placement", ROMX

; QR Code Generator - Data Placement
; ===================================
;
; Places data and ECC codewords into the matrix using the standard
; zigzag pattern (bottom-right to top-left).
;
; Implements ISO/IEC 18004 data placement algorithm.

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Place data and ECC modules
; Input:
;   - wQRCodewords: Data to place (70 bytes for V3-L)
;   - wQRModuleCount: Matrix size (29 for V3)
;   - wQRTotalCodewords: Total bytes to place
; Output:
;   - wQRMatrix: Updated with data modules
; Destroys: all registers
PlaceDataModules::
	; 1. Initialize state
	ld a, [wQRModuleCount]
	dec a
	ld [wQRDataTempCol], a      ; col = size - 1 (start at rightmost)

	ld a, -1
	ld [wQRZigzagDirection], a  ; direction = -1 (UP)

	xor a
	ld [wQRByteIndex], a        ; byte index = 0

	ld a, $80
	ld [wQRBitstreamPosition], a ; bit mask = $80 (MSB first)

.col_loop:
	; Check if col > 0 (and handle underflow check)
	ld a, [wQRDataTempCol]
	ld b, a
	ld a, [wQRModuleCount]
	cp b                        ; Check if module_count > col (col is valid)
	jp c, .done                 ; If col >= module_count, we are done (col wrapped negative)
	jp z, .done                 ; If col == module_count, also done
	ld a, b                     ; Restore col to a
	and a
	jp z, .done                 ; If col == 0, done (safety)

	; Check for timing pattern column (6)
	cp 6
	jr nz, .not_timing_col
	dec a
	ld [wQRDataTempCol], a      ; Skip column 6
.not_timing_col:

	; Initialize row based on direction
	ld a, [wQRZigzagDirection]
	cp -1
	jr z, .dir_up

	; Direction DOWN (1)
	; Start at row 0
	xor a
	ld [wQRDataTempRow], a
	jr .row_loop_start

.dir_up:
	; Direction UP (-1)
	; Start at row size - 1
	ld a, [wQRModuleCount]
	dec a
	ld [wQRDataTempRow], a

.row_loop_start:
	; Process current module pair (col, col-1) at current row

	; 1. Place bit at (row, col)
	ld a, [wQRDataTempRow]
	ld b, a
	ld a, [wQRDataTempCol]
	ld c, a
	call .try_place_bit

	; 2. Place bit at (row, col-1)
	ld a, [wQRDataTempRow]
	ld b, a
	ld a, [wQRDataTempCol]
	dec a
	ld c, a
	call .try_place_bit

	; Advance row based on direction
	ld a, [wQRZigzagDirection]
	cp -1
	jr z, .next_row_up

	; Moving DOWN
	ld a, [wQRDataTempRow]
	inc a
	ld [wQRDataTempRow], a
	
	; Check bounds (row < size)
	ld b, a
	ld a, [wQRModuleCount]
	cp b
	jr z, .col_done             ; If row == size, finished this column pair
	jr .row_loop_start

.next_row_up:
	; Moving UP
	ld a, [wQRDataTempRow]
	or a
	jr z, .col_done             ; If row was 0, finished this column pair
	dec a
	ld [wQRDataTempRow], a
	jr .row_loop_start

.col_done:
	; Advance column (col -= 2)
	ld a, [wQRDataTempCol]
	sub 2
	ld [wQRDataTempCol], a

	; Flip direction
	ld a, [wQRZigzagDirection]
	cpl
	inc a                       ; Negate
	ld [wQRZigzagDirection], a

	jp .col_loop

.done:
	ret


; Helper: Try to place a bit at (b, c)
; Checks if module is reserved. If not, places next data bit.
; Input: b=row, c=col
; Destroys: a, hl, de
.try_place_bit:
	push bc
	call IsModuleReserved
	pop bc
	ret c                       ; If reserved, return (carry set)

	; Not reserved - place next bit
	
	; Check if we have data left to place
	ld a, [wQRByteIndex]
	ld hl, wQRTotalCodewords
	cp [hl]
	jr nc, .place_padding       ; If byte_index >= total, place padding (0)

	; Get current data byte
	ld hl, wQRCodewords
	ld d, 0
	ld e, a
	add hl, de
	ld a, [hl]
	ld d, a                     ; d = data byte

	; Get current bit mask
	ld a, [wQRBitstreamPosition]
	and d
	jr z, .place_zero

.place_one:
	call SetModuleDark
	jr .advance_bit

.place_zero:
	call SetModuleLight
	; Fall through to advance

.advance_bit:
	; Shift mask right
	ld a, [wQRBitstreamPosition]
	srl a
	ld [wQRBitstreamPosition], a
	jr nz, .ret

	; Mask became 0 - reset to $80 and advance byte index
	ld a, $80
	ld [wQRBitstreamPosition], a
	ld hl, wQRByteIndex
	inc [hl]

.ret:
	ret

.place_padding:
	; Remainder bits are set to 0 (light)
	call SetModuleLight
	ret
