; SECTION "QR Matrix Format Info", ROMX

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

	; DEBUG: Write format bits right after GetFormatBits
	ld a, e
	ld [$D032], a              ; Debug: low byte after GetFormatBits
	ld a, d
	ld [$D033], a              ; Debug: high byte after GetFormatBits

	; Write both copies of format information
	; Note: WriteFormatBitsFirstCopy stores de in WRAM but clobbers de
	; So we must save/restore de for WriteFormatBitsSecondCopy
	push de
	call WriteFormatBitsFirstCopy
	pop de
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
; Bit positions (MSB-first, bit 14 of format string goes to position 0):
;   - Position 0-5: (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5)
;   - Position 6: (8, 7) - skips timing column 6
;   - Position 7: (8, 8)
;   - Position 8: (7, 8)
;   - Position 9-14: (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)
;
; For format value $77C4 (EC L Mask 0):
;   Binary: 0111 0111 1100 0100 (bits 15-0)
;   MSB-first extraction: bit 14=1, 13=1, 12=1, 11=0, 10=1, 9=1, 8=1, 7=1, 6=1, 5=0, 4=0, 3=0, 2=1, 1=0, 0=0
;
WriteFormatBitsFirstCopy::
	; DEBUG: Write format bits to debug memory for verification
	ld a, e
	ld [$D030], a              ; Debug: low byte of format bits
	ld a, d
	ld [$D031], a              ; Debug: high byte of format bits

	; Save format bits in WRAM for stable access
	ld a, e
	ld [wQRTempRow], a         ; Low byte of format bits
	ld a, d
	ld [wQRTempCol], a         ; High byte of format bits

	; Unrolled loop: Process each bit explicitly
	; This avoids complex register juggling and makes debugging easier

	; ------ Bit 0: extract bit 14, place at (8, 0) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 14
	call ExtractBit            ; a = bit 14 of format
	ld b, 8
	ld c, 0
	or a
	jr z, .bit0_light
	call SetModuleDark
	jr .bit1
.bit0_light:
	call SetModuleLight

.bit1:
	; ------ Bit 1: extract bit 13, place at (8, 1) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 13
	call ExtractBit
	ld b, 8
	ld c, 1
	or a
	jr z, .bit1_light
	call SetModuleDark
	jr .bit2
.bit1_light:
	call SetModuleLight

.bit2:
	; ------ Bit 2: extract bit 12, place at (8, 2) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 12
	call ExtractBit
	ld b, 8
	ld c, 2
	or a
	jr z, .bit2_light
	call SetModuleDark
	jr .bit3
.bit2_light:
	call SetModuleLight

.bit3:
	; ------ Bit 3: extract bit 11, place at (8, 3) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 11
	call ExtractBit
	ld b, 8
	ld c, 3
	or a
	jr z, .bit3_light
	call SetModuleDark
	jr .bit4
.bit3_light:
	call SetModuleLight

.bit4:
	; ------ Bit 4: extract bit 10, place at (8, 4) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 10
	call ExtractBit
	ld b, 8
	ld c, 4
	or a
	jr z, .bit4_light
	call SetModuleDark
	jr .bit5
.bit4_light:
	call SetModuleLight

.bit5:
	; ------ Bit 5: extract bit 9, place at (8, 5) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 9
	call ExtractBit
	ld b, 8
	ld c, 5
	or a
	jr z, .bit5_light
	call SetModuleDark
	jr .bit6
.bit5_light:
	call SetModuleLight

.bit6:
	; ------ Bit 6: extract bit 8, place at (8, 7) - skip col 6 ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 8
	call ExtractBit
	ld b, 8
	ld c, 7
	or a
	jr z, .bit6_light
	call SetModuleDark
	jr .bit7
.bit6_light:
	call SetModuleLight

.bit7:
	; ------ Bit 7: extract bit 7, place at (8, 8) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 7
	call ExtractBit
	ld b, 8
	ld c, 8
	or a
	jr z, .bit7_light
	call SetModuleDark
	jr .bit8
.bit7_light:
	call SetModuleLight

.bit8:
	; ------ Bit 8: extract bit 6, place at (7, 8) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 6
	call ExtractBit
	ld b, 7
	ld c, 8
	or a
	jr z, .bit8_light
	call SetModuleDark
	jr .bit9
.bit8_light:
	call SetModuleLight

