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
	; Calculate bit_index = row * 29 + col
	; Using: row * 29 = row * 32 - row * 3 = (row << 5) - (row << 1) - row

	; de will hold bit_index (16-bit for safety)
	ld d, 0
	ld e, c   ; Start with column

	; Calculate row * 32
	ld a, b
	add a, a  ; * 2
	add a, a  ; * 4
	add a, a  ; * 8
	add a, a  ; * 16
	add a, a  ; * 32

	; Add to bit_index: bit_index += row * 32
	add a, e
	ld e, a
	jr nc, .no_carry1
	inc d
.no_carry1:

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
	call GetAlignmentTablePtr  ; hl = alignment table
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
