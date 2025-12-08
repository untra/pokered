; SECTION "QR Matrix Generator", ROMX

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
;   - wQRCodewords: 70 bytes (55 data + 15 ECC)
; Output:
;   - wQRMatrix: 106 bytes (29x29 bits packed into bytes)
;   - Carry flag set on success
; Destroys: all registers
GenerateQRMatrix::
	; 0. Ensure the current version descriptor pointer is valid
	; This protects against startup paths that skipped LoadCurrentVersion
	call EnsureQRVersionLoaded

	; CRITICAL DEBUG: Mark entry to GenerateQRMatrix
	ld a, $DE
	ld [$D010], a  ; Marker: entered GenerateQRMatrix

	; 1. Initialize matrix to all light (0) - use descriptor matrix_bytes
	ld c, QR_VERSION_FIELD_MATRIX_BYTES
	call GetVersionWord_Impl  ; bc = matrix_bytes - direct call since we're in QR bank

	; CRITICAL DEBUG: Mark return from GetVersionWord
	push af
	ld a, $AD
	ld [$D011], a  ; Marker: GetVersionWord returned
	pop af

	; CRITICAL DEBUG: Capture matrix_bytes value returned by GetVersionWord
	push af
	ld a, b
	ld [$C790], a  ; High byte of matrix_bytes
	ld a, c
	ld [$C791], a  ; Low byte of matrix_bytes (should be 106 = 0x6A for V3)
	pop af

	; Reload HL with wQRMatrix address (since GetVersionWord destroyed it)
	ld hl, wQRMatrix

	; CRITICAL DEBUG: Capture wQRMatrix starting address
	push af
	ld a, h
	ld [$C792], a  ; High byte of wQRMatrix address
	ld a, l
	ld [$C793], a  ; Low byte of wQRMatrix address (should be 0x86)
	pop af

	; CRITICAL DEBUG: Capture HL IMMEDIATELY before clear loop
	; Use 0xD000+ which is OUTSIDE all QR buffers
	push af
	ld a, h
	ld [$D000], a  ; HL before loop (high byte)
	ld a, l
	ld [$D001], a  ; HL before loop (low byte)
	ld a, b
	ld [$D002], a  ; BC before loop (high byte)
	ld a, c
	ld [$D003], a  ; BC before loop (low byte)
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

	; CRITICAL DEBUG: Capture HL AFTER clear loop
	push af
	ld a, h
	ld [$D004], a  ; HL after loop (high byte)
	ld a, l
	ld [$D005], a  ; HL after loop (low byte)
	pop af

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_CaptureMatrixAfterClear
ENDC

	; Preload module count so helper routines (GetModuleAddress/IsModuleReserved)
	; have valid bounds during finder/timing/alignment placement.
	call GetModuleCount
	ld [wQRModuleCount], a
	ld [wQRCachedModuleCount], a

IF QR_DEBUG_STOP_AFTER_PHASE == 1
	jp .debug_display_and_stop
ENDC

	; DEBUG: Mark after clear loop
	ld a, $21
	ld [$D020], a

	; 2. Place finder patterns (3 corners)
	call PlaceFinderPatterns

	; DEBUG: Mark after PlaceFinderPatterns (step 2)
	ld a, $22
	ld [$D021], a

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_CaptureMatrixAfterFinders
ENDC

IF QR_DEBUG_STOP_AFTER_PHASE == 2
	jp .debug_display_and_stop
ENDC

	; 3. Place separators around finders
	call PlaceSeparators

	; DEBUG: Mark after PlaceSeparators (step 3)
	ld a, $23
	ld [$D022], a

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_MarkPhaseAfterSeparators
ENDC

IF QR_DEBUG_STOP_AFTER_PHASE == 3
	jp .debug_display_and_stop
ENDC

	; 4. Place timing patterns (row 6, col 6)
	call PlaceTimingPatterns

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_MarkPhaseAfterTiming
ENDC

IF QR_DEBUG_STOP_AFTER_PHASE == 4
	jp .debug_display_and_stop
