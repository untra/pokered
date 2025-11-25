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
	; Use wQRRowBuffer as temporary conversion area (32 bytes available)
	ld hl, wPlayerName
	ld de, wQRRowBuffer
	ld b, NAME_LENGTH          ; Max name length (typically 11)
	call ConvertPokemonStringToASCII
	; a = converted length

	; Now we have ASCII bytes in wQRRowBuffer
	; BuildQRURL will hex-encode these bytes
	; e.g., "RED" (52 45 44) → "524544"

	ld c, a                    ; c = payload length (ASCII byte count)

	; Set up BuildQRURL parameters
	ld b, "0"                  ; Operation byte: '0' = trainer profile
	ld a, [wPlayerID]
	ld e, a                    ; Player ID low byte
	ld a, [wPlayerID + 1]
	ld d, a                    ; Player ID high byte
	ld hl, wQRRowBuffer        ; Payload: converted ASCII bytes

	; Call generic URL builder
	call BuildQRURL
	ret


; ShowTrainerCardQR
; =================
; Complete flow: build URL and display QR code.
;
; Input:
;   wPlayerID - 2-byte player ID
;   wPlayerName - Pokemon-encoded player name
; Output:
;   Carry set on success
; Destroys: all registers

ShowTrainerCardQR::
	call BuildTrainerCardQR
	jr nc, .error
	call ShowQRCodeScreen
	ret

.error:
	; URL build failed (name too long, etc.)
	or a                       ; Clear carry
	ret
