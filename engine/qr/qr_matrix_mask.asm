SECTION "QR Matrix Masking", ROMX

; QR Code Generator - Mask Selection and Application
; ===================================================
;
; Implements QR code masking patterns and penalty calculation
; to determine the optimal mask for data readability.

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Choose best mask using heuristic (early exit when acceptable mask found)
; Input:
;   - wQRMatrix: unmasked matrix with data placed
;   - wQRPairCount: module_count (stored by GenerateQRMatrix)
; Output:
;   - a: best mask pattern index (0-7)
; Destroys: bc, de, hl
ChooseBestMaskWithHeuristic::
	; For now, use simple heuristic: just return mask 0
	; TODO: Implement full mask selection with penalty scoring
	ld a, 0
	ret


; Apply mask pattern to matrix
; Input:
;   - a: mask pattern index (0-7)
;   - wQRMatrix: matrix to mask
;   - wQRPairCount: module_count
; Output:
;   - wQRMatrix: masked matrix (XOR applied)
; Destroys: bc, de, hl
ApplyMask::
	; Save mask index to wQRRowBuffer temporarily
	ld [wQRRowBuffer], a

	; Iterate through all modules
	ld b, 0  ; Start row
.row_loop:
	ld c, 0  ; Start col
.col_loop:
	; Check if reserved
	push bc
	call IsModuleReserved
	pop bc
	jr c, .skip_module

	; Check if we should flip this module based on mask pattern
	push bc
	ld a, [wQRRowBuffer]  ; Get mask index
	call ShouldInvertMask  ; Returns carry set if should invert
	pop bc
	jr nc, .skip_module

	; Flip this module
	push bc
	call GetModuleAddress
	ld d, a  ; Save mask
	ld a, [hl]
	xor d    ; Flip bit
	ld [hl], a
	pop bc

.skip_module:
	inc c
	ld a, [wQRPairCount]  ; Get module_count
	cp c
	jr nz, .col_loop

	inc b
	ld a, [wQRPairCount]  ; Get module_count
	cp b
	jr nz, .row_loop

	ret


; Check if module should be inverted for given mask pattern
; Input:
;   - a: mask pattern index (0-7)
;   - b: row
;   - c: column
; Output:
;   - Carry flag set if should invert, clear otherwise
; Destroys: de, hl
ShouldInvertMask::
	; Dispatch based on mask index
	or a
	jr z, .mask0
	dec a
	jr z, .mask1
	dec a
	jr z, .mask2
	dec a
	jr z, .mask3
	dec a
	jr z, .mask4
	dec a
	jr z, .mask5
	dec a
	jr z, .mask6
	; Mask 7
	jr .mask7

.mask0:
	; Mask 0: (row + col) % 2 == 0
	ld a, b
	add a, c
	and $01
	jr z, .set_carry  ; Even sum, invert
	and a  ; Clear carry
	ret

.mask1:
	; Mask 1: row % 2 == 0
	ld a, b
	and $01
	jr z, .set_carry  ; Even row, invert
	and a  ; Clear carry
	ret

.mask2:
	; Mask 2: col % 3 == 0
	ld a, c
	call Mod3
	or a
	jr z, .set_carry
	and a
	ret

.mask3:
	; Mask 3: (row + col) % 3 == 0
	ld a, b
	add a, c
	call Mod3
	or a
	jr z, .set_carry
	and a
	ret

.mask4:
	; Mask 4: (row/2 + col/3) % 2 == 0
	ld a, b
	srl a  ; row / 2
	ld d, a
	ld a, c
	call Div3  ; col / 3
	add a, d   ; row/2 + col/3
	and $01
	jr z, .set_carry
	and a
	ret

.mask5:
	; Mask 5: (row*col) % 2 + (row*col) % 3 == 0
	; Multiply8x8 takes d, e as input
	ld d, b  ; d = row
	ld e, c  ; e = col
	push bc  ; Save row, col
	call Multiply8x8  ; hl = row * col
	ld a, l
	and $01  ; (row*col) % 2
	ld d, a
	ld a, l
	call Mod3  ; (row*col) % 3
	add a, d   ; sum
	pop bc   ; Restore row, col
	or a
	jr z, .set_carry
	and a
	ret

.mask6:
	; Mask 6: ((row*col) % 2 + (row*col) % 3) % 2 == 0
	ld d, b  ; d = row
	ld e, c  ; e = col
	push bc
	call Multiply8x8  ; hl = row * col
	ld a, l
	and $01  ; (row*col) % 2
	ld d, a
	ld a, l
	call Mod3  ; (row*col) % 3
	add a, d   ; sum
	and $01  ; % 2
	pop bc
	jr z, .set_carry
	and a
	ret

.mask7:
	; Mask 7: ((row+col) % 2 + (row*col) % 3) % 2 == 0
	ld a, b
	add a, c
	and $01  ; (row+col) % 2
	push af  ; Save (row+col) % 2
	ld d, b  ; d = row
	ld e, c  ; e = col
	push bc
	call Multiply8x8  ; hl = row * col
	ld a, l
	call Mod3  ; (row*col) % 3
	pop bc
	pop de   ; d = (row+col) % 2
	add a, d   ; sum
	and $01  ; % 2
	jr z, .set_carry
	and a
	ret

.set_carry:
	scf
	ret
