SECTION "QR Matrix Data Placement", ROMX

; Places the 70 data/ECC codeword bytes into the QR matrix using the QR spec's
; bottom-right zigzag traversal. Relies on fixed patterns already being drawn.
PlaceDataModules::
	; DEBUG: Capture wQRCachedModuleCount at function entry (before read)
	push af
	ld a, [wQRCachedModuleCount]
	ld [$D122], a  ; Should be 29
	pop af

	; Load cached module count (isolated from wQRPairCount to prevent corruption)
	ld a, [wQRModuleCount]          ; Read authoritative module count
	; DEBUG: Capture module count at entry (after read)
	ld [$C7F1], a
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [wQRDebugPairCountAtEntry], a
ENDC
	push af

	xor a
	ld [wQRByteIndex], a

	ld hl, wQRCodewords
	ld a, [hl]
	ld [wQRCurrentByte], a

	ld a, $80
	ld [wQRBitPosition], a

	xor a
	ld [wQRZigzagDirection], a

	pop af
	; DEBUG: Capture value popped from stack
	ld [$C7F2], a
	dec a
	; DEBUG: Capture starting column (should be 28 for V3)
	ld [$C7F3], a
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	ld [wQRDebugInitialColumn], a
ENDC
	ld c, a
	ld [wQRDataTempCol], a

	; Cache the module count in register E for the entire zigzag traversal.
	; Use wQRModuleCount directly to avoid stale cached values.
	ld a, [wQRModuleCount]
	ld e, a

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; DEBUG: Capture register E (cached module count) for test verification
	ld a, e
	ld [wQRDebugFirstModuleCache], a
ENDC

.column_pair_loop:
	ld a, c
	cp 6
	jr nz, .start_strip
	dec c

.start_strip:
	ld a, c
	ld [wQRDataTempCol], a

	; Register E already contains wQRCachedModuleCount (set at function entry)
	; Just reset D to 0 for the row iteration counter
	ld d, 0

.row_index_loop:
	ld a, [wQRZigzagDirection]
	or a
	jr z, .going_up

.going_down:
	ld a, d
	ld b, a
	jr .row_calculated

.going_up:
	; Use cached module count from register E
	ld a, e
	dec a
	sub d
	ld b, a

.row_calculated:
	push af
	ld a, b
	cp 29
	jr c, .row_valid
	ld a, b
.halt_bad_row:
	jr .halt_bad_row

.row_valid:
	pop af

	ld a, [wQRDataTempCol]
	ld c, a

	push af
	ld a, c
	cp 29
	jr c, .col_valid
	ld a, c
.halt_bad_col:
	jr .halt_bad_col

.col_valid:
	pop af

	push de
	call .try_place_bit
	pop de
	ret c

	ld a, [wQRDataTempCol]
	dec a
	ld c, a
	bit 7, c
	jr nz, .skip_left_col

	push de
	call .try_place_bit
	pop de
	ret c

.skip_left_col:
	inc d

	; Compare row iteration counter (d) with cached module count (e)
	ld a, d
	cp e
	jp nz, .row_index_loop

	ld a, [wQRZigzagDirection]
	xor 1
	ld [wQRZigzagDirection], a

	ld a, [wQRDataTempCol]
	sub 2
	ld c, a

	bit 7, c
	jr nz, .underflow_exit

	jp .column_pair_loop

.underflow_exit:
.done:
	ret


; Loads the next codeword byte into wQRCurrentByte and resets the bit mask.
; Carry set when no codewords remain.
; Preserves DE to avoid corrupting caller's module_count cache.
.fetch_next_byte:
	; FIX: Check boundary BEFORE incrementing to prevent wQRByteIndex overflow
	ld a, [wQRByteIndex]
	inc a                      ; Calculate next index (not stored yet)
	ld b, a                    ; Save next index in B

	push de

	ld a, [wQRTotalCodewords]
	cp b                       ; Compare total with next_index
	jr z, .no_data_available   ; If equal, we're at the end (0-69 = 70 bytes)
	jr c, .no_data_available   ; If total < next_index, overflow

	; Valid - store the incremented index
	ld a, b
	ld [wQRByteIndex], a

	; Load the byte at new index (wQRCodewords[wQRByteIndex])
	ld h, 0
	ld l, a                    ; HL = wQRByteIndex
	push hl
	ld hl, wQRCodewords
	pop de                     ; DE = wQRByteIndex
	add hl, de                 ; HL = wQRCodewords + wQRByteIndex
	ld a, [hl]
	ld [wQRCurrentByte], a

	pop de

	ld a, $80
	ld [wQRBitPosition], a

	xor a
	ret

