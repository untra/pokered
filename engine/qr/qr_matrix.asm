SECTION "QR Matrix Generator", ROMX

; QR Code Generator - Matrix Generation
; ======================================
;
; Generates the 29×29 QR code module matrix from codewords
;
; This is the most complex component, involving:
;   1. Fixed pattern placement (finder, timing, alignment)
;   2. Data module placement (zigzag from bottom-right)
;   3. Mask testing (8 patterns)
;   4. Format information encoding
;
; QR Code V3 Layout:
;   - Size: 29×29 modules
;   - Finder patterns: 3 (corners)
;   - Alignment patterns: 1 (at position 20,20)
;   - Timing patterns: 2 (row 6, column 6)
;   - Data area: Remaining modules (after fixed patterns)

INCLUDE "data/qr/qr_constants.asm"
INCLUDE "data/qr/qr_format_info.asm"


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Generate complete QR code matrix
; Input:
;   - wQRCodewords: 70 bytes (44 data + 26 ECC)
; Output:
;   - wQRMatrix: 106 bytes (29×29 bits packed into bytes)
;   - Carry flag set on success
; Destroys: all registers
GenerateQRMatrix::
	; 0. Load current version descriptor (Phase 2.5)
	call LoadCurrentVersion

	; 1. Initialize matrix to all light (0) - use descriptor matrix_bytes
	ld hl, wQRMatrix
	push hl
	ld a, QR_VERSION_FIELD_MATRIX_BYTES
	call GetVersionWord  ; bc = matrix_bytes
	pop hl
	xor a
.clear_loop:
	ld [hli], a
	dec bc
	ld a, b
	or c
	jr nz, .clear_loop

	; 2. Place finder patterns (3 corners)
	call PlaceFinderPatterns

	; 3. Place separators around finders
	call PlaceSeparators

	; 4. Place timing patterns (row 6, col 6)
	call PlaceTimingPatterns

	; 5. Place alignment pattern (20, 20)
	call PlaceAlignmentPattern

	; 6. Place data/ECC modules in zigzag pattern
	; Store total_codewords for later use in wQRCharCount (temp storage)
	call GetTotalCodewords  ; bc = total_codewords
	ld a, c
	ld [wQRCharCount], a    ; Store for PlaceDataModules

	; Store module_count for later use in wQRPairCount (temp storage)
	call GetModuleCount     ; a = module_count
	ld [wQRPairCount], a    ; Store for ApplyMask

	; Clear the byte index tracker
	xor a
	ld [wQRRowBuffer], a
	call PlaceDataModules

	; 7. Choose and apply best mask pattern
	call ChooseBestMask  ; a = best mask
	push af              ; Save for format info
	call ApplyMask

	; 8. Write format information
	pop af               ; Restore best mask
	call WriteFormatInfo

	; Success
	scf
	ret


; Place finder patterns in three corners
; Input: none (uses wQRMatrix and descriptor)
; Output: wQRMatrix updated with finder patterns
; Destroys: a, bc, de, hl
PlaceFinderPatterns::
	; Get module_count from descriptor
	call GetModuleCount  ; a = module_count
	ld d, a              ; Save module_count in d

	; Top-left finder: (0, 0)
	ld b, 0
	ld c, 0
	call PlaceSingleFinder

	; Top-right finder: (module_count - 7, 0)
	ld a, d
	sub 7
	ld b, a
	ld c, 0
	call PlaceSingleFinder

	; Bottom-left finder: (0, module_count - 7)
	ld b, 0
	ld a, d
	sub 7
	ld c, a
	call PlaceSingleFinder

	ret


; Place a single 7×7 finder pattern
; Input:
;   - b: top-left row
;   - c: top-left column
; Output: wQRMatrix updated
; Destroys: a, de, hl
PlaceSingleFinder:
	; Save starting position
	push bc

	; Draw outer 7×7 border (all dark)
	; Top row (row 0, cols 0-6)
	ld d, 7  ; Counter
.top_row:
	call SetModuleDark
	inc c
	dec d
	jr nz, .top_row

	; Reset to start position for bottom row
	pop bc
	push bc
	ld a, b
	add a, 6  ; Bottom row
	ld b, a
	ld d, 7
