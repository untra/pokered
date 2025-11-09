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
; Destroys: de (BC is preserved via push/pop)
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
	; Return safe address: wQRMatrix with mask $80
	; CRITICAL: Must balance stack (AF was pushed at line 22)
	pop af
	ld hl, wQRMatrix
	ld a, $80
	ret  ; BC is preserved (never pushed in invalid path)

.valid_coords:
	; Save BC at start of calculation (we'll use b and c in calculations below)
	push bc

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

	pop bc  ; Restore BC saved at .valid_coords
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
; IMPORTANT: BC is preserved - caller relies on this!
IsModuleReserved::
	push de
	push hl

	; Instrument first data-module query (expecting (28,28))
	ld a, [$c70f]
	or a
	jr nz, .skip_log_init
	ld a, b
	cp 28
	jr nz, .skip_log_init
	ld a, c
	cp 28
	jr nz, .skip_log_init
	ld a, 1
	ld [$c70f], a
	ld a, b
	ld [$c700], a
	ld a, c
	ld [$c701], a
.skip_log_init:

	; -------- Finder + separator zones --------
	ld a, b
	cp 9
	jr nc, .check_bottom_finder
	ld a, c
	cp 9
	jp c, .reserved_top_left      ; top-left finder/separator

	ld a, [wQRPairCount]
	sub 8
	ld d, a                       ; d = size - 8
	ld a, c
	cp d
	jp nc, .reserved_top_right    ; top-right finder/separator
	jr .check_timing

.check_bottom_finder:
	ld a, [wQRPairCount]
	sub 8
	ld d, a
	ld a, b
	cp d
	jr c, .check_timing
	ld a, c
	cp 9
	jp c, .reserved_bottom_left

.check_timing:
	ld a, b
	cp 6
	jp z, .reserved_row6
	ld a, c
	cp 6
	jp z, .reserved_col6

	; -------- Alignment pattern (descriptor-driven) --------
	push bc
	call GetAlignmentTablePtr
	pop bc
	ld a, [hli]
	or a
	jr z, .format_checks
	ld e, a
.alignment_loop:
	ld a, [hli]
	push hl
	push de
	sub 2
	ld d, a
	add a, 5
	ld e, a
	ld a, b
	cp d
	jr c, .alignment_next
	cp e
	jp nc, .alignment_next
	ld a, c
	cp d
	jr c, .alignment_next
	cp e
	jp nc, .alignment_next
	pop de
	pop hl
	jp .reserved_alignment
.alignment_next:
	pop de
	pop hl
	dec e
	jp nz, .alignment_loop

; -------- Format information strips --------
.format_checks:
	ld a, b
	cp 8
	jr nz, .check_format_col8
	ld a, c
	cp 9
	jp c, .reserved_row8_left
	ld a, [wQRPairCount]
	sub 8
	ld d, a
	ld a, c
	cp d
	jp nc, .reserved_row8_right
.check_format_col8:
	ld a, c
	cp 8
	jr nz, .bottom_left_format
	ld a, b
	cp 9
	jp c, .reserved_col8_top
.bottom_left_format:
	ld a, c
	cp 8
	jr nz, .not_reserved
	ld a, b
	ld d, a
	ld a, [wQRPairCount]
	sub 7
	cp d
	jp nc, .reserved_col8_bottom

.not_reserved:
	ld a, 0
	call .log_branch
	pop hl
	pop de
	and a
	ret

.reserved:
	pop hl
	pop de
	scf
	ret

.reserved_top_left:
	ld a, 1
	call .log_branch
	jp .reserved_pop

.reserved_top_right:
	ld a, 2
	call .log_branch
	jp .reserved_pop

.reserved_bottom_left:
	ld a, 3
	call .log_branch
	jp .reserved_pop

.reserved_row6:
	ld a, 4
	call .log_branch
	jp .reserved_pop

.reserved_col6:
	ld a, 5
	call .log_branch
	jp .reserved_pop

.reserved_alignment:
	ld a, 6
	call .log_branch
	jp .reserved

.reserved_row8_left:
	ld a, 7
	call .log_branch
	jp .reserved

.reserved_row8_right:
	ld a, 8
	call .log_branch
	jp .reserved

.reserved_col8_top:
	ld a, 9
	call .log_branch
	jp .reserved

.reserved_col8_bottom:
	ld a, 10
	call .log_branch
	jp .reserved

.reserved_pop:
	pop hl
	pop de
	scf
	ret

.log_branch:
	; expects code in A
	push bc
	ld b, a
	ld a, [$c70f]
	or a
	jr z, .log_done
	ld a, b
	ld [$c702], a
.log_done:
	pop bc
	ret
