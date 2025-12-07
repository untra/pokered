; SECTION "QR URL Builder", ROMX

; QR Code Generator - URL Builder
; =================================
;
; Builds QR code URLs from generic game data
;
; URL Format: {QR_BASE_URL}{op}/{playerID_hex}/{hexdata}
; Example:    HTTP://GBQR.US/GAME01/ABC4/001C4E
;
; Character Budget:
;   QR Spec V3-L:    77 chars max (ISO/IEC 18004)
;   WRAM Constraint: QR_URL_BUFFER_SIZE - 1 (null terminator)
;   Default Config:  64 bytes buffer = 63 chars max
;
;   {QR_BASE_URL}    = 21 chars (configurable, includes game ID)
;   {op}             =  1 char  | Operation character (ASCII 0-9, A-F)
;   /                =  1 char  | Separator
;   {playerID}       =  4 chars | Player ID (2 bytes, full hex encoding)
;   /                =  1 char  | Separator
;   {hexdata}        = variable | Hex-encoded payload byte sequence
;   Total: 28 + hexdata length
;
;   With default 64-byte buffer: 63 - 28 = 35 chars payload = 17 bytes max
;
; Configuration: Base URL defined in data/qr/qr_config.asm


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Build QR code URL from game data
; Input:
;   - b: Operation byte (ASCII character: 0x30-0x46 = '0'-'9','A'-'F')
;   - de: Player ID (2 bytes, little-endian: e=low, d=high)
;   - hl: Pointer to byte sequence to encode as hex (payload data)
;   - c: Length of byte sequence (in bytes)
; Output:
;   - wQRURLBuffer: Null-terminated URL string
;   - a: URL length (not including null)
;   - Carry flag set on success
; Destroys: bc, de, hl
;
; URL Format: {QR_BASE_URL}{op}/{playerID_full}/{hexdata}
; Example: b='1', de=$ABC4, hl->[$00,$1C,$4E], c=3 generates:
;          HTTP://GBQR.US/GAME01/ABC4/001C4E
BuildQRURL::
	; Save input parameters in scratch memory (can't use stack efficiently)
	; Store: operation byte, player ID, hex data pointer, hex data length
	ld a, b
	ld [wQRRowBuffer], a     ; Save operation byte
	ld a, c
	ld [wQRRowBuffer + 1], a ; Save hex data length
	ld a, e
	ld [wQRRowBuffer + 2], a ; Save player ID low
	ld a, d
	ld [wQRRowBuffer + 3], a ; Save player ID high
	ld a, l
	ld [wQRRowBuffer + 4], a ; Save hex data pointer low
	ld a, h
	ld [wQRRowBuffer + 5], a ; Save hex data pointer high

	; Buffer overflow check: Calculate total URL length before building
	; total_len = base_len + 1 (op) + 1 (/) + 4 (player) + 1 (/) + (payload*2)
	ld a, c                  ; Get payload length in bytes
	sla a                    ; Multiply by 2 (hex encoding: 2 chars per byte)
	add a, QR_BASE_URL_LENGTH + 7  ; Add fixed overhead

	; Check against buffer capacity (QR_URL_BUFFER_SIZE - 1 for null terminator)
	cp QR_URL_BUFFER_SIZE
	jr nc, .bufferOverflow   ; If total_len >= buffer_size, overflow

	; Check against QR spec limit (77 chars for V3-L)
	cp 77 + 1
	jr nc, .urlExceedsSpec   ; If total_len > 77, exceeds QR capacity

	; Set up destination pointer
	ld hl, wQRURLBuffer
	ld de, wQRURLBuffer
	push de                ; Save start address for length calculation

	; 1. Copy base URL (configurable, includes game identifier)
	push hl
	ld de, BaseURL
	ld bc, BaseURLLength
	call QRCopyData
	pop hl
	ld de, BaseURLLength
	add hl, de             ; Advance hl by BaseURLLength

	; 2. Append operation byte (already ASCII character, write directly)
	ld a, [wQRRowBuffer]   ; Get operation byte (ASCII '0'-'9','A'-'F')
	ld [hli], a            ; Write operation character

	; 3. Append separator "/" (ASCII $2F - NOT Pokemon charmap!)
	ld a, $2F
	ld [hli], a

	; 4. Convert Player ID high byte to 2-char hex
	ld a, [wQRRowBuffer + 3]  ; Get player ID high byte
	call ByteToHex            ; Converts to hex and advances hl

	; 5. Convert Player ID low byte to 2-char hex (full 4-char player ID)
	ld a, [wQRRowBuffer + 2]  ; Get player ID low byte
	call ByteToHex            ; Converts to hex and advances hl

	; 6. Append separator "/" (ASCII $2F - NOT Pokemon charmap!)
	ld a, $2F
	ld [hli], a

	; 7. Encode hex data bytes
	ld a, [wQRRowBuffer + 1]  ; Get hex data length
	or a                      ; Check if length is 0
	jr z, .skipHexData

	; Load hex data pointer into de
	ld a, [wQRRowBuffer + 4]
	ld e, a
	ld a, [wQRRowBuffer + 5]
	ld d, a

	; Load counter
	ld a, [wQRRowBuffer + 1]
	ld b, a                   ; b = loop counter

.hexDataLoop:
	ld a, [de]                ; Load byte from hex data
	inc de                    ; Advance pointer
	push bc
	push de
	call ByteToHex            ; Convert and write to URL
	pop de
	pop bc
	dec b                     ; Decrement counter
	jr nz, .hexDataLoop       ; Continue if more bytes

.skipHexData:
	; 8. Write null terminator
	xor a
	ld [hl], a                ; Write null terminator (hl now points to null byte)

	; 9. Calculate length and return
	; Length = current hl - start address
	pop de                    ; Restore start address to de
	or a                      ; Clear carry
	ld a, l
	sub e                     ; a = low byte difference
	ld c, a                   ; Save in c
	ld a, h
	sbc d                     ; a = high byte difference (should be 0)

	ld a, c                   ; Return length in a

	; Set carry flag for success
	scf

	ret

.bufferOverflow:
	; URL exceeds wQRURLBuffer capacity
	; Return carry clear to indicate error
	pop de                    ; Clean up stack (start address)
	xor a                     ; Clear carry flag
	ret

.urlExceedsSpec:
	; URL exceeds V3-L QR code capacity (77 chars)
	; Return carry clear to indicate error
	pop de                    ; Clean up stack (start address)
	xor a                     ; Clear carry flag
	ret


; Helper function: Copy data from source to destination
; Input:
;   - de: source address
;   - bc: length
;   - hl: destination address (updated)
; Output:
;   - hl: advanced by bc bytes
; Destroys: a, bc, de, hl
QRCopyData:
	ld a, [de]             ; Load byte from source
	ld [hli], a            ; Write to dest and increment hl
	inc de                 ; Increment source
	dec bc                 ; Decrement counter
	ld a, b                ; Check if bc == 0
	or c
	jr nz, QRCopyData        ; Continue if not zero
	ret


; Convert byte to 2-character hex string
; Input:
;   - a: byte to convert
;   - hl: destination pointer
; Output:
;   - [hl] and [hl+1]: two hex characters
;   - hl: advanced by 2
; Destroys: a, b, c, de
ByteToHex::
	; Save byte in b for later
	ld b, a

	; Extract high nibble (byte >> 4)
	swap a          ; Swap nibbles: 0xAB -> 0xBA
	and $0F         ; Mask low nibble: 0xBA -> 0x0A

	; Convert to hex character using lookup table
	ld de, HexChars
	add e           ; de = HexChars + nibble value
	ld e, a
	ld a, [de]      ; Load hex character from table

	; Write high nibble character
	ld [hli], a     ; Write to [hl] and increment hl

	; Extract low nibble from original byte
	ld a, b         ; Restore original byte
	and $0F         ; Mask low nibble: 0xAB -> 0x0B

	; Convert to hex character
	ld de, HexChars
	add e           ; de = HexChars + nibble value
	ld e, a
	ld a, [de]      ; Load hex character from table

	; Write low nibble character
	ld [hli], a     ; Write to [hl] and increment hl

	ret


; Convert 8-bit value to 3-digit decimal string
; Input:
;   - a: value to convert (0-255)
;   - hl: destination pointer
; Output:
;   - [hl], [hl+1], [hl+2]: three decimal digits
;   - hl: advanced by 3
; Destroys: a, bc, de
ByteToDec3::
	ld c, a         ; Save original value in c
	ld b, 0         ; b will hold hundreds digit

	; Extract hundreds digit (divide by 100)
	; Since max value is 255, hundreds can only be 0, 1, or 2
.div100Loop
	cp 100          ; Compare a with 100
	jr c, .div100Done ; If a < 100, done
	sub 100         ; a = a - 100
	inc b           ; Increment hundreds counter
	jr .div100Loop

.div100Done
	; Now: b = hundreds digit (0-2), a = remainder (0-99)

	; Convert hundreds to ASCII and write
	push af         ; Save remainder
	ld a, b
	add "0"         ; Convert to ASCII
	ld [hli], a     ; Write and increment hl
	pop af          ; Restore remainder

	; Extract tens digit (divide remainder by 10)
	ld b, 0         ; b will hold tens digit
.div10Loop
	cp 10           ; Compare a with 10
	jr c, .div10Done ; If a < 10, done
	sub 10          ; a = a - 10
	inc b           ; Increment tens counter
	jr .div10Loop

.div10Done
	; Now: b = tens digit (0-9), a = ones digit (0-9)

	; Convert tens to ASCII and write
	push af         ; Save ones digit
	ld a, b
	add "0"         ; Convert to ASCII
	ld [hli], a     ; Write and increment hl
	pop af          ; Restore ones digit

	; Convert ones to ASCII and write
	add "0"         ; Convert to ASCII
	ld [hli], a     ; Write and increment hl

	ret


; ============================================================
; CONSTANTS
; ============================================================

; Base URL (configurable in data/qr/qr_config.asm)
; Includes game identifier (e.g., "HTTP://GBQR.US/GAME0")
; MUST use explicit ASCII bytes - Pokemon charmap converts string literals!
BaseURL:
	db $48, $54, $54, $50, $3A, $2F, $2F  ; "HTTP://"
	db $47, $42, $51, $52, $2E            ; "GBQR."
	db $55, $53, $2F                      ; "US/"
	db $47, $41, $4D, $45, $30            ; "GAME0"
BaseURLEnd:
DEF BaseURLLength EQU QR_BASE_URL_LENGTH



; ============================================================
; HELPER DATA
; ============================================================

; Hex character lookup table (explicit ASCII bytes)
; MUST use explicit ASCII bytes - Pokemon charmap converts string literals!
HexChars:
	db $30, $31, $32, $33, $34, $35, $36, $37  ; "01234567"
	db $38, $39, $41, $42, $43, $44, $45, $46  ; "89ABCDEF"


; ============================================================
; USAGE EXAMPLE
; ============================================================
;
; Example: Build URL for operation '1' with Player ID $ABC4 and payload data
;
;   ld b, '1'                  ; Operation character (ASCII '1' = 0x31)
;   ld de, $ABC4               ; Player ID (e=$C4 low, d=$AB high)
;   ld hl, PayloadBuffer       ; Pointer to payload bytes
;   ld c, 3                    ; Length of payload (3 bytes)
;
;   ; PayloadBuffer contains: $00, $1C, $4E
;
;   call BuildQRURL
;   jr nc, .error
;
;   ; wQRURLBuffer now contains:
;   ; "HTTP://GBQR.US/GAME01/ABC4/001C4E\0"
;   ;  H  T  T  P  :  /  /  G  B  Q  R  .  U  S  /  G  A  M  E  0  1  /
;   ;  A  B  C  4  /  0  0  1  C  4  E \0
;
;   ; a contains length (34)
;
; ============================================================


; ============================================================
; TEST VECTORS (with default config: QR_BASE_URL = "HTTP://GBQR.US/GAME0")
; ============================================================
;
; Test Case 1: Operation '1', Player ID $ABC4, payload [$00, $1C, $4E]
;   Input:  b='1' (0x31), de=$ABC4, hl->[$00,$1C,$4E], c=3
;   Output: "HTTP://GBQR.US/GAME01/ABC4/001C4E"
;   Length: 34
;
; Test Case 2: Operation '2', Player ID $4242, payload [$15, $14, $2E]
;   Input:  b='2' (0x32), de=$4242, hl->[$15,$14,$2E], c=3
;   Output: "HTTP://GBQR.US/GAME02/4242/15142E"
;   Length: 34
;
; Test Case 3: Operation 'H', Player ID $0096, payload [$09, $C4]
;   Input:  b='H' (0x48), de=$0096, hl->[$09,$C4], c=2
;   Output: "HTTP://GBQR.US/GAME0H/0096/09C4"
;   Length: 32
;
; Test Case 4: Operation '5', Player ID $FFFF, payload [$DE, $AD, $BE, $EF]
;   Input:  b='5' (0x35), de=$FFFF, hl->[$DE,$AD,$BE,$EF], c=4
;   Output: "HTTP://GBQR.US/GAME05/FFFF/DEADBEEF"
;   Length: 36
;
; ============================================================
