; SECTION "QR Encoder", ROMX

; QR Code Generator - Alphanumeric (Base45) Encoder
; ==========================================
;
; Encodes URL string into QR code data codewords using alphanumeric mode
;
; Algorithm (from Thonky QR Tutorial):
;   1. Mode indicator: 0010 (4 bits) = alphanumeric mode
;   2. Character count: 9 bits for Version 3
;   3. Encode character pairs: (C1 x 45 + C2) as 11-bit values
;   4. Encode remainder character (if odd): 6-bit value
;   5. Terminator: 0000 (up to 4 bits)
;   6. Pad to byte boundary with zeros
;   7. Fill remaining capacity with alternating $EC, $11 bytes
;
; Input capacity: 77 characters max for QR V3-L alphanumeric (ISO/IEC 18004)
; Practical limit: QR_URL_BUFFER_SIZE - 1 (63 chars with default 64-byte buffer)
; Output: 55 bytes of data codewords for V3-L

INCLUDE "data/qr/qr_constants.asm"


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Encode URL using alphanumeric mode
; Input:
;   - wQRURLBuffer: Null-terminated URL string (max 77 chars for V3-L per spec)
;                   Actual limit: QR_URL_BUFFER_SIZE - 1 (default 63 chars)
; Output:
;   - wQRCodewords: 55 bytes of encoded data for V3-L
;   - a: Number of bytes written (should be 55 for V3-L)
;   - Carry flag set on success, clear on error
; Destroys: all registers
EncodeAlphanumeric::
	; 0. Ensure the current version descriptor pointer is initialized
	call EnsureQRVersionLoaded

	; 1. Count characters in URL
	ld hl, wQRURLBuffer
	push hl            ; Save URL buffer start
	call QRStrLen
	pop hl             ; Restore URL buffer start

	; 2. Validate length against descriptor max_chars (offset 12)
	push af            ; Save character count
	push hl            ; Save URL buffer start
	call GetMaxChars   ; bc = max_chars
	pop hl             ; Restore URL buffer start
	pop de             ; d = character count (from a), e = flags (from f)
	ld a, d            ; a = character count (was in 'a' when pushed as af)
	; Compare with max_chars+1 (in bc)
	inc c              ; c = max_chars + 1
	cp c               ; Compare char_count with max_chars+1
	jp nc, .error      ; If char_count >= max_chars+1, error

	; Save character count
	ld [wQRCharCount], a

	; 3. Initialize bit position to 0
	xor a
	ld [wQRBitPosition], a

	; 4. Point hl to output buffer
	ld hl, wQRCodewords

	; 5. Write mode indicator (4 bits: 0010 = alphanumeric)
	ld bc, QR_MODE_ALPHANUMERIC  ; bc = 0b0010
	ld a, 4            ; 4 bits
	call WriteBits

	; 6. Write character count (use descriptor charcount_bits from offset 11)
	push hl            ; Save output buffer position
	call GetCharCountBits  ; a = charcount_bits (9 for V3)
	ld d, a            ; Save bit count in d
	ld a, [wQRCharCount]
	ld c, a
	ld b, 0            ; bc = character count
	ld a, d            ; a = bit count
	pop hl             ; Restore output buffer position
	call WriteBits

	; 7. Process character pairs
	; Strategy: Use DE for URL pointer, HL for output buffer pointer
	; This avoids resetting HL to wQRCodewords on every iteration
	; Note: HL already points to correct position from previous WriteBits calls
	ld de, wQRURLBuffer  ; de = URL string pointer
	; Don't reset HL - it already points to current output position
	ld a, [wQRCharCount]
	srl a              ; a = char_count / 2 (number of pairs)
	ld [wQRPairCount], a

.pair_loop
	ld a, [wQRPairCount]
	or a
	jr z, .pairsDone

	; Get first character (use DE for URL, avoid stack)
	ld a, [de]
	inc de             ; Move to second character
	push de            ; Save URL pointer
	push hl            ; Save output pointer
	call LookupAlphanumeric
	pop hl             ; Restore output pointer
	pop de             ; Restore URL pointer
	jp nc, .error      ; Invalid character
	ld b, a            ; Save value1 in b (not on stack)

	; Get second character
	ld a, [de]
	inc de             ; Move past second character
	push de            ; Save URL pointer
	push hl            ; Save output pointer
	push bc            ; Save value1
	call LookupAlphanumeric
	pop bc             ; Restore value1 (in b)
	pop hl             ; Restore output pointer
	pop de             ; Restore URL pointer
	jp nc, .error      ; Invalid character

	; Calculate value1 * 45 + value2
	ld c, a            ; Save value2 in c
	ld a, b            ; Get value1 from b
	push de            ; Save URL pointer
	push hl            ; Save output pointer (Multiply45 will overwrite HL!)
	push bc            ; Save both char values
	call Multiply45    ; hl = value1 * 45 (destroys HL)
	pop bc             ; Restore char values
	ld a, l
	add a, c           ; a = (value1*45) + value2 (low byte)
	ld c, a
	ld a, h
	adc a, 0           ; Add carry to high byte
	ld b, a            ; bc = pair value
	pop hl             ; Restore output pointer

	; Write 11 bits - HL now correctly points to output buffer
	ld a, 11
	call WriteBits     ; Returns updated hl

	; Restore URL pointer and continue
	pop de             ; Restore URL pointer (now points past both chars)

	; Decrement pair count
	ld a, [wQRPairCount]
	dec a
	ld [wQRPairCount], a

	jr .pair_loop

