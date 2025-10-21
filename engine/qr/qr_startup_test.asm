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
	jr nc, .display_failure

	; Compare generated ECC bytes with expected reference
	ld hl, TestExpectedECC
	ld de, wQRCodewords + 44
	ld b, 26
.compare_ecc_loop:
	ld a, [de]
	cp [hl]
	jr nz, .display_failure
	inc hl
	inc de
	dec b
	jr nz, .compare_ecc_loop

	; Copy precomputed QR matrix to working buffer
	ld hl, TestQRMatrix
	ld de, wQRMatrix
	ld bc, 106  ; Packed matrix size
	call QRMemcpy

	; Stream tiles into VRAM
	call ConvertToTiles
	jr nc, .display_failure

	; Display QR code on screen
	call DisplayQRCode
	jr .wait_and_clear

.display_failure:
	call DisplayStartupFailurePattern

.wait_and_clear:
	; Wait approximately 3 seconds (180 frames at 60 FPS)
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


; Display fallback pattern if ECC or rendering fails
DisplayStartupFailurePattern::
	; Wait for VBlank before writing to BG map
	call QRWaitForVBlank

	; Fill an 8×8 block near the center with a diagnostic pattern
	ld hl, vBGMap0 + (8 * 32) + 10
	ld b, 8
.row_loop:
	push bc
	push hl
	ld b, 8
	ld a, $7F
.col_loop:
	ld [hli], a
	dec b
	jr nz, .col_loop
	pop hl
	ld bc, 32
	add hl, bc
	pop bc
	dec b
	jr nz, .row_loop

	ret


; ============================================================
; Minimal QR Tile Conversion & Display Helpers (Phase 4.5)
; ============================================================

DEF QR_MATRIX_SIZE        EQU 29
DEF QR_CANVAS_SIZE        EQU 32
DEF QR_TILE_SIZE          EQU 8
DEF QR_CANVAS_TOP_OFFSET  EQU 1
DEF QR_CANVAS_LEFT_OFFSET EQU 1


; Convert packed QR matrix to tiles and stream into vChars2
ConvertToTiles::
	ld d, 0                          ; tile row (0-3)
.row_loop:
	ld a, d
	cp 4
	jr z, .done

	ld e, 0                          ; tile column (0-3)
.col_loop:
	ld a, e
	cp 4
	jr z, .next_row

	push de                          ; preserve tile coordinates
	call QRBuildTileFromMatrix       ; output → wQRTileBuffer
	pop de

	push de
	call QRWriteStagingTileToVRAM    ; copy tile into vChars2
	pop de

	inc e
	jr .col_loop

.next_row:
	inc d
	jr .row_loop

.done:
	scf
	ret


; Display 4×4 tile grid centred on screen (tiles already in vChars2)
DisplayQRCode::
	call QRWaitForVBlank

	ld hl, vBGMap0 + (6 * 32) + 8    ; Row 6, column 8
	ld b, 4                          ; 4 tile rows
	ld d, 0                          ; current tile index
.tilemap_row_loop:
	push bc
	push hl

	ld c, 4                          ; 4 tiles per row
.tilemap_col_loop:
	ld a, d
	ld [hli], a
	inc d
	dec c
	jr nz, .tilemap_col_loop

	pop hl
	ld bc, 32
	add hl, bc
	pop bc

	dec b
	jr nz, .tilemap_row_loop
	ret


; Copy the staging tile into vChars2 for the given tile position
; Input: d = tile row (0-3), e = tile column (0-3)
QRWriteStagingTileToVRAM::
	; Wait for VBlank before writing to VRAM
	call QRWaitForVBlank

	; Compute tile index = row * 4 + col
	ld a, d
	add a, a
	add a, a
	add a, e

	; Convert tile index to byte offset (tile * 16)
	swap a
	and $F0

	ld hl, vChars2
	ld c, a
	ld b, 0
	add hl, bc

	; Copy 16 bytes from staging buffer to VRAM
	ld de, wQRTileBuffer
	ld c, 16
.copy_loop:
	ld a, [de]
	ld [hli], a
	inc de
	dec c
	jr nz, .copy_loop

	ret


; Build tile data for the given tile position into wQRTileBuffer
; Input: d = tile row (0-3), e = tile column (0-3)
QRBuildTileFromMatrix::
	; Persist tile coordinates in scratch bytes
	ld a, d
	ld [wQRBitPosition], a
	ld a, e
	ld [wQRCharCount], a

	ld hl, wQRTileBuffer
	ld b, 0                          ; row within tile (0-7)