.bit9:
	; ------ Bit 9: extract bit 5, place at (5, 8) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 5
	call ExtractBit
	ld b, 5
	ld c, 8
	or a
	jr z, .bit9_light
	call SetModuleDark
	jr .bit10
.bit9_light:
	call SetModuleLight

.bit10:
	; ------ Bit 10: extract bit 4, place at (4, 8) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 4
	call ExtractBit
	ld b, 4
	ld c, 8
	or a
	jr z, .bit10_light
	call SetModuleDark
	jr .bit11
.bit10_light:
	call SetModuleLight

.bit11:
	; ------ Bit 11: extract bit 3, place at (3, 8) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 3
	call ExtractBit
	ld b, 3
	ld c, 8
	or a
	jr z, .bit11_light
	call SetModuleDark
	jr .bit12
.bit11_light:
	call SetModuleLight

.bit12:
	; ------ Bit 12: extract bit 2, place at (2, 8) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 2
	call ExtractBit
	ld b, 2
	ld c, 8
	or a
	jr z, .bit12_light
	call SetModuleDark
	jr .bit13
.bit12_light:
	call SetModuleLight

.bit13:
	; ------ Bit 13: extract bit 1, place at (1, 8) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 1
	call ExtractBit
	ld b, 1
	ld c, 8
	or a
	jr z, .bit13_light
	call SetModuleDark
	jr .bit14
.bit13_light:
	call SetModuleLight

.bit14:
	; ------ Bit 14: extract bit 0, place at (0, 8) ------
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a
	ld a, 0
	call ExtractBit
	ld b, 0
	ld c, 8
	or a
	jr z, .bit14_light
	call SetModuleDark
	ret
.bit14_light:
	call SetModuleLight
	ret


; Write format bits - second copy (split top-right and bottom-left)
; Input:
;   - de: 15-bit format string
; Output:
;   - wQRMatrix updated
; Destroys: all registers
;
; Bit positions (version-agnostic using GetFormatPosition2):
;   - Position 0-7: (module_count-1-i, 8) for i=0..7
;   - Position 8-14: (8, module_count-15+i) for i=8..14
;
WriteFormatBitsSecondCopy::
	; Save format bits in WRAM for stable access
	ld a, e
	ld [wQRTempRow], a         ; Low byte of format bits
	ld a, d
	ld [wQRTempCol], a         ; High byte of format bits

	; Reuse wQRBitPosition as loop counter i (0 to 14)
	xor a
	ld [wQRBitPosition], a

.loop:
	; 1. Get position (row, col) for bit i
	ld a, [wQRBitPosition]
	call GetFormatPosition2    ; Returns b=row, c=col
	
	; Save row/col
	push bc

	; 2. Extract bit (14-i) from format string
	ld a, [wQRTempRow]
	ld e, a
	ld a, [wQRTempCol]
	ld d, a                    ; de = format bits
	
	; Use (14 - i) to reverse order (MSB at bottom/left)
	ld a, 14
	ld hl, wQRBitPosition
	sub [hl]                   ; a = 14 - i
	
	call ExtractBit            ; a = bit value

	; 3. Write bit to matrix
	pop bc                     ; Restore b=row, c=col
	or a
	jr z, .write_light
	call SetModuleDark
	jr .next_bit

.write_light:
	call SetModuleLight

.next_bit:
	; 4. Increment loop counter
	ld a, [wQRBitPosition]
	inc a
	ld [wQRBitPosition], a
	cp 15
	jr c, .loop

	ret


; Get row/col for format bit i in second copy
; Input:
;   - a: bit index (0-14)
; Output:
;   - b: row
;   - c: column
; Destroys: a
GetFormatPosition2::
	cp 7
	jr c, .bits_0_6
	; Bits 7-14: (8, module_count-15+i) → (8, 21-28) for V3
	push de
	ld d, a              ; Save i in d
	ld a, [wQRModuleCount] ; Use cached module count
	sub 15               ; a = module_count - 15
	add a, d             ; a = module_count - 15 + i
	ld c, a              ; c = column
	pop de
	ld b, 8              ; b = row 8
	ret
.bits_0_6:
	; Bits 0-6: (module_count-1-i, 8) → (28-i, 8) for V3
	ld c, a              ; Save i in c
	ld a, [wQRModuleCount] ; Use cached module count
	dec a                ; a = module_count - 1
	sub c                ; a = module_count - 1 - i
	ld b, a              ; b = row
	ld c, 8              ; c = column 8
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


; ============================================================