.pairsDone
	; 8. Handle remainder character (if odd count)
	; At this point: DE points past the last processed character
	;                HL points to current output position
	ld a, [wQRCharCount]
	and 1              ; Check if odd
	jr z, .noRemainder

	; Process last character (6 bits)
	; DE already points to the last (unpaired) character
	ld a, [de]         ; Load last character
	push hl            ; Save output pointer
	call LookupAlphanumeric
	pop hl             ; Restore output pointer
	jr nc, .error

	ld c, a
	ld b, 0            ; bc = remainder value
	ld a, 6
	call WriteBits     ; Returns updated hl

.noRemainder
	; 9. Write terminator (up to 4 bits of 0000)
	; Calculate how many terminator bits to add
	; Cap to min(4, bits_remaining_to_byte_boundary)
	ld a, [wQRBitPosition]
	or a
	jr z, .noTerminator ; If at byte boundary, no terminator needed

	; Calculate bits remaining to byte boundary
	ld b, a            ; b = current bit position
	ld a, 8
	sub b              ; a = bits to boundary (1-7)

	; Cap terminator to min(4, bits_remaining)
	cp 4
	jr c, .useRemaining ; If < 4, use actual remaining
	ld a, 4            ; Otherwise use 4
.useRemaining
	; a now contains safe number of terminator bits
	ld bc, 0           ; Value = 0
	; HL already points to current output position
	call WriteBits

.noTerminator
	; 10. Pad to byte boundary
	ld a, [wQRBitPosition]
	or a
	jr z, .byteAligned

	; Fill rest of current byte with zeros
	; (WriteBits already handles this)

.byteAligned
	; 11. Fill remaining capacity with $EC/$11 alternating
	; Calculate how many bytes we've written
	ld a, [wQRBitPosition]
	or a
	jr z, .onByteBoundary
	; If not on byte boundary, we have a partial byte
	; Move to next byte
	inc hl

.onByteBoundary
	; Calculate bytes written: hl - wQRCodewords
	push hl
	ld de, wQRCodewords
	or a               ; Clear carry
	ld a, l
	sub e
	ld c, a            ; c = bytes written (low)
	ld a, h
	sbc d
	ld b, a            ; bc = bytes written
	pop hl

	; We need to fill to total_data bytes (use descriptor)
	push hl
	push bc            ; Save bytes written
	call GetTotalDataBytes  ; bc = total_data (55 for V3)
	ld a, c            ; a = total_data (assumes < 256)
	pop bc             ; Restore bytes written
	sub c              ; a = bytes remaining
	pop hl
	jr z, .done        ; If 0, we're done

	ld b, a            ; b = bytes remaining
	ld a, QR_PAD_BYTE_1  ; Start with $EC

.pad_loop
	ld [hli], a        ; Write padding byte
	dec b
	jr z, .done

	; Alternate between $EC and $11
	cp QR_PAD_BYTE_1
	jr z, .useByte2
	ld a, QR_PAD_BYTE_1
	jr .pad_loop

.useByte2
	ld a, QR_PAD_BYTE_2
	jr .pad_loop

.done
	; Success! Return total_data bytes written (from descriptor)
	call GetTotalDataBytes  ; bc = total_data
	ld a, c            ; a = total_data (assumes < 256)
	scf
	ret

.error
	; Error - clear carry
	or a
	ret


; Lookup alphanumeric value for a character
; Input:
;   - a: ASCII character
; Output:
;   - a: Alphanumeric value (0-44)
;   - Carry flag set if valid character
; Destroys: hl, bc
LookupAlphanumeric::
	push de            ; Save de
	ld c, a            ; Save character in c
	ld hl, AlphanumericTable
	ld b, 0            ; b will hold the index counter

.search_loop
	ld a, [hli]        ; Load character from table
	cp c               ; Compare with target character
	jr z, .found       ; If match, we found it

	inc b              ; Increment index counter
	ld a, b
	cp AlphanumericTableLength  ; Check if we've searched all 45 chars
	jr c, .search_loop  ; Continue if b < 45

	; Not found - clear carry and return
	or a               ; Clear carry flag
	pop de
	ret

.found
	ld a, b            ; Return index in a
	scf                ; Set carry flag for success
	pop de
	ret


