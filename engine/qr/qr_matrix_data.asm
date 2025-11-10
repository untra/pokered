SECTION "QR Matrix Data Placement", ROMX

; ---------------------------------------------------------------------------
; PlaceDataModules
; ---------------------------------------------------------------------------
; Places the 70 data/ECC codeword bytes into the QR matrix using the QR spec's
; bottom-right zigzag traversal. Relies on fixed patterns already being drawn
; and uses existing helpers (IsModuleReserved, SetModuleDark/Light).
; ---------------------------------------------------------------------------
PlaceDataModules::
	; CRITICAL FIX: Cache wQRModuleCount at entry to prevent corruption
	; Load into fixed register (e) and NEVER read from memory again
	ld a, [wQRModuleCount]

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_PlaceDataModules_Entry
ENDC

	push af  ; Save on stack as backup

	; Reset byte/bit trackers
	xor a
	ld [wQRByteIndex], a

	ld hl, wQRCodewords
	ld a, [hl]
	ld [wQRCurrentByte], a

	ld a, $80
	ld [wQRBitPosition], a

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_InitCountersAndFlags
ENDC

	; Start moving upward from the bottom-right corner
	xor a                     ; a = 0 (ZIGZAG_UP)
	ld [wQRTempBank], a       ; reuse as direction scratch

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_CaptureInitialDirection
ENDC

	; Restore cached wQRModuleCount from stack
	pop af  ; a = cached wQRModuleCount (29)

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_StoreInitialModuleCount
ENDC

	dec a
	ld c, a                   ; column 28 (right column of first pair)
	; Ensure zigzag column temp is initialized before any other routine touches it
	ld [wQRDataTempCol], a

	; CRITICAL: Store cached module_count back to memory for IsModuleReserved
	inc a  ; Restore to 29
	ld [wQRModuleCount], a

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; Store initial column value
	ld a, c
	call Debug_StoreInitialColumn
ENDC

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
	call Debug_MarkFirstStripStart
ENDC

	; Store current column for this strip
	ld a, c
	ld [wQRDataTempCol], a

	; Cache module_count in register e to avoid repeated memory reads
	; This prevents corruption issues if wQRModuleCount is modified elsewhere
	ld a, [wQRModuleCount]    ; module_count = 29
	ld e, a                   ; e = module_count (cached)

	; DIAGNOSTIC: Store E right after caching
	ld a, e
	ld [$C7F2], a              ; Store E at strip start

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_CaptureCachedCount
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
	call Debug_CaptureTempColValue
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
	call Debug_RecordRowInit
	call Debug_CaptureRowColAfterCalc
ENDC

	; Try placing bit at RIGHT column (col = zigzag temp column)
	push de                   ; preserve iteration index

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_MarkRightColumnAttempt
ENDC

	call .try_place_bit

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_CaptureBCAfterRight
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
	call Debug_MarkLeftColumnAttempt
ENDC
	call .try_place_bit
	pop de
	ret c                     ; exit if out of data

.skip_left_col:
	; Increment iteration counter
	inc d

	; Check if we've completed all rows in this strip (d == module_count)
	; DIAGNOSTIC: Capture D and E before comparison
	ld a, d
	ld [$C7F0], a              ; Store D (iteration index)
	ld a, e
	ld [$C7F1], a              ; Store E (cached module_count)

	ld a, d
	cp e                       ; compare d with cached module_count in e
	jp nz, .row_index_loop     ; continue if d < module_count

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_MarkStripComplete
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

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_LogTimingColumnCheck
ENDC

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
; Carry set when no codewords remain (index >= wQRTotalCodewords).
; CRITICAL: Preserves DE to avoid corrupting caller's module_count cache!
; ---------------------------------------------------------------------------
.fetch_next_byte:
	ld a, [wQRByteIndex]
	inc a
	ld [wQRByteIndex], a

	push de                   ; Save DE (caller may have module_count cached in e)
	ld e, a                   ; Use e as temp for comparison

	ld a, [wQRTotalCodewords] ; CRITICAL FIX: Use dedicated variable (not wQRCharCount!)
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
	; DIAGNOSTIC: Log that we're returning with carry set
	; E contains byte_index+1, A contains wQRTotalCodewords from line 251
	push af
	ld a, $FF
	ld [$C7F5], a             ; Marker: returned with carry
	ld a, e
	ld [$C7F6], a             ; Store byte_index+1 that failed (from E)
	ld a, [wQRTotalCodewords]
	ld [$C7F7], a             ; Store wQRTotalCodewords at failure
	pop af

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
	call IsModuleReserved
	jp c, .skip_module  ; If reserved, skip this module (changed to JP due to distance)

	push bc
	push hl
	push de  ; CRITICAL FIX: Save caller's DE (including cached module_count in E)

	; Extract bit using current mask (DON'T advance yet!)
	ld a, [wQRCurrentByte]
	ld d, a
	ld a, [wQRBitPosition]
	and d
	ld e, 0
	jr z, .bit_is_zero
	ld e, 1
.bit_is_zero:

	; Save the dark/light flag before restoring caller's registers
	ld a, e  ; A = dark/light flag (0 or 1)

	; Write the module BEFORE advancing bitstream
	pop de   ; CRITICAL FIX: Restore caller's DE first (restores cached module_count)
	pop hl
	pop bc

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_CaptureBCAfterPop
ENDC

	; Call Set function (BC is preserved by GetModuleAddress)
	; A already contains dark/light flag from above
	or a
	jr z, .set_light

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_MarkSetModuleDark
ENDC

	call SetModuleDark
	jr .advance_bitstream

.set_light:

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_MarkSetModuleLight
ENDC

	call SetModuleLight

.advance_bitstream:

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_CaptureBCAtAdvance
	call Debug_IncrementPlacementCounter
	call Debug_LogPlacementCoordinates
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

IF DEF(QR_ENABLE_DEBUG_BUFFER)
INCLUDE "engine/qr/qr_matrix_data_debug.asm"
ENDC
