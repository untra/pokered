SECTION "QR Math Helpers", ROMX

; QR Code Generator - Math Helpers
; ================================
;
; Extracted math operations used by QR matrix generation.
; These are general-purpose math functions that may be reused
; across the QR codebase.


; Calculate a % 3
; Input: a
; Output: a = a % 3
; Destroys: bc (saved/restored internally)
Mod3::
	push bc
	ld c, a
	xor a
.mod3_loop:
	ld a, c
	sub 3
	jr c, .mod3_done
	ld c, a
	jr .mod3_loop
.mod3_done:
	ld a, c
	pop bc
	ret


; Calculate a / 3
; Input: a
; Output: a = a / 3
; Destroys: e (quotient accumulator)
Div3::
	ld e, 0  ; quotient
.div3_loop:
	sub 3
	jr c, .div3_done
	inc e
	jr .div3_loop
.div3_done:
	ld a, e
	ret


; Multiply b * c
; Input: b, c
; Output: hl = b * c
; Destroys: de
MultiplyBC::
	ld hl, 0
	ld a, b
	or a
	ret z  ; If b == 0, return 0
	ld d, 0
	ld e, c
.mult_loop:
	add hl, de
	dec a
	jr nz, .mult_loop
	ret


; Multiply two 8-bit numbers to get 16-bit result
; Input:
;   - d: multiplicand (0-255)
;   - e: multiplier (0-255)
; Output:
;   - hl: 16-bit product (0-65025)
; Destroys: a, bc
; Algorithm: Shift-and-add (8 iterations, unrolled)
;   For each bit in e (multiplier):
;     If bit is set, add d to result
;     Double d (shift left)
Multiply8x8::
	; Initialize result to 0
	ld hl, 0

	; Initialize multiplicand in bc (16-bit to allow shifting)
	ld b, 0
	ld c, d  ; bc = multiplicand (initially d)

	; Process 8 bits of multiplier (e)
	ld a, e  ; a = multiplier

	; Bit 0
	rra      ; Shift bit 0 into carry
	jr nc, .skip_bit0
	add hl, bc  ; result += multiplicand
.skip_bit0:
	sla c    ; multiplicand <<= 1
	rl b     ; Propagate carry to high byte

	; Bit 1
	rra
	jr nc, .skip_bit1
	add hl, bc
.skip_bit1:
	sla c
	rl b

	; Bit 2
	rra
	jr nc, .skip_bit2
	add hl, bc
.skip_bit2:
	sla c
	rl b

	; Bit 3
	rra
	jr nc, .skip_bit3
	add hl, bc
.skip_bit3:
	sla c
	rl b

	; Bit 4
	rra
	jr nc, .skip_bit4
	add hl, bc
.skip_bit4:
	sla c
	rl b

	; Bit 5
	rra
	jr nc, .skip_bit5
	add hl, bc
.skip_bit5:
	sla c
	rl b

	; Bit 6
	rra
	jr nc, .skip_bit6
	add hl, bc
.skip_bit6:
	sla c
	rl b

	; Bit 7
	rra
	jr nc, .skip_bit7
	add hl, bc
.skip_bit7:

	; Result is in hl
	ret
