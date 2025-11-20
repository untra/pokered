SECTION "QR Matrix Helpers", ROMX

; QR Code Generator - Matrix Helper Functions
; ============================================
;
; Low-level helper functions for QR matrix operations.
; These are performance-critical functions called frequently
; during matrix generation.


; Get module address and bit mask
; Input:
;   - b: row (0-28)
;   - c: column (0-28)
; Output:
;   - hl: byte address in wQRMatrix
;   - a: bit mask for this module
; Destroys: de (BC is preserved via push/pop)
; Note: Caller must ensure correct ROM bank is loaded before calling
GetModuleAddress::
	; INPUT VALIDATION: Check if coordinates are in valid range (0-28)
	push af
	ld a, b
	cp 29
	jr nc, .invalid_coords  ; row >= 29
	ld a, c
	cp 29
	jr nc, .invalid_coords  ; col >= 29
	pop af
	jr .valid_coords

.invalid_coords:
	; Return safe address: wQRMatrix with mask $80
	; CRITICAL: Must balance stack (AF was pushed at line 22)
	pop af
	ld hl, wQRMatrix
	ld a, $80
	ret  ; BC is preserved (never pushed in invalid path)

.valid_coords:
	; Save BC at start of calculation (we'll use b and c in calculations below)
	push bc

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_GetModuleAddressEntry
ENDC

	; Calculate bit_index = row * 29 + col
	; Using: row * 29 = row * 32 - row * 3 = (row << 5) - (row << 1) - row

	; de will hold bit_index (16-bit for safety)
	ld d, 0
	ld e, c   ; Start with column

	; Calculate row * 32 using 16-bit arithmetic to avoid overflow
	; Use hl as temporary for row * 32
	; BUG FIX: Previous code used 8-bit 'a' register which overflowed at row 8
	; (8 * 32 = 256, wraps to 0 in 8-bit), causing rows 8-28 to corrupt earlier rows
	ld h, 0
	ld l, b       ; hl = row
	add hl, hl    ; * 2
	add hl, hl    ; * 4
	add hl, hl    ; * 8
	add hl, hl    ; * 16
	add hl, hl    ; * 32 (16-bit, no overflow!)

	; Add to bit_index: bit_index += row * 32
	; de currently has column, hl has row*32
	add hl, de    ; hl = row*32 + col
	ld d, h
	ld e, l       ; de = bit_index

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

	pop bc  ; Restore BC saved at .valid_coords
	ret

.bit_masks:
	db $80, $40, $20, $10, $08, $04, $02, $01  ; MSB first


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


; IsModuleReserved - Canonical reserved zone check for QR V3
; ============================================================
; This is the SINGLE SOURCE OF TRUTH for reserved module detection.
; Both PlaceDataModules and ApplyFixedMask call this function before
; writing to modules, ensuring consistent protection of all reserved zones.
;
; Reserved zones checked (10 total):
;   1-3. Finder patterns (top-left, top-right, bottom-left)
;   4-5. Timing patterns (row 6, column 6)
;   6.   Alignment pattern (center at 22,22 for V3)
;   7-10. Format information (row 8 left/right, column 8 top/bottom)
;
; Input:
;   - b: row
;   - c: column
; Output:
;   - Carry flag set if reserved, clear otherwise
; Destroys: a, de, hl
; IMPORTANT: BC is preserved - caller relies on this!
IsModuleReserved::
	push de
	push hl

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	call Debug_IsModuleReservedEntry
ENDC

	; -------- OPTIMIZATION: Spatial partitioning fast path --------
	; Quick reject for center data area (V3-specific: 29×29)
	; Center region [10-19, 10-19] is guaranteed non-reserved
	; EXCEPT: row=6 (timing), col=6 (timing), col=8 (format)
	; This fast path avoids expensive zone checks for ~34% of modules
	; NOTE: V5/V11 will need different bounds

	ld a, b  ; row
	cp 10
	jr c, .slow_path  ; row < 10 (might be finder/format)
	cp 20
	jr nc, .slow_path  ; row >= 20 (might be finder/alignment)
	cp 6
	jr z, .slow_path  ; row == 6 (timing pattern)

	; Row is in [10-19] and != 6, check column
	ld a, c  ; col
	cp 10
	jr c, .slow_path  ; col < 10 (might be finder/format)
	cp 20
	jr nc, .slow_path  ; col >= 20 (might be alignment)
	cp 6
	jr z, .slow_path  ; col == 6 (timing pattern)
	cp 8
	jr z, .slow_path  ; col == 8 (format info)

	; Fast path: guaranteed non-reserved
	ld a, 0
	call .log_branch
	pop hl
	pop de
	and a  ; Clear carry
	ret

.slow_path:
	; -------- Finder + separator zones --------
	ld a, b
	cp 9
	jr nc, .check_bottom_finder
	ld a, c
	cp 9
	jr nc, .check_top_right_finder
	ld a, 1  ; Branch code: top-left finder
	jp .set_reserved

.check_top_right_finder:
	ld a, [wQRModuleCount]
	sub 8
	ld d, a                       ; d = size - 8
	ld a, c
	cp d
	jr c, .check_timing
	ld a, 2  ; Branch code: top-right finder
	jp .set_reserved

.check_bottom_finder:
	ld a, [wQRModuleCount]
	sub 8
	ld d, a
	ld a, b
	cp d
	jr c, .check_timing
	ld a, c
	cp 9
	jr nc, .check_timing
	ld a, 3  ; Branch code: bottom-left finder
	jp .set_reserved

.check_timing:
	ld a, b
	cp 6
	jr nz, .check_col6_timing
	ld a, 4  ; Branch code: row 6 timing
	jp .set_reserved

.check_col6_timing:
	ld a, c
	cp 6
	jr nz, .check_alignment
	ld a, 5  ; Branch code: col 6 timing
	jp .set_reserved

.check_alignment:

	; -------- Alignment pattern (descriptor-driven) --------
	push bc
	call GetAlignmentTablePtr
	pop bc
	ld a, [hli]
	or a
	jr z, .format_checks
	ld e, a
.alignment_loop:
	ld a, [hli]
	push hl
	push de
	sub 2           ; a = center - 2 (min bound)
	ld d, a         ; d = min_bound
	add a, 5        ; 
	ld e, a         ; e = max_bound
	ld a, b
	cp d
	jr c, .alignment_next
	cp e
	jp nc, .alignment_next
	ld a, c
	cp d
	jr c, .alignment_next
	cp e
	jp nc, .alignment_next
	pop de                 ; Remove DE pushed at line 263
	pop hl                 ; Remove HL pushed at line 262
	; NOTE: BC was already popped at line 255, don't pop again!
	ld a, 6  ; Branch code: alignment pattern
	jp .set_reserved
.alignment_next:
	pop de
	pop hl
	dec e
	jp nz, .alignment_loop

; -------- Format information strips --------
.format_checks:
	; CRITICAL FIX: Explicit dark module check
	; Dark module at (4*version + 9, 8) = (module_count - 8, 8)
	; For V3: (21, 8), V5: (29, 8), V11: (53, 8)
	; This is a fallback check - should be caught by bottom_left_finder,
	; but adding explicit check to ensure it's never missed
	ld a, c
	cp 8
	jr nz, .check_row8_format
	ld a, [wQRModuleCount]
	sub 8                ; a = dark_module_row (21 for V3)
	cp b                 ; Compare with current row
	jr nz, .check_row8_format
	; Row == dark_module_row and col == 8 -> reserved!
	ld a, 11  ; Branch code: dark module
	jp .set_reserved

.check_row8_format:
	ld a, b
	cp 8
	jr nz, .check_format_col8
	ld a, c
	cp 9
	jr nc, .check_row8_right
	ld a, 7  ; Branch code: row 8 left format
	jp .set_reserved

.check_row8_right:
	ld a, [wQRModuleCount]
	sub 8
	ld d, a
	ld a, c
	cp d
	jr c, .check_format_col8
	ld a, 8  ; Branch code: row 8 right format
	jp .set_reserved

.check_format_col8:
	ld a, c
	cp 8
	jr nz, .not_reserved
	ld a, b
	cp 9
	jr nc, .bottom_left_format
	ld a, 9  ; Branch code: col 8 top format
	jp .set_reserved

.bottom_left_format:
	ld a, [wQRModuleCount]
	sub 7
	ld d, a                       ; d = size - 7 (22 for V3)
	ld a, b                       ; a = row
	cp d                          ; Compare row with (size - 7)
	jr c, .not_reserved
	ld a, 10  ; Branch code: col 8 bottom format
	jp .set_reserved

.not_reserved:
	ld a, 0
	call .log_branch
	pop hl
	pop de
	and a
	ret

; -------- OPTIMIZATION: Consolidated reserved exit --------
; Single exit point for all reserved module detections (replaces 11 duplicate labels)
; Input: A = branch code (1-10 for debugging)
; Stack: DE and HL pushed at function entry
.set_reserved:
	call .log_branch
	pop hl
	pop de
	scf
	ret

.log_branch:
	; expects code in A
	; CRITICAL FIX: Do NOT push/pop ANY register here - the stack already has DE and HL!
	; Use memory ($C703) for temporary storage instead.
	ld [$C703], a     ; Save branch code to memory
	ld a, [$c70f]     ; Check if logging is enabled
	or a
	jr z, .log_done
	ld a, [$C703]     ; Restore branch code
	ld [$c702], a     ; Store it
.log_done:
	ld a, [$C703]     ; Restore A to original value
	ret