.bottom_row:
	call SetModuleDark
	inc c
	dec d
	jr nz, .bottom_row

	; Left column (rows 0-6, col 0)
	pop bc
	push bc
	ld d, 7
.left_col:
	call SetModuleDark
	inc b
	dec d
	jr nz, .left_col

	; Right column (rows 0-6, col 6)
	pop bc
	push bc
	ld a, c
	add a, 6
	ld c, a
	ld d, 7
.right_col:
	call SetModuleDark
	inc b
	dec d
	jr nz, .right_col

	; Fill inner 5×5 area with light (rows 1-5, cols 1-5)
	pop bc
	push bc
	inc b  ; Start at row 1
	inc c  ; Start at col 1
	ld d, 5  ; 5 rows
.inner_row_loop:
	push bc
	push de
	ld e, 5  ; 5 cols
.inner_col_loop:
	call SetModuleLight
	inc c
	dec e
	jr nz, .inner_col_loop
	pop de
	pop bc
	inc b
	dec d
	jr nz, .inner_row_loop

	; Fill center 3×3 with dark (rows 2-4, cols 2-4)
	pop bc
	ld a, b
	add a, 2
	ld b, a
	ld a, c
	add a, 2
	ld c, a
	ld d, 3  ; 3 rows
.center_row_loop:
	push bc
	push de
	ld e, 3  ; 3 cols
.center_col_loop:
	call SetModuleDark
	inc c
	dec e
	jr nz, .center_col_loop
	pop de
	pop bc
	inc b
	dec d
	jr nz, .center_row_loop

	ret


; Place separators (white borders around finders)
; Input: none (uses wQRMatrix and descriptor)
; Output: wQRMatrix updated with separators
; Destroys: a, bc, de, hl
PlaceSeparators::
	; Get module_count from descriptor
	call GetModuleCount  ; a = module_count
	push af              ; Save for later use

	; Top-left separator (row 7, cols 0-7 and col 7, rows 0-7)
	ld b, 7
	ld c, 0
	ld d, 8
.tl_horiz:
	call SetModuleLight
	inc c
	dec d
	jr nz, .tl_horiz

	ld b, 0
	ld c, 7
	ld d, 8
.tl_vert:
	call SetModuleLight
	inc b
	dec d
	jr nz, .tl_vert

	; Top-right separator (row 7, cols (module_count - 8) to (module_count - 1))
	pop af               ; a = module_count
	push af
	sub 8
	ld e, a              ; e = module_count - 8
	ld b, 7
	ld c, e
	ld d, 8
.tr_horiz:
	call SetModuleLight
	inc c
	dec d
	jr nz, .tr_horiz

	ld b, 0
	ld c, e              ; col = module_count - 8
	ld d, 8
.tr_vert:
	call SetModuleLight
	inc b
	dec d
	jr nz, .tr_vert

	; Bottom-left separator (row (module_count - 8), cols 0-7)
	pop af               ; a = module_count
	sub 8
	ld e, a              ; e = module_count - 8
	ld b, e
	ld c, 0
	ld d, 8
.bl_horiz:
	call SetModuleLight
	inc c
	dec d
	jr nz, .bl_horiz

	ld b, e              ; row = module_count - 8
	ld c, 7
	ld d, 8
.bl_vert:
	call SetModuleLight
	inc b
	dec d
	jr nz, .bl_vert

	ret


; Place timing patterns
; Input: none (uses wQRMatrix)
; Output: wQRMatrix updated with timing patterns
; Destroys: a, bc, hl
PlaceTimingPatterns::
	; Horizontal timing pattern: row 6, columns 8 to 20
	; Alternates: dark (even col), light (odd col)
	ld b, 6
	ld c, 8
	ld d, 13  ; 13 modules (8 to 20 inclusive)
.horiz_loop:
	; Check if column is even or odd
	ld a, c
	and $01
	jr nz, .horiz_light
	call SetModuleDark
	jr .horiz_next
.horiz_light:
	call SetModuleLight
.horiz_next:
	inc c
	dec d
	jr nz, .horiz_loop

	; Vertical timing pattern: column 6, rows 8 to 20
	ld b, 8
	ld c, 6
	ld d, 13  ; 13 modules
