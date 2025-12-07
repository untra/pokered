; SECTION "QR Intro Display", ROMX

EXPORT DisplayIntroQR

; QR Code Intro Display
; =====================
; Displays a dynamically-generated QR code after the intro movie
; following the QR Library Integration Guide (docs/QR_LIBRARY_INTEGRATION.md)
;
; This implements Step 6 from the integration guide: full QR generation pipeline
; without using a precomputed matrix.

INCLUDE "constants/hardware.inc"

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Display QR code during intro sequence
; Input: none (LCD should already be off from intro cleanup)
; Output: QR code displayed for 3 seconds
; Destroys: all registers
;
; Pipeline (Integration Guide Step 6):
;   1. LoadCurrentVersion     - Initialize V3 descriptor
;   2. Copy base URL          - "HTTP://GBQR.US/GAME0" → wQRURLBuffer
;   3. EncodeAlphanumeric     - URL → QR codewords
;   4. GenerateECC            - Add Reed-Solomon error correction
;   5. GenerateQRMatrix       - Create 29×29 matrix (NOW WORKING!)
;   6. ConvertToTiles         - Stream matrix → VRAM tiles
;   7. DisplayQRCode          - Write tilemap references
;   8. Wait 3 seconds         - Display time
DisplayIntroQR::
	; STACK OVERFLOW PROTECTION (diagnostic test)
	; Check if SP is dangerously low before proceeding
	ld hl, 0
	add hl, sp          ; hl = current SP
	ld a, h             ; Check high byte
	cp $C5              ; Is SP < $C500?
	jp c, .stack_overflow_abort

	; Save critical state
	push af
	push bc
	push de
	push hl

	; CRITICAL FIX: Save and disable interrupts globally
	; Shared QR code routines (e.g., QRWriteStagingTileToVRAM) execute 'ei',
	; which would violate the Init requirement to keep interrupts off.
	; By clearing IE, 'ei' becomes harmless.
	ldh a, [rIE]
	push af
	xor a
	ldh [rIE], a

	; CRITICAL FIX: Turn off LCD before VRAM operations
	; Must wait for VBlank first to avoid corruption
