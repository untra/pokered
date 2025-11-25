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

	; CRITICAL FIX: Turn off LCD before VRAM operations
	; Must wait for VBlank first to avoid corruption
.wait_lcd_off:
	ldh a, [rLY]
	cp 144
	jr c, .wait_lcd_off
	xor a
	ldh [rLCDC], a              ; Turn off LCD

	; Step 1: Load V3 descriptor (29×29 QR code)
	call LoadCurrentVersion

	; Step 1.5: Configure runtime display settings (Task 1.4)
	; Write tiles to VRAM $86F0 (tile IDs $6F-$7E), display at row 6, col 8
	ld hl, $86F0           ; VRAM tile base address
	ld e, $6F              ; Tile ID offset for tilemap
	ld b, 6                ; Display row (0-14)
	ld c, 8                ; Display column (0-16)
	call SetQRDisplayConfig

	; Step 2: Copy base URL to buffer
	; "HTTP://GBQR.US/GAME0" (21 chars + null = 22 bytes)
	ld hl, .base_url
	ld de, wQRURLBuffer
	ld bc, 22
	call .memcpy

	; Step 3: Encode URL to alphanumeric codewords
	; EncodeAlphanumeric expects hl = URL buffer (already loaded by function)
	ld hl, wQRURLBuffer
	call EncodeAlphanumeric
	jr nc, .display_failure

	; Step 4: Generate Reed-Solomon error correction codewords
	call GenerateECC
	jr nc, .display_failure

	; Step 5: Generate QR matrix from data + ECC
	call GenerateQRMatrix
	jr nc, .display_failure

	; Step 6: Set up palette (white on black for QR code)
	ld a, QR_BG_PALETTE  ; Use configurable palette constant
	ldh [rBGP], a

	; Step 7: Convert QR matrix to Game Boy tiles and stream to VRAM
	call ConvertToTiles
	jr nc, .display_failure

	; Turn LCD back ON before displaying QR code
	; Use LCDC_BLOCK01 for 8000-method addressing so tile ID $6F → VRAM $86F0
	ld a, LCDC_ON | LCDC_BLOCK01 | LCDC_BG_9800 | LCDC_BG_ON
	ldh [rLCDC], a

	; CRITICAL FIX: Disable ALL Auto BG Transfers
	; The VBlank interrupt handler will overwrite our manual VRAM writes
	; if any of these are enabled.
	xor a
	ldh [hAutoBGTransferEnabled], a
	ldh [hVBlankCopyBGSource], a
	ldh [hVBlankCopyDoubleSize], a
	ldh [hVBlankCopySize], a
	ldh [hVBlankCopySize], a
	ldh [hRedrawRowOrColumnMode], a

	; CRITICAL FIX: Ensure VRAM Bank 0 (Tile Map) is selected
	; If Intro left rVBK=1, we would be writing to Attributes instead of Tiles!
	ldh [rVBK], a

	; Step 8: Display QR code tilemap
	call DisplayQRCode

	; Wait approximately 3 seconds (180 frames at 60 FPS)
	ld b, 180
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
	; If generation failed, just skip QR display and continue to title
	; Could display an error pattern here if desired

.done:
	; Restore state
	pop hl
	pop de
	pop bc
	pop af
	ret

; Base URL data (21 chars + null terminator)
.base_url:
	db "HTTP://GBQR.US/GAME0", 0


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


; Cleanup QR display before returning to title screen
; Clears QR tiles from VRAM and tilemap entries to prevent corruption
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

	; Clear 16 QR tiles at $86F0 (256 bytes)
	; These tile addresses were configured via SetQRDisplayConfig
	ld hl, $86F0
	ld bc, 256          ; 16 tiles * 16 bytes each
	ld d, 0             ; d = zero value for filling
.clear_tiles_loop:
	ld [hl], d
	inc hl
	dec bc
	ld a, b
	or c
	jr nz, .clear_tiles_loop

	; Clear 4x4 tilemap area at row 6, col 8
	; Tilemap base $9800, row 6 = offset $C0 (6*32), col 8 = offset 8
	; Total offset = $C0 + 8 = $C8, so address = $98C8
	ld hl, $9800 + (6 * 32) + 8
	ld b, 4             ; 4 rows
.clear_tilemap_row:
	ld c, 4             ; 4 columns per row
	push hl
.clear_tilemap_col:
	ld a, $7F           ; Blank/space tile
	ld [hli], a
	dec c
	jr nz, .clear_tilemap_col
	pop hl
	; Move to next row (add 32 to hl)
	ld de, 32
	add hl, de
	dec b
	jr nz, .clear_tilemap_row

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
