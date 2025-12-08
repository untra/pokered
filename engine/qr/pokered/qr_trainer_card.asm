; SECTION "QR Trainer Card", ROMX

; QR Code - Trainer Card with Full Pokédex Payload
; =================================================
;
; Builds a QR URL containing trainer statistics with full Pokédex bitmaps.
; URL: HTTP://GBQR.US/GAME00/{playerID}/{hexdata}
;
; All data is hex-encoded in the payload for uniform parsing.
; The hexdata payload contains:
;   Offset 0-6:   Player name (7 bytes, Pokemon text encoding, $50 terminated)
;   Offset 7-8:   Play time (total minutes, 16-bit big-endian)
;   Offset 9-11:  Money (binary, 24-bit big-endian from BCD)
;   Offset 12-30: Pokédex seen bitmap (19 bytes = 152 bits)
;   Offset 31-49: Pokédex caught bitmap (19 bytes = 152 bits)
;   Offset 50:    Total seen count (validation)
;   Offset 51:    Total caught count (validation)
;   Offset 52:    Badges bitmask
;   Offset 53-58: Party Pokémon IDs (6 bytes)
;
; Total payload: 59 bytes → 118 hex chars
; Total URL: 145 chars (fits in 172-byte UNION buffer and V5-L 154-char limit)

INCLUDE "data/qr/qr_constants.asm"

; Player name max length (from Pokemon Red constants)
IF !DEF(NAME_LENGTH)
DEF NAME_LENGTH EQU 11
ENDC

; Payload size constants
DEF TRAINER_CARD_PAYLOAD_SIZE EQU 59   ; Full: name + bitmaps + stats (all hex-encoded)
DEF PLAYER_NAME_SIZE EQU 7             ; Max player name length in Pokemon Red
DEF POKEDEX_BITMAP_SIZE EQU 19         ; ceil(151/8) = 19 bytes per bitmap

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; BuildTrainerCardQR
; ==================
; Builds a QR URL with full trainer statistics.
;
; Input:
;   wPlayerID - 2-byte player ID
;   wPlayerName - Pokemon-encoded player name
;   wPlayTimeHours, wPlayTimeMinutes - Play time
;   wPlayerMoney - 3-byte BCD money
;   wPokedexSeen, wPokedexOwned - Pokémon bitmaps
;   wObtainedBadges - Badge flags
;   wPartySpecies - Party Pokémon IDs
; Output:
;   wQRURLBuffer - Completed URL string
;   Carry set on success
; Destroys: all registers

BuildTrainerCardQR::
	; Use wQRCodewords as payload staging buffer (134 bytes available)
	; This is safe because we haven't started QR encoding yet

	; === Offset 0-6: Player name (7 bytes, Pokemon encoding) ===
	ld hl, wQRCodewords
	ld de, wPlayerName
	ld b, PLAYER_NAME_SIZE
.copy_name:
	ld a, [de]
	inc de
	ld [hli], a
	dec b
	jr nz, .copy_name
	; hl now at offset 7

	; === Offset 7-8: Play time (minutes, big-endian) ===
	push hl                    ; Save destination
	call CalculatePlayTimeMinutes
	; de = total minutes
	pop hl                     ; Restore destination
	ld a, d                    ; High byte first (big-endian)
	ld [hli], a
	ld a, e                    ; Low byte
	ld [hli], a
	; hl now at offset 9

	; === Offset 9-11: Money (binary, big-endian) ===
	push hl                    ; Save destination
	ld hl, wPlayerMoney
	call ConvertBCDToBinary3
	; c:de = 24-bit binary money
	pop hl                     ; Restore destination (offset 9)
	ld a, c                    ; High byte
	ld [hli], a
	ld a, d                    ; Mid byte
	ld [hli], a
	ld a, e                    ; Low byte
	ld [hli], a
	; hl now at offset 12

	; === Offset 12-30: Pokédex seen bitmap (19 bytes) ===
	ld de, wPokedexSeen
	ld b, POKEDEX_BITMAP_SIZE
.copy_seen_bitmap:
	ld a, [de]
	inc de
	ld [hli], a
	dec b
	jr nz, .copy_seen_bitmap
	; hl now at offset 31

	; === Offset 31-49: Pokédex caught bitmap (19 bytes) ===
	ld de, wPokedexOwned
	ld b, POKEDEX_BITMAP_SIZE