.row_loop:
	ld d, 0                          ; low plane accumulator
	ld e, 0                          ; high plane accumulator
	ld c, 0                          ; column within tile (0-7)
.col_loop:
	ld a, c
	cp QR_TILE_SIZE
	jr z, .store_row

	; Get bit mask for current column from lookup table
	; Column 0 = bit 7 (0x80), Column 1 = bit 6 (0x40), ..., Column 7 = bit 0 (0x01)
	ld a, c                          ; a = column number (0-7)
	ld hl, QRMatrixBitMaskTable
	add a, l
	ld l, a
	ld a, 0
	adc a, h
	ld h, a
	ld a, [hl]                       ; a = bit mask from table
	push af                          ; save mask

	; Preserve accumulators and offsets while querying matrix
	push de
	push bc
	ld a, [wQRBitPosition]
	ld d, a
	ld a, [wQRCharCount]
	ld e, a
	call QRLookupModule
	pop bc
	pop de
	pop af                           ; restore mask
	jr nc, .increment_column

	; Dark module → OR mask into both bitplanes
	push af                          ; save mask again
	or d
	ld d, a
	pop af                           ; restore mask
	or e
	ld e, a

.increment_column:
	inc c
	jr .col_loop

.store_row:
	ld a, d
	ld [hli], a
	ld a, e
	ld [hli], a

	inc b
	ld a, b
	cp QR_TILE_SIZE
	jr nz, .row_loop
	ret


; Determine whether the module at the specified tile-relative offset is dark.
; Input:
;   - d: tile row (0-3)
;   - e: tile column (0-3)
;   - b: row offset within tile (0-7)
;   - c: column offset within tile (0-7)
; Output:
;   - Carry set if module is dark, clear if light
;   - All registers restored on return
QRLookupModule::
	push de
	push bc

	; Compute canvas row (0-31)
	ld a, d
	add a, a
	add a, a
	add a, a
	add a, b
	cp QR_CANVAS_TOP_OFFSET
	jr c, .light
	sub QR_CANVAS_TOP_OFFSET
	cp QR_MATRIX_SIZE
	jr nc, .light
	ld d, a                  ; module row (0-28)

	; Compute canvas column (0-31)
	ld a, e
	add a, a
	add a, a
	add a, a
	add a, c
	cp QR_CANVAS_LEFT_OFFSET
	jr c, .light
	sub QR_CANVAS_LEFT_OFFSET
	cp QR_MATRIX_SIZE
	jr nc, .light
	ld e, a                  ; module column (0-28)

	; Compute bit index = row * 29 + column (29 = 16 + 8 + 4 + 1)
	ld a, d
	ld h, 0
	ld l, a                  ; hl = row
	add hl, hl               ; row * 2
	add hl, hl               ; row * 4
	push hl                  ; save row * 4
	add hl, hl               ; row * 8
	push hl                  ; save row * 8
	add hl, hl               ; row * 16
	pop bc                   ; bc = row * 8
	add hl, bc               ; hl = row * 24
	pop bc                   ; bc = row * 4
	add hl, bc               ; hl = row * 28
	ld a, d                  ; a = row (d still contains module row)
	ld c, a
	ld b, 0                  ; bc = row
	add hl, bc               ; hl = row * 29
	ld a, e                  ; a = column
	add a, l                 ; add column to low byte
	ld l, a
	ld a, 0
	adc a, h                 ; add carry to high byte
	ld h, a                  ; hl = row * 29 + column = bit index

	; Preserve bit offset (hl & 7)
	ld a, l
	and 7
	ld b, a                  ; bit offset (0-7)

	; Convert to byte index (hl >> 3)
	srl h
	rr l
	srl h
	rr l
	srl h
	rr l
	ld d, h
	ld e, l                  ; de = byte index

	; Look up mask = 1 << (7 - bit_offset)
	ld a, 7
	sub b
	ld c, a
	ld b, 0
	ld hl, QRMatrixBitMaskTable
	add hl, bc
	ld b, [hl]

	; Load matrix byte and test mask
	ld hl, wQRMatrix
	add hl, de
	ld a, [hl]
	and b
	jr z, .light

	scf
	jr .return

.light
	or a                     ; clear carry

.return
	pop bc
	pop de
	ret

QRMatrixBitMaskTable::
	db $80, $40, $20, $10, $08, $04, $02, $01


; Test data
TestURLString:
	db "HTTP://GBQR.US/", 0

TestEncodedData:
	INCLUDE "data/qr/test_url_encoded.asm"

TestQRMatrix:
	INCLUDE "data/qr/test_qr_matrix.asm"

TestExpectedECC:
	INCLUDE "data/qr/test_ecc_expected.asm"
