; SECTION "QR ECC Generator", ROMX

; QR Code Generator - Reed-Solomon Error Correction
; ===================================================
;
; Generates Reed-Solomon error correction codewords for QR Code V3-L
;
; Specifications (descriptor-driven, no hard-coded values):
;   - Data codewords: 55 bytes (V3-L per ISO/IEC 18004)
;   - ECC codewords: 15 bytes (V3-L, Level L)
;   - Total codewords: 70 bytes
;   - Blocks: 1 (simpler than multi-block versions)
;   - Generator polynomial: degree 15 (V3-L)
;   - GF(256) arithmetic with primitive polynomial 0x11D
;
; This is the most computationally intensive part of QR code generation.
; The implementation uses log/antilog tables for efficient GF multiplication.

INCLUDE "data/qr/qr_ecc_tables.asm"


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Generate Reed-Solomon error correction codewords
; Input:
;   - wQRCodewords[0..data_bytes-1]: data bytes (55 for V3-L)
; Output:
;   - wQRCodewords[data_bytes..69]: ECC bytes (15 for V3-L)
;   - Carry flag set on success
; Destroys: all registers
; Uses: wQRECCWorkspace[0-69] as temporary workspace (70 bytes)
; Uses: wQRECCDataBytes, wQRECCTotalBytes for storing data/ECC byte counts (safe to reuse after URL encoding)
; Time: ~55,000 cycles (~52ms at 1.05MHz for V3-L)
;
; Algorithm: Polynomial Long Division
;   1. Copy data to msg_out buffer + append ECC zeros
;   2. For each data byte i (0 to data_bytes-1):
;      - coef = msg_out[i]
;      - If coef != 0:
;        - For each generator coefficient j (0 to ecc_bytes):
;          - msg_out[i+j] ^= gf_mult(generator[j], coef)
;   3. Copy last ecc_bytes of msg_out to wQRCodewords
GenerateECC::
	; Get descriptor values
	call GetTotalDataBytes     ; bc = data byte count (55 for V3-L)
	ld a, c
	ld [wQRECCDataBytes], a         ; Save data_bytes in wQRECCDataBytes

	call GetTotalECCBytes      ; bc = ECC byte count (15 for V3-L)
	ld a, c
	ld [wQRECCTotalBytes], a         ; Save ecc_bytes in wQRECCTotalBytes

	; Step 1: Copy data to wQRECCWorkspace and zero-extend
	; Copy data_bytes data bytes
	ld a, [wQRECCDataBytes]
	ld b, a
	ld hl, wQRCodewords
	ld de, wQRECCWorkspace
.copy_data:
	ld a, [hli]
	ld [de], a
	inc de
	dec b
	jr nz, .copy_data

	; Append ecc_bytes zeros
	ld a, [wQRECCTotalBytes]
	ld b, a
	xor a
.append_zeros:
	ld [de], a
	inc de
	dec b
	jr nz, .append_zeros

	; Step 1.5: Select Generator Polynomial
	; Load pointer to correct polynomial based on wQRECCTotalBytes
	ld a, [wQRECCTotalBytes]
	cp 15
	jr z, .use_v3
	cp 26
	jr z, .use_v5
	; Fallback to V3 if unknown (should not happen)
.use_v3:
	ld hl, QRGeneratorPoly_V3_L
	jr .store_poly
.use_v5:
	ld hl, QRGeneratorPoly_V5_L
.store_poly:
	ld a, l
	ld [wQRTempRow], a
	ld a, h
	ld [wQRTempCol], a

	; Step 2: Polynomial long division
	; Outer loop: process positions 0 to (data_bytes-1)
	ld e, 0                  ; E = outer loop index
	
.outer_loop:
	; Save outer loop index to memory
	ld a, e
	ld [wQRECCLoopCounter], a

	; Calculate address of msg_out[i]
	ld hl, wQRECCWorkspace
	ld d, 0
	add hl, de              ; HL = &msg_out[i]

	; Load coefficient
	ld a, [hl]
	or a
	; Skip if zero
	jr z, .next_outer

	; B = coef (for GF multiplication)
	ld b, a

	; Inner loop: XOR generator polynomial coefficients
	ld c, 0                 ; C = inner loop index

.inner_loop:
	; Calculate msg_out[i+j] address
	; Load i from memory
	ld hl, wQRECCWorkspace
	ld a, [wQRECCLoopCounter]  ; A = i
	add c                   ; A = i + j
	ld d, 0
	ld e, a
	add hl, de              ; HL = &msg_out[i+j]

	; Save msg_out[i+j] pointer
	push hl

	; Get generator[j] from selected polynomial
	ld a, [wQRTempRow]
	ld l, a
	ld a, [wQRTempCol]
	ld h, a
	ld d, 0
	ld e, c                 ; E = j
	add hl, de              ; HL = &generator[j]
	ld a, [hl]              ; A = generator[j]

	; Call GF multiply: a = gf_mult(generator[j], coef)
	; B contains coef, GF256Multiply preserves BC
	call GF256Multiply

	; Restore msg_out[i+j] pointer
	pop hl                  ; Restore HL=&msg_out[i+j]

	; XOR result with msg_out[i+j]
	xor [hl]
	ld [hl], a

	; Next inner iteration
	inc c
	ld a, [wQRECCTotalBytes] ; Load ECC byte count (15 or 26)
	inc a                    ; Poly length = count + 1 (16 or 27)
	cp c                     ; Compare with current index C (V3 bound = QRGeneratorPoly_V3_LLength)
	jr nz, .inner_loop

