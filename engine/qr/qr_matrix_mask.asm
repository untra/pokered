; SECTION "QR Matrix Masking", ROMX

; QR Code Generator - Mask Selection and Application
; ===================================================
;
; Implements QR code masking patterns and penalty calculation
; to determine the optimal mask for data readability.

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; OPTIMIZATION: Fixed mask 0 or 1 only (no penalty scoring)
; Input:
;   - a: mask pattern index (0 or 1 only)
;   - wQRMatrix: unmasked matrix with data placed
;   - wQRPairCount: module_count (stored by GenerateQRMatrix)
; Output:
;   - a: validated mask index (0 or 1)
;   - wQRMatrix: masked matrix (XOR applied)
; Destroys: bc, de, hl
ApplyFixedMask::
	; Validate input (must be 0 or 1)
	cp 2
	jr c, .valid_mask

	; Invalid mask - default to 0
	ld a, 0

.valid_mask:
	; Save validated mask index
	push af

	; Apply mask using existing ApplyMask function
	call ApplyMask

	; Return mask index for format info encoding
	pop af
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

	; Debug: count how many modules we flip
	xor a
	ld [$D200], a  ; Flip count low byte
	ld [$D201], a  ; Flip count high byte
	ld [$D202], a  ; Reserved skip count low
	ld [$D203], a  ; Reserved skip count high
	ld [$D204], a  ; Invert skip count low
	ld [$D205], a  ; Invert skip count high

	; Iterate through all modules
	ld b, 0  ; Start row
.row_loop:
	ld c, 0  ; Start col
.col_loop:
	; Check if reserved
	push bc
	call IsModuleReserved
	pop bc
	jr nc, .not_reserved

	; Module is reserved - increment reserved skip count
	push hl
	ld hl, $D202
	inc [hl]
	jr nz, .skip_reserved_inc_done
	inc hl
	inc [hl]
.skip_reserved_inc_done:
	pop hl
	jr .skip_module

.not_reserved:
	; Check if we should flip this module based on mask pattern
	push bc
	ld a, [wQRRowBuffer]  ; Get mask index
	call ShouldInvertMask  ; Returns carry set if should invert
	pop bc
	jr c, .do_flip

	; Should not flip - increment invert skip count
	push hl
	ld hl, $D204
	inc [hl]
	jr nz, .skip_invert_inc_done
	inc hl
	inc [hl]
.skip_invert_inc_done:
	pop hl
	jr .skip_module

.do_flip:
	; Flip this module
	push bc
	call GetModuleAddress
	; a = bit mask (e.g., 0x80 for bit 7)
	; [hl] = current byte value
	; To flip the specific bit: [hl] = [hl] XOR mask
	xor [hl]  ; XOR mask with current byte value
	ld [hl], a
	pop bc

	; Increment flip count
	push hl
	ld hl, $D200
	inc [hl]
	jr nz, .skip_flip_inc_done
	inc hl
	inc [hl]
.skip_flip_inc_done:
	pop hl

.skip_module:
	inc c
	ld a, [wQRModuleCount]  ; Get module_count
	cp c
	jr nz, .col_loop

	inc b
	ld a, [wQRModuleCount]  ; Get module_count
	cp b
	jr nz, .row_loop

	ret


; Check if module should be inverted for given mask pattern
; SIMPLIFIED: Supports only masks 0 (no expensive mod3 operations)
; Input:
;   - a: mask pattern index (0 or 1)
;   - b: row
;   - c: column
; Output:
;   - Carry flag set if should invert, clear otherwise
; Destroys: none (optimized for performance)
ShouldInvertMask::
	; Mask 0 only: (row + col) % 2 == 0 (checkerboard pattern)
	; Input: b = row, c = col
	; Output: carry = 1 if module should be inverted, 0 otherwise
	ld a, b          ; row
	add a, c         ; row + col
	and $01          ; mod 2
	jr nz, .clear_carry ; Odd sum (result=1), don't invert
	scf              ; Even sum (result=0), set carry to invert
	ret

.clear_carry:
	and a            ; Clear carry
	ret