.vert_loop:
	; Check if row is even or odd
	ld a, b
	and $01
	jr nz, .vert_light
	call SetModuleDark
	jr .vert_next
.vert_light:
	call SetModuleLight
.vert_next:
	inc b
	dec d
	jr nz, .vert_loop

	ret


; Place alignment pattern using descriptor table
; Input: none (uses wQRMatrix and descriptor)
; Output: wQRMatrix updated with alignment pattern
; Destroys: a, bc, de, hl
PlaceAlignmentPattern::
	; Get alignment pattern position from descriptor
	push bc
	call GetAlignmentTablePtr  ; hl = alignment table
	ld a, [hli]                ; a = count
	or a
	jr z, .no_alignment        ; If count == 0, no alignment pattern
	ld a, [hl]                 ; a = center position (20 for V3)
	pop bc

	; Alignment pattern is 5×5 centered at (a, a)
	; So top-left is at (a-2, a-2)
	sub 2
	ld b, a                    ; b = top-left row
	ld c, a                    ; c = top-left col

	; Draw outer 5×5 border (all dark)
	; Top row
	push bc
	ld d, 5
.top_row:
	call SetModuleDark
	inc c
	dec d
	jr nz, .top_row

	; Bottom row
	pop bc
	push bc
	ld a, b
	add a, 4  ; bottom row = top + 4
	ld b, a
	ld d, 5
.bottom_row:
	call SetModuleDark
	inc c
	dec d
	jr nz, .bottom_row

	; Left column
	pop bc
	push bc
	ld d, 5
.left_col:
	call SetModuleDark
	inc b
	dec d
	jr nz, .left_col

	; Right column
	pop bc
	push bc
	ld a, c
	add a, 4  ; right col = left + 4
	ld c, a
	ld d, 5
.right_col:
	call SetModuleDark
	inc b
	dec d
	jr nz, .right_col

	; Fill inner 3×3 with light
	pop bc
	push bc
	inc b  ; row + 1
	inc c  ; col + 1
	ld d, 3
.inner_row_loop:
	push bc
	push de
	ld e, 3
.inner_col_loop:
	call SetModuleLight
	inc c
	dec e
	jr nz, .inner_col_loop
	pop de
	pop bc
	inc b
	dec d
	jr nz, .inner_row_loop

	; Set center dark (center row, center col)
	pop bc
	inc b  ; row + 2
	inc b
	inc c  ; col + 2
	inc c
	call SetModuleDark

	ret

.no_alignment:
	pop bc
	ret


