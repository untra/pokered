; QR Code Generator - URL Builder
; =================================
;
; Builds the QR code URL from game data
;
; URL Format: HTTP://GBQR.CO/[6HEX]/[2HEX]/[ADDITIONAL]
; Example:    HTTP://GBQR.CO/GAME01/AB/001C4EX
;
; Character Budget (47 char max):
;   HTTP://GBQR.CO/  = 16 chars | Base URL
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
	; TODO: Implement URL building
	;
	; Algorithm:
	;   1. Copy base URL "HTTP://GBQR.CO/" to wQRURLBuffer
	;   2. Append game constant "GAME01"
	;   3. Append separator "/"
	;   4. Convert Trainer ID high byte to 2-char hex
	;   5. Append separator "/"
	;   6. Convert species number to 3-digit decimal
	;   7. Convert Trainer ID low byte to 2-char hex
	;   8. Append extra data "EX" (placeholder)
	;   9. Write null terminator
	;   10. Return length in a
	;
	; Test:
	;   wPokedexNum = 1, wPlayerID = $ABC4
	;   Expected: "HTTP://GBQR.CO/GAME01/AB/001C4EX"
	;   Length: 32

	; Placeholder
	xor a
	ret


; Convert byte to 2-character hex string
; Input:
;   - a: byte to convert
;   - hl: destination pointer
; Output:
;   - [hl] and [hl+1]: two hex characters
;   - hl: advanced by 2
; Destroys: a, b
ByteToHex::
	; TODO: Convert byte to hex
	;
	; Example: a=$AB -> [hl]='A', [hl+1]='B'
	;
	; Algorithm:
	;   1. Save byte in b
	;   2. Extract high nibble (byte >> 4)
	;   3. Convert to ASCII hex character
	;   4. Write to [hl], increment hl
	;   5. Extract low nibble (byte & $0F)
	;   6. Convert to ASCII hex character
	;   7. Write to [hl], increment hl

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
	; TODO: Convert byte to 3-digit decimal
	;
	; Example: a=151 -> [hl]='1', [hl+1]='5', [hl+2]='1'
	;          a=1   -> [hl]='0', [hl+1]='0', [hl+2]='1'
	;
	; Algorithm:
	;   1. Divide by 100 -> hundreds digit
	;   2. Remainder divide by 10 -> tens digit
	;   3. Remainder -> ones digit
	;   4. Convert each to ASCII ('0' + digit)
	;   5. Write to destination

	ret


; ============================================================
; CONSTANTS
; ============================================================

; Base URL (16 characters)
BaseURL:
	db "HTTP://GBQR.CO/"
BaseURLLength EQU $ - BaseURL

; Game version constant (6 characters)
; This identifies the ROM version (Red, Blue, Yellow, etc.)
GameConstant:
	db "GAME01"
GameConstantLength EQU $ - GameConstant

; Extra suffix (2 characters)
; Could encode additional data like version, language, etc.
ExtraSuffix:
	db "EX"
ExtraSuffixLength EQU $ - ExtraSuffix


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
;   ; "HTTP://GBQR.CO/GAME01/12/02534EX\0"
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
;   Output: "HTTP://GBQR.CO/GAME01/AB/001C4EX"
;   Length: 32
;
; Test Case 2: Mew (#151), TID $4242
;   Input:  wPokedexNum = 151, wPlayerID = $4242
;   Output: "HTTP://GBQR.CO/GAME01/42/15142EX"
;   Length: 32
;
; Test Case 3: Charmander (#4), TID $0096
;   Input:  wPokedexNum = 4, wPlayerID = $0096
;   Output: "HTTP://GBQR.CO/GAME01/00/00496EX"
;   Length: 32
;
; ============================================================
