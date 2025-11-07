SECTION "QR Matrix Helpers", ROMX

; QR Code Generator - Matrix Helper Functions
; ============================================
;
; Low-level helper functions for QR matrix operations.
; These are performance-critical functions called frequently
; during matrix generation.


; Get module address and bit mask
; Input:
;   - b: row (0-28)
;   - c: column (0-28)
; Output:
;   - hl: byte address in wQRMatrix
;   - a: bit mask for this module
; Destroys: de
; Note: Caller must ensure correct ROM bank is loaded before calling
GetModuleAddress::
	; INPUT VALIDATION: Check if coordinates are in valid range (0-28)
	push af
	ld a, b
	cp 29
	jr nc, .invalid_coords  ; row >= 29
	ld a, c
	cp 29
	jr nc, .invalid_coords  ; col >= 29
	pop af
	jr .valid_coords

.invalid_coords:
	; Log error and return safe address
	pop af
	push af
	ld a, $FF
	ldh [$FF81], a  ; Invalid coords flag
	ld a, b
	ldh [$FF82], a  ; Bad row
	ld a, c
	ldh [$FF83], a  ; Bad col
	pop af
	; Return safe address: $C075 with mask $80
	ld hl, wQRMatrix
	ld a, $80
	ret

.valid_coords:
	; INSTRUMENTATION: Capture first 5 calls (using HRAM for safety)
	push af
	push hl
	push bc
	ldh a, [$FF80]  ; Call counter (moved to HRAM)
	cp 5
	jr nc, .skip_capture

	; Calculate base address for this call's data: $FF90 + (counter * 5)
	ld hl, $FF90
	ld c, a
	ld b, 0
	add a, a  ; * 2
	add a, a  ; * 4
	add a, c  ; * 5
	ld c, a
	ld b, 0
	add hl, bc  ; hl = $FF90 + (counter * 5)

	; Save input registers: row (b), col (c from stack)
	pop bc    ; Restore original b, c
	push bc   ; Save again
	ld a, b
	ld [hli], a  ; Save row
	ld a, c
	ld [hli], a  ; Save col
	push hl      ; Save hl (will write output here later)

	; Increment call counter
	ldh a, [$FF80]
	inc a
	ldh [$FF80], a

	pop hl
	pop bc
	pop hl
	pop af
	jr .start_calculation

.skip_capture:
	pop bc
	pop hl
	pop af

.start_calculation:
	; Calculate bit_index = row * 29 + col
	; Using: row * 29 = row * 32 - row * 3 = (row << 5) - (row << 1) - row

	; de will hold bit_index (16-bit for safety)
	ld d, 0
	ld e, c   ; Start with column

	; Calculate row * 32 using 16-bit arithmetic to avoid overflow
	; Use hl as temporary for row * 32
	; BUG FIX: Previous code used 8-bit 'a' register which overflowed at row 8
	; (8 * 32 = 256, wraps to 0 in 8-bit), causing rows 8-28 to corrupt earlier rows
	ld h, 0
	ld l, b       ; hl = row
	add hl, hl    ; * 2
	add hl, hl    ; * 4
	add hl, hl    ; * 8
	add hl, hl    ; * 16
	add hl, hl    ; * 32 (16-bit, no overflow!)

	; Add to bit_index: bit_index += row * 32
	; de currently has column, hl has row*32
	add hl, de    ; hl = row*32 + col
	ld d, h
	ld e, l       ; de = bit_index

	; Subtract row * 2
	ld a, b
	add a, a  ; * 2
	ld h, a   ; Save row * 2

	ld a, e
	sub h     ; bit_index -= row * 2
	ld e, a
	jr nc, .no_carry2
	dec d
.no_carry2:

	; Subtract row * 1
	ld a, e
	sub b     ; bit_index -= row
	ld e, a
	jr nc, .no_carry3
	dec d
.no_carry3:

	; Now de = bit_index = row * 29 + col

	; Divide by 8 to get byte offset: byte_offset = bit_index >> 3
	; We can use e only since bit_index < 841 (fits in 10 bits)
	ld a, e
	srl d
	rr a  ; Shift right bit 0 from d into carry, then into a
	srl d
	rr a
	srl d
	rr a      ; a = byte_offset

	; Calculate address: hl = wQRMatrix + byte_offset
	ld hl, wQRMatrix
	add a, l
	ld l, a
	jr nc, .no_carry4
	inc h
.no_carry4:

	; Calculate bit position: bit_pos = bit_index & 7
	ld a, e
	and $07

	; Get bit mask from table
	push hl   ; Save address
	ld hl, .bit_masks
	add a, l
	ld l, a
	jr nc, .no_carry5
	inc h