.copy_caught_bitmap:
	ld a, [de]
	inc de
	ld [hli], a
	dec b
	jr nz, .copy_caught_bitmap
	; hl now at offset 50

	; === Offset 50: Total seen count (for validation) ===
	push hl
	ld hl, wPokedexSeen
	ld b, POKEDEX_BITMAP_SIZE
	call CountSetBits
	ld a, [wNumSetBits]
	pop hl
	ld [hli], a
	; hl now at offset 51

	; === Offset 51: Total caught count (for validation) ===
	push hl
	ld hl, wPokedexOwned
	ld b, POKEDEX_BITMAP_SIZE
	call CountSetBits
	ld a, [wNumSetBits]
	pop hl
	ld [hli], a
	; hl now at offset 52

	; === Offset 52: Badges bitmask ===
	ld a, [wObtainedBadges]
	ld [hli], a
	; hl now at offset 53

	; === Offset 53-58: Party Pokémon IDs (6 bytes) ===
	ld de, wPartySpecies
	ld b, 6                    ; PARTY_LENGTH
.copy_party:
	ld a, [de]
	inc de
	ld [hli], a
	dec b
	jr nz, .copy_party
	; hl now at offset 59 (end of payload)

	; === Build URL with name and payload ===
	ld hl, wQRCodewords        ; Payload buffer
	ld c, TRAINER_CARD_PAYLOAD_SIZE
	call BuildTrainerCardQRURL
	ret


; ShowTrainerCardQR
; =================
; Full-screen QR flow that renders the code over the trainer portrait space.
; Waits for B to exit, then the caller redraws the card.

ShowTrainerCardQR::
	call BuildTrainerCardQR
	jr nc, .error

	; Blank the portrait tiles so QR data doesn't mix with sprite graphics.
	call ClearTrainerPortraitVRAM

	; Use vFrontPic ($9000) for the 4×4 QR - reuses the cleared sprite area.
	; In 8800 addressing mode, tile ID $00 maps to $9000.
	ld hl, $9000
	ld e, $00
	ld b, 2                  ; Row 2 (one tile down from portrait box)
	ld c, 14                 ; Column 14 (one tile left of portrait box)
	call SetQRDisplayConfig

	call ShowQRCodeScreen
	ret

.error:
	or a
	ret


; ShowTrainerCardQRInline
; =======================
; Displays QR code inline on trainer card, replacing the trainer sprite.
; Does NOT take over the screen - keeps trainer card visible.
;
; Input:
;   wPlayerID - 2-byte player ID
;   wPlayerName - Pokemon-encoded player name
; Output:
;   Carry set on success
; Destroys: all registers

ShowTrainerCardQRInline::
	call BuildTrainerCardQR
	jr nc, .error

	; STEP 0: Hide OAM sprites (trainer portrait is rendered via hardware sprites)
	; This moves all sprites off-screen so they don't overlay the QR code
	call HideSprites

	; STEP 1: Blank sprite area in wTileMap using white tile $7F
	; This points the tilemap to existing white tile at $97F0
	call BlankSpriteAreaInTilemap

	; STEP 2: Wait for VBlank to propagate tilemap change
	; (sprite visually disappears, showing white area)
	call DelayFrame

	; STEP 3: Configure QR display
	; Use vFrontPic ($9000) for QR tiles
	; In 8800 addressing mode, tile ID $00 maps to $9000
	ld hl, $9000
	ld e, $00                ; Tile ID offset for $9000 in 8800 addressing
	ld b, 2                  ; Row 2 (one tile down from portrait box)
	ld c, 13                 ; Column 13 (left of portrait box)
	call SetQRDisplayConfig

	; STEP 4: Generate QR data in WRAM (no screen changes)
	; Use V5 (37x37 modules, 5x5 tiles) for trainer card
	call LoadV5Version

	call EncodeAlphanumeric
	jr nc, .error

	call GenerateECC
	jr nc, .error

	call GenerateQRMatrix
	jr nc, .error

	; STEP 5: Write QR tiles to VRAM at $9000 (during VBlank)
	; Tilemap still points to $7F, so this is invisible
	call ConvertToTiles
	jr nc, .error

	; STEP 6: Update wTileMap with QR tile IDs (4x4 area)
	call UpdateTrainerCardQRTilemap

	; STEP 7: Switch LCDC to $8800 addressing mode
	; CRITICAL FIX: Without this, tile ID $00 fetches from $8000 (garbage)
	; instead of $9000 where QR tiles were written by ConvertToTiles
	ldh a, [rLCDC]
	push af                    ; Save original LCDC for restoration
	res 4, a                   ; bit 4 = 0 -> $8800 addressing
	ldh [rLCDC], a

	; STEP 8: Let VBlank copy wTileMap to VRAM with correct addressing
	ld a, 1
	ldh [hAutoBGTransferEnabled], a
	call DelayFrame            ; VBlank copies wTileMap to vBGMap0

	; STEP 9: Wait for A or B to dismiss
	call .WaitForAOrB

	; STEP 10: Restore LCDC
	pop af
	ldh [rLCDC], a

	scf                      ; Success
	ret

