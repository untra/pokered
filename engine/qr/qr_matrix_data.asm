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

	; CRITICAL FIX for early termination bug:
	; Cache module_count in wQRPairCount (unused during data placement) to avoid
	; reloading from wQRModuleCount inside the loop. If wQRModuleCount gets corrupted
	; after this point, we'll still use the correct cached value.
	ld [wQRPairCount], a  ; wQRPairCount = 29 (repurposed as module_count cache)

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture wQRPairCount immediately after setting
	ld [$D0FE], a  ; Should be 29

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

	; CRITICAL FIX: Load module_count from wQRPairCount (cached at line 64) instead
	; of wQRModuleCount. This prevents using a corrupted value if wQRModuleCount
	; gets overwritten during data placement (e.g., by IsModuleReserved or other
	; routines that might accidentally write to it).
	;
	; Original bug: Reloaded wQRModuleCount from memory here, which could be corrupted
	; to a small value (e.g., 12), causing the row loop to exit after only 12 iterations
	; instead of 29, leading to premature column exhaustion.
	ld a, [wQRPairCount]      ; module_count = 29 (cached, corruption-safe)

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture wQRPairCount immediately before using
	ld [$D0FD], a  ; Should be 29
	; DEBUG: Capture A immediately before ld e, a
	ld [$D0FC], a  ; Should also be 29
ENDC

	ld e, a                   ; e = module_count (cached in register for row loop)

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture E immediately after ld e, a
	push af
	ld a, e
	ld [$D0FB], a  ; Should be 29
	pop af
ENDC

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
	; FIX: Don't use register e (gets corrupted). Reload from wQRPairCount instead.
	ld a, [wQRPairCount]      ; Reload module_count from memory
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
	call Debug_CaptureCarryAfterTryPlaceBit  ; Capture carry immediately after return
	call Debug_CaptureBCAfterRight
	; Capture exit if we're about to return with carry
	jr nc, .no_exit_right
	call Debug_CaptureBitMaskState
	call Debug_MarkExitRightColumn
.no_exit_right:
ENDC

	pop de

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_CaptureCarryBeforeRetC  ; Capture carry right before ret c
ENDC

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

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; Capture exit if we're about to return with carry
	jr nc, .no_exit_left
	call Debug_CaptureBitMaskState
	call Debug_MarkExitLeftColumn
.no_exit_left:
ENDC

	pop de
	ret c                     ; exit if out of data

.skip_left_col:
	; Increment iteration counter
	inc d

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_IncrementRowIteration
ENDC

	; Check if we've completed all rows in this strip (d == module_count)
	; FIX: Don't use register e (gets corrupted). Reload from wQRPairCount instead.
	ld a, d
	push bc
	ld b, a                    ; Save d in b temporarily
	ld a, [wQRPairCount]       ; Reload module_count from memory
	ld c, a                    ; c = module_count
	ld a, b                    ; Restore d to a
	cp c                       ; compare d with module_count
	pop bc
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
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_CaptureFinalColumnValue
	call Debug_CaptureBitMaskState
	call Debug_MarkExitDone
ENDC
	ret