ENDC

	; DEBUG: Mark after PlaceTimingPatterns (step 4)
	ld a, $24
	ld [$D023], a

	; 5. Place alignment pattern (22, 22 for V3)
	call PlaceAlignmentPattern

	; DEBUG: Mark after PlaceAlignmentPattern (step 5)
	ld a, $25
	ld [$D024], a

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_CaptureMatrixAfterAlignment
ENDC

IF QR_DEBUG_STOP_AFTER_PHASE == 5
	jp .debug_display_and_stop
ENDC

	; DEBUG: Mark before step 6
	ld a, $26
	ld [$D025], a

	; 6. Place data/ECC modules in zigzag pattern
	; Store total_codewords in dedicated variable for PlaceDataModules
	call GetTotalCodewords  ; bc = total_codewords
	ld a, c
	ld [wQRTotalCodewords], a    ; Store for PlaceDataModules (CRITICAL: dedicated variable!)

	; DEBUG: Capture wQRTotalCodewords immediately after setting
	ld [$D0FF], a  ; Store at $D0FF (should be 70 for V3)

	; Store module_count for later use in wQRModuleCount and wQRCachedModuleCount
	; DEBUG: Capture descriptor pointer IMMEDIATELY before calling GetModuleCount
	push af
IF QR_ENABLE_DEBUG_BUFFER
	ld a, $BE
	ld [wQRDebugInstrumentationMarker], a

	; Capture the CURRENT value of wCurrentQRVersionPtr (not what it was at LoadCurrentVersion)
	ld a, [wCurrentQRVersionPtr]
	ld [wQRDebugDescriptorPtr], a
	ld a, [wCurrentQRVersionPtr + 1]
	ld [wQRDebugDescriptorPtr + 1], a

	; Sequence marker: PlaceDataModules instrumentation scheduled
	ld a, $01
	ld [wQRDebugSequenceStart], a
ENDC

	; Also capture what's at the beginning of wQRMatrix (in case it's corrupted)
	ld hl, wQRMatrix
	ld a, [hl]
	ld [$C750], a  ; First byte of matrix before GetModuleCount
	pop af

	call GetModuleCount     ; a = module_count
	; DEBUG: Capture module count returned by GetModuleCount
	ld [$C7F0], a
	ld [wQRModuleCount], a  ; Store for ApplyMask and bounds checking
	ld [wQRCachedModuleCount], a  ; Store cached copy for PlaceDataModules zigzag loop

	; DEBUG: Verify write succeeded immediately
	push af
	ld a, [wQRCachedModuleCount]
	ld [$D120], a  ; Should be 29
	pop af

IF QR_ENABLE_DEBUG_BUFFER
	; DEBUG: Capture wQRPairCount right after setting
	ld [wQRDebugPairCountAfterSet], a
ENDC

	; DEBUG: Also capture what GetModuleCount actually read from the descriptor
	push hl
	push af
	; Manually reproduce what GetVersionByte does
	push bc
	push de
	ld c, 1  ; QR_VERSION_FIELD_MODULE_COUNT offset
	ldh a, [hLoadedROMBank]
	ld d, a
	ld a, [wCurrentQRVersionBank]
	ldh [hLoadedROMBank], a
	ld [rROMB], a
	ld a, [wCurrentQRVersionPtr]
	ld l, a
	ld a, [wCurrentQRVersionPtr + 1]
	ld h, a
	ld b, 0
	add hl, bc
	ld a, [hl]  ; This is what we read from descriptor[1]
	ld [$C751], a  ; Store the raw byte read
	ld a, d
	ldh [hLoadedROMBank], a
	ld [rROMB], a
	pop de
	pop bc
	pop af
	pop hl

	; Clear the byte index tracker
	xor a
	ld [wQRBitPosition], a
	ld [wQRRowBuffer], a

IF QR_ENABLE_DEBUG_BUFFER
	; DEBUG: Capture wQRModuleCount right before PlaceDataModules
	push af
	ld a, [wQRModuleCount]
	ld [wQRDebugPairCountBeforeCall], a

	; DEBUG: Capture wQRCharCount before PlaceDataModules
	ld a, [wQRCharCount]
	ld [$D100], a  ; Store wQRCharCount at fixed debug address
	pop af

	; DEBUG: Verify wQRCachedModuleCount before PlaceDataModules call
	push af
	ld a, [wQRCachedModuleCount]
	ld [$D121], a  ; Should still be 29
	pop af