; Place data/ECC modules in zigzag pattern
; Input:
;   - wQRCodewords: 70 bytes of data/ECC
;   - wQRMatrix: matrix with fixed patterns already placed
; Output: wQRMatrix updated with data modules
; Destroys: all registers
PlaceDataModules::
	; Initialize bit index to 0
	xor a
	ld [wQRBitPosition], a  ; Current bit within byte
	ld hl, wQRCodewords
	ld [wQRCurrentByte], a  ; Byte index (we'll use wQRRowBuffer for this)

	; Start at rightmost column pair (28, 27)
	ld c, 28
	ld d, -1  ; Direction: -1 = up, +1 = down

.column_pair_loop:
	; Process current 2-column strip
	; Reset row based on direction
	ld a, d
	cp -1
	jr nz, .going_down
	; Going up: start at bottom (row 28)
	ld b, 28
	jr .process_strip
.going_down:
	; Going down: start at top (row 0)
	ld b, 0

.process_strip:
	; Process entire column strip (29 rows)
	push de  ; Save direction
	ld e, 29  ; Row counter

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

	; Check if we need to skip timing column
	cp 6
	jr nz, .no_skip
	dec c  ; Skip column 6
.no_skip:

	; Check if done (column < 0)
	bit 7, c  ; Check if negative
	jr nz, .done

	; Reverse direction (negate d: d = -d)
	ld a, d
	cpl        ; Complement (flip all bits)
	inc a      ; Add 1 (two's complement negation)
	ld d, a

	jr .column_pair_loop

.done:
	ret


; Helper: Try to place one bit at (b, c)
; Input: b=row, c=col
; Destroys: nothing (uses stack)
.try_place_bit:
	; Check if reserved
	call IsModuleReserved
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

	ld a, d
.shift_loop:
	or a
	jr z, .done_shift
	rra
	dec e
	jr nz, .shift_loop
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
	jr .advance_bit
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
.skip:
	ret


; Test mask pattern and calculate penalty score
; Input:
;   - a: mask pattern index (0-7)
;   - wQRMatrix: matrix (will be temporarily masked)
; Output:
;   - bc: penalty score (lower is better)
; Destroys: de, hl
TestMaskPattern::
	; Apply mask temporarily
	push af
	call ApplyMask

	; Calculate penalty (accumulate in de)
	ld de, 0

	; Rule 1: Consecutive modules
	call PenaltyConsecutive
	add hl, de
	ld d, h
	ld e, l

	; Rule 2: 2×2 blocks
	call PenaltyBlocks
	add hl, de
	ld d, h
	ld e, l

	; Rule 4: Balance (skip Rule 3 - pattern matching)
	call PenaltyBalance
	add hl, de

	; Result in hl, move to bc
	ld b, h
	ld c, l

	; Unapply mask (XOR twice = identity)
	pop af
	call ApplyMask

	ret


; Calculate penalty for consecutive same-color modules (Rule 1)
; Output: hl = penalty
; Destroys: all registers
PenaltyConsecutive:
	ld hl, 0  ; penalty accumulator
	push hl   ; Save on stack

	; Check all rows
	ld b, 0  ; row counter
.row_loop:
	push bc

	ld c, 0  ; col = 0
	call GetModuleValue  ; Get first module in row
	ld d, a  ; d = prev_color
	ld e, 1  ; e = count

	ld c, 1  ; Start from col 1
.row_col_loop:
	push bc
	push de
	call GetModuleValue  ; a = current color
	pop de
	pop bc

	; Compare with previous
	cp d
	jr nz, .row_diff_color

	; Same color, increment count
	inc e
	jr .row_next_col

.row_diff_color:
	; Different color, check if count >= 5
	ld a, e
	cp 5
	jr c, .row_reset_count

	; Add penalty: (count - 5) + 3
	sub 5
	add a, 3
	ld e, a
	pop hl  ; Get penalty accumulator
	ld d, 0
	add hl, de
	push hl
	ld e, 1  ; Reset count
	jr .row_got_color

.row_reset_count:
	ld e, 1
.row_got_color:
	; Update prev_color
	push bc
	call GetModuleValue
	ld d, a
	pop bc

.row_next_col:
	inc c
	ld a, [wQRPairCount]  ; module_count
	cp c
	jr nz, .row_col_loop

	; End of row, check final count
	ld a, e
	cp 5
	jr c, .row_done
	sub 5
	add a, 3
	ld e, a
	pop hl
	ld d, 0
	add hl, de
	push hl

.row_done:
	pop bc  ; row counter
	inc b
	ld a, [wQRPairCount]
	cp b
	jr z, .check_columns
	pop hl
	push hl
	push bc
	jr .row_loop

.check_columns:
	; Check all columns
	ld c, 0  ; col counter
.col_loop:
	push bc

	ld b, 0  ; row = 0
	call GetModuleValue
	ld d, a  ; prev_color
	ld e, 1  ; count

	ld b, 1  ; Start from row 1
.col_row_loop:
	push bc
	push de
	call GetModuleValue
	pop de
	pop bc

	cp d
	jr nz, .col_diff_color

	inc e
	jr .col_next_row

.col_diff_color:
	ld a, e
	cp 5
	jr c, .col_reset_count

	sub 5
	add a, 3
	ld e, a
	pop hl
	ld d, 0
	add hl, de
	push hl
	ld e, 1
	jr .col_got_color

.col_reset_count:
	ld e, 1
.col_got_color:
	push bc
	call GetModuleValue
	ld d, a
	pop bc

.col_next_row:
	inc b
	ld a, [wQRPairCount]
	cp b
	jr nz, .col_row_loop

	; End of column
	ld a, e
	cp 5
	jr c, .col_done
	sub 5
	add a, 3
	ld e, a
	pop hl
	ld d, 0
	add hl, de
	push hl

.col_done:
	pop bc
	inc c
	ld a, [wQRPairCount]
	cp c
	jr z, .done
	pop hl
	push hl
	push bc
	jr .col_loop

.done:
	pop hl
	ret


; Calculate penalty for 2×2 blocks (Rule 2)
; Output: hl = penalty
; Destroys: all registers
PenaltyBlocks:
	ld hl, 0

	; Get module_count - 1
	ld a, [wQRPairCount]
	dec a
	ld d, a  ; d = max_row

	ld b, 0  ; row
.row_loop:
	ld c, 0  ; col
.col_loop:
	; Get color at (b, c)
	push bc
	push de
	call GetModuleValue
	ld e, a  ; e = color
	pop de
	pop bc

	; Check (b, c+1)
	push bc
	push de
	push hl
	inc c
	call GetModuleValue
	pop hl
	pop de
	pop bc
	cp e
	jr nz, .not_block

	; Check (b+1, c)
	push bc
	push de
	push hl
	inc b
	call GetModuleValue
	dec b
	pop hl
	pop de
	pop bc
	cp e
	jr nz, .not_block

	; Check (b+1, c+1)
	push bc
	push de
	push hl
	inc b
	inc c
	call GetModuleValue
	pop hl
	pop de
	pop bc
	cp e
	jr nz, .not_block

	; Found 2×2 block, add penalty of 3
	inc hl
	inc hl
	inc hl

.not_block:
	inc c
	ld a, d  ; max_col = module_count - 1
	cp c
	jr nz, .col_loop

	inc b
	cp b
	jr nz, .row_loop

	ret


; Calculate penalty for dark/light balance (Rule 4)
; Output: hl = penalty
; Destroys: all registers
PenaltyBalance:
	; Count dark modules
	ld de, 0  ; dark_count
	ld b, 0   ; row
.row_loop:
	ld c, 0  ; col
.col_loop:
	push bc
	push de
	call GetModuleValue
	pop de
	pop bc
	or a
	jr z, .light
	inc de  ; Increment dark count
.light:
	inc c
	ld a, [wQRPairCount]
	cp c
	jr nz, .col_loop

	inc b
	ld a, [wQRPairCount]
	cp b
	jr nz, .row_loop

	; de = dark_count
	; Calculate percent = (dark_count * 100) / (module_count * module_count)
	; For V3: 841 total modules
	; Simplified: percent = (dark_count * 100) / total
	;   deviation = abs(percent - 50) / 5
	;   penalty = deviation * 10

	; This is complex for Z80, use simplified approach:
	; If dark_count > 420 (50%), penalty based on excess
	; If dark_count < 420, penalty based on deficit

	ld hl, 420  ; Approx 50% for 29×29 = 841
	ld a, d
	cp h
	jr c, .dark_low
	jr nz, .dark_high
	ld a, e
	cp l
	jr c, .dark_low
	jr z, .balanced

.dark_high:
	; dark_count > 420
	; Calculate (dark_count - 420) / 42 * 10
	ld a, e
	sub l
	ld e, a
	ld a, d
	sbc a, h
	ld d, a
	; de = excess, divide by 42 (approx 5% of 841)
	; Simplified: just use de / 40 * 10 = de / 4
	srl d
	rr e
	srl d
	rr e
	; Multiply by 10
	ld h, d
	ld l, e
	add hl, hl  ; *2
	add hl, de  ; *3
	add hl, hl  ; *6
	add hl, de  ; *7
	add hl, hl  ; *14
	; Close enough approximation
	ret

.dark_low:
	; dark_count < 420
	ld a, l
	sub e
	ld e, a
	ld a, h
	sbc a, d
	ld d, a
	; Similar calculation
	srl d
	rr e
	srl d
	rr e
	ld h, d
	ld l, e
	add hl, hl
	add hl, de
	add hl, hl
	add hl, de
	add hl, hl
	ret

.balanced:
	ld hl, 0
	ret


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


; Choose best mask pattern
; Input: wQRMatrix (unmasked)
; Output:
;   - a: best mask index (0-7)
; Destroys: all registers
ChooseBestMask::
	ld d, 0  ; best_mask = 0
	ld hl, $FFFF  ; best_penalty = MAX
	push hl  ; Save best_penalty on stack
	push de  ; Save best_mask on stack

	ld e, 0  ; current_mask = 0
.test_loop:
	; Test current mask
	ld a, e
	call TestMaskPattern  ; bc = penalty

	; Compare with best_penalty
	pop de  ; de = best_mask (d), stack marker (e)
	pop hl  ; hl = best_penalty

	; If bc < hl, update best
	ld a, b
	cp h
	jr c, .update_best
	jr nz, .not_better
	ld a, c
	cp l
	jr c, .update_best
	jr .not_better

.update_best:
	; New best found
	ld h, b
	ld l, c  ; best_penalty = penalty
	ld a, e
	ld d, a  ; best_mask = current_mask

.not_better:
	push hl  ; Save best_penalty
	push de  ; Save best_mask

	; Next mask
	ld a, e
	inc a
	ld e, a
	cp 8
	jr nz, .test_loop

	; Done testing all masks
	pop de  ; de = best_mask
	pop hl  ; Clean stack

	ld a, d  ; Return best_mask in a
	ret


; Apply mask pattern to matrix
; Input:
;   - a: mask pattern index (0-7)
;   - wQRMatrix: unmasked matrix
; Output:
;   - wQRMatrix: masked matrix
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
ShouldInvertMask:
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
	jr z, .set_carry
	and a
	ret

.mask2:
	; Mask 2: col % 3 == 0
	ld a, c
	call Mod3
	jr z, .set_carry
	and a
	ret

.mask3:
	; Mask 3: (row + col) % 3 == 0
	ld a, b
	add a, c
	call Mod3
	jr z, .set_carry
	and a
	ret

.mask4:
	; Mask 4: (row/2 + col/3) % 2 == 0
	ld a, b
	srl a  ; row / 2
	ld d, a
	ld a, c
	call Div3  ; a = col / 3
	add a, d   ; a = row/2 + col/3
	and $01
	jr z, .set_carry
	and a
	ret

.mask5:
	; Mask 5: (row*col) % 2 + (row*col) % 3 == 0
	call MultiplyBC  ; hl = row * col
	ld a, l
	and $01  ; (row*col) % 2
	ld d, a
	ld a, l
	call Mod3  ; a = (row*col) % 3
	add a, d   ; a = (row*col) % 2 + (row*col) % 3
	jr z, .set_carry
	and a
	ret

.mask6:
	; Mask 6: ((row*col) % 2 + (row*col) % 3) % 2 == 0
	call MultiplyBC  ; hl = row * col
	ld a, l
	and $01  ; (row*col) % 2
	ld d, a
	ld a, l
	call Mod3  ; a = (row*col) % 3
	add a, d   ; a = (row*col) % 2 + (row*col) % 3
	and $01
	jr z, .set_carry
	and a
	ret

.mask7:
	; Mask 7: ((row+col) % 2 + (row*col) % 3) % 2 == 0
	ld a, b
	add a, c
	and $01  ; (row+col) % 2
	ld d, a
	call MultiplyBC  ; hl = row * col
	ld a, l
	call Mod3  ; a = (row*col) % 3
	add a, d   ; a = (row+col) % 2 + (row*col) % 3
	and $01
	jr z, .set_carry
	and a
	ret

.set_carry:
	scf
	ret


; Helper: Calculate a % 3
; Input: a
; Output: a = a % 3
; Destroys: none
Mod3:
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


; Helper: Calculate a / 3
; Input: a
; Output: a = a / 3
; Destroys: de
Div3:
	ld e, 0  ; quotient
.div3_loop:
	sub 3
	jr c, .div3_done
	inc e
	jr .div3_loop
.div3_done:
	ld a, e
	ret


; Helper: Multiply b * c
; Input: b, c
; Output: hl = b * c
; Destroys: de
MultiplyBC:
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


; Write format information
; Input:
;   - a: mask pattern index (0-7)
;   - wQRMatrix: masked matrix
; Output:
;   - wQRMatrix: with format information written
; Destroys: all registers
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

	; Always set dark module at (8, 4*version + 9)
	; For V3: (8, 21)
	call GetModuleCount        ; a = module_count (29 for V3)
	; Calculate: version = (module_count - 17) / 4
	; For V3: (29 - 17) / 4 = 3
	sub 17
	srl a
	srl a                      ; a = version

	; dark_col = 4 * version + 9
	add a, a
	add a, a                   ; a = 4 * version
	add a, 9                   ; a = 4 * version + 9

	ld c, a                    ; c = dark_col
	ld b, 8                    ; b = row 8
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
	; Get bit c from de
	push bc
	push de
	ld a, c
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
; Bit positions:
;   - Bits 0-7: (28, 8), (27, 8), (26, 8), (25, 8), (24, 8), (23, 8), (22, 8), (21, 8)
;   - Bits 8-14: (8, 21), (8, 22), (8, 23), (8, 24), (8, 25), (8, 26), (8, 27), (8, 28)
WriteFormatBitsSecondCopy::
	push de

	; Process bits 0-14
	ld c, 0
.bit_loop:
	; Get bit c from de
	push bc
	push de
	ld a, c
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
	cp 7
	jr z, .bit_6
	cp 8
	jr z, .bit_7
	cp 9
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
	; Bits 8-14: (8, 21+i-8) = (8, 13+i)
	add a, 13
	ld c, a
	ld b, 8
	ret
.bits_0_7:
	; Bits 0-7: (28-i, 8)
	ld c, a
	ld a, 28
	sub c
	ld b, a
	ld c, 8
	ret


; ============================================================
; HELPER FUNCTIONS
; ============================================================

; Set a module in the matrix to dark (1)
; Input:
;   - b: row (0-28)
;   - c: column (0-28)
; Output: wQRMatrix updated
; Destroys: a, de, hl
SetModuleDark::
	call GetModuleAddress
	or [hl]  ; Set bit
	ld [hl], a
	ret


; Set a module in the matrix to light (0)
; Input:
;   - b: row (0-28)
;   - c: column (0-28)
; Output: wQRMatrix updated
; Destroys: a, de, hl
SetModuleLight::
	call GetModuleAddress
	cpl      ; Invert mask
	and [hl] ; Clear bit
	ld [hl], a
	ret


; Get module address and bit mask
; Input:
;   - b: row (0-28)
;   - c: column (0-28)
; Output:
;   - hl: byte address in wQRMatrix
;   - a: bit mask for this module
; Destroys: de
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

	pop hl
	pop de

	; Check timing patterns
	ld a, b
	cp 6
	jr z, .is_reserved_pop  ; row == 6 (horizontal timing)
	ld a, c
	cp 6
	jr z, .is_reserved_pop  ; col == 6 (vertical timing)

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
	jr .is_reserved_pop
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
	jr c, .is_reserved_pop
.not_format_horiz:

	; Vertical format strip: col 8, rows 0-8
	ld a, c
	cp 8
	jr nz, .not_format_vert1
	ld a, b
	cp 9
	jr c, .is_reserved_pop
.not_format_vert1:

	; Top-right format strip: row 8, cols >= (module_count - 8)
	; d still contains module_count - 8 from earlier
	ld a, b
	cp 8
	jr nz, .not_format_tr
	ld a, c
	cp d
	jr nc, .is_reserved_pop
.not_format_tr:

	; Bottom-left format strip: col 8, rows >= (module_count - 8)
	ld a, c
	cp 8
	jr nz, .not_reserved
	ld a, b
	cp d
	jr nc, .is_reserved_pop

.not_reserved:
	pop hl
	pop de
	and a  ; Clear carry
	ret

.is_reserved_pop:
	pop hl
	pop de
	scf    ; Set carry
	ret


; ============================================================
; CONSTANTS
; ============================================================
; (Constants now defined in data/qr/qr_constants.asm - included globally)


; ============================================================
; TEST NOTES
; ============================================================
;
; Testing strategy:
;   1. Test fixed patterns separately:
;      - Verify finder patterns at correct positions
;      - Check timing pattern alternation
;      - Verify alignment pattern shape
;
;   2. Test data placement:
;      - Use known codewords
;      - Verify zigzag pattern
;      - Check that reserved areas are skipped
;
;   3. Test masking:
;      - Apply each mask to test matrix
;      - Verify mask formulas are correct
;      - Check penalty calculation
;
;   4. Visual inspection:
;      - Generate matrix from test fixtures
;      - Print as ASCII art
;      - Compare with Python reference
;      - Scan with QR code reader
;
; ============================================================
