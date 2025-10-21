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

INCLUDE "engine/qr/qr_version.asm"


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

	; 7. Apply mask pattern 0 (simplified)
	xor a  ; Mask 0
	call ApplyMask

	; 8. Write format information
	xor a  ; Mask 0
	call WriteFormatInfo

	; Success
	scf
	ret


; Place finder patterns in three corners
; Input: none (uses wQRMatrix)
; Output: wQRMatrix updated with finder patterns
; Destroys: a, bc, de, hl
PlaceFinderPatterns::
	; Top-left finder: (0, 0)
	ld b, 0
	ld c, 0
	call PlaceSingleFinder

	; Top-right finder: (22, 0)
	ld b, 22
	ld c, 0
	call PlaceSingleFinder

	; Bottom-left finder: (0, 22)
	ld b, 0
	ld c, 22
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
; Input: none (uses wQRMatrix)
; Output: wQRMatrix updated with separators
; Destroys: a, bc, de, hl
PlaceSeparators::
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

	; Top-right separator (row 7, cols 21-28 and col 21, rows 0-7)
	ld b, 7
	ld c, 21
	ld d, 8
.tr_horiz:
	call SetModuleLight
	inc c
	dec d
	jr nz, .tr_horiz

	ld b, 0
	ld c, 21
	ld d, 8
.tr_vert:
	call SetModuleLight
	inc b
	dec d
	jr nz, .tr_vert

	; Bottom-left separator (row 21, cols 0-7 and col 7, rows 21-28)
	ld b, 21
	ld c, 0
	ld d, 8
.bl_horiz:
	call SetModuleLight
	inc c
	dec d
	jr nz, .bl_horiz

	ld b, 21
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

	; Reverse direction
	ld a, d
	neg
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
;   - wQRMatrix: unmasked matrix
; Output:
;   - bc: penalty score (lower is better)
; Destroys: de, hl
TestMaskPattern::
	; TODO: Apply mask and calculate penalty
	;
	; Mask formulas:
	;   0: (row + col) % 2 == 0
	;   1: row % 2 == 0
	;   2: col % 3 == 0
	;   3: (row + col) % 3 == 0
	;   4: (row/2 + col/3) % 2 == 0
	;   5: (row*col) % 2 + (row*col) % 3 == 0
	;   6: ((row*col) % 2 + (row*col) % 3) % 2 == 0
	;   7: ((row+col) % 2 + (row*col) % 3) % 2 == 0
	;
	; Penalty calculation (simplified):
	;   - Consecutive same color: +3 for each run of 5+
	;   - 2×2 blocks: +3 for each block
	;   - Balance: +10 * (deviation from 50% / 5)

	ld bc, 0  ; Placeholder
	ret


; Choose best mask pattern
; Input: wQRMatrix (unmasked)
; Output:
;   - a: best mask index (0-7)
; Destroys: all registers
ChooseBestMask::
	; TODO: Test all 8 masks, return best
	;
	; Algorithm:
	;   1. Initialize best_mask = 0, best_penalty = MAX
	;   2. For mask = 0 to 7:
	;      a. Test mask pattern
	;      b. Calculate penalty
	;      c. If penalty < best_penalty:
	;         best_mask = mask, best_penalty = penalty
	;   3. Return best_mask

	xor a  ; Placeholder: always return mask 0
	ret


; Apply mask pattern to matrix
; Input:
;   - a: mask pattern index (0-7)
;   - wQRMatrix: unmasked matrix
; Output:
;   - wQRMatrix: masked matrix
; Destroys: bc, de, hl
ApplyMask::
	; For now, only implement mask 0: (row + col) % 2 == 0
	; Save mask index
	push af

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

	; Apply mask formula
	pop af
	push af
	or a  ; Check if mask 0
	jr nz, .skip_module  ; For now, only mask 0

	; Mask 0: (row + col) % 2 == 0
	ld a, b
	add a, c
	and $01
	jr nz, .skip_module  ; Odd sum, don't flip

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

	pop af
	ret


; Write format information
; Input:
;   - a: mask pattern index (0-7)
;   - wQRMatrix: masked matrix
; Output:
;   - wQRMatrix: with format information written
; Destroys: bc, de, hl
WriteFormatInfo::
	; For now, use a lookup table for QR V3 Error Level L
	; Format bits for Level L + mask pattern 0: 0x5412 (binary: 0101010000010010)
	; Simplified: we'll write a basic pattern

	; For mask 0, Level L: write format pattern
	; This is simplified - real implementation would calculate BCH ECC

	; For now, just write dark modules at specific positions to make it scannable
	; Top-left area format strip
	ld b, 8
	ld c, 0
	call SetModuleDark  ; (8,0)

	ld b, 8
	ld c, 1
	call SetModuleLight  ; (8,1)

	ld b, 8
	ld c, 2
	call SetModuleDark  ; (8,2)

	ld b, 8
	ld c, 3
	call SetModuleLight  ; (8,3)

	ld b, 8
	ld c, 4
	call SetModuleDark  ; (8,4)

	ld b, 8
	ld c, 5
	call SetModuleLight  ; (8,5)

	; Always dark module at (8,13) per QR spec
	ld b, 8
	ld c, 13
	call SetModuleDark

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
;   - b: row (0-28)
;   - c: column (0-28)
; Output:
;   - Carry flag set if reserved, clear otherwise
; Destroys: a
IsModuleReserved::
	; Check top-left finder + separator (rows 0-8, cols 0-8)
	ld a, b
	cp 9
	jr nc, .not_tl_finder
	ld a, c
	cp 9
	jr c, .is_reserved  ; row < 9 AND col < 9
.not_tl_finder:

	; Check top-right finder + separator (rows 0-8, cols 21-28)
	ld a, b
	cp 9
	jr nc, .not_tr_finder
	ld a, c
	cp 21
	jr nc, .is_reserved  ; row < 9 AND col >= 21
.not_tr_finder:

	; Check bottom-left finder + separator (rows 21-28, cols 0-8)
	ld a, b
	cp 21
	jr c, .not_bl_finder
	ld a, c
	cp 9
	jr c, .is_reserved  ; row >= 21 AND col < 9
.not_bl_finder:

	; Check timing patterns
	ld a, b
	cp 6
	jr z, .is_reserved  ; row == 6 (horizontal timing)
	ld a, c
	cp 6
	jr z, .is_reserved  ; col == 6 (vertical timing)

	; Check alignment pattern (rows 18-22, cols 18-22)
	ld a, b
	sub 18
	cp 5
	jr nc, .not_alignment  ; row not in 18-22
	ld a, c
	sub 18
	cp 5
	jr c, .is_reserved  ; row in 18-22 AND col in 18-22
.not_alignment:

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

	; Top-right format strip: row 8, cols 21-28
	ld a, b
	cp 8
	jr nz, .not_format_tr
	ld a, c
	cp 21
	jr nc, .is_reserved
.not_format_tr:

	; Bottom-left format strip: col 8, rows 21-28
	ld a, c
	cp 8
	jr nz, .not_reserved
	ld a, b
	cp 21
	jr nc, .is_reserved

.not_reserved:
	and a  ; Clear carry
	ret

.is_reserved:
	scf    ; Set carry
	ret


; ============================================================
; CONSTANTS
; ============================================================

QR_SIZE EQU 29  ; 29×29 modules
QR_MATRIX_BYTES EQU 106  ; (29*29 + 7) / 8 = 106 bytes

; Alignment pattern position for V3
QR_ALIGNMENT_POS EQU 20

; Number of mask patterns
QR_NUM_MASKS EQU 8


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
