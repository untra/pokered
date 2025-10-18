; QR Code Generator - Alphanumeric Encoder
; ==========================================
;
; Encodes URL string into QR code data codewords using alphanumeric mode
;
; Algorithm (from Thonky QR Tutorial):
;   1. Mode indicator: 0010 (4 bits) = alphanumeric mode
;   2. Character count: 9 bits for Version 3
;   3. Encode character pairs: (C1 × 45 + C2) as 11-bit values
;   4. Encode remainder character (if odd): 6-bit value
;   5. Terminator: 0000 (up to 4 bits)
;   6. Pad to byte boundary with zeros
;   7. Fill remaining capacity with alternating $EC, $11 bytes
;
; Input capacity: 47 characters max for QR V3 alphanumeric
; Output: 44 bytes of data codewords


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Encode URL using alphanumeric mode
; Input:
;   - wQRURLBuffer: Null-terminated URL string (max 47 chars)
; Output:
;   - wQRCodewords: 44 bytes of encoded data
;   - a: Number of bytes written (should be 44)
;   - Carry flag set on success
; Destroys: all registers
EncodeAlphanumeric::
	; TODO: Implement alphanumeric encoding
	;
	; Algorithm:
	;   1. Count characters in URL (stop at null)
	;   2. Validate length (<= 47)
	;   3. Write mode indicator (0010) to bit stream
	;   4. Write character count (9 bits) to bit stream
	;   5. Process character pairs:
	;      - Lookup each character in alphanumeric table
	;      - Calculate: value1 * 45 + value2
	;      - Write as 11-bit value to bit stream
	;   6. Process remainder character (if odd count):
	;      - Lookup character value
	;      - Write as 6-bit value to bit stream
	;   7. Write terminator (0000, up to 4 bits)
	;   8. Pad to byte boundary with zeros
	;   9. Fill remaining 44 bytes with $EC/$11 alternating
	;
	; Test:
	;   URL: "HTTP://GBQR.CO/GAME01/AB/001C4EX"
	;   Expected first bytes: $21 $03 $1A $A6 $5F ...
	;   (Compare with TestData_Bulbasaur in test_fixtures.asm)

	; Placeholder
	xor a
	ret


; Lookup alphanumeric value for a character
; Input:
;   - a: ASCII character
; Output:
;   - a: Alphanumeric value (0-44)
;   - Carry flag set if valid character
; Destroys: hl
LookupAlphanumeric::
	; TODO: Implement character lookup
	;
	; Alphanumeric table (45 characters):
	;   0-9  -> values 0-9
	;   A-Z  -> values 10-35
	;   SPACE -> value 36
	;   $ % * + - . / : -> values 37-44
	;
	; Algorithm:
	;   1. Check if character is in valid range
	;   2. Search AlphanumericTable for character
	;   3. Return index if found
	;   4. Set carry on success, clear on failure

	scf  ; Placeholder: always succeed
	ret


; Write N bits to the bit stream
; Input:
;   - bc: value to write (right-aligned)
;   - a: number of bits to write (1-16)
;   - hl: pointer to current byte in output buffer
;   - d: current bit position in byte (0-7)
; Output:
;   - hl: updated output pointer
;   - d: updated bit position
; Destroys: a, bc, e
WriteBits::
	; TODO: Implement bit-level writing
	;
	; This is the most complex part of encoding.
	; Bits are written MSB first, packed into bytes.
	;
	; Example: Write 11 bits with value $1CD (0b00111001101)
	;   Current byte: [hl] = $21 (0b00100001), bit position d = 0
	;   After writing:
	;     Byte 0: $21 (unchanged, already had first 8 bits)
	;     Byte 1: $CD >> 3 = need to shift and combine
	;
	; Algorithm:
	;   1. While bits_remaining > 0:
	;      a. Calculate bits_in_current_byte = 8 - bit_position
	;      b. Take min(bits_in_current_byte, bits_remaining)
	;      c. Extract those bits from value
	;      d. Shift and OR into current byte
	;      e. Update bit_position and byte pointer
	;      f. Decrement bits_remaining

	ret


