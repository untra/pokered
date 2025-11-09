SECTION "QR Matrix Data Placement", ROMX

; ---------------------------------------------------------------------------
; PlaceDataModules
; ---------------------------------------------------------------------------
; Places the 70 data/ECC codeword bytes into the QR matrix using the QR spec's
; bottom-right zigzag traversal. Relies on fixed patterns already being drawn
; and uses existing helpers (IsModuleReserved, SetModuleDark/Light).
; ---------------------------------------------------------------------------
PlaceDataModules::
	; Reset byte/bit trackers
	xor a
	ld [wQRByteIndex], a      ; current byte index (FIX: use wQRByteIndex, not wQRRowBuffer!)

	; Preload first byte and mask
    ld hl, wQRCodewords
    ld a, [hl]
    ld [wQRCurrentByte], a

	ld a, $80
	ld [wQRBitPosition], a

	; Start with direction = upward (-1)
	ld a, ZIGZAG_UP
	ld [wQRTempBank], a       ; Store direction in temp variable

	; Begin at rightmost column pair: columns 28/27
	ld a, [wQRPairCount]      ; module_count (29 for V3)
	dec a
	ld c, a                   ; c = 28 (right column of pair)

.column_pair_loop:
	; Skip timing column (column 6) by moving left one more column
	ld a, c
	cp 6
	jr nz, .start_strip
	dec c

.start_strip:
	; Save column pair start
	ld a, c
	ld [wQRTempCol], a

	; Process all 29 rows in this column pair
	ld a, [wQRPairCount]      ; module_count = 29
	ld [wQRTempRow], a        ; Row index counter (29 iterations)
	ld d, 0                   ; D = row iteration index (0 to 28) - use register!

.row_index_loop:
	; Calculate actual row based on direction and index (D has iteration index)
	ld a, [wQRTempBank]       ; Load direction
	cp ZIGZAG_UP
	jr z, .going_up

.going_down:
	; When going down: row = index (0, 1, 2, ..., 28)
	ld a, d                   ; D = row iteration index
	ld b, a                   ; b = row
	jr .row_calculated

.going_up:
	; When going up: row = (size - 1) - index = 28 - index
	ld a, [wQRPairCount]
	dec a                     ; a = 28
	sub d                     ; a = 28 - index (D has index)
	ld b, a                   ; b = row

.row_calculated:
	; Restore right column
	ld a, [wQRTempCol]
	ld c, a

	; Try place bit in right column (col)
	push de                   ; Save D (row iteration index)
	call .try_place_bit
	pop de                    ; Restore D
	ret c                     ; Stop if no more data

	; Try place bit in left column (col - 1)
	ld a, [wQRTempCol]
	dec a
	ld c, a
	bit 7, c                  ; Check if underflow (< 0)
	jr nz, .skip_left_col
	push de                   ; Save D again
	call .try_place_bit
	pop de                    ; Restore D
	ret c                     ; Stop if no more data

.skip_left_col:
	; Increment row iteration index (in register D)
	inc d                     ; D++ (row iteration index)

	; Decrement row counter
	ld a, [wQRTempRow]
	dec a
	ld [wQRTempRow], a
	jr nz, .row_index_loop

	; Flip direction for next column pair
	ld a, [wQRTempBank]
	cp ZIGZAG_UP
	jr z, .flip_to_down
	ld a, ZIGZAG_UP
	jr .store_direction
.flip_to_down:
	ld a, ZIGZAG_DOWN
.store_direction:
	ld [wQRTempBank], a

	; Move to next column pair (2 columns left)
	ld a, [wQRTempCol]
	sub 2
	ld c, a

	; Stop if column underflowed (< 0)
	bit 7, c
	jr nz, .done

	jr .column_pair_loop

.done:
	ret


; ---------------------------------------------------------------------------
; .fetch_next_byte
; Loads the next codeword byte into wQRCurrentByte and resets the bit mask.
; Carry set when no codewords remain (index >= wQRCharCount).
; ---------------------------------------------------------------------------

.fetch_next_byte:
    ld a, [wQRByteIndex]      ; FIX: use wQRByteIndex
    inc a
    ld [wQRByteIndex], a      ; FIX: use wQRByteIndex
    ld e, a

    ; Reject indices >= total_codewords
    ld a, [wQRCharCount]
    cp e
    jr c, .no_data
    jr z, .no_data

    ld d, 0
    ld hl, wQRCodewords
    add hl, de
    ld a, [hl]
    ld [wQRCurrentByte], a

    ld a, $80
    ld [wQRBitPosition], a
    xor a                        ; clear carry
    ret

.no_data:
	scf
	ret


; ---------------------------------------------------------------------------
; .try_place_bit
; Attempts to emit one data bit at (b,c). Carry set only when we run out of
; data bits; reserved modules simply return early with carry clear.
; ---------------------------------------------------------------------------
.try_place_bit:
	call IsModuleReserved
	jr c, .skip_module           ; reserved slots do not consume bits

	; Preserve BC and HL only (we'll use DE for bit extraction)
	push bc
	push hl

	; Extract bit using current mask (use D temporarily)
	ld a, [wQRCurrentByte]
	ld d, a
	ld a, [wQRBitPosition]
	and d
	jr z, .bit_zero
	ld a, 1              ; Bit is 1
	jr .bit_extracted
.bit_zero:
	xor a                ; Bit is 0
.bit_extracted:
	; Save bit value in E register (not RAM!) - E is preserved across the code below
	ld e, a              ; E = bit value (0 or 1)

	; Shift mask and load next byte when exhausted
	ld a, [wQRBitPosition]
	srl a
	ld [wQRBitPosition], a
	jr nz, .mask_ready

	call .fetch_next_byte
	jr c, .out_of_data

.mask_ready:
	; Restore registers for SetModule* call
	pop hl
	pop bc

	; Load bit value from E register
	ld a, e              ; E still has bit value
	or a                 ; Check if bit is zero
	jr z, .set_light
	call SetModuleDark
	jr .placed
.set_light:
	call SetModuleLight
.placed:
	xor a                ; success, carry clear
	ret

.out_of_data:
	pop hl
	pop bc
	scf
	ret

.skip_module:
	xor a
	ret
