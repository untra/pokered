; SECTION "QR Character Conversion", ROMX

; QR Code Character Conversion
; ============================
;
; Converts Pokemon internal character encoding to ASCII for QR URL encoding.
;
; Pokemon character encoding:
;   $80-$99 = A-Z (uppercase letters)
;   $A0-$B9 = a-z (lowercase letters)
;   $F6-$FF = 0-9 (digits)
;   $7F     = space
;   $50     = string terminator (@)
;
; ASCII encoding:
;   $41-$5A = A-Z
;   $61-$7A = a-z
;   $30-$39 = 0-9
;   $20     = space
;   $00     = null terminator

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; PokemonCharToASCII
; ==================
; Converts a single Pokemon internal character to ASCII.
;
; Input:
;   a = Pokemon character code
; Output:
;   a = ASCII equivalent (or $00 for unmapped/terminator)
;   Carry set if valid conversion, clear if unmapped
; Destroys: flags

PokemonCharToASCII::
	; Check for string terminator first
	cp $50                     ; @ terminator
	jr z, .terminator

	; Check for space
	cp $7F
	jr z, .space

	; Check for uppercase letters ($80-$99 → A-Z)
	cp $80
	jr c, .check_lowercase     ; Below $80, check other ranges
	cp $9A                     ; $80-$99 = A-Z
	jr nc, .check_lowercase
	; Convert $80-$99 to ASCII $41-$5A (A-Z)
	sub $80 - $41              ; a = a - $80 + $41 = a - $3F
	scf
	ret

.check_lowercase:
	; Check for lowercase letters ($A0-$B9 → a-z)
	cp $A0
	jr c, .check_digits
	cp $BA                     ; $A0-$B9 = a-z
	jr nc, .check_digits
	; Convert $A0-$B9 to ASCII $61-$7A (a-z)
	sub $A0 - $61              ; a = a - $A0 + $61 = a - $3F
	scf
	ret

.check_digits:
	; Check for digits ($F6-$FF → 0-9)
	cp $F6
	jr c, .unmapped
	; $F6-$FF → 0-9
	; Convert $F6-$FF to ASCII $30-$39 (0-9)
	sub $F6 - $30              ; a = a - $F6 + $30 = a - $C6
	scf
	ret

.space:
	ld a, $20                  ; ASCII space
	scf
	ret

.terminator:
	xor a                      ; Return null terminator
	scf
	ret

.unmapped:
	; Character has no ASCII equivalent - return null
	xor a
	or a                       ; Clear carry (failure)
	ret


; ConvertPokemonStringToASCII
; ===========================
; Converts a Pokemon string to ASCII in a destination buffer.
;
; Input:
;   hl = source Pokemon string (terminated by $50)
;   de = destination ASCII buffer
;   b = max length (excluding null terminator)
; Output:
;   a = actual length converted (not including null)
;   de = points past the null terminator
;   Carry set on success
; Destroys: a, bc, de, hl

ConvertPokemonStringToASCII::
	ld c, 0                    ; Character counter

.loop:
	ld a, [hli]                ; Get Pokemon character
	cp $50                     ; Check for terminator
	jr z, .done

	; Check if we've hit max length
	ld a, c
	cp b
	jr nc, .done               ; At max length, stop

	; Convert character
	dec hl                     ; Back up to re-read
	ld a, [hli]                ; Get character again
	push hl
	push bc
	call PokemonCharToASCII
	pop bc
	pop hl

	; Skip if invalid character
	jr nc, .loop

	; Write ASCII character to destination
	ld [de], a
	inc de
	inc c
	jr .loop

.done:
	; Write null terminator
	xor a
	ld [de], a
	inc de

	; Return length in a
	ld a, c
	scf
	ret
