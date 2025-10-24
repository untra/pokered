; QR Code Format Information Lookup Table
; =========================================
;
; Auto-generated BCH(15,5) encoded format strings for all EC levels and mask patterns.
; Each entry is a 16-bit word containing the complete 15-bit format information
; (BCH encoded + XORed with 0x5412).
;
; Format structure:
;   - Input: 5 bits (2-bit EC level + 3-bit mask pattern)
;   - BCH encoding: 10 error correction bits added
;   - XOR mask: 0x5412 applied to result
;   - Total: 15 bits stored in 16-bit word
;
; Table index: (EC_level << 3) | mask_pattern
; For EC Level L (01) with mask 0-7, indices are 8-15
;
; Usage:
;   ld a, mask_pattern     ; 0-7
;   or $08                 ; Add EC Level L offset (01 << 3)
;   add a, a               ; Multiply by 2 (word size)
;   ld hl, FormatInfoTable
;   add a, l
;   ld l, a
;   ld a, [hli]            ; Load low byte
;   ld c, a
;   ld a, [hl]             ; Load high byte
;   ld b, a
;   ; bc now contains 15-bit format string
;
; Reference: ISO/IEC 18004:2015 Section 7.9
;

; EC Level M (00) - Error Correction ~15%
FormatInfo_M::
	dw $5412  ; Mask 0: 101010000010010
	dw $5125  ; Mask 1: 101000100100101
	dw $5E7C  ; Mask 2: 101111001111100
	dw $5B4B  ; Mask 3: 101101101001011
	dw $45F9  ; Mask 4: 100010111111001
	dw $40CE  ; Mask 5: 100000011001110
	dw $4F97  ; Mask 6: 100111110010111
	dw $4AA0  ; Mask 7: 100101010100000

; EC Level L (01) - Error Correction ~7% [DEFAULT for DMG]
FormatInfo_L::
	dw $77C4  ; Mask 0: 111011111000100
	dw $72F3  ; Mask 1: 111001011110011
	dw $7DAA  ; Mask 2: 111110110101010
	dw $789D  ; Mask 3: 111100010011101
	dw $662F  ; Mask 4: 110011000101111
	dw $6318  ; Mask 5: 110001100011000
	dw $6C41  ; Mask 6: 110110001000001
	dw $6976  ; Mask 7: 110100101110110

; EC Level H (10) - Error Correction ~30%
FormatInfo_H::
	dw $1689  ; Mask 0: 001011010001001
	dw $13BE  ; Mask 1: 001001110111110
	dw $1CE7  ; Mask 2: 001110011100111
	dw $19D0  ; Mask 3: 001100111010000
	dw $0762  ; Mask 4: 000011101100010
	dw $0255  ; Mask 5: 000001001010101
	dw $0D0C  ; Mask 6: 000110100001100
	dw $083B  ; Mask 7: 000100000111011

; EC Level Q (11) - Error Correction ~25%
FormatInfo_Q::
	dw $355F  ; Mask 0: 011010101011111
	dw $3068  ; Mask 1: 011000001101000
	dw $3F31  ; Mask 2: 011111100110001
	dw $3A06  ; Mask 3: 011101000000110
	dw $24B4  ; Mask 4: 010010010110100
	dw $2183  ; Mask 5: 010000110000011
	dw $2EDA  ; Mask 6: 010111011011010
	dw $2BED  ; Mask 7: 010101111101101

; Complete lookup table (all 32 entries)
; Index = (EC_level << 3) | mask_pattern
FormatInfoTable::
	; EC Level M (indices 0-7)
	dw $5412, $5125, $5E7C, $5B4B, $45F9, $40CE, $4F97, $4AA0
	; EC Level L (indices 8-15) [DEFAULT for DMG]
	dw $77C4, $72F3, $7DAA, $789D, $662F, $6318, $6C41, $6976
	; EC Level H (indices 16-23)
	dw $1689, $13BE, $1CE7, $19D0, $0762, $0255, $0D0C, $083B
	; EC Level Q (indices 24-31)
	dw $355F, $3068, $3F31, $3A06, $24B4, $2183, $2EDA, $2BED

; Table size: 64 bytes (32 words)
