; SECTION "QR Show Screen", ROMX

; QR Code Show Screen - Reusable Display Function
; ================================================
;
; Provides a unified QR code display function that handles:
;   - Screen state save/restore
;   - QR generation pipeline execution
;   - Button input handling (B to exit)
;   - Tilemap cleanup
;
; This function is designed to be called from various game contexts:
;   - Trainer Card (A button → show QR)
;   - Pokédex menu (QR option)
;   - Any future QR display needs
;
; Usage:
;   1. Build URL in wQRURLBuffer (using BuildQRURL or direct copy)
;   2. Call ShowQRCodeScreen
;   3. Function returns when user presses B button

INCLUDE "constants/hardware.inc"
INCLUDE "data/qr/qr_constants.asm"

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; ShowQRCodeScreen
; ================
; Displays a QR code and waits for B button to dismiss.
;
; Input:
;   - wQRURLBuffer: URL string to encode (null-terminated)
; Output:
;   - Carry set on success, clear on failure
;   - a = QR_ERROR_* code if failed
; Destroys: all registers
;
; Steps:
;   1. Save current screen state (LCD settings, palette)
;   2. Turn off LCD for safe VRAM access
;   3. Run QR pipeline (encode → ECC → matrix → tiles → display)
;   4. Turn LCD back on
;   5. Wait for B button press
;   6. Restore screen state
;   7. Return

ShowQRCodeScreen::
	; Save critical state
	push af
	push bc
	push de
	push hl

	; Save current LCD state for restoration
	; Using wQRRowBuffer[0] for LCDC, wQRRowBuffer[1] for BGP
	ld hl, wQRRowBuffer
	ldh a, [rLCDC]
	ld [hli], a              ; wQRRowBuffer[0] = LCDC
	ldh a, [rBGP]
	ld [hl], a               ; wQRRowBuffer[1] = BGP

	; Step 1: Load V3 descriptor
	call LoadCurrentVersion

	; Step 2: Encode URL to alphanumeric codewords
	; URL should already be in wQRURLBuffer
	call EncodeAlphanumeric
	jr nc, .encode_failed

	; Step 3: Generate Reed-Solomon error correction
	call GenerateECC
	jr nc, .ecc_failed

	; Step 4: Generate QR matrix
	call GenerateQRMatrix
	jr nc, .matrix_failed

	; Step 5: Set up QR display palette
	ld a, QR_BG_PALETTE
	ldh [rBGP], a

	; Step 6: Convert matrix to tiles and stream to VRAM
	call ConvertToTiles
	jr nc, .display_failed

	; Ensure LCD is on for display
	ld a, LCDC_ON | LCDC_BLOCK21 | LCDC_BG_9800 | LCDC_BG_ON
	ldh [rLCDC], a

	; Step 7: Display QR code tilemap
	call DisplayQRCode

	; Step 8: Wait for B button to dismiss
	call .WaitForBButton

	; Success - restore state and return
	jr .restore_state

.encode_failed:
	ld a, QR_ERROR_ENCODING_FAILED
	jr .return_failure

.ecc_failed:
	ld a, QR_ERROR_ECC_FAILED
	jr .return_failure

.matrix_failed:
	ld a, QR_ERROR_MATRIX_FAILED
	jr .return_failure

.display_failed:
	ld a, QR_ERROR_DISPLAY_FAILED

.return_failure:
	; Store error code, restore state, clear carry
	ld b, a                    ; Save error code
	call .RestoreScreenState
	ld a, b                    ; Restore error code
	pop hl
	pop de
	pop bc
	pop af
	or a                       ; Clear carry (failure)
	ret

.restore_state:
	call .RestoreScreenState
	pop hl
	pop de
	pop bc
	pop af
	scf                        ; Set carry (success)
	ret


; ============================================================
; INTERNAL HELPERS
; ============================================================

; Wait for B button press to dismiss QR code
; Input: none
; Output: returns when B is pressed
; Destroys: a
.WaitForBButton:
	; First wait for any held buttons to be released
.wait_release:
	call .ReadJoypad
	and a
	jr nz, .wait_release

	; Now wait for B button press
.wait_b_press:
	call .ReadJoypad
	bit 1, a                   ; Check B button (bit 1 of low nibble)
	jr z, .wait_b_press
	ret


; Read current joypad state
; Output: a = button states (bit 0=A, 1=B, 2=Select, 3=Start)
; Destroys: a
.ReadJoypad:
	; Read buttons (A, B, Select, Start)
	ld a, $20                  ; Select button keys
	ldh [rJOYP], a
	ldh a, [rJOYP]             ; Read multiple times for stabilization
	ldh a, [rJOYP]
	cpl                        ; Invert (buttons are active low)
	and $0F                    ; Mask to lower nibble
	ret


; Restore saved screen state
; Input: wQRRowBuffer[0]=LCDC, wQRRowBuffer[1]=BGP
; Output: LCD and palette restored
; Destroys: a, hl
.RestoreScreenState:
	; Wait for VBlank before changing LCD settings
	call .WaitVBlank

	; Restore palette and LCDC from wQRRowBuffer
	ld hl, wQRRowBuffer
	ld a, [hli]              ; wQRRowBuffer[0] = saved LCDC
	ld b, a                  ; Save LCDC in b temporarily
	ld a, [hl]               ; wQRRowBuffer[1] = saved BGP
	ldh [rBGP], a            ; Restore BGP first
	ld a, b
	ldh [rLCDC], a           ; Restore LCDC
	ret


; Wait for VBlank period
; Output: returns during VBlank
; Destroys: a
.WaitVBlank:
	ldh a, [rLCDC]
	and LCDC_ON
	ret z                      ; LCD off, no VBlank to wait for

	; Wait for scanline >= 144
.wait:
	ldh a, [rLY]
	cp 144
	jr c, .wait
	ret


; ============================================================
; SCRATCH VARIABLES
; ============================================================
; Uses wQRRowBuffer[0] and wQRRowBuffer[1] temporarily since penalty
; scoring only happens during matrix generation, not display.
; Access via: ld hl, wQRRowBuffer / ld a, [hli] for LCDC, ld a, [hl] for BGP
;
; Byte 0 = Saved LCD control register (wQRSavedLCDC)
; Byte 1 = Saved background palette (wQRSavedBGP)


; ============================================================
; USAGE NOTES
; ============================================================
;
; Example: Display QR code from trainer card
;
;   ShowTrainerCardQR:
;       ; Build URL with trainer info
;       call BuildTrainerCardQR   ; Populates wQRURLBuffer
;
;       ; Show QR and wait for B button
;       call ShowQRCodeScreen
;       jr nc, .error
;
;       ; User pressed B, return to trainer card
;       ret
;
;   .error:
;       ; Display error message
;       ld hl, QRErrorText
;       call PrintText
;       ret
;
; ============================================================
