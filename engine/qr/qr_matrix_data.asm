SECTION "QR Matrix Data Placement", ROMX

; QR Code Generator - Data Module Placement
; ==========================================
;
; Places data and ECC codewords into the QR matrix using
; zigzag pattern starting from bottom-right.


; Place data/ECC modules in zigzag pattern
; Input:
;   - wQRCodewords: 70 bytes of data/ECC
;   - wQRMatrix: matrix with fixed patterns already placed
; Output: wQRMatrix updated with data modules
; Destroys: all registers
;
; Zigzag rules (V3-L):
;   • Start at bottom-right module (28,28) and work leftward in 2-column strips.
;   • First strip (cols 28/27) traverses upward; direction flips each strip.
;   • Skip the timing column entirely (jump from col 7 to col 5).
;   • Skip any reserved modules (finders, separators, timing, alignment, format).
;   • Bits are emitted MSB-first for each codeword byte.
;   • Total payload: 70 bytes = 560 data bits.
PlaceDataModules::
	; Get module_count for dynamic calculations (V3 uses 29 modules)
	call GetModuleCount  ; a = module_count
	ld [$c51F], a        ; Store module_count in temp memory (c51F used for this function)
	dec a                ; a = module_count - 1

	; Initialize bit index to 0
	push af              ; Save module_count - 1
	xor a
	ld [wQRBitPosition], a  ; Current bit within byte
	ld hl, wQRCodewords
	ld [wQRRowBuffer], a    ; Byte index (using wQRRowBuffer for byte counter)
	pop af               ; Restore module_count - 1

	; Start at rightmost column pair (module_count-1, module_count-2)
	ld c, a              ; c = module_count - 1
	ld d, ZIGZAG_UP      ; Direction: -1 = up, +1 = down

.column_pair_loop:
	; Process current 2-column strip
	; Use counter-based approach matching Python reference:
	; Counter goes 0 -> module_count-1 (0 -> 28 for V3)
	; Row is calculated from counter based on direction
	push de  ; Save direction

	; Initialize counter to 0
	ld e, 0

.row_loop:
	; Calculate row from counter based on direction
	; Going UP: row = module_count - 1 - counter
	; Going DOWN: row = counter
	ld a, d
	cp ZIGZAG_UP
	jr nz, .calc_row_down

.calc_row_up:
	; Going UP: row = (module_count - 1) - counter
	ld a, [$c51F]        ; a = module_count
	dec a                ; a = module_count - 1
	sub e                ; a = (module_count - 1) - counter
	ld b, a              ; b = row
	jr .row_calculated

.calc_row_down:
	; Going DOWN: row = counter
	ld a, e
	ld b, a              ; b = row

.row_calculated:
	; CRITICAL FIX: Save coordinates to temp storage to avoid register corruption
	; We need to place in RIGHT column first, then LEFT column
	; Original code modified C between push/pop causing register corruption

	; Save current row/col to temp storage
	ld a, b
	ld [$c520], a  ; Save row
	ld a, c
	ld [$c521], a  ; Save right column

	; Place RIGHT column (c)
	push de
	call .try_place_bit
	pop de

	; Restore coordinates and place LEFT column (c-1)
	ld a, [$c520]
	ld b, a        ; Restore row
	ld a, [$c521]
	dec a          ; col - 1 (left column)
	ld c, a
	push de
	call .try_place_bit
	pop de

	; Restore original column value for loop continuation
	ld a, [$c521]
	ld c, a

	; Advance counter
	inc e
	; Check if counter reached module_count
	ld a, [$c51F]        ; Load module_count
	cp e                 ; Compare module_count with counter
	jp nz, .row_loop     ; Continue if counter < module_count (changed to jp)

	pop de  ; Restore direction

	; Move to next column pair (2 columns left)
	ld a, c
	sub 2
	ld c, a

	; Check if we need to skip timing column
	cp 6
	jr nz, .no_skip
	dec c  ; Skip column 6
.no_skip:

	; Check if done (column < 0)
	; Column should be: 28, 26, 24, ..., 8, 5, 3, 1, then negative/wrap
	; After sub 2: if c was 1, c becomes 255 ($FF)
	; After sub 2: if c was 0, c becomes 254 ($FE)
	cp $FE        ; Check if >= 254 (wrapped around)
	jr nc, .done  ; Exit if c >= 254

	; Also check bit 7 as backup (in case c is in range 128-253)
	bit 7, c
	jr nz, .done

	; Reverse direction (negate d: d = -d)
	ld a, d
	cpl        ; Complement (flip all bits)
	inc a      ; Add 1 (two's complement negation)
	ld d, a

	jp .column_pair_loop  ; Changed to jp due to long distance

.done:
	ret


; Helper: Try to place one bit at (b, c)
; Input: b=row, c=col
; Destroys: nothing (uses stack)
.try_place_bit:
	; Check if reserved (IsModuleReserved preserves bc via its own push/pop)
	call IsModuleReserved
	ret c  ; Skip if reserved (return early)

	; Get next bit from codewords
	push bc
	push de
	push hl

	; Load current byte
	ld hl, wQRCodewords
	ld a, [wQRRowBuffer]  ; Byte index (0-69)
	add a, l
	ld l, a
	jr nc, .no_carry
	inc h
.no_carry:

	; Check if we've processed all codewords (stored in wQRCharCount)
	ld a, [wQRRowBuffer]
	ld e, a
	ld a, [wQRCharCount]  ; Get total_codewords

	cp e
	jp c, .no_more_data   ; If total_codewords < byte_index, no more data (changed to jp)
	jp z, .no_more_data   ; If total_codewords == byte_index, no more data (changed to jp)

	; Get current byte
	ld a, [hl]
	ld d, a

	; Get bit position (0-7)
	ld a, [wQRBitPosition]
	ld e, a

	; Extract bit: (byte >> (7 - bit_pos)) & 1
	ld a, 7
	sub e
	ld e, a  ; e = 7 - bit_pos

	; Check if e is 0 before entering loop (prevents underflow to 255)
	ld a, e
	or a
	jr z, .no_shift_needed

	ld a, d
.shift_loop:
	srl a  ; CRITICAL FIX: Use srl instead of rra to avoid carry flag corruption
	dec e
	jr nz, .shift_loop
	jp .done_shift  ; Changed to jp

.no_shift_needed:
	ld a, d
.done_shift:
	and $01  ; Isolate bit

	; Set module based on bit value
	pop hl
	pop de
	pop bc
	push bc
	push de
	push hl

	or a
	jr z, .set_light

	call SetModuleDark
	jp .advance_bit  ; Changed to jp

.set_light:
	call SetModuleLight

.advance_bit:
	; Increment bit position
	ld a, [wQRBitPosition]
	inc a
	and $07  ; Wrap to 0-7
	ld [wQRBitPosition], a

	jr nz, .same_byte

	; Move to next byte
	ld a, [wQRRowBuffer]
	inc a
	ld [wQRRowBuffer], a

.same_byte:
.no_more_data:
	pop hl
	pop de
	pop bc
	ret
