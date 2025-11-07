SECTION "QR Matrix Generator", ROMX

; QR Code Generator - Matrix Generation
; ======================================
;
; Generates the 29x29 QR code module matrix from codewords
;
; This is the most complex component, involving:
;   1. Fixed pattern placement (finder, timing, alignment)
;   2. Data module placement (zigzag from bottom-right)
;   3. Mask testing (8 patterns)
;   4. Format information encoding
;
; QR Code V3 Layout:
;   - Size: 29x29 modules
;   - Finder patterns: 3 (corners)
;   - Alignment patterns: 1 (at position 20,20)
;   - Timing patterns: 2 (row 6, column 6)
;   - Data area: Remaining modules (after fixed patterns)


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Generate complete QR code matrix
; Input:
;   - wQRCodewords: 70 bytes (44 data + 26 ECC)
; Output:
;   - wQRMatrix: 106 bytes (29x29 bits packed into bytes)
;   - Carry flag set on success
; Destroys: all registers
GenerateQRMatrix::
	qr_breadcrumb $AA, $c500

	; INSTRUMENTATION: Initialize GetModuleAddress call counter (moved to HRAM)
	push af
	xor a
	ldh [$FF80], a  ; Clear call counter
	ldh [$FF81], a  ; Clear invalid coords flag
	ldh [$FF84], a  ; Clear out-of-bounds address flag
	pop af

	; 0. Load current version descriptor (Phase 2.5)
	call LoadCurrentVersion

	; 1. Initialize matrix to all light (0) - use descriptor matrix_bytes
	ld a, QR_VERSION_FIELD_MATRIX_BYTES
	call GetVersionWord  ; bc = matrix_bytes (GetVersionWord destroys HL, so don't use push/pop)

	; Reload HL with wQRMatrix address (since GetVersionWord destroyed it)
	ld hl, wQRMatrix

	; INSTRUMENTATION: Save HL before clear loop
	push af
	ld a, h
	ld [$c520], a
	ld a, l
	ld [$c521], a
	pop af

	; CRITICAL FIX: The clear loop was overwriting 'a' during the loop check!
	; Save the value to write (0x00) in 'd', and use 'a' only for the loop condition
	ld d, 0              ; d = value to write (0)
.clear_loop:
	ld a, d
	ld [hli], a
	dec bc
	ld a, b
	or c
	jr nz, .clear_loop

	; INSTRUMENTATION: Check first few bytes of matrix after clear
	push hl
	push af
	ld hl, wQRMatrix
	ld a, [hli]
	ld [$c522], a  ; First byte
	ld a, [hli]
	ld [$c523], a  ; Second byte
	pop af
	pop hl

	; INSTRUMENTATION: Mark after clear loop
	push af
	ld a, $BB
	ld [$c505], a
	pop af

	; 2. Place finder patterns (3 corners)
	call PlaceFinderPatterns
	; INSTRUMENTATION
	push af
	ld a, $C1
	ld [$c506], a
	pop af

	; 3. Place separators around finders
	call PlaceSeparators
	; INSTRUMENTATION
	push af
	ld a, $C2
	ld [$c507], a
	pop af

	; 4. Place timing patterns (row 6, col 6)
	call PlaceTimingPatterns
	; INSTRUMENTATION
	push af
	ld a, $C3
	ld [$c508], a
	pop af

	; 5. Place alignment pattern (20, 20)
	call PlaceAlignmentPattern
	; INSTRUMENTATION
	push af
	ld a, $C4
	ld [$c509], a
	pop af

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
	; INSTRUMENTATION
	push af
	ld a, $C5
	ld [$c50A], a
	pop af

	; INSTRUMENTATION: Save first 16 bytes of unmasked matrix to $C600-$C60F
	push bc
	push de
	push hl
	ld hl, wQRMatrix
	ld de, $C600
	ld bc, 16
	call QRMemcpy
	pop hl
	pop de
	pop bc

	; 7. Apply fixed mask pattern (performance-optimized: no penalty scoring)
	ld a, 0                           ; Use fixed mask 0 (checkerboard - best for DMG)
	call ApplyFixedMask               ; Apply mask, returns validated mask index in a
	; INSTRUMENTATION: Save selected mask for debugging
	ld [$c5FB], a  ; Store selected mask index (0 or 1)
	; INSTRUMENTATION: Check if we returned
	push af
	ld a, $CA
	ld [$c5FA], a  ; Returned from ApplyFixedMask
	pop af
	push af              ; Save for format info
	; INSTRUMENTATION
	push af
	ld a, $C6
	ld [$c50B], a
	pop af

	; 8. Write format information
	pop af               ; Restore best mask
	call WriteFormatInfo
	; INSTRUMENTATION
	push af
	ld a, $C7
	ld [$c50C], a
	pop af

	; Success
	scf
	ret


; Place finder patterns in three corners
; Input: none (uses wQRMatrix and descriptor)
; Output: wQRMatrix updated with finder patterns
; Destroys: a, bc, de, hl
PlaceFinderPatterns::
	; DEBUG: Entry breadcrumb
	ld a, $B0
	ld [$c530], a

	; Get module_count from descriptor
	call GetModuleCount  ; a = module_count
	ld [wQRBitPosition], a  ; Save module_count to scratch RAM (PlaceSingleFinder destroys d/e!)

	; Top-left finder: (row=0, col=0)
	ld b, 0
	ld c, 0
	call PlaceSingleFinder

	; Top-right finder: (row=0, col=module_count-7)
	; For V3: (0, 22) - top row, rightmost columns
	ld a, $B1            ; DEBUG: Breadcrumb before top-right
	ld [$c531], a
	ld b, 0              ; row = 0 (top)
	ld a, [wQRBitPosition]  ; Restore module_count from scratch RAM
	sub 7
	ld c, a              ; col = module_count - 7 = 22
	call PlaceSingleFinder
	ld a, $B2            ; DEBUG: Breadcrumb after top-right
	ld [$c532], a

	; Bottom-left finder: (row=module_count-7, col=0)
	; For V3: (22, 0) - bottom rows, leftmost column
	ld a, $B3            ; DEBUG: Breadcrumb before bottom-left
	ld [$c533], a
	ld a, [wQRBitPosition]  ; Restore module_count from scratch RAM
	sub 7
	ld b, a              ; row = module_count - 7 = 22
	ld c, 0              ; col = 0 (left)
	call PlaceSingleFinder
	ld a, $B4            ; DEBUG: Breadcrumb after bottom-left
	ld [$c534], a

	ret


; Place a single 7x7 finder pattern
; Input:
;   - b: top-left row
;   - c: top-left column
; Output: wQRMatrix updated
; Destroys: a, de, hl
PlaceSingleFinder:
	; Save starting position to WRAM (avoids stack corruption)
	ld a, b
	ld [wQRTempRow], a
	ld a, c
	ld [wQRTempCol], a

	; Draw outer 7x7 border (all dark)
	; Top row (row 0, cols 0-6)
	ld d, 7  ; Counter
.top_row:
	call SetModuleDark
	inc c
	dec d
	jr nz, .top_row

	; Reset to start position for bottom row
	ld a, [wQRTempRow]
	add a, 6  ; Bottom row
	ld b, a
	ld a, [wQRTempCol]
	ld c, a
	ld d, 7
.bottom_row:
	call SetModuleDark
	inc c
	dec d
	jr nz, .bottom_row

	; Left column (rows 0-6, col 0)
	ld a, [wQRTempRow]
	ld b, a
	ld a, [wQRTempCol]
	ld c, a
	ld d, 7
.left_col:
	call SetModuleDark
	inc b
	dec d
	jr nz, .left_col

	; Right column (rows 0-6, col 6)
	ld a, [wQRTempRow]
	ld b, a
	ld a, [wQRTempCol]
	add a, 6
	ld c, a
	ld d, 7
.right_col:
	call SetModuleDark
	inc b
	dec d
	jr nz, .right_col

	; Fill inner 5x5 area with light (rows 1-5, cols 1-5)
	ld a, [wQRTempRow]
	inc a  ; Start at row 1
	ld b, a
	ld a, [wQRTempCol]
	inc a  ; Start at col 1
	ld c, a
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

	; Fill center 3x3 with dark (rows 2-4, cols 2-4)
	ld a, [wQRTempRow]
	add a, 2
	ld b, a
	ld a, [wQRTempCol]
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
	; DEBUG: Entry breadcrumb
	ld a, $C0
	ld [$c531], a

	; Calculate timing pattern length: module_count - 16
	; For V3: 29 - 16 = 13
	; For V5: 37 - 16 = 21
	; For V11: 61 - 16 = 45
	call GetModuleCount  ; a = module_count
	sub 16               ; a = timing_length
	ld d, a              ; d = timing_length

	; Horizontal timing pattern: row 6, columns 8 to (8 + timing_length - 1)
	; Alternates: dark (even col), light (odd col)
	ld b, 6
	ld c, 8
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

	; Recalculate timing length for vertical pattern
	call GetModuleCount  ; a = module_count
	sub 16               ; a = timing_length
	ld d, a              ; d = timing_length

	; Vertical timing pattern: column 6, rows 8 to (8 + timing_length - 1)
	ld b, 8
	ld c, 6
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
	; DEBUG: Entry breadcrumb
	ld a, $C5
	ld [$c532], a

	; Get alignment pattern position from descriptor
	call GetAlignmentTablePtr  ; hl = alignment table
	ld a, [hli]                ; a = count
	or a
	jr z, .no_alignment        ; If count == 0, no alignment pattern (no stack operations yet)

	; Count > 0, we will draw the pattern
	ld a, [hl]                 ; a = center position (20 for V3)

	; Alignment pattern is 5x5 centered at (a, a)
	; So top-left is at (a-2, a-2)
	sub 2
	ld b, a                    ; b = top-left row
	ld c, a                    ; c = top-left col

	; Draw outer 5x5 border (all dark)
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

	; Fill inner 3x3 with light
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
	; No push was done, so no pop needed - just return
	ret

; ============================================================
; HELPER FUNCTIONS
; ============================================================

SetModuleDark::
	push de
	call GetModuleAddress
	or [hl]  ; Set bit
	ld [hl], a
	pop de
	ret


; Set a module in the matrix to light (0)
; Input:
;   - b: row (0-28)
;   - c: column (0-28)
; Output: wQRMatrix updated
; Destroys: a, hl
SetModuleLight::
	push de
	call GetModuleAddress
	cpl      ; Invert mask
	and [hl] ; Clear bit
	ld [hl], a
	pop de
	ret



; ============================================================
; CONSTANTS
; ============================================================
; (Constants now defined in data/qr/qr_constants.asm - included globally)
