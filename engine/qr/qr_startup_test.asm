; QR Code Startup Test Display
; ============================
; This routine displays a test QR code on startup to validate the ECC implementation.
;
; Flow:
; 1. Copy precomputed test URL to wQRURLBuffer
; 2. Copy precomputed encoded data to wQRCodewords
; 3. Call GenerateECC to generate error correction bytes
; 4. Copy precomputed QR matrix to buffer
; 5. Call stub tile converter
; 6. Call stub display routine
; 7. Wait 3 seconds
; 8. Return to normal boot sequence

SECTION "QR Startup Test", ROMX

; Main entry point - called during game initialization
DisplayStartupQRTest::
	; Save any critical state if needed
	push af
	push bc
	push de
	push hl

	; Copy test URL to buffer (for reference/debugging)
	ld hl, TestURLString
	ld de, wQRURLBuffer
	ld bc, 16  ; "HTTP://GBQR.US/" + null
	call QRMemcpy

	; Copy precomputed encoded data to wQRCodewords
	ld hl, TestEncodedData
	ld de, wQRCodewords
	ld bc, 44  ; Data bytes only
	call QRMemcpy

	; *** THE ACTUAL TEST! ***
	; Call GenerateECC to fill in the ECC bytes (wQRCodewords+44)
	call GenerateECC

	; At this point, wQRCodewords[44..69] should contain valid ECC bytes
	; Now copy the precomputed QR matrix to a buffer
	; (For now we'll use the precomputed matrix since we haven't implemented matrix generation yet)
	ld hl, TestQRMatrix
	ld de, wQRRowBuffer  ; Temporary - using row buffer to hold packed matrix
	ld bc, 106  ; Packed matrix size
	call QRMemcpy

	; Call stub tile converter
	call ConvertToTiles_Stub

	; Call stub display routine
	call DisplayQRToScreen_Stub

	; Wait approximately 3 seconds
	; At 60 FPS, that's 180 frames
	ld b, 180
.wait_loop:
	call QRDelayFrame
	dec b
	jr nz, .wait_loop

	; Clear screen before continuing
	call QRClearScreen

	; Restore state
	pop hl
	pop de
	pop bc
	pop af

	ret


; Stub: Convert QR matrix to Game Boy tiles
; For now, this does nothing - just returns
; Phase 6 will implement this fully
ConvertToTiles_Stub::
	; TODO: Phase 6 - Convert 29x29 QR matrix to 4x4 grid of 8x8 tiles
	; Input: wQRRowBuffer has packed matrix (106 bytes)
	; Output: wQRTileBuffer has 16 tiles (256 bytes)
	ret


; Stub: Display QR code on screen
; For now, this shows a simple message
; Phase 6 will implement this fully
DisplayQRToScreen_Stub::
	; Wait for VBlank
	call QRWaitForVBlank

	; For now, just write a test pattern or message
	; In Phase 6, we'll:
	; - Copy tiles to VRAM
	; - Set up tilemap
	; - Display "SCAN TO SHARE" text

	; Simple test: fill center of screen with a pattern
	ld hl, vBGMap0 + (8 * 32) + 10  ; Center position
	ld b, 8  ; 8 rows
.row_loop:
	push bc
	push hl
	ld b, 8  ; 8 columns
	ld a, $7F  ; Tile index (should be a visible tile)
.col_loop:
	ld [hli], a
	dec b
	jr nz, .col_loop
	pop hl
	ld bc, 32  ; Next row
	add hl, bc
	pop bc
	dec b
	jr nz, .row_loop

	ret


; Helper: Wait for VBlank
QRWaitForVBlank::
	ldh a, [rLY]
	cp 144
	jr c, QRWaitForVBlank
	ret


; Helper: Delay one frame
QRDelayFrame::
	ldh a, [rLY]
	cp 144
	jr nz, QRDelayFrame
.wait_vblank_end:
	ldh a, [rLY]
	cp 144
	jr nc, .wait_vblank_end
	ret


; Helper: Clear screen
QRClearScreen::
	call QRWaitForVBlank
	ld hl, vBGMap0
	ld bc, 32 * 32
	xor a
.clear_loop:
	ld [hli], a
	dec bc
	ld a, b
	or c
	jr nz, .clear_loop
	ret


; Helper: Memory copy
; Input: HL = source, DE = dest, BC = length
QRMemcpy::
.loop:
	ld a, [hli]
	ld [de], a
	inc de
	dec bc
	ld a, b
	or c
	jr nz, .loop
	ret


; Test data
TestURLString:
	db "HTTP://GBQR.US/", 0

TestEncodedData:
	INCLUDE "data/qr/test_url_encoded.asm"

TestQRMatrix:
	INCLUDE "data/qr/test_qr_matrix.asm"