ENDC

	call PlaceDataModules

	; DEBUG: Mark after PlaceDataModules (step 6 complete)
	ld a, $60
	ld [$D026], a

	; DEBUG: Capture wQRCharCount after PlaceDataModules
	push af
	ld a, [wQRCharCount]
	ld [$D101], a  ; Store wQRCharCount after PlaceDataModules
	; Also capture wQRByteIndex to see how many bytes were consumed
	ld a, [wQRByteIndex]
	ld [$D102], a  ; Store wQRByteIndex (should be 69 if all bytes used)
	pop af

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_CaptureMatrixAfterDataPlacement
ENDC

IF QR_DEBUG_STOP_AFTER_PHASE == 6
	jp .debug_display_and_stop
ENDC

	; DEBUG: Mark before step 7 (masking)
	ld a, $70
	ld [$D027], a

	; 7. Apply mask pattern 0 (checkerboard)
	ld a, 0                          ; Use mask 0: (row + col) % 2 == 0
	call ApplyFixedMask              ; Apply mask, returns validated mask index in a

	push af                          ; Save mask for format info BEFORE debug marker clobbers a

	; DEBUG: Mark after ApplyFixedMask (step 7 complete)
	ld a, $77
	ld [$D028], a

IF QR_DEBUG_STOP_AFTER_PHASE == 7
	pop af  ; Clean stack before jump
	jp .debug_display_and_stop
ENDC

	; 7.5. Refresh finder/separator patterns AFTER masking
	; This fixes any stray writes from data placement and prevents mask corruption
	call PlaceFinderPatterns
	; DEBUG: Mark after PlaceFinderPatterns
	ld a, $71
	ld [$D015], a
	call PlaceSeparators
	; DEBUG: Mark after PlaceSeparators
	ld a, $72
	ld [$D016], a

	; 8. Write format information
	pop af                           ; Restore best mask
	call WriteFormatInfo
	; DEBUG: Mark after WriteFormatInfo
	ld a, $80
	ld [$D017], a

IF QR_DEBUG_STOP_AFTER_PHASE == 8
	jp .debug_display_and_stop
ENDC

	; DEBUG: Mark just before scf/ret
	ld a, $FF
	ld [$D018], a

	; Success
	scf
	ret

.debug_display_and_stop:
	; Debug mode: display current matrix state and stop
	; Convert matrix to tiles
	call ConvertToTiles
	; Display QR code on screen
	call DisplayQRCode
	; Infinite loop - user can inspect the display
.debug_loop:
	halt
	jr .debug_loop


; Place finder patterns in three corners
; Input: none (uses wQRMatrix and descriptor)
; Output: wQRMatrix updated with finder patterns
; Destroys: a, bc, de, hl
PlaceFinderPatterns::
	; Get module_count from descriptor
	call GetModuleCount  ; a = module_count
	ld [wQRBitPosition], a  ; Save module_count to scratch RAM (PlaceSingleFinder destroys d/e!)

	; Top-left finder: (row=0, col=0)
	ld b, 0
	ld c, 0
	call PlaceSingleFinder

	; Top-right finder: (row=0, col=module_count-7)
	; For V3: (0, 22) - top row, rightmost columns
	ld b, 0              ; row = 0 (top)
	ld a, [wQRBitPosition]  ; Restore module_count from scratch RAM
	sub 7
	ld c, a              ; col = module_count - 7 = 22
	call PlaceSingleFinder

	; Bottom-left finder: (row=module_count-7, col=0)
	; For V3: (22, 0) - bottom rows, leftmost column
	ld a, [wQRBitPosition]  ; Restore module_count from scratch RAM
	sub 7
	ld b, a              ; row = module_count - 7 = 22
	ld c, 0              ; col = 0 (left)
	call PlaceSingleFinder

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
	ld d, 7  ; length
	ld e, 1  ; dark
	call DrawHorizontalLine

	; Reset to start position for bottom row
	ld a, [wQRTempRow]
	add a, 6  ; Bottom row
	ld b, a
	ld a, [wQRTempCol]
	ld c, a
	ld d, 7  ; length
	ld e, 1  ; dark
	call DrawHorizontalLine

	; Left column (rows 0-6, col 0)
	ld a, [wQRTempRow]
	ld b, a
	ld a, [wQRTempCol]
	ld c, a
	ld d, 7  ; length
	ld e, 1  ; dark
	call DrawVerticalLine

	; Right column (rows 0-6, col 6)
	ld a, [wQRTempRow]
	ld b, a
	ld a, [wQRTempCol]
	add a, 6
	ld c, a
	ld d, 7  ; length
	ld e, 1  ; dark
	call DrawVerticalLine

	; Fill inner 5x5 area with light (rows 1-5, cols 1-5)
	ld a, [wQRTempRow]
	inc a  ; Start at row 1
	ld b, a
	ld a, [wQRTempCol]
	inc a  ; Start at col 1
	ld [wQRTempBank], a  ; FIX: Store starting column in dedicated temp (not wQRTempRow+1!)
	; Draw 5 horizontal lines of 5 light modules each
	push bc  ; Save starting row
	ld e, 0  ; light