.no_carry5:
	ld a, [hl]  ; Get bit mask
	pop hl      ; Restore address

	; INSTRUMENTATION: Save output (hl, a) for first 5 calls
	push bc
	push de
	ld d, a     ; Save mask in d
	ldh a, [$FF80]
	cp 1
	jr c, .no_output_save  ; Skip if counter is 0 (shouldn't happen)
	cp 6
	jr nc, .no_output_save  ; Skip if counter > 5

	; Calculate offset: (counter - 1) * 5 + 2 (skip row,col)
	dec a       ; counter - 1
	ld e, a
	add a, a    ; * 2
	add a, a    ; * 4
	add a, e    ; * 5
	add a, 2    ; skip row, col
	ld e, a
	ld bc, $FF90
	add a, c
	ld c, a
	ld a, 0
	adc a, b
	ld b, a     ; bc = $FF90 + offset

	; Save hl and mask
	ld a, h
	ld [bc], a
	inc bc
	ld a, l
	ld [bc], a
	inc bc
	ld a, d     ; Restore mask
	ld [bc], a

.no_output_save:
	ld a, d     ; Restore mask
	pop de
	pop bc

	; BOUNDS CHECK: Verify hl is in range $C075-$C0DE
	push af
	push bc
	ld a, h
	cp $C0
	jr nz, .out_of_bounds
	ld a, l
	cp $75
	jr c, .out_of_bounds
	cp $DF
	jr nc, .out_of_bounds
	pop bc
	pop af
	ret

.out_of_bounds:
	; OUT OF BOUNDS! Log error and continue (to see what happens)
	ld a, $FF
	ldh [$FF84], a  ; Out-of-bounds address flag (moved to HRAM)
	ld a, h
	ldh [$FF85], a  ; Bad address high
	ld a, l
	ldh [$FF86], a  ; Bad address low
	pop bc
	pop af
	ret

.bit_masks:
	db $80, $40, $20, $10, $08, $04, $02, $01  ; MSB first


; Get module value (0 = light, 1 = dark)
; Input: b = row, c = col
; Output: a = module value (0 or 1)
; Destroys: de, hl
GetModuleValue:
	call GetModuleAddress  ; hl = address, a = bit mask
	ld d, a
	ld a, [hl]
	and d
	jr z, .is_light
	ld a, 1
	ret
.is_light:
	xor a
	ret


; Check if module is reserved
; Input:
;   - b: row
;   - c: column
; Output:
;   - Carry flag set if reserved, clear otherwise
; Destroys: a, de, hl
IsModuleReserved::
	push de
	push hl

	; Get module_count from descriptor
	call GetModuleCount  ; a = module_count
	sub 8
	ld d, a              ; d = module_count - 8

	; Check top-left finder + separator (rows 0-8, cols 0-8)
	ld a, b
	cp 9
	jr nc, .not_tl_finder
	ld a, c
	cp 9
	jr c, .is_reserved_pop  ; row < 9 AND col < 9
.not_tl_finder:

	; Check top-right finder + separator (rows 0-8, cols >= module_count - 8)
	ld a, b
	cp 9
	jr nc, .not_tr_finder
	ld a, c
	cp d
	jr nc, .is_reserved_pop  ; row < 9 AND col >= module_count - 8
.not_tr_finder:

	; Check bottom-left finder + separator (rows >= module_count - 8, cols 0-8)
	ld a, b
	cp d
	jr c, .not_bl_finder
	ld a, c
	cp 9
	jr c, .is_reserved_pop  ; row >= module_count - 8 AND col < 9
.not_bl_finder:

	; Check timing patterns (don't pop yet - .is_reserved_pop will do it)
	ld a, b
	cp 6
	jr z, .is_reserved_pop  ; row == 6 (horizontal timing)
	ld a, c
	cp 6
	jr z, .is_reserved_pop  ; col == 6 (vertical timing)

	; If we get here, not in finder/separator/timing, so pop before continuing
	pop hl
	pop de

	; Check alignment pattern using descriptor table
	; CRITICAL: GetAlignmentTablePtr clobbers b/c, but caller needs original row/col
	; Push/pop bc to preserve coordinates across descriptor call
	push bc
	call GetAlignmentTablePtr  ; hl = alignment table
	pop bc
	ld a, [hli]                ; a = count
	or a
	jr z, .no_alignment_check  ; No alignment patterns
	ld e, a                    ; e = count
.check_alignment_loop:
	ld a, [hli]                ; a = center position
	push hl
	push de
	; Check if (b, c) is within ±2 of (center, center)
	; Range: [center-2, center+2] for both row and col
	sub 2
	ld d, a                    ; d = center - 2
	add a, 5                   ; a = center + 3
	ld e, a                    ; e = center + 3 (upper bound + 1)
	; Check row
	ld a, b
	cp d
	jr c, .alignment_next      ; row < center - 2
	cp e
	jr nc, .alignment_next     ; row >= center + 3
	; Check col
	ld a, c
	cp d
	jr c, .alignment_next      ; col < center - 2
	cp e
	jr nc, .alignment_next     ; col >= center + 3
	; Module is within alignment pattern
	pop de
	pop hl
	jr .is_reserved
.alignment_next:
	pop de
	pop hl
	dec e
	jr nz, .check_alignment_loop
.no_alignment_check:

	; Check format info areas
	; Horizontal format strip: row 8, cols 0-8
	ld a, b
	cp 8
	jr nz, .not_format_horiz
	ld a, c
	cp 9
	jr c, .is_reserved
.not_format_horiz:

	; Vertical format strip: col 8, rows 0-8
	ld a, c
	cp 8
	jr nz, .not_format_vert1
	ld a, b
	cp 9
	jr c, .is_reserved
.not_format_vert1:

	; Top-right format strip: row 8, cols >= (module_count - 8)
	; d still contains module_count - 8 from earlier
	ld a, b
	cp 8
	jr nz, .not_format_tr
	ld a, c
	cp d
	jr nc, .is_reserved
.not_format_tr:

	; Bottom-left format strip: col 8, rows >= (module_count - 8)
	ld a, c
	cp 8
	jr nz, .not_reserved
	ld a, b
	cp d
	jr nc, .is_reserved

.not_reserved:
	; Stack already balanced - do NOT pop here
	and a  ; Clear carry
	ret

.is_reserved:
	; Stack already balanced - do NOT pop here
	scf    ; Set carry
	ret

.is_reserved_pop:
	; Stack has DE/HL pushed - pop before returning
	pop hl
	pop de
	scf    ; Set carry
	ret
