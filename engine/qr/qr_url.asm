SECTION "QR URL Builder", ROMX

; QR Code Generator - URL Builder
; =================================
;
; Builds the QR code URL from game data
;
; URL Format: HTTP://GBQR.US/[6HEX]/[2HEX]/[ADDITIONAL]
; Example:    HTTP://GBQR.US/GAME01/AB/001C4EX
;
; Character Budget (47 char max):
;   HTTP://GBQR.US/  = 16 chars | Base URL
;   GAME01           =  6 chars | Constant (game version identifier)
;   /                =  1 char  | Separator
;   AB               =  2 chars | Trainer ID high byte
;   /                =  1 char  | Separator
;   001C4EX          =  7 chars | Species (3) + TID low (2) + extra (2)
;   Total: 33 chars (14 chars remaining for expansion)


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Build QR code URL from game data
; Input:
;   - wPokedexNum: Pokémon species number (1-151)
;   - wPlayerID: Trainer ID (2 bytes)
; Output:
;   - wQRURLBuffer: Null-terminated URL string
;   - a: URL length (not including null)
;   - Carry flag set on success
; Destroys: bc, de, hl
BuildQRURL::
	; Set up destination pointer and save start address
	ld hl, wQRURLBuffer
	push hl                ; Save start address for length calculation

	; 1. Copy base URL "HTTP://GBQR.US/" (15 bytes)
	ld de, BaseURL
	ld bc, BaseURLLength
	call CopyData

	; 2. Append game constant "GAME01" (6 bytes)
	ld de, GameConstant
	ld bc, GameConstantLength
	call CopyData

	; 3. Append separator "/"
	ld a, "/"
	ld [hli], a

	; 4. Convert Trainer ID high byte to 2-char hex
	ld a, [wPlayerID + 1]  ; Get high byte of trainer ID
	call ByteToHex         ; Converts to hex and advances hl

	; 5. Append separator "/"
	ld a, "/"
	ld [hli], a

	; 6. Convert species number to 3-digit decimal
	ld a, [wPokedexNum]    ; Get species number
	call ByteToDec3        ; Converts to decimal and advances hl

	; 7. Convert Trainer ID low byte to 2-char hex
	ld a, [wPlayerID]      ; Get low byte of trainer ID
	call ByteToHex         ; Converts to hex and advances hl

	; 8. Append extra data "EX" (2 bytes)
	ld de, ExtraSuffix
	ld bc, ExtraSuffixLength
	call CopyData

	; 9. Write null terminator
	xor a
	ld [hl], a             ; Write null terminator (hl now points to null byte)

	; 10. Calculate length and return
	; Length = current hl - start address
	pop de                 ; Restore start address to de
	or a                   ; Clear carry
	ld a, l
	sub e                  ; a = low byte difference
	ld c, a                ; Save low byte
	ld a, h
	sbc d                  ; a = high byte difference (should be 0)
	; Length is now in c (should be 32)

	ld a, c                ; Return length in a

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

; Game version constant (6 characters)
; This identifies the ROM version (Red, Blue, Yellow, etc.)
GameConstant:
	db "GAME01"
GameConstantEnd:
DEF GameConstantLength EQU GameConstantEnd - GameConstant

; Extra suffix (2 characters)
; Could encode additional data like version, language, etc.
ExtraSuffix:
	db "EX"
ExtraSuffixEnd:
DEF ExtraSuffixLength EQU ExtraSuffixEnd - ExtraSuffix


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
; Example: Build URL for Pikachu (#25) with Trainer ID $1234
;
;   ld a, 25
;   ld [wPokedexNum], a
;   ld hl, $1234
;   ld [wPlayerID], hl
;
;   call BuildQRURL
;   jr nc, .error
;
;   ; wQRURLBuffer now contains:
;   ; "HTTP://GBQR.US/GAME01/12/02534EX\0"
;   ;  H  T  T  P  :  /  /  G  B  Q  R  .  C  O  /
;   ;  G  A  M  E  0  1  /  1  2  /  0  2  5  3  4  E  X \0
;
;   ; a contains length (32)
;
; ============================================================


; ============================================================
; TEST VECTORS
; ============================================================
;
; Test Case 1: Bulbasaur (#1), TID $ABC4
;   Input:  wPokedexNum = 1, wPlayerID = $ABC4
;   Output: "HTTP://GBQR.US/GAME01/AB/001C4EX"
;   Length: 32
;
; Test Case 2: Mew (#151), TID $4242
;   Input:  wPokedexNum = 151, wPlayerID = $4242
;   Output: "HTTP://GBQR.US/GAME01/42/15142EX"
;   Length: 32
;
; Test Case 3: Charmander (#4), TID $0096
;   Input:  wPokedexNum = 4, wPlayerID = $0096
;   Output: "HTTP://GBQR.US/GAME01/00/00496EX"
;   Length: 32
;
; ============================================================