.inner_row_loop:
	ld a, [wQRTempBank]  ; FIX: Reload starting column from dedicated temp
	ld c, a
	ld d, 5  ; 5 cols per row
	call DrawHorizontalLine
	inc b    ; Next row
	ld a, b
	ld c, a  ; Temporarily store row
	ld a, [wQRTempRow]
	add a, 6  ; End row = start + 6 (1 past the 5 rows)
	cp c     ; Compare with current row
	jr nz, .inner_row_loop
	pop bc   ; Restore registers

	; Fill center 3x3 with dark (rows 2-4, cols 2-4)
	ld a, [wQRTempRow]
	add a, 2
	ld b, a
	ld a, [wQRTempCol]
	add a, 2
	ld [wQRTempBank], a  ; FIX: Store starting column in dedicated temp (not wQRTempRow+1!)
	; Draw 3 horizontal lines of 3 dark modules each
	push bc  ; Save starting row
	ld e, 1  ; dark
.center_row_loop:
	ld a, [wQRTempBank]  ; FIX: Reload starting column from dedicated temp
	ld c, a
	ld d, 3  ; 3 cols per row
	call DrawHorizontalLine
	inc b    ; Next row
	ld a, b
	ld c, a  ; Temporarily store row
	ld a, [wQRTempRow]
	add a, 5  ; End row = start + 5 (rows 2-4 is 3 rows)
	cp c     ; Compare with current row
	jr nz, .center_row_loop
	pop bc   ; Restore registers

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
	ld d, 8  ; length
	ld e, 0  ; light
	call DrawHorizontalLine

	ld b, 0
	ld c, 7
	ld d, 8  ; length
	ld e, 0  ; light
	call DrawVerticalLine

	; Top-right separator (row 7, cols (module_count - 8) to (module_count - 1))
	pop af               ; a = module_count
	push af
	sub 8
	ld [wQRTempRow], a   ; temp storage for module_count - 8
	ld b, 7
	ld c, a              ; col = module_count - 8
	ld d, 8  ; length
	ld e, 0  ; light
	call DrawHorizontalLine

	ld b, 0
	ld a, [wQRTempRow]
	ld c, a              ; col = module_count - 8
	ld d, 8  ; length
	ld e, 0  ; light
	call DrawVerticalLine

	; Bottom-left separator (row (module_count - 8), cols 0-7)
	pop af               ; a = module_count
	sub 8
	ld [wQRTempRow], a   ; temp storage for module_count - 8
	ld b, a              ; row = module_count - 8
	ld c, 0
	ld d, 8  ; length
	ld e, 0  ; light
	call DrawHorizontalLine

	ld a, [wQRTempRow]
	ld b, a              ; row = module_count - 8
	ld c, 7
	ld d, 8  ; length
	ld e, 0  ; light
	call DrawVerticalLine

	ret


; Place timing patterns
; Input: none (uses wQRMatrix)
; Output: wQRMatrix updated with timing patterns
; Destroys: a, bc, hl
PlaceTimingPatterns::
	; Calculate timing pattern length: module_count - 16 (13 for V3)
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


