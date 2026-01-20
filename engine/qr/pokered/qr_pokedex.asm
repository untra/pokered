; SECTION "QR Pokedex", ROMX

; QR Code - Pokedex URL Builder
; =============================
;
; Builds a QR URL for a Pokedex entry.
; URL: HTTP://GBQR.US/GAME08/{PLAYER_ID}/{MON_ID}
;
; Example: Bulbasaur (#1) viewed by player $ABC4 → HTTP://GBQR.US/GAME08/ABC4/01
;
; The mon ID is a single byte (1-151) hex-encoded in the payload.

INCLUDE "constants/hardware.inc"
INCLUDE "data/qr/qr_constants.asm"

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; BuildPokedexQR
; ==============
; Builds a QR URL for a Pokedex entry.
;
; Input:
;   wPokedexNum - Pokedex number (1-151)
;   wPlayerID - 2-byte player ID
; Output:
;   wQRURLBuffer - Completed URL string
;   Carry set on success
; Destroys: all registers

BuildPokedexQR::
	; Store Pokedex number in temp buffer for hex encoding
	; NOTE: Use offset +6 because BuildQRURL uses wQRRowBuffer[0-5] for
	; saving its input parameters. Using offset 0 would cause the payload
	; to be overwritten before it's read!
	ld a, [wPokedexNum]
	ld [wQRRowBuffer + 6], a   ; Single byte payload at safe offset

	; Set up BuildQRURL parameters
	ld b, $38                  ; Operation byte: ASCII '8' = Pokedex entry
	ld a, [wPlayerID]
	ld e, a                    ; Player ID low byte
	ld a, [wPlayerID + 1]
	ld d, a                    ; Player ID high byte
	ld hl, wQRRowBuffer + 6    ; Payload: mon ID byte (at safe offset)
	ld c, 1                    ; Payload length: 1 byte

	; Call generic URL builder
	call BuildQRURL
	ret


; ShowPokedexQR
; =============
; Complete flow: build URL and display QR code.
;
; Input:
;   wPokedexNum - Pokedex number (1-151)
;   wPlayerID - 2-byte player ID
; Output:
;   Carry set on success
; Destroys: all registers

ShowPokedexQR::
	call BuildPokedexQR
	jr nc, .error

	; Configure QR display for Pokédex context
	; Uses vChars1 at $8C00 to avoid clobbering Pokédex tiles
	; Tile IDs $C0-$CF (16 tiles for 4x4 QR grid)
	ld hl, $8C00             ; VRAM tile base in vChars1
	ld e, $C0                ; Tile ID offset ($8C00-$8000)/16 = $C0
	ld b, QR_DISPLAY_ROW     ; Row (default 6)
	ld c, QR_DISPLAY_COL     ; Column (default 8)
	call SetQRDisplayConfig

	call ShowQRCodeScreen
	ret

.error:
	; URL build failed
	or a                       ; Clear carry
	ret


; ShowPokedexQROverlay
; ====================
; Displays QR code inline on the Pokédex data screen.
; Clears the sprite box, writes QR tiles to vFrontPic ($9000), and updates
; wTileMap so the overlay survives the VBlank tilemap copy.
; Temporarily switches LCDC to $8800 addressing so tile ID 0 maps to $9000.
;
; Input:
;   wPokedexNum - Pokedex number (1-151)
;   wPlayerID - 2-byte player ID
; Output:
;   Carry set on success (caller should redraw the sprite afterwards)
; Destroys: all registers

ShowPokedexQROverlay::
	; Blank the sprite box so the QR shows cleanly.
	call .ClearSpriteArea
	ld a, 1
	ldh [hAutoBGTransferEnabled], a
	call DelayFrame

	; Build the URL for the current Pokédex entry (op '8' + trainer ID + mon ID).
	call BuildPokedexQR
	jr nc, .overlayError

	; Configure QR display for Pokédex overlay.
	; vFrontPic ($9000) with tile ID $00, row/col 2,2 centered in sprite box.
	ld hl, $9000
	ld e, $00
	ld b, 2
	ld c, 2
	call SetQRDisplayConfig

	; Generate and draw QR inline (no LCDC/palette changes).
	call LoadV3Version      ; V3 (29x29) for Pokedex
	call EncodeAlphanumeric
	jr nc, .overlayError
	call GenerateECC
	jr nc, .overlayError
	call GenerateQRMatrix
	jr nc, .overlayError
	call ConvertToTiles
	jr nc, .overlayError

	; Map the QR tiles into the Pokedex sprite area.
	call UpdatePokedexQRTilemap

	; Switch LCDC to $8800 addressing mode so tile ID 0 → $9000
	; (In $8000 mode, tile ID 0 would fetch from $8000 instead of $9000)
	ldh a, [rLCDC]
	push af                    ; save original LCDC
	res 4, a                   ; bit 4 = 0 → $8800 addressing
	ldh [rLCDC], a

	; Now let VBlank copy the tilemap with correct tile addressing
	ld a, 1
	ldh [hAutoBGTransferEnabled], a
	call DelayFrame

	; Wait for player to dismiss with A or B.
	call .WaitForAOrB

	; Restore original LCDC before returning
	pop af
	ldh [rLCDC], a

	scf
	ret

.overlayError:
	or a                       ; Clear carry (failure)
	ret

.ClearSpriteArea:
	hlcoord 1, 1
	ld b, 7
	ld a, CHARVAL(" ")
.clearRowLoop:
	push hl
	ld c, 7
.clearColLoop:
	ld [hli], a
	dec c
	jr nz, .clearColLoop
	pop hl
	ld de, SCREEN_WIDTH
	add hl, de
	dec b
	jr nz, .clearRowLoop
	ret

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


; UpdatePokedexQRTilemap
; ======================
; Writes NxN QR tile IDs into wTileMap at (2,2) on the data screen.
; N is determined by version descriptor (4 for V3, 5 for V5).
; Input: wQRTileIDOffset = first QR tile ID (usually $00 for vFrontPic)
; Output: wTileMap updated; carry unaffected
; Destroys: a, b, c, d, hl
UpdatePokedexQRTilemap:
	; Cache tile dimensions from version descriptor FIRST
	; CRITICAL: GetTileHeight/GetTileWidth destroy HL register internally,
	; so we MUST do this before setting HL to wTileMap address!
	call GetTileHeight
	ld [wQRTempTileHeight], a  ; Cache height (5 for V5)
	call GetTileWidth
	ld [wQRTempTileWidth], a   ; Cache width (5 for V5)

	; Get starting tile ID from runtime config
	ld a, [wQRTileIDOffset]
	ld d, a                    ; d = current tile ID

	; NOW set HL to wTileMap address (AFTER descriptor calls that destroy HL)
	hlcoord 2, 2

	; Load cached height as row counter
	ld a, [wQRTempTileHeight]
	ld b, a                    ; b = rows (4 for V3, 5 for V5)

.tileRowLoop:
	; Load cached width as column counter
	ld a, [wQRTempTileWidth]
	ld c, a                    ; c = columns (4 for V3, 5 for V5)

.tileColLoop:
	ld a, d
	ld [hli], a
	inc d
	dec c
	jr nz, .tileColLoop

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
	jr nz, .tileRowLoop
	ret
