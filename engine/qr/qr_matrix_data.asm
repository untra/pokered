SECTION "QR Matrix Data Placement", ROMX

; ---------------------------------------------------------------------------
; PlaceDataModules
; ---------------------------------------------------------------------------
; Places the 70 data/ECC codeword bytes into the QR matrix using the QR spec's
; bottom-right zigzag traversal. Relies on fixed patterns already being drawn
; and uses existing helpers (IsModuleReserved, SetModuleDark/Light).
; ---------------------------------------------------------------------------
PlaceDataModules::
	; DEBUG: Store wQRPairCount at ENTRY (VERY FIRST INSTRUCTION)
	push af
	ld a, [wQRPairCount]
	ld [wQRDebugPairCountAtEntry], a
	pop af

	; Reset byte/bit trackers
	xor a
	ld [wQRByteIndex], a

	ld hl, wQRCodewords
	ld a, [hl]
	ld [wQRCurrentByte], a

	ld a, $80
	ld [wQRBitPosition], a

	; DEBUG: Initialize placement counter (counts successful data writes)
	xor a
	ld [wQRRowBuffer], a      ; Reuse as debug counter (0-255)

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Sequence marker - Entry to PlaceDataModules
	push af
	ld a, $01
	ld [wQRDebugSequenceStart], a
	pop af
ENDC

	; Start moving upward from the bottom-right corner
	xor a                     ; a = 0 (ZIGZAG_UP)
	ld [wQRTempBank], a       ; reuse as direction scratch

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture initial direction flag (DEBUGGING_ZIGZAG.md Step 3)
	push af
	ld a, [wQRTempBank]
	ld [wQRDebugInitialDirection], a
	pop af
ENDC

	; DEBUG: Store initial wQRPairCount value
	ld a, [wQRPairCount]
	ld [wQRDebugModuleCount], a

	ld a, [wQRPairCount]
	dec a
	ld c, a                   ; column 28 (right column of first pair)
	; Ensure zigzag column temp is initialized before any other routine touches it
	ld [wQRDataTempCol], a

	; DEBUG: Store initial column value
	ld a, c
	ld [wQRDebugInitialColumn], a

.column_pair_loop:
	; Skip timing column (column 6) if we land on it
	; This handles the case where we're starting a new strip
	ld a, c
	cp 6
	jr nz, .start_strip
	; Column 6 is timing pattern, skip to column 5
	dec c

.start_strip:
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Sequence marker - First start_strip execution
	push af
	ld a, [wQRDebugSequenceStartStrip]
	or a
	jr nz, .skip_first_strip_mark
	ld a, $02
	ld [wQRDebugSequenceStartStrip], a
.skip_first_strip_mark:
	pop af
ENDC

	; Store current column for this strip
	ld a, c
	ld [wQRDataTempCol], a

	; Cache module_count in register e to avoid repeated memory reads
	; This prevents corruption issues if wQRPairCount is modified elsewhere
	ld a, [wQRPairCount]      ; module_count = 29
	ld e, a                   ; e = module_count (cached)

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture cached count (once)
	push af
	ld a, [wQRDebugFirstModuleCache]
	or a
	jr nz, .skip_cache_log
	ld a, e
	ld [wQRDebugFirstModuleCache], a
	ld a, $03
	ld [wQRDebugSequenceModuleCache], a
.skip_cache_log:
	pop af
ENDC

	ld d, 0                   ; iteration index within the strip (0-28)

.row_index_loop:
	; Pick the row based on direction and iteration index
	ld a, [wQRTempBank]
	or a                      ; Check if direction is 0 (ZIGZAG_UP)
	jr z, .going_up

.going_down:
	; Going down: row = iteration index (0 → 28)
	ld a, d
	ld b, a
	jr .row_calculated

.going_up:
	; Going up: row = (module_count - 1) - iteration index (28 → 0)
	ld a, e                   ; Use cached module_count from e
	dec a
	sub d
	ld b, a

.row_calculated:
	; ASSERTION: Ensure row (b) is in range [0, 28]
	push af
	ld a, b
	cp 29
	jr c, .row_valid
	; HALT on invalid row - store bad value for debugging
	ld a, b
	ld [$C7FF], a             ; Store bad row value
.halt_bad_row:
	jr .halt_bad_row

.row_valid:
	pop af

	; b = row, now get column
	ld a, [wQRDataTempCol]
	ld c, a

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture wQRTempCol value on first load
	push af
	push bc
	ld a, [wQRDebugTempColValue]
	or a
	jr nz, .skip_temp_col_capture
	ld a, [wQRDataTempCol]
	ld [wQRDebugTempColValue], a
.skip_temp_col_capture:
	pop bc
	pop af
ENDC

	; ASSERTION: Ensure col (c) is in range [0, 28]
	push af
	ld a, c
	cp 29
	jr c, .col_valid
	; HALT on invalid col - store bad value for debugging
	ld a, c
	ld [$C7FE], a             ; Store bad col value