; Place alignment patterns using descriptor table
; For V3 (1 center): draws 1 pattern
; For V5+ (2+ centers): draws patterns at all (row,col) combos except finder overlap
; Input: none (uses wQRMatrix and descriptor)
; Output: wQRMatrix updated with alignment patterns
; Destroys: a, bc, de, hl
PlaceAlignmentPattern::
	; Get alignment table pointer and count
	call GetAlignmentTablePtr  ; hl = alignment table
	ld a, [hli]                ; a = count
	or a
	ret z                      ; If count == 0, no alignment patterns

	; Save count and table base+1 (pointing to first center)
	ld [wQRAlignCount], a      ; Store center count
	ld a, l
	ld [wQRAlignTableLo], a    ; Store table pointer (after count byte)
	ld a, h
	ld [wQRAlignTableHi], a

	; Outer loop: iterate row centers (index i)
	xor a
	ld [wQRAlignRowIdx], a     ; i = 0

.outer_loop:
	; Inner loop: iterate column centers (index j)
	xor a
	ld [wQRAlignColIdx], a     ; j = 0

.inner_loop:
	; Get row center: table[i]
	ld a, [wQRAlignTableLo]
	ld l, a
	ld a, [wQRAlignTableHi]
	ld h, a
	ld a, [wQRAlignRowIdx]
	add a, l
	ld l, a
	jr nc, .no_carry1
	inc h
.no_carry1:
	ld a, [hl]                 ; a = row center
	ld b, a                    ; b = row center

	; Get col center: table[j]
	ld a, [wQRAlignTableLo]
	ld l, a
	ld a, [wQRAlignTableHi]
	ld h, a
	ld a, [wQRAlignColIdx]
	add a, l
	ld l, a
	jr nc, .no_carry2
	inc h
