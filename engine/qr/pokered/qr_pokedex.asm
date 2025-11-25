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
	ld a, [wPokedexNum]
	ld [wQRRowBuffer], a       ; Single byte payload

	; Set up BuildQRURL parameters
	ld b, "8"                  ; Operation byte: '8' = Pokedex entry
	ld a, [wPlayerID]
	ld e, a                    ; Player ID low byte
	ld a, [wPlayerID + 1]
	ld d, a                    ; Player ID high byte
	ld hl, wQRRowBuffer        ; Payload: mon ID byte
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
	call ShowQRCodeScreen
	ret

.error:
	; URL build failed
	or a                       ; Clear carry
	ret