.halt_bad_col:
	jr .halt_bad_col

.col_valid:
	pop af

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Record row/column initialization and capture first state
	push af
	ld a, [wQRDebugSequenceRowInit]
	or a
	jr nz, .skip_row_init_mark
	ld a, $04
	ld [wQRDebugSequenceRowInit], a
.skip_row_init_mark:
	pop af

	push af
	ld a, [wQRDebugFirstCaptureMarker]
	or a
	jr nz, .skip_first_capture
	ld a, b
	ld [wQRDebugFirstRow], a
	ld a, c
	ld [wQRDebugFirstCol], a
	ld a, d
	ld [wQRDebugFirstIter], a
	ld a, e
	ld [wQRDebugFirstModuleCache], a
	ld a, [wQRRowBuffer]
	ld [wQRDebugFirstRowBuffer], a
	ld a, $A5
	ld [wQRDebugFirstCaptureMarker], a
.skip_first_capture:
	pop af
ENDC

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture row/col AFTER full calculation (DEBUGGING_ZIGZAG.md Step 1)
	; This captures b and c after .row_calculated but before try_place_bit
	; Piggyback on wQRDebugFirstCaptureMarker which is set by earlier block
	push af
	ld a, [wQRDebugFirstCaptureMarker]
	cp $A5                    ; Check if first capture marker is set
	jr nz, .skip_after_calc_capture  ; Skip if not yet set (shouldn't happen) or if 0
	; Marker is $A5, meaning this IS the first iteration (set by block above)
	; Check if we already captured (use wQRDebugRowAfterCalc as secondary flag)
	ld a, [wQRDebugRowAfterCalc]
	or a
	jr nz, .skip_after_calc_capture  ; Already captured, skip
	ld a, b                   ; Row value
	ld [wQRDebugRowAfterCalc], a
	ld a, c                   ; Column value
	ld [wQRDebugColAfterCalc], a
.skip_after_calc_capture:
	pop af
ENDC

	; Try placing bit at RIGHT column (col = zigzag temp column)
	push de                   ; preserve iteration index

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Mark first right-column attempt
	push af
	ld a, [wQRDebugSequenceRightAttempt]
	or a
	jr nz, .skip_right_attempt_mark
	ld a, $05
	ld [wQRDebugSequenceRightAttempt], a
	; Also capture BC before first right attempt
	ld a, b
	ld [$C7F5], a
	ld a, c
	ld [$C7F6], a
.skip_right_attempt_mark:
	pop af
ENDC

	call .try_place_bit

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture BC after first right attempt
	push af
	ld a, [$C7F5]     ; Check if this is first call
	or a
	jr z, .skip_bc_after_right
	cp $FF            ; Check if already captured
	jr z, .skip_bc_after_right
	ld a, b
	ld [$C7F7], a
	ld a, c
	ld [$C7F8], a
	ld a, $FF         ; Mark as captured
	ld [$C7F5], a
.skip_bc_after_right:
	pop af
ENDC

	pop de
	ret c                     ; exit if out of data

	; Try placing bit at LEFT column (col = zigzag temp column - 1)
	ld a, [wQRDataTempCol]
	dec a
	ld c, a
	bit 7, c                  ; check for underflow (0 - 1 = $FF)
	jr nz, .skip_left_col     ; skip if column went negative

	push de
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Mark first left-column attempt
	push af
	ld a, [wQRDebugSequenceLeftAttempt]
	or a
	jr nz, .skip_left_attempt_mark
	ld a, $06
	ld [wQRDebugSequenceLeftAttempt], a
.skip_left_attempt_mark:
	pop af
ENDC
	call .try_place_bit
	pop de
	ret c                     ; exit if out of data

.skip_left_col:
	; Increment iteration counter
	inc d

	; Check if we've completed all rows in this strip (d == module_count)
	ld a, d
	cp e                       ; compare d with cached module_count in e
	jp nz, .row_index_loop     ; continue if d < module_count

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Mark first strip completion
	push af
	ld a, [wQRDebugSequenceStripComplete]
	or a
	jr nz, .skip_strip_complete_mark
	ld a, $07
	ld [wQRDebugSequenceStripComplete], a
.skip_strip_complete_mark:
	pop af
ENDC

	; Strip complete, flip direction for next column pair
	; Toggle direction: 0 <-> 1
	ld a, [wQRTempBank]
	xor 1                     ; Toggle between 0 (UP) and 1 (DOWN)
	ld [wQRTempBank], a

	; Move two columns left for next strip
	ld a, [wQRDataTempCol]
	sub 2
	ld c, a

	; DEBUG: Log if we just hit column 6 (will be skipped on next iteration)
	push af
	ld a, c
	cp 6
	jr nz, .no_timing_skip_needed
	ld a, $01
	ld [$C740], a             ; Flag that timing skip will occur
.no_timing_skip_needed:
	pop af

	; Check if we've gone past column 0 (underflow)
	bit 7, c
	jr nz, .done

	; Continue to next column pair
	; Note: timing column 6 skip is handled at .column_pair_loop entry
	jp .column_pair_loop

.done:
	ret


; ---------------------------------------------------------------------------
; .fetch_next_byte
; Loads the next codeword byte into wQRCurrentByte and resets the bit mask.
; Carry set when no codewords remain (index >= wQRCharCount).
; CRITICAL: Preserves DE to avoid corrupting caller's module_count cache!
; ---------------------------------------------------------------------------
.fetch_next_byte:
	ld a, [wQRByteIndex]
	inc a
	ld [wQRByteIndex], a

	push de                   ; Save DE (caller may have module_count cached in e)
	ld e, a                   ; Use e as temp for comparison

	ld a, [wQRCharCount]
	cp e
	jr c, .no_data_pop
	jr z, .no_data_pop

	ld d, 0                   ; de = byte index
	ld hl, wQRCodewords
	add hl, de                ; hl = wQRCodewords + index
	ld a, [hl]
	ld [wQRCurrentByte], a

	pop de                    ; Restore DE

	ld a, $80
	ld [wQRBitPosition], a
	xor a
	ret

.no_data_pop:
	pop de                    ; Restore DE even on error path
	scf
	ret


; ---------------------------------------------------------------------------
; .try_place_bit
; Attempts to emit one data bit at (b,c). Carry set only when we run out of
; data bits; reserved modules simply return early with carry clear.
; CRITICAL FIX: Only advance bitstream AFTER successful write!
; ---------------------------------------------------------------------------
.try_place_bit:
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture first try_place_bit call (DEBUGGING_ZIGZAG.md Step 2)
	push af
	ld a, [wQRDebugTryPlaceBitCounter]
	or a                      ; Check if already captured
	jr nz, .skip_first_try_place_capture
	inc a
	ld [wQRDebugTryPlaceBitCounter], a  ; Mark as captured
	ld a, b
	ld [wQRDebugFirstTryPlaceBitRow], a
	ld a, c
	ld [wQRDebugFirstTryPlaceBitCol], a
	; Also capture BC for debugging (should be same as above)
	ld a, $AB         ; Marker to verify write happens
	ld [$C7F4], a
	ld a, b
	ld [$C7F2], a
	ld a, c
	ld [$C7F3], a
.skip_first_try_place_capture:
	pop af
ENDC

	; TEMPORARILY DISABLED: IsModuleReserved logging (suspected to corrupt registers)
	; Just call IsModuleReserved directly
	call IsModuleReserved
	jr c, .skip_module

	push bc
	push hl

	; Extract bit using current mask (DON'T advance yet!)
	ld a, [wQRCurrentByte]
	ld d, a
	ld a, [wQRBitPosition]
	and d
	ld e, 0
	jr z, .bit_is_zero
	ld e, 1
.bit_is_zero:

	; Write the module BEFORE advancing bitstream
	pop hl
	pop bc

	; DEBUG: Save coordinates BEFORE calling Set functions
	; (Set functions preserve BC, but let's be explicit)
	push bc                   ; Save for logging after write

	ld a, e
	or a
	jr z, .set_light
	call SetModuleDark
	jr .advance_bitstream

.set_light:
	call SetModuleLight

.advance_bitstream:
	; DEBUG: Pop saved coordinates for logging
	pop bc                    ; Restore coordinates we just wrote

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Increment placement counter
	push bc
	push af
	ld a, [wQRRowBuffer]
	inc a
	ld [wQRRowBuffer], a
	pop af
	pop bc

	; DEBUG: Store coordinate of this placement
	; For first 20 placements, store row,col in wQRDebugCoords
	push bc
	push af

	; CRITICAL DEBUG: Capture BC before any calculations to verify it's correct here
	ld a, [wQRRowBuffer]
	cp 1
	jr nz, .not_first_placement_log
	; First placement: store BC at dedicated location for verification
	ld a, b
	ld [$C7E0], a   ; First placement row (should be 28)
	ld a, c
	ld [$C7E1], a   ; First placement col (should be 28)
.not_first_placement_log:

	ld a, [wQRRowBuffer]
	cp 21                     ; Only log first 20 placements
	jr nc, .skip_debug_log

	; Calculate offset: (counter - 1) * 2
	dec a                     ; counter - 1 (since we just incremented)
	add a, a                  ; * 2
	ld e, a
	ld d, 0
	ld hl, wQRDebugCoords
	add hl, de

	; Store row at offset, col at offset+1
	ld [hl], b                ; row
	inc hl
	ld [hl], c                ; col

.skip_debug_log:
	pop af
	pop bc
ENDC

	; NOW advance mask after successful write
	ld a, [wQRBitPosition]
	srl a
	ld [wQRBitPosition], a
	jr nz, .done_advance

	; Mask exhausted, fetch next byte
	call .fetch_next_byte
	ret c  ; Return with carry if no more data

.done_advance:
	xor a  ; Clear carry (success)
	ret

.skip_module:
	xor a  ; Clear carry (not an error, just skipped)
	ret