.no_carry2:
	ld a, [hl]                 ; a = col center
	ld c, a                    ; c = col center

	; Skip if pattern overlaps ANY of the 3 finder patterns
	; 1. Top-Left Finder: row < 9 AND col < 9
	ld a, b
	cp 9
	jr nc, .check_bl_finder    ; row >= 9, check bottom-left
	ld a, c
	cp 9
	jr c, .skip_pattern        ; row < 9 AND col < 9 (TL) -> skip

	; 2. Top-Right Finder: row < 9 AND col >= module_count - 9
	; (We know row < 9 here because we didn't jump to .check_bl_finder)
	ld a, [wQRModuleCount]
	sub 9
	cp c
	jr z, .skip_pattern       ; col == limit
	jr c, .skip_pattern       ; col > limit (TR) -> skip
	jp .not_finder_overlap    ; row < 9 but not TL or TR -> safe

.check_bl_finder:
	; 3. Bottom-Left Finder: row >= module_count - 9 AND col < 9
	ld a, [wQRModuleCount]
	sub 9
	cp b
	jr z, .check_bl_col       ; row == limit
	jr nc, .not_finder_overlap; row < limit -> safe
.check_bl_col:
	ld a, c
	cp 9
	jr c, .skip_pattern       ; BL -> skip

.not_finder_overlap:
	; Draw alignment pattern at (b, c)
	call DrawSingleAlignmentPattern

.skip_pattern:
	; Increment j, check if done
	ld a, [wQRAlignColIdx]
	inc a
	ld [wQRAlignColIdx], a
	ld b, a
	ld a, [wQRAlignCount]
	cp b
	jr nz, .inner_loop         ; j < count, continue inner

	; Increment i, check if done
	ld a, [wQRAlignRowIdx]
	inc a
	ld [wQRAlignRowIdx], a
	ld b, a
	ld a, [wQRAlignCount]
	cp b
	jr nz, .outer_loop         ; i < count, continue outer

	ret

; Draw a single 5x5 alignment pattern centered at (b, c)
; Input: b = row center, c = col center
; Output: wQRMatrix updated
; Destroys: a, de, hl (preserves bc on return)
DrawSingleAlignmentPattern:
	; Save center coordinates
	push bc

	; Convert center to top-left corner
	ld a, b
	sub 2
	ld b, a                    ; b = top-left row
	ld a, c
	sub 2
	ld c, a                    ; c = top-left col

	; Draw outer 5x5 border (all dark)
	; Top row
	push bc
	ld d, 5  ; length
	ld e, 1  ; dark
	call DrawHorizontalLine

	; Bottom row
	pop bc
	push bc
	ld a, b
	add a, 4  ; bottom row = top + 4
	ld b, a
	ld d, 5  ; length
	ld e, 1  ; dark
	call DrawHorizontalLine

	; Left column
	pop bc
	push bc
	ld d, 5  ; length
	ld e, 1  ; dark
	call DrawVerticalLine

	; Right column
	pop bc
	push bc
	ld a, c
	add a, 4  ; right col = left + 4
	ld c, a
	ld d, 5  ; length
	ld e, 1  ; dark
	call DrawVerticalLine

	; Fill inner 3x3 with light
	pop bc
	push bc
	inc b  ; row + 1
	inc c  ; col + 1
	ld a, c
	ld [wQRTempBank], a  ; Save starting column
	ld a, b
	ld [wQRTempRow], a   ; Save starting row for loop comparison
	ld e, 0  ; light
.inner_row_loop:
	ld a, [wQRTempBank]  ; Reload starting column
	ld c, a
	ld d, 3  ; 3 cols per row
	call DrawHorizontalLine
	inc b    ; Next row
	ld a, [wQRTempRow]
	add a, 3             ; End row = start + 3
	cp b                 ; Compare with current row
	jr nz, .inner_row_loop

	; Set center dark (center row, center col)
	pop bc
	inc b  ; row + 2
	inc b
	inc c  ; col + 2
	inc c
	call SetModuleDark

	; Restore and return
	pop bc
	ret

; ============================================================
; HELPER FUNCTIONS
; ============================================================

; Set a module in the matrix to dark (1)
; Input:
;   - b: row (0-28)
;   - c: column (0-28)
; Output: wQRMatrix updated
; Destroys: a, hl
; Note: Callers (PlaceDataModules, ApplyFixedMask) must check IsModuleReserved first
SetModuleDark::
IF QR_ENABLE_DEBUG_BUFFER
	call Debug_SetModuleDark
ENDC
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
; Note: Callers (PlaceDataModules, ApplyFixedMask) must check IsModuleReserved first
SetModuleLight::
IF QR_ENABLE_DEBUG_BUFFER
	call Debug_SetModuleLight
ENDC
	push de
	call GetModuleAddress
	cpl      ; Invert mask
	and [hl] ; Clear bit
	ld [hl], a
	pop de
	ret


; DrawHorizontalLine
; Draws a horizontal line of modules (all dark or all light)
; This helper eliminates duplicate loop structures in pattern placement code.
; Input:
;   b = row
;   c = starting column
;   d = length (number of modules to draw)
;   e = 0 (light) or 1 (dark)
; Preserves: b (row unchanged), c (updated to end position)
; Destroys: d (decremented to 0), hl, a
DrawHorizontalLine::
	ld a, e
	or a
	jr z, .draw_light
.draw_dark:
	push bc
	call SetModuleDark
	pop bc
	inc c
	dec d
	jr nz, .draw_dark
	ret
.draw_light:
	push bc
	call SetModuleLight
	pop bc
	inc c
	dec d
	jr nz, .draw_light
	ret


; DrawVerticalLine
; Draws a vertical line of modules (all dark or all light)
; This helper eliminates duplicate loop structures in pattern placement code.
; Input:
;   b = starting row
;   c = column
;   d = length (number of modules to draw)
;   e = 0 (light) or 1 (dark)
; Preserves: b (updated to end position), c (column unchanged)
; Destroys: d (decremented to 0), hl, a
DrawVerticalLine::
	ld a, e
	or a
	jr z, .draw_light
.draw_dark:
	push bc
	call SetModuleDark
	pop bc
	inc b
	dec d
	jr nz, .draw_dark
	ret
.draw_light:
	push bc
	call SetModuleLight
	pop bc
	inc b
	dec d
	jr nz, .draw_light
	ret



; ============================================================
; CONSTANTS
; ============================================================
; (Constants now defined in data/qr/qr_constants.asm - included globally)