.error:
	or a                     ; Clear carry
	ret

; Wait for A or B button press
; Input: none
; Output: returns when A or B is pressed
; Destroys: a
.WaitForAOrB:
	; Wait for buttons to be released first
.waitRelease:
	call JoypadLowSensitivity
	ldh a, [hJoy5]
	and a
	jr nz, .waitRelease

	; Then wait for A or B to be pressed
.waitPress:
	call JoypadLowSensitivity
	ldh a, [hJoy5]
	and PAD_A | PAD_B
	jr z, .waitPress
	ret

; Clear the sprite VRAM tile data to blank (white) tiles.
; Clears the vFrontPic area ($9000-$918F) where QR tiles will be written.
; V5 needs 400 bytes (25 tiles * 16 bytes), V3 needs 256 bytes (16 tiles).
; Note: VBlank is only ~4560 cycles, so we chunk writes (64 bytes each = ~2300 cycles).
; We clear 7 chunks = 448 bytes, enough for V5.
ClearTrainerPortraitVRAM:
	ld hl, $9000
	ld b, 5                  ; 5 chunks of 64 bytes each = 448 bytes (V5 needs 400)

.chunk_loop:
	; Wait for VBlank before each chunk
.wait_vblank:
	ldh a, [rLY]
	cp 144
	jr c, .wait_vblank

	; Clear 64 bytes (4 tiles) per VBlank - fits comfortably
	ld c, 64
	xor a
.clear_inner:
	ld [hli], a
	dec c
	jr nz, .clear_inner

	dec b
	jr nz, .chunk_loop
	ret


; BlankSpriteAreaInTilemap
; ========================
; Blanks the trainer portrait + QR area using tile $7F.
; Clears a 5x6 tile area starting at (col 14, row 1) to cover:
;   - Original trainer portrait position
;   - V5's 5x5 QR tile grid at (col 14, row 2)
; Tile $7F at $97F0 is a known white tile in 8800 addressing mode.
; Input: none
; Output: wTileMap updated with $7F tiles
; Destroys: a, bc, hl
BlankSpriteAreaInTilemap:
	ld hl, wTileMap + (1 * SCREEN_WIDTH) + 14  ; Row 1, Col 14
	ld b, 6                    ; 6 rows (rows 1-6)
.row_loop:
	ld c, 5                    ; 5 columns (cols 14-18)
	ld a, $7F                  ; White tile at $97F0
.col_loop:
	ld [hli], a
	dec c
	jr nz, .col_loop
	; Move to next row: add (SCREEN_WIDTH - 5) = 15
	ld a, l
	add SCREEN_WIDTH - 5
	ld l, a
	ld a, h
	adc 0
	ld h, a
	dec b
	jr nz, .row_loop
	ret


; UpdateTrainerCardQRTilemap
; ==========================
; Writes NxN QR tile IDs to wTileMap at position (14,2).
; N is determined by version descriptor (4 for V3, 5 for V5).
; VBlank will copy this to vBGMap0 when autoBG is enabled.
;
; Input: wQRTileIDOffset (starting tile ID, typically $00)
; Output: wTileMap updated with QR tile layout
; Destroys: a, bc, de, hl
UpdateTrainerCardQRTilemap:
	; Cache tile dimensions from version descriptor FIRST
	; CRITICAL: GetTileHeight/GetTileWidth destroy HL register internally,
	; so we MUST do this before setting HL to wTileMap address!
	call GetTileHeight
	ld [wQRTempTileHeight], a  ; Cache height (5 for V5)
	call GetTileWidth
	ld [wQRTempTileWidth], a   ; Cache width (5 for V5)

	; Get starting tile ID from runtime config
	ld a, [wQRTileIDOffset]
	ld d, a                    ; d = current tile ID (0x00)

	; NOW set HL to wTileMap address (AFTER descriptor calls that destroy HL)
	hlcoord 14, 2              ; hl = wTileMap + (2*20) + 14

	; Load cached height as row counter
	ld a, [wQRTempTileHeight]
	ld b, a                    ; b = rows (4 for V3, 5 for V5)

