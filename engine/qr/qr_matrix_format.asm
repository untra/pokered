SECTION "QR Matrix Format Info", ROMX

; QR Code Generator - Format Information Encoding
; ================================================
;
; Writes format information bits (EC level + mask pattern)
; to the QR matrix in two copies for redundancy.

WriteFormatInfo::
	; Save mask pattern
	push af

	; Get format bits from lookup table
	; EC Level L (01) = offset 8
	or $08                     ; a = 0b01000 | mask_pattern
	call GetFormatBits         ; de = 15-bit format string

	; Write both copies of format information
	call WriteFormatBitsFirstCopy
	call WriteFormatBitsSecondCopy

	; Always set dark module at (4*version + 9, 8)
	; For V3: (21, 8) - row = 4*version + 9, col = 8
	call GetModuleCount        ; a = module_count (29 for V3)
	; Calculate: version = (module_count - 17) / 4
	; For V3: (29 - 17) / 4 = 3
	sub 17
	srl a
	srl a                      ; a = version

	; dark_row = 4 * version + 9
	add a, a
	add a, a                   ; a = 4 * version
	add a, 9                   ; a = 4 * version + 9

	ld b, a                    ; b = dark_row = 4*version + 9
	ld c, 8                    ; c = col 8
	call SetModuleDark

	pop af
	ret


; Get format bits from lookup table
; Input:
;   - a: table index (EC_level << 3 | mask_pattern)
; Output:
;   - de: 16-bit format string (only low 15 bits used)
; Destroys: hl
GetFormatBits::
	; Multiply index by 2 (word size)
	add a, a
	ld e, a
	ld d, 0

	; Load from table
	ld hl, FormatInfoTable
	add hl, de

	; Read word (little-endian)
	ld a, [hli]
	ld e, a
	ld a, [hl]
	ld d, a

	ret


; Write format bits - first copy (around top-left finder)
; Input:
;   - de: 15-bit format string
; Output:
;   - wQRMatrix updated
; Destroys: all registers
;
; Bit positions:
;   - Bits 0-5: (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5)
;   - Bit 6: (8, 7) - skips timing column 6
;   - Bit 7: (8, 8)
;   - Bit 8: (7, 8)
;   - Bits 9-14: (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)
WriteFormatBitsFirstCopy::
	push de                    ; Save format bits

	; Process bits 0-14
	ld c, 0                    ; Bit counter
.bit_loop:
	; Get bit c from de (extract MSB-first: bit 14-c)
	push bc
	push de
	ld a, 14
	sub c                      ; a = 14 - c (MSB-first)
	call ExtractBit            ; a = bit value (0 or 1)
	ld d, a                    ; Save bit value
	pop hl                     ; hl = format bits
	pop bc
	push hl
	push bc

	; Get position for bit c
	ld a, c
	call GetFormatPosition1    ; b = row, c = col

	; Set module based on bit value
	ld a, d
	or a
	jr z, .set_light
	call SetModuleDark
	jr .next_bit
.set_light:
	call SetModuleLight

.next_bit:
	pop bc
	pop de
	inc c
	ld a, c
	cp 15
	jr nz, .bit_loop

	pop de
	ret


; Write format bits - second copy (split top-right and bottom-left)
; Input:
;   - de: 15-bit format string
; Output:
;   - wQRMatrix updated
; Destroys: all registers
;
; Bit positions (descriptor-driven):
;   - Bits 0-7: (module_count-1-i, 8) for i=0..7
;     V3: (28, 8), (27, 8), (26, 8), (25, 8), (24, 8), (23, 8), (22, 8), (21, 8)
;   - Bits 8-14: (8, module_count-15+i) for i=8..14
;     V3: (8, 22), (8, 23), (8, 24), (8, 25), (8, 26), (8, 27), (8, 28)
;     Note: Column 21 is reserved for dark module, so bits start at column 22
WriteFormatBitsSecondCopy::
	push de

	; Process bits 0-14
	ld c, 0
.bit_loop:
	; Get bit c from de (extract MSB-first: bit 14-c)
	push bc
	push de
	ld a, 14
	sub c                      ; a = 14 - c (MSB-first)
	call ExtractBit
	ld d, a
	pop hl
	pop bc
	push hl
	push bc

	; Get position for bit c
	ld a, c
	call GetFormatPosition2    ; b = row, c = col

	; Set module
	ld a, d
	or a
	jr z, .set_light
	call SetModuleDark
	jr .next_bit
.set_light:
	call SetModuleLight

.next_bit:
	pop bc
	pop de
	inc c
	ld a, c
	cp 15
	jr nz, .bit_loop

	pop de
	ret


; Extract bit i from 16-bit value in de
; Input:
;   - de: 16-bit value
;   - a: bit index (0-14)
; Output:
;   - a: bit value (0 or 1)
; Destroys: none
ExtractBit::
	push bc
	push de
	push hl

	ld c, a                    ; Save bit index
	ld h, d
	ld l, e                    ; hl = value

	; Shift right by c positions
	ld b, c
	or a
	jr z, .done_shift
.shift_loop:
	srl h
	rr l
	dec b
	jr nz, .shift_loop

.done_shift:
	ld a, l
	and $01                    ; Isolate bit 0

	pop hl
	pop de
	pop bc
	ret


; Get row/col for format bit i in first copy
; Input:
;   - a: bit index (0-14)
; Output:
;   - b: row
;   - c: column
; Destroys: none
GetFormatPosition1::
	cp 6
	jr c, .bits_0_5
	jr z, .bit_6
	cp 7
	jr z, .bit_7
	cp 8
	jr z, .bit_8
	; Bits 9-14: (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)
	ld b, 14
	sub b                      ; a = i - 14 (negative)
	cpl                        ; Complement
	inc a                      ; a = 14 - i (two's complement negation)
	ld b, a
	ld c, 8
	ret
.bits_0_5:
	; Bits 0-5: (8, i)
	ld c, a
	ld b, 8
	ret
.bit_6:
	ld b, 8
	ld c, 7
	ret
.bit_7:
	ld b, 8
	ld c, 8
	ret
.bit_8:
	ld b, 7
	ld c, 8
	ret


; Get row/col for format bit i in second copy
; Input:
;   - a: bit index (0-14)
; Output:
;   - b: row
;   - c: column
; Destroys: a
GetFormatPosition2::
	cp 8
	jr c, .bits_0_7
	; Bits 8-14: (8, module_count-15+i) → (8, 22-28) for V3
	push de
	ld d, a              ; Save i in d
	call GetModuleCount  ; a = module_count
	sub 15               ; a = module_count - 15
	add a, d             ; a = module_count - 15 + i
	ld c, a              ; c = column
	pop de
	ld b, 8              ; b = row 8
	ret
.bits_0_7:
	; Bits 0-7: (module_count-1-i, 8) → (28-i, 8) for V3
	ld c, a              ; Save i in c
	call GetModuleCount  ; a = module_count
	dec a                ; a = module_count - 1
	sub c                ; a = module_count - 1 - i
	ld b, a              ; b = row
	ld c, 8              ; c = column 8
	ret


; ============================================================