.wait_lcd_off:
	ldh a, [rLY]
	cp 144
	jr c, .wait_lcd_off
	call DisableLCD             ; Turn off LCD cleanly before VRAM writes

	; Ensure VRAM Bank 0 is selected for all tile data writes
	xor a
	ldh [rVBK], a

	; Step 1: Load V3 descriptor (29×29 QR code)
	call LoadCurrentVersion

	; Step 1.5: Configure runtime display settings (Task 1.4)
	; Write tiles to VRAM $86F0 (tile IDs $6F-$7E), display at row 10, col 8
	; (moved down to make room for UNTRA logo above)
	ld hl, $86F0           ; VRAM tile base address
	ld e, $6F              ; Tile ID offset for tilemap
	ld b, 10               ; Display row (0-14) - moved down for UNTRA
	ld c, 8                ; Display column (0-16)
	call SetQRDisplayConfig

	; Step 2: Copy base URL to buffer
	; "HTTP://GBQR.US/GAME0" (21 chars + null = 22 bytes) -> Actually 20 chars + null = 21 bytes
	; We clear the buffer first to be safe
	ld hl, wQRURLBuffer
	ld bc, QR_URL_BUFFER_SIZE
	xor a
	call .memset

	ld hl, .base_url
	ld de, wQRURLBuffer
	ld bc, 21
	call .memcpy

	; Step 3: Encode URL to alphanumeric codewords
	; EncodeAlphanumeric expects hl = URL buffer (already loaded by function)
	ld hl, wQRURLBuffer
	call EncodeAlphanumeric
	jp nc, .display_failure

	; Step 4: Generate Reed-Solomon error correction codewords
	call GenerateECC
	jp nc, .display_failure

	; Step 5: Generate QR matrix from data + ECC
	call GenerateQRMatrix
	jp nc, .display_failure

	; Step 6: Set up palette (white on black for QR code)
	ld a, QR_BG_PALETTE  ; Use configurable palette constant
	ldh [rBGP], a

	; Step 7: Convert QR matrix to Game Boy tiles and stream to VRAM
	call ConvertToTiles
	jp nc, .display_failure

	; Load UNTRA tiles to $8800 while LCD is still off (safe VRAM access)
	ld hl, UntraTiles
	ld de, $8800
	ld bc, 60 * 16
	call .memcpy

	; CRITICAL FIX: Disable ALL Auto BG Transfers while LCD is off so
	; nothing overwrites our manual VRAM writes once the LCD comes back on.
	xor a
	ldh [hAutoBGTransferEnabled], a
	ldh [hVBlankCopyBGSource], a
	ldh [hVBlankCopyDoubleSize], a
	ldh [hVBlankCopySize], a
	ldh [hVBlankCopySize], a
	ldh [hRedrawRowOrColumnMode], a

	; Step 8: Display QR code tilemap (LCD still off for safe VRAM access)
	call DisplayQRCode

	; Skip QR attributes since we are in DMG mode
	; Attribute writes would corrupt tilemap if rVBK doesn't switch
	; ld a, 1
	; ldh [rVBK], a                ; Select attribute map
	; ... (skipped)

	; Step 9: Display UNTRA logo tilemap while LCD is still off
	call .write_untra_tilemap

	; Set up CGB palette 0 for the QR code (white → black)
	ld a, $80           ; Auto-increment, palette 0 start
	ldh [rBCPS], a
	; Color 0: White ($7FFF)
	ld a, $FF
	ldh [rBCPD], a
	ld a, $7F
	ldh [rBCPD], a
	; Color 1: Light gray ($56B5)
	ld a, $B5
	ldh [rBCPD], a
	ld a, $56
	ldh [rBCPD], a
	; Color 2: Dark gray ($294A)
	ld a, $4A
	ldh [rBCPD], a
	ld a, $29
	ldh [rBCPD], a
	; Color 3: Black ($0000)
	xor a
	ldh [rBCPD], a
	ldh [rBCPD], a
	; Also set DMG palette again after palette writes
	ld a, QR_BG_PALETTE
	ldh [rBGP], a

	; Set up CGB palette 1 for UNTRA logo (white/cyan/dark blue/black)
	ld a, $88           ; Auto-increment, palette 1 start
	ldh [rBCPS], a
	; Color 0: White ($7FFF)
	ld a, $FF
	ldh [rBCPD], a
	ld a, $7F
	ldh [rBCPD], a
	; Color 1: Cyan ($7B80) - #00e7f7
	ld a, $80
	ldh [rBCPD], a
	ld a, $7B
	ldh [rBCPD], a
	; Color 2: Dark blue ($4040) - #001481
	ld a, $40
	ldh [rBCPD], a
	ld a, $40
	ldh [rBCPD], a
	; Color 3: Black ($0000)
	xor a
	ldh [rBCPD], a
	ldh [rBCPD], a

	; Turn LCD back ON after all VRAM/palette writes
	; Use LCDC_BLOCK01 for 8000-method addressing so tile ID $6F → VRAM $86F0
	; Hardcoded Safe Value: $91 (LCD On, Window Off, BG $9800, BG Tiles $8000, BG On)
	ld a, $91
	ldh [rLCDC], a
	
	; Force standard DMG palette for compatibility/testing visibility
	ld a, $E4
	ldh [rBGP], a

	; Reset scroll and give one frame to latch before visible wait
	xor a
	ldh [rSCX], a
	ldh [rSCY], a
	call .delay_frame

	; Wait approximately 2 seconds (120 frames at 60 FPS)
	ld b, 120
.wait_loop:
	call .delay_frame
	dec b
	jr nz, .wait_loop

	; CLEANUP: Clear QR display before returning to title screen
	; This prevents leftover QR tiles/tilemap from corrupting title sprites
	call .cleanup_qr_display

	; Success - return
	jr .done

.stack_overflow_abort:
	; Stack is too low - abort QR generation to prevent crash
	; This is a diagnostic test to confirm stack overflow hypothesis
	; If ROM boots successfully with this guard, stack overflow is confirmed
	ret  ; Return immediately without popping (we never pushed)