.row_loop:
	; Load cached width as column counter
	ld a, [wQRTempTileWidth]
	ld c, a                    ; c = columns (4 for V3, 5 for V5)

.col_loop:
	ld a, d
	ld [hli], a                ; Write tile ID to wTileMap
	inc d                      ; Next tile ID
	dec c
	jr nz, .col_loop

	; Move to next row in wTileMap
	; Need to add (SCREEN_WIDTH - tile_width) to hl
	ld a, [wQRTempTileWidth]
	ld c, a                    ; c = tile_width
	ld a, SCREEN_WIDTH
	sub c                      ; a = SCREEN_WIDTH - tile_width
	add l
	ld l, a
	ld a, h
	adc 0
	ld h, a

	dec b
	jr nz, .row_loop
	ret


; ============================================================
; TRAINER CARD URL BUILDER
; ============================================================

; BuildTrainerCardQRURL
; =====================
; Builds a QR URL with all data hex-encoded in the payload.
; Format: HTTP://GBQR.US/GAME00/{playerID}/{hexdata}
;
; Player name is included in the hex payload (offset 0-6).
;
; Input:
;   hl = pointer to hex payload data
;   c = length of hex payload (59 bytes)
; Output:
;   wQRURLBuffer = completed URL string
;   Carry set on success
; Destroys: all registers