.next_outer:
	; Restore E from memory
	ld a, [wQRECCLoopCounter]
	ld e, a

	; Next outer iteration
	inc e
	ld a, e
	ld b, a                    ; Save E temporarily
	ld a, [wQRECCDataBytes]         ; Load data_bytes
	cp b                       ; Compare with current index
	ld a, b                    ; Restore E to A
	jr nz, .outer_loop

	; Step 3: Copy ECC bytes to output
	; INSTRUMENTATION: Snapshot wQRECCWorkspace[55-69] before copy-back
IF QR_ENABLE_DEBUG_BUFFER
	push hl
	push de
	push bc
	ld hl, wQRECCWorkspace
	ld de, 55
	add hl, de              ; hl = wQRECCWorkspace + 55
	ld de, wQRMatrixSnapshot1
	ld b, 15                ; Copy 15 ECC bytes
.debug_copy_ecc:
	ld a, [hli]
	ld [de], a
	inc de
	dec b
	jr nz, .debug_copy_ecc
	pop bc
	pop de
	pop hl
ENDC

	; b = ecc_bytes count
	ld a, [wQRECCTotalBytes]
	ld b, a

	; hl = wQRECCWorkspace + data_bytes (source of ECC bytes)
	ld hl, wQRECCWorkspace
	ld a, [wQRECCDataBytes]         ; data_bytes
	ld d, 0
	ld e, a
	add hl, de                  ; hl = wQRECCWorkspace + data_bytes
	push hl                     ; CRITICAL: Save source pointer!

	; de = wQRCodewords + data_bytes (destination for ECC bytes)
	ld a, [wQRECCDataBytes]         ; data_bytes = 55
	ld c, a
	ld b, 0                     ; bc = 55
	ld hl, wQRCodewords         ; hl = base address
	add hl, bc                  ; hl = wQRCodewords + 55
	ld d, h
	ld e, l                     ; de = wQRCodewords + data_bytes

	pop hl                      ; Restore HL = wQRECCWorkspace + data_bytes (source)

	; Reload ECC byte count for loop
	ld a, [wQRECCTotalBytes]
	ld b, a

.copy_ecc:
	ld a, [hli]
	ld [de], a
	inc de
	dec b
	jr nz, .copy_ecc

	scf
	ret


; ============================================================
; HELPER FUNCTIONS
; ============================================================

; Copy memory block
; Input:
;   - HL: source address
;   - DE: destination address
;   - BC: number of bytes to copy
; Destroys: af, hl, de, bc
MemCopy::
	; Check if BC is zero
	ld a, b
	or c
	ret z                    ; Return if nothing to copy

.loop:
	ld a, [hli]              ; Load from source
	ld [de], a               ; Store to dest
	inc de                   ; Next dest
	dec bc                   ; Decrement counter
	ld a, b
	or c                     ; Check if BC == 0
	jr nz, .loop

	ret


; Galois Field (256) multiplication
; Input:
;   - a: multiplicand (x)
;   - b: multiplier (y)
; Output:
;   - a: product in GF(256)
; Preserves: b
; Destroys: hl, de, c
; Cycles: ~50-60 cycles
;
; Algorithm: antilog[(log[x] + log[y]) mod 255]
; Special cases: if x=0 or y=0, return 0
GF256Multiply::
	; Save b (coef) - caller expects it preserved
	; MUST push BEFORE any returns!
	push bc

	; Check if a is zero
	or a
	jr z, .return_zero

	; Check if b is zero
	ld c, a                  ; C = original A (generator[j])
	ld a, b                  ; A = B (coef)
	or a
	jr z, .return_zero

	; Look up log[original_a] (C = generator[j])
	ld hl, GFLog
	ld b, 0                  ; B = 0
	add hl, bc               ; HL = &GFLog[generator[j]]
	ld c, [hl]               ; C = log[generator[j]]

	; Look up log[b] (A = coef)
	ld hl, GFLog
	ld e, a                  ; E = coef
	ld d, 0                  ; D = 0
	add hl, de               ; HL = &GFLog[coef]
	ld a, [hl]               ; A = log[coef]

	; Add logarithms: log[generator[j]] + log[coef]
	; CRITICAL: Must use 16-bit addition to handle sums ≥255
	; The sum can be 0-509 (two 8-bit log values 0-254)
	; GFExp table is extended to 512 bytes to avoid modulo
	add a, c                 ; A = (log[generator[j]] + log[coef]) & 0xFF
	ld c, a                  ; C = low byte of sum
	ld b, 0                  ; B = 0
	jr nc, .no_carry         ; If no carry, sum < 256
	inc b                    ; If carry, sum ≥ 256, so B = 1

.no_carry:
	; Look up antilog using 16-bit index
	ld hl, GFExp
	add hl, bc               ; HL = &GFExp[sum] (BC = full 16-bit sum)
	ld a, [hl]               ; A = antilog = result

	pop bc                   ; Restore BC
	ret

.return_zero:
	pop bc                   ; Restore BC
	xor a
	ret


; ============================================================
; NOTES
; ============================================================
;
; This implementation uses log/antilog tables for efficient GF(256)
; multiplication instead of the shift-and-XOR method used in qrc1.
;
; Performance:
;   - Initialization: ~100 cycles + descriptor lookups
;   - Per data byte: ~400-500 cycles (shift + 15 GF multiplies for V3-L)
;   - Total for 55 bytes: ~28,000 cycles (~27ms at 1.05MHz)
;   - This meets the target of <3 seconds for full QR generation
;
; Memory usage:
;   - ROM: ~180 bytes (code) + tables = ~980 bytes
;   - RAM: 70 bytes (wQRCodewords: 55 data + 15 ECC for V3-L)
;
; The GF(256) tables and generator polynomial are included from
; data/qr/qr_ecc_tables.asm (auto-generated by tools/qr_gen_gf256_tables.py)
;
; ============================================================
