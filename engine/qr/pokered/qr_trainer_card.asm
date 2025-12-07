; SECTION "QR Trainer Card", ROMX

; QR Code - Trainer Card URL Builder
; ==================================
;
; Builds a QR URL for the trainer card screen.
; URL: HTTP://GBQR.US/GAME00/{PLAYER_ID}/{NAME_ASCII_HEX}
;
; Example: Player "RED" with ID $ABC4 → HTTP://GBQR.US/GAME00/ABC4/524544
;
; The player name is converted from Pokemon internal encoding to ASCII,
; then each ASCII byte is hex-encoded in the URL payload.

INCLUDE "data/qr/qr_constants.asm"

; Player name max length (from Pokemon Red constants)
IF !DEF(NAME_LENGTH)
DEF NAME_LENGTH EQU 11
ENDC

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; BuildTrainerCardQR
; ==================
; Builds a QR URL for the trainer card screen.
;
; Input:
;   wPlayerID - 2-byte player ID
;   wPlayerName - Pokemon-encoded player name (terminated by $50)
; Output:
;   wQRURLBuffer - Completed URL string
;   Carry set on success
; Destroys: all registers

BuildTrainerCardQR::
	; Convert player name from Pokemon encoding to ASCII
	; NOTE: Use offset +6 because BuildQRURL uses wQRRowBuffer[0-5] for
	; saving its input parameters. Using offset 0 would cause the payload
	; to be overwritten before it's read!
	ld hl, wPlayerName
	ld de, wQRRowBuffer + 6    ; Safe offset for payload
	ld b, NAME_LENGTH          ; Max name length (typically 11)
	call ConvertPokemonStringToASCII
	; a = converted length

	; Now we have ASCII bytes in wQRRowBuffer+6
	; BuildQRURL will hex-encode these bytes
	; e.g., "RED" (52 45 44) → "524544"

	ld c, a                    ; c = payload length (ASCII byte count)

	; Set up BuildQRURL parameters
	ld b, $30                  ; Operation byte: ASCII '0' = trainer profile
	ld a, [wPlayerID]
	ld e, a                    ; Player ID low byte
	ld a, [wPlayerID + 1]
	ld d, a                    ; Player ID high byte
	ld hl, wQRRowBuffer + 6    ; Payload: converted ASCII bytes (at safe offset)

	; Call generic URL builder
	call BuildQRURL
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
	ld c, 14                 ; Column 14 (one tile left of portrait box)
	call SetQRDisplayConfig

	; STEP 4: Generate QR data in WRAM (no screen changes)
	call LoadCurrentVersion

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
	; VBlank will copy this to VRAM, revealing the QR
	call UpdateTrainerCardQRTilemap

	scf                      ; Success
	ret

.error:
	or a                     ; Clear carry
	ret

; Clear the sprite VRAM tile data to blank (white) tiles.
; Clears the vFrontPic area ($9000-$90FF) where QR tiles will be written.
; Note: 256 bytes takes ~9000 cycles but VBlank is only ~4560 cycles.
; We chunk the clear across multiple VBlanks (64 bytes each = ~2300 cycles).
ClearTrainerPortraitVRAM:
	ld hl, $9000
	ld b, 4                  ; 4 chunks of 64 bytes each = 256 bytes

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
; Blanks the sprite + QR area using tile $7F.
; Covers both original sprite position (row 1, col 15) and QR position (row 2, col 14).
; Tile $7F at $97F0 is a known white tile in 8800 addressing mode.
; Input: none
; Output: wTileMap updated with $7F tiles
; Destroys: a, bc, hl
BlankSpriteAreaInTilemap:
	ld hl, wTileMap + (1 * SCREEN_WIDTH) + 14
	ld b, 6                    ; 6 rows (covers sprite + QR area) 
.row_loop:
	ld c, 5                    ; 5 columns (covers cols 14-18)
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
; Updates wTileMap at position (14,2) with 4x4 QR tile IDs in row-major order.
; This is CRITICAL because Pokemon Red uses double-buffering:
;   - CopyUncompressedPicToTilemap sets up the sprite in wTileMap with column-major order
;   - VBlank continuously copies wTileMap to VRAM, overwriting any direct VRAM writes
;   - Without this fix, QR displays as 7,7,2 pattern instead of 4x4
;
; Input: wQRTileIDOffset (starting tile ID, typically $00)
; Output: wTileMap updated with 4x4 QR tile layout
; Destroys: a, bc, de, hl
UpdateTrainerCardQRTilemap:
	; Get starting tile ID from runtime config
	ld a, [wQRTileIDOffset]
	ld d, a                    ; d = current tile ID

	; Calculate wTileMap address for (col=14, row=2)
	; Formula: wTileMap + (row * SCREEN_WIDTH) + col
	; = wTileMap + (2 * 20) + 14 = wTileMap + 54
	ld hl, wTileMap + (2 * SCREEN_WIDTH) + 14

	; Write 4 rows of 4 tiles each (row-major order)
	ld b, 4                    ; 4 rows
.row_loop:
	ld c, 4                    ; 4 columns per row
.col_loop:
	ld a, d
	ld [hli], a                ; Write tile ID to wTileMap
	inc d                      ; Next tile ID
	dec c
	jr nz, .col_loop

	; Move to next row in wTileMap: add (SCREEN_WIDTH - 4) = 16 to hl
	ld a, l
	add SCREEN_WIDTH - 4
	ld l, a
	ld a, h
	adc 0
	ld h, a

	dec b
	jr nz, .row_loop
	ret
