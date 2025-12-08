; SECTION "QR Matrix Helpers", ROMX

; QR Code Generator - Matrix Helper Functions
; ============================================
;
; Low-level helper functions for QR matrix operations.
; These are performance-critical functions called frequently
; during matrix generation.


; Get module address and bit mask
; Input:
;   - b: row (0 to module_count-1)
;   - c: column (0 to module_count-1)
; Output:
;   - hl: byte address in wQRMatrix
;   - a: bit mask for this module
; Destroys: de (BC is preserved via push/pop)
; Note: Caller must ensure correct ROM bank is loaded before calling
GetModuleAddress::
	; INPUT VALIDATION: Check if coordinates are in valid range
	push af
	ld a, [wQRModuleCount]
	ld d, a             ; d = module_count
	ld a, b
	cp d
	jr nc, .invalid_coords  ; row >= module_count
	ld a, c
	cp d
	jr nc, .invalid_coords  ; col >= module_count
	pop af
	jr .valid_coords

.invalid_coords:
	; Return safe address: wQRMatrix with mask $80
	; CRITICAL: Must balance stack (AF was pushed)
	pop af
	ld hl, wQRMatrix
	ld a, $80
	ret  ; BC is preserved (never pushed in invalid path)

.valid_coords:
	; Save BC at start of calculation (we'll use b and c in calculations below)
	push bc

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_GetModuleAddressEntry
ENDC

	; Calculate bit_index = row * module_count + col
	; Use version-specific multiplication for efficiency
	ld a, [wQRModuleCount]
	cp 29
	jr z, .mult_29
	cp 37
	jr z, .mult_37
	; Default: assume 45 (V7) or use generic path
	jr .mult_45

.mult_29:
	; row * 29 = row * 32 - row * 3 = (row << 5) - (row << 1) - row
	ld d, 0
	ld e, c   ; Start with column

	ld h, 0
	ld l, b       ; hl = row
	add hl, hl    ; * 2
	add hl, hl    ; * 4
	add hl, hl    ; * 8
	add hl, hl    ; * 16
	add hl, hl    ; * 32

	add hl, de    ; hl = row*32 + col
	ld d, h
	ld e, l       ; de = row*32 + col

	; Subtract row * 2
	ld a, b
	add a, a      ; * 2
	ld h, a

	ld a, e
	sub h
	ld e, a
	jr nc, .m29_nc2
	dec d
.m29_nc2:

	; Subtract row * 1
	ld a, e
	sub b
	ld e, a
	jr nc, .mult_done
	dec d
	jr .mult_done

.mult_37:
	; row * 37 = row * 32 + row * 4 + row = (row << 5) + (row << 2) + row
	ld d, 0
	ld e, c   ; Start with column

	ld h, 0
	ld l, b       ; hl = row
	add hl, hl    ; * 2
	add hl, hl    ; * 4
	push hl       ; Save row * 4
	add hl, hl    ; * 8
	add hl, hl    ; * 16
	add hl, hl    ; * 32

	add hl, de    ; hl = row*32 + col
	ld d, h
	ld e, l       ; de = row*32 + col

	; Add row * 4
	pop hl        ; hl = row * 4
	add hl, de    ; hl = row*32 + col + row*4
	ld d, h
	ld e, l

	; Add row * 1
	ld a, e
	add b
	ld e, a
	jr nc, .mult_done
	inc d
	jr .mult_done

.mult_45:
	; row * 45 = row * 32 + row * 8 + row * 4 + row
	ld d, 0
	ld e, c   ; Start with column

	ld h, 0
	ld l, b       ; hl = row
	add hl, hl    ; * 2
	add hl, hl    ; * 4
	push hl       ; Save row * 4
	add hl, hl    ; * 8
	push hl       ; Save row * 8
	add hl, hl    ; * 16
	add hl, hl    ; * 32

	add hl, de    ; hl = row*32 + col
	ld d, h
	ld e, l       ; de = row*32 + col

	; Add row * 8
	pop hl        ; hl = row * 8
	add hl, de
	ld d, h
	ld e, l

	; Add row * 4
	pop hl        ; hl = row * 4
	add hl, de
	ld d, h
	ld e, l

	; Add row * 1
	ld a, e
	add b
	ld e, a
	jr nc, .mult_done
	inc d

.mult_done:
	; Now de = bit_index = row * module_count + col

	; Divide by 8 to get byte offset: byte_offset = bit_index >> 3
	; Max bit_index: V3=841, V5=1369, V7=2025 (all fit in 11 bits)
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

IF QR_ENABLE_DEBUG_BUFFER
	call Debug_IsModuleReservedEntry
ENDC

	; -------- OPTIMIZATION: Spatial partitioning fast path --------
	; Quick reject for center data area (version-agnostic)
	; Center region [10, module_count-10) is guaranteed non-reserved
	; EXCEPT: row=6 (timing), col=6 (timing), col=8 (format)
	; This fast path avoids expensive zone checks for ~34% of modules

	; Calculate upper bound: module_count - 10
	ld a, [wQRModuleCount]
	sub 10
	ld d, a            ; d = upper bound (19 for V3, 27 for V5)

	ld a, b  ; row
	cp 10
	jr c, .slow_path  ; row < 10 (might be finder/format)
	cp d
	jr nc, .slow_path  ; row >= (module_count - 10) (might be finder/alignment)
	cp 6
	jr z, .slow_path  ; row == 6 (timing pattern)

	; Row is in [10, upper_bound) and != 6, check column
	ld a, c  ; col
	cp 10
	jr c, .slow_path  ; col < 10 (might be finder/format)
	cp d
	jr nc, .slow_path  ; col >= (module_count - 10) (might be alignment)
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
	; To support V5+ (which has grid of alignment patterns), we must check
	; if 'row' matches ANY center AND 'col' matches ANY center.
	; The previous logic only checked diagonal pairs (center, center).

	push bc
	call GetAlignmentTablePtr  ; hl = alignment table, a = count
	pop bc
	
	ld a, [hli]       ; a = count
	or a
	jp z, .format_checks ; No alignment patterns (JP for range)
	
	ld e, a           ; e = count
	ld d, 0           ; d = flags (bit 0 = row match, bit 1 = col match)

	; Save table start for second pass or use a different approach?
	; Since we need to check both row and col against the SAME list of centers,
	; and N is small (V3=1, V5=2), we can just iterate the list.
	
	; 1. Load Count
	cp 1
	jp z, .one_center
	cp 2
	jp z, .two_centers
	jp .format_checks ; 0 or >2 not supported by unrolled logic

.one_center:
	ld a, [hli]       ; Load C1
	ld h, a           ; h = C1
	ld l, a           ; l = C1
	call .check_pair_sub
	jp .format_checks

.two_centers:
	ld a, [hli]       ; Load C1
	ld d, a           ; d = C1
	ld a, [hli]       ; Load C2
	ld e, a           ; e = C2
	
	; Check (C1, C1)
	ld h, d
	ld l, d
	call .check_pair_sub
	
	; Check (C1, C2)
	ld h, d
	ld l, e
	call .check_pair_sub
	
	; Check (C2, C1)
	ld h, e
	ld l, d
	call .check_pair_sub
	
	; Check (C2, C2)
	ld h, e
	ld l, e
	call .check_pair_sub
	
	jp .format_checks

.found_alignment:
	ld a, 6
	jp .set_reserved

; Subroutine: Check if module (b,c) is reserved by alignment center (h, l)
; Inputs: h = Row Center, l = Col Center
;         b = Module Row, c = Module Col
; Output: Jumps to .found_alignment if match (clearing stack). Returns if no match.
.check_pair_sub:
	; 1. Check Finder Overlap
	; TL: r<9, c<9
	ld a, h
	cp 9 
	jr nc, .check_bl_sub
	ld a, l
	cp 9
	ret c    ; TL Overlap -> Skip (Return)
	
	; TR: r<9, c>=size-9
	ld a, [wQRModuleCount]
	sub 9
	cp l
	ret z
	ret c    ; TR Overlap -> Skip
	jr .valid_pair_sub ; valid

.check_bl_sub:
	; BL: r>=size-9, c<9
	ld a, [wQRModuleCount]
	sub 9
	ld [wQRTempCol], a
	
	push bc
	ld a, [wQRTempCol]
	ld b, a
	ld a, h  ; Row Center
	sub b
	pop bc
	
	jr c, .valid_pair_sub ; r < limit -> Not BL
	
	ld a, l ; Col Center
	cp 9
	ret c    ; BL Overlap -> Skip

.valid_pair_sub:
	; Check Range (Row)
	ld a, h
	sub 2
	ld [wQRTempCol], a
	
	push bc
	ld a, b  ; Module Row
	ld b, a
	ld a, [wQRTempCol]
	ld c, a
	ld a, b
	sub c
	pop bc
	
	cp 5
	ret nc   ; Row not in range
	
	; Check Range (Col)
	ld a, l
	sub 2
	ld [wQRTempCol], a
	
	push bc
	ld a, c  ; Module Col
	ld b, a
	ld a, [wQRTempCol]
	ld c, a
	ld a, b
	sub c
	pop bc
	
	cp 5
	ret nc   ; Col not in range
	
	; Match!
	pop af   ; Discard return address
	jp .found_alignment

.col_match:
	; Both Row and Col matched an alignment zone!
	ld a, 6
	jp .set_reserved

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