BuildTrainerCardQRURL:
	; Save payload pointer and length
	ld a, l
	ld [wQRRowBuffer], a       ; Save payload pointer low
	ld a, h
	ld [wQRRowBuffer + 1], a   ; Save payload pointer high
	ld a, c
	ld [wQRRowBuffer + 2], a   ; Save payload length

	; Calculate total URL length and check capacity
	; Format: base(20) + op(1) + /(1) + playerID(4) + /(1) + hex(c*2)
	; = 27 + c*2
	sla c                      ; c = payload_len * 2
	ld a, 27                   ; Fixed overhead
	add c
	cp QR_URL_BUFFER_SIZE
	jr nc, .overflow           ; URL too long

	; Start building URL
	ld hl, wQRURLBuffer
	push hl                    ; Save start for length calc

	; 1. Copy base URL (HTTP://GBQR.US/GAME0)
	ld de, BaseURL
	ld bc, QR_BASE_URL_LENGTH
.copy_base:
	ld a, [de]
	ld [hli], a
	inc de
	dec bc
	ld a, b
	or c
	jr nz, .copy_base

	; 2. Operation byte '0' (trainer card)
	ld a, $30                  ; ASCII '0'
	ld [hli], a

	; 3. Separator
	ld a, $2F                  ; ASCII '/'
	ld [hli], a

	; 4. Player ID (4 hex chars)
	ld a, [wPlayerID + 1]      ; High byte first
	call ByteToHex
	ld a, [wPlayerID]          ; Low byte
	call ByteToHex

	; 5. Separator
	ld a, $2F                  ; ASCII '/'
	ld [hli], a

	; 6. Hex-encoded payload (includes name at offset 0-6)
	ld a, [wQRRowBuffer]       ; Get payload pointer
	ld e, a
	ld a, [wQRRowBuffer + 1]
	ld d, a                    ; de = payload pointer

	ld a, [wQRRowBuffer + 2]   ; Get payload length
	ld b, a                    ; b = byte count

	or a
	jr z, .done                ; No payload

.hex_loop:
	ld a, [de]
	inc de
	push bc
	push de
	call ByteToHex             ; Writes 2 hex chars, advances hl
	pop de
	pop bc
	dec b
	jr nz, .hex_loop

.done:
	; 7. Null terminator
	xor a
	ld [hl], a

	; Calculate length
	pop de                     ; Start address
	or a
	ld a, l
	sub e
	; a = URL length

	scf                        ; Success
	ret

.overflow:
	or a                       ; Clear carry = error
	ret


; ============================================================
; HELPER FUNCTIONS FOR TRAINER CARD PAYLOAD
; ============================================================

; ConvertBCDToBinary3
; ===================
; Converts a 3-byte BCD value to 24-bit binary.
; Pokemon stores money as BCD: $12 $34 $56 = 123,456 decimal
;
; Input:
;   hl = pointer to 3-byte BCD value (high byte first)
; Output:
;   c:de = 24-bit binary result (c=high, de=low)
; Destroys: a, b, hl
;
; Algorithm: result = 0; for each nibble: result = result*10 + nibble
; Max input: $99 $99 $99 = 999,999 = $0F423F (fits in 20 bits)

ConvertBCDToBinary3:
	; Initialize result to 0
	ld c, 0                    ; Result high byte
	ld d, 0                    ; Result mid byte
	ld e, 0                    ; Result low byte

	; Process 3 BCD bytes (6 nibbles total)
	ld b, 3                    ; 3 bytes to process

.bcd_byte_loop:
	; Load next BCD byte
	ld a, [hli]
	push af                    ; Save BCD byte
	push hl                    ; Save pointer

	; Process high nibble first
	swap a
	and $0F
	call .add_nibble_to_result

	; Process low nibble
	pop hl
	pop af
	push hl
	and $0F
	call .add_nibble_to_result

	pop hl                     ; Restore pointer
	dec b
	jr nz, .bcd_byte_loop

	ret

; Helper: result = result * 10 + a (nibble in a, result in c:de)
; Uses the equation: x*10 = x*8 + x*2 = (x<<3) + (x<<1)
; NOTE: Uses scratch memory instead of push bc to avoid corrupting c (result high byte)
.add_nibble_to_result:
	; Save nibble and loop counter to scratch (NOT stack - avoids c corruption)
	ld [wQRTempRow], a         ; Save nibble to add
	ld a, b
	ld [wQRTempCol], a         ; Save loop counter (b only, not c!)

	; Multiply c:de by 10
	; First, save original c:de for the x*2 part
	ld a, c
	push af                    ; Save c
	ld a, d
	ld b, a                    ; b = original d
	ld a, e
	push af                    ; Save e

	; Calculate x*8 (shift left 3 times)
	; Shift 1
	sla e
	rl d
	rl c
	; Shift 2
	sla e
	rl d
	rl c
	; Shift 3
	sla e
	rl d
	rl c
	; Now c:de = original * 8

	; Add original * 2
	pop af                     ; a = original e
	sla a                      ; a = original e * 2
	add e
	ld e, a
	ld a, b                    ; a = original d
	rla                        ; a = original d * 2 (with carry)
	adc d
	ld d, a
	pop af                     ; a = original c
	rla                        ; a = original c * 2 (with carry)
	adc c
	ld c, a
	; Now c:de = original * 10

	; Add the nibble
	ld a, [wQRTempRow]         ; Restore nibble from scratch
	add e
	ld e, a
	ld a, 0
	adc d
	ld d, a
	ld a, 0
	adc c
	ld c, a

	; Restore loop counter (b only) from scratch
	ld a, [wQRTempCol]
	ld b, a
	ret


; CalculatePlayTimeMinutes
; ========================
; Converts hours and minutes to total minutes (16-bit).
;
; Input:
;   wPlayTimeHours - hours (0-255)
;   wPlayTimeMinutes - minutes (0-59)
; Output:
;   de = total minutes (16-bit)
; Destroys: a, bc
;
; Formula: total = hours * 60 + minutes
; Max: 255 * 60 + 59 = 15,359 = $3BFF (fits in 16 bits)

CalculatePlayTimeMinutes:
	; Load hours and multiply by 60
	ld a, [wPlayTimeHours]
	or a
	jr z, .just_minutes        ; Skip multiply if hours = 0

	; Set up multiplication: hours * 60
	; hMultiplicand (3 bytes, big-endian) = hours
	xor a
	ldh [hMultiplicand], a     ; High byte = 0
	ldh [hMultiplicand + 1], a ; Mid byte = 0
	ld a, [wPlayTimeHours]
	ldh [hMultiplicand + 2], a ; Low byte = hours

	; hMultiplier = 60
	ld a, 60
	ldh [hMultiplier], a

	; Call multiply
	call Multiply

	; Result in hProduct (4 bytes, big-endian)
	; We only need low 2 bytes (max 255*60 = 15300 fits in 16 bits)
	ldh a, [hProduct + 2]
	ld d, a
	ldh a, [hProduct + 3]
	ld e, a
	jr .add_minutes

.just_minutes:
	ld de, 0

.add_minutes:
	; Add minutes to de
	ld a, [wPlayTimeMinutes]
	add e
	ld e, a
	ld a, 0
	adc d
	ld d, a

	ret
