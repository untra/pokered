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
	; Using dedicated WRAM variables (not wQRRowBuffer, which gets overwritten by encoder)
	ldh a, [rLCDC]
	ld [wQRSavedLCDC], a
	ldh a, [rBGP]
	ld [wQRSavedBGP], a

	; NOTE: Display config (VRAM location, tile IDs) must be set by caller
	; via SetQRDisplayConfig BEFORE calling ShowQRCodeScreen.
	; Different contexts use different safe VRAM regions:
	;   - Intro: $86F0, tile IDs $6F-$7E (upper vChars0)
	;   - Trainer card: $8C00, tile IDs $C0-$CF (vChars1)
	;   - Pokédex: (caller decides based on active tileset)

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
	; Select tile-data addressing based on VRAM base chosen by caller:
	;   - <$8800 → use $8000 addressing (block01)
	;   - >=$8800 → use $8800 addressing (block21) so tile ID 0 maps to $9000
	ld a, [wQRVRAMTileBase + 1]
	cp $88
	jr c, .use8000
	ld a, LCDC_BLOCK21
	jr .lcdc_ready
.use8000
	ld a, LCDC_BLOCK01
.lcdc_ready
	or LCDC_ON | LCDC_BG_9800 | LCDC_BG_ON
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
; Input: wQRSavedLCDC, wQRSavedBGP (dedicated WRAM variables)
; Output: LCD and palette restored
; Destroys: a
.RestoreScreenState:
	; Wait for VBlank before changing LCD settings
	call .WaitVBlank

	; Restore palette and LCDC from dedicated save variables
	ld a, [wQRSavedBGP]
	ldh [rBGP], a            ; Restore BGP first
	ld a, [wQRSavedLCDC]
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
; STATE SAVE VARIABLES
; ============================================================
; Uses dedicated WRAM variables wQRSavedLCDC and wQRSavedBGP for
; screen state preservation. These are ISOLATED from wQRRowBuffer
; which is used by the encoder and penalty scoring code.
;
; This prevents the bug where saved LCDC/BGP values were overwritten
; during QR generation, causing garbage to be restored on exit.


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
