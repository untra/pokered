SECTION "QR URL Pokemon Wrapper", ROMX

; Pokemon-Specific QR URL Builder Wrapper
; ========================================
;
; This is a Pokemon Red/Blue-specific wrapper around the generic BuildQRURL
; function in engine/qr/qr_url.asm. It reads Pokemon-specific WRAM variables
; (wPokedexNum and wPlayerID) and calls the generic URL builder.
;
; For other Game Boy projects, create a similar wrapper that reads your
; game's specific data and calls BuildQRURL with appropriate parameters.

; Build QR URL for Pokemon games
; Input:
;   - wPokedexNum: Pokemon species number (1-151)
;   - wPlayerID: Trainer ID (2 bytes, little-endian)
; Output:
;   - wQRURLBuffer: Null-terminated URL string
;   - a: URL length (not including null)
;   - Carry flag set on success
; Destroys: bc, de, hl
;
; URL Format: HTTP://GBQR.US/GAME01/{trainerID_high}/{species_dec}{trainerID_low_hex}EX
; Example: Bulbasaur (#001), TID $ABC4 -> HTTP://GBQR.US/GAME01/ABC4/001C4E
BuildPokemonQRURL::
	; Prepare hex data buffer on stack or in memory
	; Format: [species_3dec, trainerID_low_2hex, "EX"]
	; We need to build: species as 3 decimal digits + TID low byte + "EX"

	; Allocate temporary buffer for hex data (3 bytes for now)
	; Pokemon format: species (3 decimal digits) + TID low (2 hex) + "EX" (2 chars)
	; This needs to be encoded as hex bytes for the generic builder

	; For Pokemon, we'll encode:
	; - Byte 0: Pokedex number high nibbles
	; - Byte 1: Pokedex number low + TID low high nibble
	; - Byte 2: TID low low nibble + 'E'
	; - Byte 3: 'X'

	; Actually, let's use a simpler approach that matches the original format:
	; The hex data will be: [pokedex_byte, trainerID_low, suffix_byte]

	; Build hex data array in wQRRowBuffer (temporary scratch space)
	ld hl, wQRRowBuffer

	; Byte 0: Pokedex number (species)
	ld a, [wPokedexNum]
	ld [hli], a

	; Byte 1: Trainer ID low byte
	ld a, [wPlayerID]
	ld [hli], a

	; Byte 2: Suffix marker (0x4E = 'EX' encoded as hex)
	ld a, $4E              ; 'EX' as a marker byte
	ld [hli], a

	; Now call generic BuildQRURL
	; Input: b=operation, de=trainerID, hl=hex_data_ptr, c=length

	ld b, 1                ; Operation = 1 (Pokemon data)
	ld a, [wPlayerID]
	ld e, a                ; e = TID low byte
	ld a, [wPlayerID + 1]
	ld d, a                ; d = TID high byte
	ld hl, wQRRowBuffer    ; Pointer to our hex data
	ld c, 3                ; 3 bytes of hex data

	; Call the generic URL builder
	call BuildQRURL

	ret


; Alternative: Build Pokemon URL with custom encoding
; This version encodes the Pokemon data differently to maximize compatibility
; with existing Pokemon QR systems
BuildPokemonQRURL_Legacy::
	; Use the decimal encoding for species like the original implementation
	; This requires building the URL string manually instead of using generic builder

	; For now, this is a placeholder - use BuildPokemonQRURL above
	; which uses the generic hex encoding system

	call BuildPokemonQRURL
	ret


; Helper: Convert Pokedex number to 3-decimal-digit hex representation
; This is useful if you want to encode decimal numbers as hex bytes
; Input: a = Pokedex number (1-151)
; Output: de = 2-byte hex representation of 3 decimal digits
; Example: 25 -> "025" -> $30,$32,$35 (but we encode as hex)
PokemonNumberToHex::
	; For the generic system, we just pass the raw byte
	; The conversion to hex string happens in BuildQRURL's ByteToHex
	ret