; ---------------------------------------------------------------------------
; .fetch_next_byte
; Loads the next codeword byte into wQRCurrentByte and resets the bit mask.
; Carry set when no codewords remain (new_index >= wQRTotalCodewords).
; CRITICAL: Preserves DE to avoid corrupting caller's module_count cache!
; ---------------------------------------------------------------------------
.fetch_next_byte:
	; Increment byte index first
	ld a, [wQRByteIndex]
	inc a
	ld [wQRByteIndex], a       ; wQRByteIndex now holds new index (1-70)

	; CRITICAL FIX: Use 16-bit comparison to avoid register collision
	; Previous bug: Used E for both comparison temp AND module_count cache
	; New approach: Use BC for total, HL for index (no register reuse)

	push de                    ; Save DE (caller's module_count cache in E)

	; Load total codewords into BC (16-bit)
	ld b, 0
	ld a, [wQRTotalCodewords]  ; a = total (70 for V3)
	ld c, a                    ; bc = total (0x0000-0x0046)

	; Load new byte index into HL (16-bit)
	ld h, 0
	ld a, [wQRByteIndex]       ; a = new_index (1-70)
	ld l, a                    ; hl = new_index (0x0001-0x0046)

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; Debug: C = total, L = index
	push bc
	push hl
	call Debug_CaptureFetchByteComparison
	pop hl
	pop bc
ENDC

	; 16-bit comparison: is new_index >= total?
	; Method: subtract (total - index), check for borrow/zero
	; If (total - index) < 0 or == 0, then index >= total (exhausted)
	ld a, c                    ; a = total_low
	sub l                      ; a = total - index
	ld a, b                    ; a = total_high (always 0)
	sbc h                      ; a = total_high - index_high - borrow

	; Result in carry flag:
	; carry=1: total < index (impossible, but treat as exhausted)
	; carry=0 and zero=1: total == index (exhausted)
	; carry=0 and zero=0: total > index (data available)

	jr c, .no_data_available   ; total < index (shouldn't happen)
	jr z, .no_data_available   ; total == index (exactly exhausted)

	; Data available: fetch byte at (index - 1) since we already incremented
	; hl still contains new_index
	dec hl                     ; hl = index - 1 (0-based offset)
	push hl                    ; Save for array access
	ld hl, wQRCodewords
	pop de                     ; de = offset
	add hl, de                 ; hl = wQRCodewords + offset
	ld a, [hl]
	ld [wQRCurrentByte], a

	pop de                     ; Restore caller's DE

	; Reset bit mask to start at MSB
	ld a, $80
	ld [wQRBitPosition], a

	xor a                      ; Clear carry (success)
	ret

.no_data_available:
	pop de                     ; Restore caller's DE
	scf                        ; Set carry (exhausted)
	ret


; ---------------------------------------------------------------------------
; .try_place_bit
; Attempts to emit one data bit at (b,c).
;
; Inputs:
;   B = row (0-28)
;   C = col (0-28)
;
; Outputs:
;   Carry flag semantics:
;     carry=0: Success (bit placed OR module was reserved - both are normal flow)
;     carry=1: Data exhausted (no more codewords, caller should stop)
;
; CRITICAL: Carry=1 ONLY when .fetch_next_byte returns exhaustion.
; Reserved modules return carry=0 (not an error, just skip position).
; ---------------------------------------------------------------------------
.try_place_bit:
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_TryPlaceBit_Entry  ; Capture B, C
ENDC

	; Check if current module is reserved (finder/timing/format/etc)
	; IsModuleReserved sets carry=1 if reserved, carry=0 if available
	call IsModuleReserved

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_TryPlaceBit_AfterReservedCheck  ; Capture carry
ENDC

	; If reserved, skip this position and return success (carry=0)
	; This is NOT an error - reserved modules are expected and normal
	jp c, .skip_module  ; JP used due to distance (>128 bytes)

	; Module is available for data placement
	; Save ALL caller registers before extracting bit value
	push bc               ; Save row/col
	push hl               ; Save any HL usage
	push de               ; CRITICAL: Save DE (E contains cached module_count=29)

	; Extract current bit from wQRCurrentByte using wQRBitPosition mask
	; DON'T advance bitstream yet - only advance AFTER successful write
	ld a, [wQRCurrentByte]    ; a = current byte
	ld d, a                    ; d = current byte
	ld a, [wQRBitPosition]    ; a = bit mask ($80, $40, $20, ..., $01)
	and d                      ; a = masked bit (0x00 or non-zero)

	; Convert to 0/1 flag
	ld e, 0                    ; assume light (0)
	jr z, .bit_is_zero         ; if masked result is zero, bit is light
	ld e, 1                    ; bit is dark (1)
.bit_is_zero:

	; Save dark/light flag in A before restoring registers
	ld a, e                    ; a = 0 (light) or 1 (dark)

	; CRITICAL: Restore ALL caller's registers BEFORE calling Set functions
	; This ensures module_count cache in E is restored for future iterations
	pop de                     ; Restore caller's DE (module_count cache)
	pop hl                     ; Restore caller's HL
	pop bc                     ; Restore row/col for Set functions

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_CaptureBCAfterPop
	call Debug_TryPlaceBit_BeforeSetModule  ; Capture A (dark/light flag)
ENDC

	; Call appropriate Set function based on bit value
	; SetModuleDark and SetModuleLight preserve BC (row/col) internally
	or a                       ; Test if a == 0 (light)
	jr z, .set_light

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_MarkSetModuleDark
ENDC

	call SetModuleDark         ; Set bit at (B, C) to dark
	jr .advance_bitstream

.set_light:

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_MarkSetModuleLight
ENDC

	call SetModuleLight        ; Clear bit at (B, C) to light

.advance_bitstream:
	; Bit successfully written - NOW advance the bitstream

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_CaptureBCAtAdvance
	call Debug_IncrementPlacementCounter
	call Debug_LogPlacementCoordinates
	call Debug_TryPlaceBit_BeforeAdvance  ; Capture mask before shift
ENDC

	; Shift bit mask right: $80 → $40 → $20 → ... → $01 → $00
	ld a, [wQRBitPosition]
	srl a                      ; Shift right logical (carry ignored here)
	ld [wQRBitPosition], a

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_TryPlaceBit_AfterMaskShift  ; Capture mask after shift + zero flag
ENDC

	; If mask is not zero, we still have bits left in current byte
	jr nz, .done_advance

	; Mask is zero ($00) - we've exhausted all 8 bits in current byte
	; Fetch next byte from codewords array
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_TryPlaceBit_BeforeFetch  ; Mark about to fetch
ENDC

	call .fetch_next_byte      ; Load next byte, returns carry=1 if exhausted

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_TryPlaceBit_AfterFetch  ; Capture carry + new mask
	jr nc, .no_early_exit
	ld a, $03
	call Debug_TryPlaceBit_ExitPath  ; Mark ret c exit path
.no_early_exit:
ENDC

	; Propagate carry from fetch_next_byte:
	; carry=1: No more codewords (return carry=1 to signal exhaustion)
	; carry=0: Next byte loaded successfully (continue)
	ret c                      ; Return with carry=1 (data exhausted)

.done_advance:
	; Success - bit placed and bitstream advanced
	; Return carry=0 to signal normal continuation
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld a, $01
	call Debug_TryPlaceBit_ExitPath  ; Mark exit path + carry
ENDC
	xor a                      ; Clear carry (success)
	ret

.skip_module:
	; Module was reserved - skip this position without placing data
	; This is NORMAL flow, not an error
	; Return carry=0 to signal caller should continue
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld a, $02
	call Debug_TryPlaceBit_ExitPath  ; Mark exit path + carry
ENDC
	xor a                      ; Clear carry (success - just skipped)
	ret

IF DEF(QR_ENABLE_DEBUG_BUFFER)
INCLUDE "engine/qr/qr_matrix_data_debug.asm"
ENDC