.display_failure:
	; If generation failed, ensure LCD is ON before returning!
	; Init disabled LCD, we kept it off. If we return with LCD off, game hangs at title title screen.
	ld a, LCDC_DEFAULT
	ldh [rLCDC], a

.done:
	; Restore Interrupts
	pop af
	ldh [rIE], a

	; Restore state
	pop hl
	pop de
	pop bc
	pop af
	ret

; Base URL data (21 chars + null terminator)
; MUST use explicit ASCII bytes - Pokemon charmap converts string literals!
.base_url:
	db $48, $54, $54, $50, $3A, $2F, $2F  ; "HTTP://"
	db $47, $42, $51, $52, $2E            ; "GBQR."
	db $55, $53, $2F                      ; "US/"
	db $47, $41, $4D, $45, $30            ; "GAME0"
	db $00                                ; null terminator


; ============================================================
; HELPER FUNCTIONS
; ============================================================

; Wait for VBlank
; NOTE: These are local labels (prefixed with .) since they're only
; used within DisplayIntroQR
.wait_vblank:
	ldh a, [rLY]
	cp 144
	jr c, .wait_vblank
	ret


; Delay one frame (handles both LCD ON and LCD OFF cases)
.delay_frame:
	; Check if LCD is ON - if not, use cycle delay instead of VBlank wait
	ldh a, [rLCDC]
	and LCDC_ON
	jr z, .lcd_off_delay

	; LCD is ON - use VBlank timing
	ldh a, [rLY]
	cp 144
	jr c, .delay_frame
.wait_vblank_end:
	ldh a, [rLY]
	cp 144
	jr nc, .wait_vblank_end
	ret

.lcd_off_delay:
	; LCD is OFF - use cycle delay (~16ms = 1 frame at 60Hz)
	; Game Boy CPU: 4.194304 MHz, so ~69905 cycles per frame
	; Each iteration: 4 cycles (dec) + 1 (ld) + 1 (or) + 3/2 (jr) = ~9 cycles
	; Target: 69905 / 9 ≈ 7767 iterations
	push bc
	ld bc, 7767
.lcd_delay_loop:
	dec bc
	ld a, b
	or c
	jr nz, .lcd_delay_loop
	pop bc
	ret



; Memory fill helper
; Input: HL = dest, BC = length, A = value to fill
.memset:
	push de
	ld d, a
.memset_loop:
	ld a, d
	ld [hli], a
	dec bc
	ld a, b
	or c
	jr nz, .memset_loop
	pop de
	ret
	
; Memory copy helper
; Input: HL = source, DE = dest, BC = length
.memcpy:
	ld a, [hli]
	ld [de], a
	inc de
	dec bc
	ld a, b
	or c
	jr nz, .memcpy
	ret


; Write UNTRA tilemap at row 2, col 4 (12 wide × 5 tall) - centered
; Tile IDs start at $80 ($8800 = tile $80 in LCDC_BLOCK01 mode)
; Also sets GBC tile attributes to use palette 1
.write_untra_tilemap:
	; First write tile IDs to VRAM bank 0
	xor a
	ldh [rVBK], a                ; Select VRAM bank 0 (tile IDs)
	ld hl, $9800 + (2 * 32) + 4  ; Row 2, col 4 (centered: (20-12)/2 = 4)
	ld c, $80                    ; Starting tile ID
	ld b, 5                      ; 5 rows
.untra_row:
	push hl
	ld d, 12                     ; 12 columns
.untra_col:
	ld [hl], c
	inc hl
	inc c
	dec d
	jr nz, .untra_col
	pop hl
	; Move to next row (+32)
	ld de, 32
	add hl, de
	dec b
	jr nz, .untra_row

	; Skip tile attributes writing (DMG mode)
	
	; Switch back to VRAM bank 0 (just in case)
	xor a
	ldh [rVBK], a
	ret