.no_data_available:
	; DEBUG: Capture stop reason (reached end of codewords)
	push af
	ld a, [wQRByteIndex]
	ld [$D103], a  ; Store final wQRByteIndex (should be 69 if all bytes used)
	pop af

	pop de
	scf
	ret


; Attempts to emit one data bit at (b,c).
; Inputs: B = row (0-28), C = col (0-28)
; Outputs: carry=0 success, carry=1 data exhausted
.try_place_bit:
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; Capture coordinates to wQRDebugCoords buffer (first 20 placements = 40 bytes)
	; FIX: Don't use DE for offset calculation - preserve E (module count cache)
	push af
	ld a, [$C7F4]  ; Counter: how many coords captured so far
	cp 40  ; Stop after 40 bytes (20 placements)
	jr nc, .skip_coord_capture
	; Calculate HL = wQRDebugCoords + offset using "add A to HL" pattern
	ld hl, wQRDebugCoords
	add a, l
	ld l, a
	adc a, h
	sub l
	ld h, a
	ld [hl], b  ; Store row
	inc hl
	ld [hl], c  ; Store col
	ld a, [$C7F4]
	add a, 2
	ld [$C7F4], a
.skip_coord_capture:
	pop af
ENDC

	; REMOVED: .guard_finder_zone is redundant with IsModuleReserved
	; Now using only IsModuleReserved for all reserved checks
	push bc
	call IsModuleReserved
	pop bc

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	jr nc, .not_reserved_debug
	; Log skip by IsModuleReserved (reason code 2)
	push af
	ld a, [wQRDebugSkipByReserved]
	inc a
	ld [wQRDebugSkipByReserved], a
	call .log_skip_reason
	ld a, 2  ; Reason: IsModuleReserved
	call .store_skip_entry
	pop af
	jp .skip_module
.not_reserved_debug:
ELSE
	jp c, .skip_module
ENDC

	push bc
	push hl
	push de

	ld a, [wQRCurrentByte]
	ld d, a
	ld a, [wQRBitPosition]
	and d

	ld e, 0
	jr z, .bit_is_zero
	ld e, 1
.bit_is_zero:

	ld a, e

	pop de
	pop hl
	pop bc

	or a
	jr z, .set_light

	call SetModuleDark
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	push af
	ld a, [wQRDebugSuccessfulWrites]
	inc a
	ld [wQRDebugSuccessfulWrites], a
	pop af
ENDC
	jr .advance_bitstream

.set_light:
	call SetModuleLight
IF DEF(QR_ENABLE_DEBUG_BUFFER)
	push af
	ld a, [wQRDebugSuccessfulWrites]
	inc a
	ld [wQRDebugSuccessfulWrites], a
	pop af
ENDC

.advance_bitstream:
	ld a, [wQRBitPosition]
	srl a
	ld [wQRBitPosition], a

	jr nz, .done_advance

	call .fetch_next_byte

	ret c

.done_advance:
	xor a
	ret

.skip_module:
	xor a
	ret

; REMOVED: .guard_finder_zone was redundant with IsModuleReserved
; All finder zone checks are now handled by IsModuleReserved

IF DEF(QR_ENABLE_DEBUG_BUFFER)
; Helper: Dummy call for skip reason logging (placeholder for potential debug output)
; Called with b=row, c=col before storing entry
.log_skip_reason:
	ret

; Helper: Store skip entry to wQRDebugSkipLog
; Input: a = reason code (1=guard, 2=reserved), b = row, c = col
; Modifies: hl only (preserves DE for module count cache)
.store_skip_entry:
	push bc         ; Save row/col
	push af         ; Save reason code

	; Check if log is full (20 entries max)
	ld a, [wQRDebugSkipLogCount]
	cp 20
	jr nc, .skip_log_full

	; Calculate offset: count * 3, using B as temp
	ld b, a
	add a, a    ; a * 2
	add a, b    ; a * 3

	; HL = wQRDebugSkipLog + offset using "add A to HL" pattern
	ld hl, wQRDebugSkipLog
	add a, l
	ld l, a
	adc a, h
	sub l
	ld h, a

	; Restore original values from stack
	pop af          ; A = reason code
	pop bc          ; B = row, C = col

	; Store row, col, reason
	push af         ; save reason temporarily
	ld a, b
	ld [hli], a     ; row
	ld a, c
	ld [hli], a     ; col
	pop af          ; restore reason
	ld [hl], a      ; reason

	; Increment count
	ld a, [wQRDebugSkipLogCount]
	inc a
	ld [wQRDebugSkipLogCount], a

	ret

.skip_log_full:
	pop af
	pop bc
	ret
ENDC
