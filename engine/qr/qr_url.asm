SECTION "QR URL Builder", ROMX

; QR Code Generator - URL Builder
; =================================
;
; Builds QR code URLs from generic game data
;
; URL Format: HTTP://GBQR.US/GAME{op}/{trainerID_high}/{hexdata}
; Example:    HTTP://GBQR.US/GAME01/AB/001C4E
;
; Character Budget (47 char max):
;   HTTP://GBQR.US/  = 16 chars | Base URL
;   GAME0            =  5 chars | Game prefix
;   {op}             =  1 char  | Operation byte (0-9)
;   /                =  1 char  | Separator
;   {trainerID_high} =  2 chars | Trainer ID high byte (hex)
;   /                =  1 char  | Separator
;   {hexdata}        = variable | Hex-encoded byte sequence
;   Total: 26 + hexdata length (21 chars remaining for hex data)


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Build QR code URL from game data
; Input:
;   - b: Operation byte (encoded in URL as GAME0{b})
;   - de: Trainer ID (2 bytes, little-endian: e=low, d=high)
;   - hl: Pointer to byte sequence to encode as hex
;   - c: Length of byte sequence (in bytes)
; Output:
;   - wQRURLBuffer: Null-terminated URL string
;   - a: URL length (not including null)
;   - Carry flag set on success
; Destroys: bc, de, hl
;
; URL Format: HTTP://GBQR.US/GAME{op}/{trainerID_high}/{hexdata}
; Example: b=1, de=$ABC4, hl->[$00,$1C,$4E] generates:
;          HTTP://GBQR.US/GAME01/AB/001C4EX
BuildQRURL::
	; Save input parameters in scratch memory (can't use stack efficiently)
	; Store: operation byte, trainer ID, hex data pointer, hex data length
	ld a, b
	ld [wQRRowBuffer], a     ; Save operation byte
	ld a, c
	ld [wQRRowBuffer + 1], a ; Save hex data length
	ld a, e
	ld [wQRRowBuffer + 2], a ; Save trainer ID low
	ld a, d
	ld [wQRRowBuffer + 3], a ; Save trainer ID high
	ld a, l
	ld [wQRRowBuffer + 4], a ; Save hex data pointer low
	ld a, h
	ld [wQRRowBuffer + 5], a ; Save hex data pointer high

	; Set up destination pointer
	ld hl, wQRURLBuffer
	ld de, wQRURLBuffer
	push de                ; Save start address for length calculation

	; 1. Copy base URL "HTTP://GBQR.US/" (16 bytes)
	push hl
	ld de, BaseURL
	ld bc, BaseURLLength
	call CopyData
	pop hl
	ld de, BaseURLLength
	add hl, de             ; Advance hl by BaseURLLength

	; 2. Append game constant "GAME0" (5 bytes)
	push hl
	ld de, GameConstant
	ld bc, GameConstantLength
	call CopyData
	pop hl
	ld de, GameConstantLength
	add hl, de

	; 3. Append operation byte as single hex digit
	ld a, [wQRRowBuffer]   ; Get operation byte
	add "0"                ; Convert to ASCII digit (assumes 0-9)
	ld [hli], a            ; Write operation digit

	; 4. Append separator "/"
	ld a, "/"
	ld [hli], a

	; 5. Convert Trainer ID high byte to 2-char hex
	ld a, [wQRRowBuffer + 3]  ; Get trainer ID high byte
	call ByteToHex            ; Converts to hex and advances hl

	; 6. Append separator "/"
	ld a, "/"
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


; Helper function: Copy data from source to destination
; Input:
;   - de: source address
;   - bc: length
;   - hl: destination address (updated)
; Output:
;   - hl: advanced by bc bytes
; Destroys: a, bc, de, hl
CopyData:
	ld a, [de]             ; Load byte from source
	ld [hli], a            ; Write to dest and increment hl
	inc de                 ; Increment source
	dec bc                 ; Decrement counter
	ld a, b                ; Check if bc == 0
	or c
	jr nz, CopyData        ; Continue if not zero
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

; Base URL (16 characters)
BaseURL:
	db "HTTP://GBQR.US/"
BaseURLEnd:
DEF BaseURLLength EQU BaseURLEnd - BaseURL

; Game prefix constant (5 characters)
; The operation byte is appended as a single digit
GameConstant:
	db "GAME0"
GameConstantEnd:
DEF GameConstantLength EQU GameConstantEnd - GameConstant



; ============================================================
; HELPER DATA
; ============================================================

; Hex character lookup table
HexChars:
	db "0123456789ABCDEF"


; ============================================================
; USAGE EXAMPLE
; ============================================================
;
; Example: Build URL for operation 1 with Trainer ID $ABC4 and hex data
;
;   ld b, 1                    ; Operation byte
;   ld de, $ABC4               ; Trainer ID (e=$C4 low, d=$AB high)
;   ld hl, HexDataBuffer       ; Pointer to hex data bytes
;   ld c, 3                    ; Length of hex data (3 bytes)
;
;   ; HexDataBuffer contains: $00, $1C, $4E
;
;   call BuildQRURL
;   jr nc, .error
;
;   ; wQRURLBuffer now contains:
;   ; "HTTP://GBQR.US/GAME01/AB/001C4E\0"
;   ;  H  T  T  P  :  /  /  G  B  Q  R  .  U  S  /
;   ;  G  A  M  E  0  1  /  A  B  /  0  0  1  C  4  E \0
;
;   ; a contains length (32)
;
; ============================================================


; ============================================================
; TEST VECTORS
; ============================================================
;
; Test Case 1: Operation 1, TID $ABC4, hex data [$00, $1C, $4E]
;   Input:  b=1, de=$ABC4, hl->[$00,$1C,$4E], c=3
;   Output: "HTTP://GBQR.US/GAME01/AB/001C4E"
;   Length: 32
;
; Test Case 2: Operation 2, TID $4242, hex data [$15, $14, $2E]
;   Input:  b=2, de=$4242, hl->[$15,$14,$2E], c=3
;   Output: "HTTP://GBQR.US/GAME02/42/15142E"
;   Length: 32
;
; Test Case 3: Operation 0, TID $0096, hex data [$00, $49, $6E]
;   Input:  b=0, de=$0096, hl->[$00,$49,$6E], c=3
;   Output: "HTTP://GBQR.US/GAME00/00/00496E"
;   Length: 32
;
; ============================================================