; Cleanup QR and UNTRA display before returning to title screen
; Clears tiles from VRAM and tilemap entries to prevent corruption
; Input: none
; Destroys: a, bc, de, hl
.cleanup_qr_display:
	; Wait for VBlank before turning off LCD
.wait_vblank_cleanup:
	ldh a, [rLY]
	cp 144
	jr c, .wait_vblank_cleanup

	; Turn off LCD for safe VRAM access
	xor a
	ldh [rLCDC], a

	; Clear UNTRA tiles at $8800 (60 tiles = 960 bytes)
	ld hl, $8800
	ld bc, 60 * 16
	ld d, 0             ; d = zero value for filling
.clear_untra_tiles:
	ld [hl], d
	inc hl
	dec bc
	ld a, b
	or c
	jr nz, .clear_untra_tiles

	; Clear 16 QR tiles at $86F0 (256 bytes)
	ld hl, $86F0
	ld bc, 256          ; 16 tiles * 16 bytes each
.clear_qr_tiles:
	ld [hl], d
	inc hl
	dec bc
	ld a, b
	or c
	jr nz, .clear_qr_tiles

	; Clear UNTRA tilemap area at row 2, col 4 (12×5) - centered
	ld hl, $9800 + (2 * 32) + 4
	ld b, 5             ; 5 rows
.clear_untra_tilemap_row:
	ld c, 12            ; 12 columns per row
	push hl
.clear_untra_tilemap_col:
	ld a, $7F           ; Blank/space tile
	ld [hli], a
	dec c
	jr nz, .clear_untra_tilemap_col
	pop hl
	ld de, 32
	add hl, de
	dec b
	jr nz, .clear_untra_tilemap_row

	; Clear 4x4 QR tilemap area at row 10, col 8
	ld hl, $9800 + (10 * 32) + 8
	ld b, 4             ; 4 rows
.clear_qr_tilemap_row:
	ld c, 4             ; 4 columns per row
	push hl
.clear_qr_tilemap_col:
	ld a, $7F           ; Blank/space tile
	ld [hli], a
	dec c
	jr nz, .clear_qr_tilemap_col
	pop hl
	ld de, 32
	add hl, de
	dec b
	jr nz, .clear_qr_tilemap_row
	; Skip clearing attribute maps (DMG mode)
	
	; Switch back to VRAM bank 0
	xor a
	ldh [rVBK], a

	; Switch back to VRAM bank 0
	xor a
	ldh [rVBK], a

	; Turn LCD back on with full default config
	; PrepareTitleScreen needs VBlank for ClearScreen/Delay3
	; Must include LCDC_OBJ_ON or title screen sprites won't display
	; (EnableLCD only sets the ON bit, doesn't restore other flags)
	ld a, LCDC_DEFAULT
	ldh [rLCDC], a

	ret


; ============================================================
; NOTES
; ============================================================
;
; This function follows the QR Library Integration Guide (Step 6):
;
;   ShowQRCode::
;       call LoadCurrentVersion     ; Initialize V3 descriptor
;       call GenerateHighScoreQR    ; Build URL (your wrapper)
;       call EncodeAlphanumeric     ; Encode to QR codewords
;       call GenerateECC            ; Add error correction
;       call GenerateQRMatrix       ; Create QR matrix
;       call ConvertToTiles         ; Stream to VRAM tiles
;       call DisplayQRCode          ; Show on screen
;       call WaitForButtonPress     ; Wait for user
;       ret
;
; Our implementation is simpler because:
; - We don't use BuildQRURL (no player ID/payload needed)
; - We copy the base URL directly to wQRURLBuffer
; - We display for fixed time (3 seconds) instead of button press
;
; The static URL "HTTP://GBQR.US/GAME0" (21 chars) generates a
; scannable V3 QR code that appears after the intro movie but
; before the title screen.
;
; Total execution time: ~4-5 seconds (mostly ECC and matrix generation)
; Display time: 3 seconds
;
; ============================================================

; ============================================================
; UNTRA LOGO TILE DATA
; ============================================================
; 60 tiles (12×5) = 960 bytes

UntraTiles:
	INCBIN "gfx/qr/untra.2bpp"
UntraTilesEnd:
