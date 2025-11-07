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
PlaceDataModules::
	; DEBUG: Entry breadcrumb
	ld a, $D0
	ld [$c510], a

	; INSTRUMENTATION: Initialize bit placement counter (moved to HRAM)
	push af
	xor a
	ldh [$FFAA], a  ; Bits placed counter (moved to HRAM)
	ldh [$FFAB], a  ; First-10-placements counter (moved to HRAM)
	pop af

	; Get module_count for dynamic calculations
	; For V3: 29-1 = 28, For V5: 37-1 = 36, For V11: 61-1 = 60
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

	; DEBUG: Save initial column
	ld a, c
	ld [$c511], a

	; WATCHDOG: Initialize loop counter (max 20 iterations: 28,26,24...8,5,3,1 = ~15 iterations)
	push hl
	ld hl, $c518  ; Watchdog counter location
	ld [hl], 20   ; Max iterations
	pop hl

.column_pair_loop:
	; WATCHDOG: Check iteration counter
	push hl
	ld hl, $c518
	dec [hl]
	ld a, [hl]
	pop hl
	jr z, .watchdog_timeout

	; DEBUG: Save current column and direction
	ld a, c
	ld [$c512], a
	ld a, d
	ld [$c513], a
	; Process current 2-column strip
	; Reset row based on direction
	ld a, d
	cp ZIGZAG_UP
	jr nz, .going_down
	; Going up: start at bottom (row = module_count - 1)
	ld a, [$c51F]        ; a = module_count
	dec a                ; a = module_count - 1
	ld b, a              ; b = module_count - 1
	jr .process_strip
.going_down:
	; Going down: start at top (row 0)
	ld b, 0

.process_strip:
	; Process entire column strip (module_count rows)
	push de  ; Save direction
	ld a, [$c51F]        ; a = module_count
	ld e, a              ; e = module_count (row counter)

.row_loop:
	; Try to place bit in right column first, then left
	push bc
	push de
	call .try_place_bit
	pop de
	pop bc

	; Try left column
	push bc
	push de
	dec c  ; Move to left column
	call .try_place_bit
	inc c  ; Restore column
	pop de
	pop bc

	; Move to next row
	ld a, d
	add a, b
	ld b, a

	dec e
	jr nz, .row_loop

	pop de  ; Restore direction

	; Move to next column pair (2 columns left)
	ld a, c
	sub 2
	ld c, a

	; DEBUG: Save column after decrement
	ld [$c514], a

	; Check if we need to skip timing column
	cp 6
	jr nz, .no_skip
	dec c  ; Skip column 6
	; DEBUG: Save column after skip
	ld a, c
	ld [$c515], a
.no_skip:

	; DEBUG: Save column before negative check
	ld a, c
	ld [$c516], a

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

	jr .column_pair_loop

.watchdog_timeout:
	; WATCHDOG: Timeout occurred - log error and exit
	ld a, $EE
	ld [$c519], a  ; Error marker
	; Fall through to .done

.done:
	; DEBUG: Exit breadcrumb
	ld a, $DF
	ld [$c517], a
	ret


; Helper: Try to place one bit at (b, c)
; Input: b=row, c=col
; Destroys: nothing (uses stack)
.try_place_bit:
	; Check if reserved
	call IsModuleReserved

	; INSTRUMENTATION: Log IsModuleReserved result for first 10 attempts (moved to HRAM)
	push af
	push hl
	ldh a, [$FFAB]
	cp 10
	jr nc, .skip_reserve_log
	jr c, .do_reserve_log
	jr z, .do_reserve_log
.do_reserve_log:
	; Calculate offset: counter * 3
	add a, a  ; * 2
	push bc
	ld c, a
	ldh a, [$FFAB]
	add a, c  ; + counter = * 3
	pop bc
	ld l, a
	ld h, 0
	ld de, $FFB0
	add hl, de  ; hl = $FFB0 + (counter * 3)

	ld a, b
	ld [hli], a  ; Save row
	ld a, c
	ld [hli], a  ; Save col
	pop af
	push af
	ld a, 0
	jr nc, .not_reserved
	ld a, 1
.not_reserved:
	ld [hl], a   ; Save reserved flag (0=not reserved, 1=reserved)

	; Increment counter
	ldh a, [$FFAB]
	inc a
	ldh [$FFAB], a
.skip_reserve_log:
	pop hl
	pop af

	jr c, .skip  ; Skip if reserved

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
	jr c, .no_more_data   ; If total_codewords < byte_index, no more data
	jr z, .no_more_data   ; If total_codewords == byte_index, no more data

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
	rra
	dec e
	jr nz, .shift_loop
	jr .done_shift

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

	; INSTRUMENTATION: Increment bits placed counter (moved to HRAM)
	push af
	ldh a, [$FFAA]
	inc a
	ldh [$FFAA], a
	pop af

	jr .advance_bit
.set_light:
	call SetModuleLight

	; INSTRUMENTATION: Increment bits placed counter (moved to HRAM)
	push af
	ldh a, [$FFAA]
	inc a
	ldh [$FFAA], a
	pop af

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
.skip:
	ret