; ============================================================
; CONSTANTS
; ============================================================

; Mode indicator for alphanumeric
QR_MODE_ALPHANUMERIC EQU %0010  ; 4 bits

; Character count bit length for Version 3
QR_CHARCOUNT_BITS EQU 9  ; 9 bits for V3

; Padding bytes
QR_PAD_BYTE_1 EQU $EC
QR_PAD_BYTE_2 EQU $11

; Data capacity for Version 3
QR_DATA_CAPACITY EQU 44  ; bytes


; ============================================================
; DATA TABLES
; ============================================================

; Alphanumeric character table (45 characters)
; Characters are in order: 0-9, A-Z, SPACE, $%*+-./:
AlphanumericTable:
	db "0123456789"           ; 0-9
	db "ABCDEFGHIJKLMNOPQRSTUVWXYZ"  ; 10-35
	db " "                     ; 36
	db "$%*+-./:"              ; 37-44
AlphanumericTableEnd:
AlphanumericTableLength EQU AlphanumericTableEnd - AlphanumericTable


; ============================================================
; HELPER FUNCTIONS
; ============================================================

; Multiply a by 45 (for pair encoding)
; Input: a = value
; Output: hl = a * 45
; Destroys: de
Multiply45::
	; TODO: Implement multiplication
	;
	; Optimization: 45 = 32 + 8 + 4 + 1
	; So: a * 45 = (a << 5) + (a << 3) + (a << 2) + a
	;
	; Algorithm:
	;   1. Save a in l
	;   2. Calculate a << 5 (a * 32)
	;   3. Add a << 3 (a * 8)
	;   4. Add a << 2 (a * 4)
	;   5. Add a (a * 1)
	;   6. Result in hl

	ld hl, 0  ; Placeholder
	ret


; Count characters in null-terminated string
; Input: hl = pointer to string
; Output: a = character count
; Destroys: hl
StrLen::
	; TODO: Count characters until null
	;
	; Algorithm:
	;   1. Initialize counter to 0
	;   2. Load byte from [hl]
	;   3. If byte is 0, return counter
	;   4. Increment counter and hl
	;   5. Repeat from step 2

	xor a  ; Placeholder
	ret


; ============================================================
; TEST CASES
; ============================================================
;
; Test Case 1: "AB" (2 characters)
;   Mode: 0010 (4 bits)
;   Count: 000000010 (9 bits, value=2)
;   Pair AB: A=10, B=11 -> 10*45+11 = 461 = 0b00111001101 (11 bits)
;   Terminator: 0000 (4 bits)
;   Total bits: 4 + 9 + 11 + 4 = 28 bits = 3.5 bytes
;   Padded to 4 bytes, then filled to 44 bytes with $EC/$11
;
;   Expected bytes:
;     Byte 0: 0010_0000 = $20 (mode + count high)
;     Byte 1: 0001_0001 = $11 (count low + pair high)
;     Byte 2: 1100_1101 = $CD (pair low + terminator)
;     Byte 3: $EC (first padding byte)
;     Byte 4: $11 (second padding byte)
;     ...continuing $EC/$11 pattern to byte 43
;
; Test Case 2: "HTTP://GBQR.CO/GAME01/AB/001C4EX"
;   Length: 32 characters
;   Mode: 0010
;   Count: 000100000 (9 bits, value=32)
;   16 pairs + no remainder
;   Expected: See TestData_Bulbasaur in test_fixtures.asm
;
; ============================================================


; ============================================================
; PERFORMANCE NOTES
; ============================================================
; - String length check: ~50 cycles
; - Mode + count writing: ~100 cycles
; - Pair encoding: ~200 cycles per pair (16 pairs = 3200 cycles)
; - Padding: ~500 cycles
; - Total: ~4000 cycles (~0.24 seconds at 1.05 MHz)
; ============================================================