; Write N bits to the bit stream (simplified byte-oriented version)
; Input:
;   - bc: value to write (right-aligned, up to 16 bits)
;   - a: number of bits to write (must be 4, 6, 9, or 11 for our use case)
;   - hl: pointer to output buffer (will be updated)
;   - [wQRBitPosition]: current bit offset (0-7 within current byte)
; Output:
;   - hl: advanced to current write position
;   - [wQRBitPosition]: updated bit position
; Destroys: a, bc, de
;
; Note: This is a specialized version for QR encoding that writes bits
; one at a time. For production, a lookup table approach would be faster.
WriteBits::
	; Pre-align BC: shift left by (16 - num_bits) positions
	; This converts right-aligned input to left-aligned (MSB at bit 15)
	; so the existing shift-left loop will emit bits in the correct order
	push hl            ; Save output pointer

	ld d, a            ; d = num_bits (save for later)

	; Calculate shift amount: 16 - num_bits
	ld e, a            ; e = num_bits
	ld a, 16           ; a = 16
	sub e              ; a = 16 - num_bits
	or a               ; Check if shift amount is 0
	jr z, .aligned     ; If 16 bits, already aligned

	; Shift BC left by 'a' positions
	; sla c; rl b shifts the 16-bit value BC left by 1
	ld e, a            ; e = shift count
.pre_align_loop
	sla c              ; Shift C left (LSB = 0)
	rl b               ; Rotate B left with carry from C
	dec e              ; Decrement shift counter
	jr nz, .pre_align_loop

.aligned
	; BC is now left-aligned (MSB at bit 15)
	ld a, d            ; a = num_bits (restore)
	ld e, a            ; e = bit counter
	pop hl             ; Restore output pointer

.loop
	; Check if done
	ld a, e
	or a
	ret z

	; Get current bit position
	ld a, [wQRBitPosition]

	; If bit position is 0, we're at the start of a new byte
	or a
	jr nz, .notNewByte
	ld [hl], 0         ; Clear the byte

.notNewByte
	; Extract MSB from bc and write it
	; Check if bit 15 of bc is set (for up to 16-bit values)
	; We'll check bit (e-1) of bc

	; Shift bc left to get next bit into carry
	; sla c puts C[7] into carry, rl b puts B[7] (original bit 15) into carry
	sla c
	rl b

	; If carry set, set the corresponding bit in [hl]
	jr nc, .bitIsZero

	; Set bit at position [wQRBitPosition]
	push bc
	ld a, [wQRBitPosition]
	ld b, a
	ld a, $80          ; Start with bit 7
.shiftBit
	ld c, a
	ld a, b
	or a
	ld a, c
	jr z, .shifted
	srl a              ; Shift right to get to correct bit position
	dec b
	jr .shiftBit
.shifted
	or [hl]            ; OR with current byte
	ld [hl], a
	pop bc

.bitIsZero
	; Increment bit position
	ld a, [wQRBitPosition]
	inc a
	cp 8
	jr nz, .sameByte

	; Move to next byte
	inc hl
	xor a              ; Reset bit position to 0

.sameByte
	ld [wQRBitPosition], a

	; Decrement bits remaining
	dec e
	jr .loop


; ============================================================
; HELPER FUNCTIONS
; ============================================================

; Multiply a by 45 (for pair encoding)
; Input: a = value (0-44)
; Output: hl = a * 45
; Destroys: de, bc
Multiply45::
	; Use approach: 45 = 9 * 5, so a * 45 = (a * 9) * 5
	; Step 1: Calculate a * 9 = a * 8 + a
	; Step 2: Multiply result by 5

	ld l, a            ; hl = a
	ld h, 0

	; Save original value
	ld c, l
	ld b, h            ; bc = a

	; hl = a * 8
	add hl, hl         ; hl = a * 2
	add hl, hl         ; hl = a * 4
	add hl, hl         ; hl = a * 8

	; hl = a * 8 + a = a * 9
	add hl, bc         ; hl = a * 9

	; Now multiply by 5: hl * 5 = hl * 4 + hl
	ld d, h
	ld e, l            ; de = a * 9 (save it)

	add hl, hl         ; hl = (a*9) * 2
	add hl, hl         ; hl = (a*9) * 4

	add hl, de         ; hl = (a*9)*4 + (a*9) = (a*9)*5 = a*45

	ret


	; Count characters in null-terminated string
	; Input: hl = pointer to string
	; Output: a = character count
	; Destroys: hl
QRStrLen::
	push bc           ; Save bc (we'll use b as counter)
	ld b, 0           ; Initialize counter to 0

.loop
	ld a, [hl]        ; Load byte from [hl]
	or a              ; Check if byte is 0 (null terminator)
	jr z, .done       ; If zero, we're done
	inc b             ; Increment counter
	inc hl            ; Move to next character
	jr .loop          ; Repeat

.done
	ld a, b           ; Return count in a
	pop bc            ; Restore bc
	ret
