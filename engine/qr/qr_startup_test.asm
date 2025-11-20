; =============================================================================
; QR Startup Test - Diagnostic Test Harness
; =============================================================================
; This file is a specialized test ROM that validates QR code generation.
; Unlike production code, this file intentionally contains extensive
; instrumentation and diagnostic writes for debugging purposes.
;
; Debug marker ranges:
; - $C600-$C609: Entry markers and version pointer captures
; - $C43X: Descriptor field reads (module count, codewords)
; - $C75X-$C79X: Matrix generation markers
; - $D000-$D005: HL/BC register captures around clear loop
; - $D010-$D011: GenerateQRMatrix entry/exit markers
; - $D100+: GetModuleAddress call trace (first 10 calls, 2 bytes each)
;
; Flow:
; 1. Copy precomputed test URL to wQRURLBuffer
; 2. Copy precomputed encoded data to wQRCodewords
; 3. Call GenerateECC to generate error correction bytes
; 4. Generate QR matrix dynamically from data+ECC
; 5. Convert matrix to tiles and stream into VRAM
; 6. Display QR tilemap on screen
; 7. Wait 3 seconds
; 8. Return to normal boot sequence
; =============================================================================

SECTION "QR Startup Test", ROMX

; Main entry point - called during game initialization
DisplayStartupQRTest::
	; INSTRUMENTATION: Mark entry to this function (use dedicated addresses to avoid conflicts)
	ld a, $DD
	ld [$c600], a  ; Entry marker
	xor a
	ld [$c601], a
	ld [$c602], a
	ld [$c603], a
	ld [$c604], a
	ld [$c605], a
	; Reset failure reason marker (0 = success)
	ld [$c616], a

IF DEF(QR_ENABLE_DEBUG_BUFFER)
	; Initialize debug counters
	xor a
	ld [wQRDebugGetModuleAddressCounter], a
	ld [wQRDebugSetModuleDarkCounter], a
	ld [wQRDebugSetModuleLightCounter], a

	; Clear trace buffer ($D100, 80 bytes)
	ld hl, $D100
	ld bc, 80
.clear_trace:
	xor a
	ld [hli], a
	dec bc
	ld a, b
	or c
	jr nz, .clear_trace
ENDC

	; Save any critical state if needed
	push af
	push bc
	push de
	push hl

	; Ensure descriptor pointers are ready for downstream routines
	call LoadCurrentVersion

	; DEBUG: Snapshot wCurrentQRVersionPtr IMMEDIATELY after LoadCurrentVersion
	ld a, [wCurrentQRVersionPtr]
	ld [$C760], a
	ld a, [wCurrentQRVersionPtr + 1]
	ld [$C761], a

	ld a, [wCurrentQRVersionPtr]
	ld [$c438], a
	ld a, [wCurrentQRVersionPtr + 1]
	ld [$c439], a
	ld a, [wCurrentQRVersionBank]
	ld [$c43A], a

	; DEBUG: Snapshot wCurrentQRVersionPtr IMMEDIATELY before GetModuleCount
	ld a, [wCurrentQRVersionPtr]
	ld [$C762], a
	ld a, [wCurrentQRVersionPtr + 1]
	ld [$C763], a

	call GetModuleCount
	ld [$c43B], a

	; DEBUG: Snapshot wCurrentQRVersionPtr IMMEDIATELY after GetModuleCount
	ld a, [wCurrentQRVersionPtr]
	ld [$C764], a
	ld a, [wCurrentQRVersionPtr + 1]
	ld [$C765], a
	call GetTotalCodewords
	ld a, c
	ld [$c43C], a
	ld a, b
	ld [$c43D], a

	; Build URL dynamically using qr_url (replaces hardcoded TestURLString)
	ld b, '1'              ; Operation = '1' (game mode/test)
	ld de, $ABC4           ; Player ID = 0xABC4 (test value from original URL)
	ld hl, TestPayload     ; Payload bytes: 001C4E
	ld c, 3                ; 3 bytes payload
	call BuildQRURL        ; Build "HTTP://GBQR.US/GAME01/ABC4/001C4E" in wQRURLBuffer
	jr c, .url_build_success

	; Record URL builder failure and abort
	ld a, 1
	ld [$c616], a
	jp .display_failure

.url_build_success:

	; Encode URL using alphanumeric encoding (tests our encoding fix!)
	call EncodeAlphanumeric    ; Encode the URL in wQRURLBuffer → wQRCodewords
	jr c, .encoding_success

	ld a, 2
	ld [$c616], a
	jp .display_failure

.encoding_success:

	; Generate ECC codewords
	call GenerateECC           ; Generate Reed-Solomon ECC for the encoded data
	jr c, .ecc_success

	ld a, 3
	ld [$c616], a
	jp .display_failure

.ecc_success:

	; CRITICAL DEBUG: Capture first 4 bytes after encoding and ECC
	push hl
	ld hl, wQRCodewords
	ld a, [hl+]
	ld [$C780], a  ; Byte 0
	ld a, [hl+]
	ld [$C781], a  ; Byte 1
	ld a, [hl+]
	ld [$C782], a  ; Byte 2
	ld a, [hl]
	ld [$C783], a  ; Byte 3
	pop hl

	; Note: GenerateECC already ran above - don't call again!

	; INSTRUMENTATION: Mark that encoding + ECC completed successfully
	ld a, $AA
	ld [$c610], a  ; Encode/ECC pipeline completed

	; INSTRUMENTATION: Mark that we passed encoding/ECC checks
	ld a, $EE
	ld [$c611], a  ; Encode/ECC pipeline passed

	; INSTRUMENTATION: Mark BEFORE calling GenerateQRMatrix
	ld a, $DD
	ld [$c612], a  ; Before GenerateQRMatrix call

	; Build the QR matrix dynamically (no precomputed fixture copy)
	call GenerateQRMatrix

	; INSTRUMENTATION: Mark AFTER calling GenerateQRMatrix (even if it failed)
	push af
	ld a, $FF
	ld [$c613], a  ; After GenerateQRMatrix call
	pop af

	; VERIFICATION: Capture function entry breadcrumbs to check for corruption
	push af
	push hl
	ld a, [$c530]
	ld [$c620], a  ; Should be $B0 (PlaceFinderPatterns)
	ld a, [$c531]
	ld [$c621], a  ; Should be $C0 (PlaceTimingPatterns)
	ld a, [$c532]
	ld [$c622], a  ; Should be $C5 (PlaceAlignmentPattern)
	pop hl
	pop af

	jp nc, .display_failure

	; INSTRUMENTATION: Mark dynamic matrix generation reached
	ld a, $CC
	ld [$c614], a  ; Matrix generation success

	; INSTRUMENTATION: Record matrix buffer location
	ld hl, wQRMatrix
	ld a, h
	ld [$c400], a
	ld a, l
	ld [$c401], a

	; INSTRUMENTATION: Check first bytes of wQRMatrix after generation
	ld a, [hl]
	ld [$c409], a                  ; Byte 0 - should be $FE
	inc hl
	ld a, [hl]
	ld [$c40A], a                  ; Byte 1 - should be $86
	inc hl
	ld a, [hl]
	ld [$c40B], a                  ; Byte 2 - should be $B3
	inc hl
	ld a, [hl]
	ld [$c40C], a                  ; Byte 3 - should be $FC

	; Try direct addressing for byte 4
	ld hl, wQRMatrix
	inc hl
	inc hl
	inc hl
	inc hl
	ld a, [hl]
	ld [$c40D], a                  ; Byte 4 - should be $14

	; CRITICAL TEST: Call QRLookupModule directly for pixel (1,1) of tile (0,0)
	; This should return DARK (carry set) because it's the top-left finder corner
	ld d, 0  ; tile row
	ld e, 0  ; tile col
	ld b, 1  ; pixel row within tile
	ld c, 1  ; pixel col within tile
	call QRLookupModule
	ld a, 0
	jr nc, .lookup_returned_light
	ld a, 1  ; Dark
.lookup_returned_light:
	ld [$c437], a  ; 0 = light (BUG!), 1 = dark (correct)

	; INSTRUMENTATION: Mark before LCD off
	ld a, $A1
	ld [$c431], a

	; INSTRUMENTATION: Check if LCD is already off before waiting
	ldh a, [rLCDC]
	ld [$c434], a  ; Save current LCDC state

	; Turn off LCD for safe VRAM access during tile upload
	; SKIP VBlank wait if LCD is already off (would hang forever!)
	ldh a, [rLCDC]
	and LCDCF_ON
	jr z, .lcd_already_off
	call QRWaitForVBlank
.lcd_already_off:

	; INSTRUMENTATION: Mark after VBlank wait
	ld a, $A2
	ld [$c432], a

	xor a
	ldh [rLCDC], a

	; INSTRUMENTATION: Mark after LCD off
	ld a, $A3
	ld [$c433], a

	; INSTRUMENTATION: Verify LCD is off
	ldh a, [rLCDC]
	ld [$c41E], a  ; Should be 0x00

	; Clear all VRAM with LCD safely off
	ld hl, vChars0  ; Use symbolic constant instead of hard-coded $8000
	ld bc, $2000  ; 8KB of VRAM ($8000-$9FFF)
	xor a
.clear_vram:
	ld [hli], a
	dec bc
	ld a, b
	or c
	ld a, 0
	jr nz, .clear_vram

	; CRITICAL FIX: Create white tile at index 0 for background
	; This prevents QR pattern from tiling across the screen
	; Tile 0 will be solid white (both bitplanes = $00)
	; QR tiles will be written to indices 1-16 instead
	; Note: Tile already cleared to $00 above, which is white in both planes

	; Clear tilemap to tile index 0 (white background)
	ld hl, vBGMap0  ; Use symbolic constant instead of hard-coded $9800
	ld bc, 32 * 32
	xor a
.clear_tilemap:
	ld [hli], a
	dec bc
	ld a, b
	or c
	ld a, 0
	jr nz, .clear_tilemap

	; INSTRUMENTATION: Zero out QRLookup capture flags before tile conversion
	xor a
	ld [$c440], a  ; QRLookup byte index high (capture flag for first instrumentation)
	ld [$c441], a  ; QRLookup byte index low
	ld [$c442], a  ; QRLookup bit mask
	ld [$c443], a  ; QRLookup matrix byte
	ld [$c444], a  ; QRLookup captured flag
	ld [$c445], a  ; QRLookup actual read flag (capture flag for second instrumentation)
	ld [$c446], a  ; QRLookup actual mask

	; Stream tiles into VRAM (now safe with LCD off)
	call ConvertToTiles
	jr nc, .display_failure

	; INSTRUMENTATION: Check LCD state after conversion
	ldh a, [rLCDC]
	ld [$c41F], a  ; Should still be 0x00

	; Set up palette for QR code display (white on black)
	ld a, QR_BG_PALETTE  ; Use configurable palette constant
	ldh [rBGP], a

	; Turn LCD back on
	ld a, LCDCF_ON | LCDCF_BG8000 | LCDCF_BG9800 | LCDCF_BGON
	ldh [rLCDC], a

	; Display QR code on screen (tilemap writes are OK during VBlank)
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

	; DISABLED: Don't clear screen - keep QR visible for screenshots/observation
	; The old QRClearScreen function wrote 1024 bytes during VBlank (impossible - needs
	; ~6000 cycles but VBlank is only ~1140 cycles), causing VRAM corruption and crashes.
	; For the test ROM, we want the QR to stay on screen anyway.
	; call QRClearScreen

	; INSTRUMENTATION: Mark completion
	push af
	ld a, $FF
	ld [$c415], a
	pop af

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


; Helper: Clear screen to all white
; This clears all VRAM tiles to white, then clears the tilemap
QRClearScreenToWhite::
	; Turn off LCD to safely clear VRAM
	call QRWaitForVBlank
	ldh a, [rLCDC]
	and LCDCF_ON
	jr z, .lcd_already_off

	; Wait for VBlank before turning off LCD
	ldh a, [rLY]
	cp 144
	jr c, QRClearScreenToWhite

	; Turn LCD off
	xor a
	ldh [rLCDC], a
.lcd_already_off:

	; Clear all tiles in $8000-$8FFF (256 tiles x 16 bytes = 4096 bytes)
	ld hl, vChars0  ; VRAM tile data start (symbolic constant)
	ld bc, 256 * 16  ; 256 tiles
	xor a
.fill_vram:
	ld [hli], a
	dec bc
	ld a, b
	or c
	ld a, 0  ; Restore a to 0 for next iteration
	jr nz, .fill_vram

	; Clear tilemap to all tile 0
	ld hl, vBGMap0  ; Tilemap start (symbolic constant)
	ld bc, 32 * 32
	xor a
.clear_tilemap:
	ld [hli], a
	dec bc
	ld a, b
	or c
	ld a, 0  ; Restore a to 0 for next iteration
	jr nz, .clear_tilemap

	; Turn LCD back on with same settings
	ld a, LCDCF_ON | LCDCF_BG8000 | LCDCF_BG9800 | LCDCF_BGON
	ldh [rLCDC], a
	ret


; Helper: Clear screen (original function, kept for compatibility)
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

	; Fill an 8x8 block near the center with a diagnostic pattern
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

; Note: QR_MATRIX_SIZE is defined in test_matrix_fixtures.asm
DEF QR_CANVAS_SIZE        EQU 32
DEF QR_TILE_SIZE          EQU 8
DEF QR_CANVAS_TOP_OFFSET  EQU 1
DEF QR_CANVAS_LEFT_OFFSET EQU 1


; Convert packed QR matrix to tiles and stream into vChars2
ConvertToTiles::
	; INSTRUMENTATION: Mark entry
	push af
	ld a, $BB
	ld [$c409], a
	xor a
	ld [$c458], a  ; Clear tile counter
	pop af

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

	; INSTRUMENTATION: Increment tile counter
	push af
	ld a, [$c458]
	inc a
	ld [$c458], a
	pop af

	inc e
	jr .col_loop

.next_row:
	inc d
	jr .row_loop

.done:
	; INSTRUMENTATION: Mark completion
	push af
	ld a, $CC
	ld [$c40A], a
	pop af

	scf
	ret


; Display 4x4 tile grid centred on screen (tiles already in vChars2)
DisplayQRCode::
	call QRWaitForVBlank

	ld hl, vBGMap0 + (6 * 32) + 8    ; Row 6, column 8
	ld b, 4                          ; 4 tile rows
	ld d, 1                          ; current tile index (FIXED: start at 1, not 0)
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
	; Skip VBlank wait if LCD is off (safe VRAM access already guaranteed)
	push af
	ldh a, [rLCDC]
	and LCDCF_ON
	jr z, .lcd_off
	pop af
	call QRWaitForVBlank
	jr .proceed
.lcd_off:
	pop af
.proceed:

	; Compute tile index = row * 4 + col + 1
	; CRITICAL FIX: +1 offset so QR tiles occupy indices 1-16, leaving 0 for white background
	ld a, d
	add a, a
	add a, a
	add a, e
	inc a  ; Add 1 to skip tile 0 (white background tile)

	; Convert tile index to byte offset (tile * 16)
	; CRITICAL FIX: Can't use swap trick for indices > 15!
	; Must use proper 16-bit multiplication: offset = index * 16
	ld l, a
	ld h, 0       ; HL = tile index (1-16)
	add hl, hl    ; HL = index * 2
	add hl, hl    ; HL = index * 4
	add hl, hl    ; HL = index * 8
	add hl, hl    ; HL = index * 16 (byte offset)

	; Add base address vChars0
	ld bc, vChars0
	add hl, bc    ; HL = vChars0 + (index * 16)

	; INSTRUMENTATION: Save first write address
	push af
	ld a, [$c41A]  ; Check if first write already recorded
	or a
	jr nz, .skip_first_write_save
	ld a, h
	ld [$c41A], a  ; Save H
	ld a, l
	ld [$c41B], a  ; Save L
.skip_first_write_save:
	pop af

	; INSTRUMENTATION: Save address for tile (3,3) specifically
	push af
	push bc
	ld a, d
	cp 3
	jr nz, .not_tile_3_3
	ld a, e
	cp 3
	jr nz, .not_tile_3_3
	; This is tile (3,3) - save its address
	ld a, h
	ld [$c456], a  ; Save H for tile (3,3)
	ld a, l
	ld [$c457], a  ; Save L for tile (3,3)
.not_tile_3_3:
	pop bc
	pop af

	; Copy 16 bytes from staging buffer to VRAM
	ld de, wQRTileBuffer
	ld c, 16
.copy_loop:
	ld a, [de]
	ld [hli], a
	inc de
	dec c
	jr nz, .copy_loop

	; INSTRUMENTATION: Save last write address
	push af
	ld a, h
	ld [$c41C], a  ; Save final H
	ld a, l
	ld [$c41D], a  ; Save final L
	pop af

	ret


; Build tile data for the given tile position into wQRTileBuffer
; Input: d = tile row (0-3), e = tile column (0-3)
QRBuildTileFromMatrix::
	; INSTRUMENTATION: Save entry params
	push af
	ld a, d
	ld [$c450], a  ; Tile row
	ld a, e
	ld [$c451], a  ; Tile col
	pop af

	; Persist tile coordinates in scratch bytes
	ld a, d
	ld [wQRBitPosition], a
	ld a, e
	ld [wQRCurrentByte], a       ; tile column (use wQRCurrentByte instead of wQRCharCount)

	ld hl, wQRTileBuffer             ; Initialize write pointer
	ld b, 0                          ; row within tile (0-7)
.row_loop:
	push hl                          ; Save current write position
	ld d, 0                          ; low plane accumulator
	ld e, 0                          ; high plane accumulator
	ld c, 0                          ; column within tile (0-7)
.col_loop:
	ld a, c
	cp QR_TILE_SIZE
	jr z, .store_row

	; Get bit mask for current column from lookup table
	push hl                          ; save HL (current write position)
	ld a, c                          ; a = column number (0-7)
	ld hl, QRMatrixBitMaskTable
	add a, l
	ld l, a
	ld a, 0
	adc a, h
	ld h, a
	ld a, [hl]                       ; a = bit mask from table
	pop hl                           ; restore HL
	push af                          ; save mask

	; Preserve accumulators and offsets while querying matrix
	push de                          ; Save accumulators
	push bc                          ; Save pixel row/col
	ld a, [wQRBitPosition]
	ld d, a                          ; d = tile row
	ld a, [wQRCurrentByte]           ; Restore tile column (use wQRCurrentByte)
	ld e, a                          ; e = tile col
	pop bc                           ; Restore pixel row/col (b=row, c=col)

	; INSTRUMENTATION: Capture FIRST lookup params only
	push af
	push bc
	push de
	ld a, [$c452]  ; Check if already captured
	or a
	jr nz, .skip_first_lookup_params
	ld a, d
	ld [$c452], a  ; Tile row for first lookup
	ld a, e
	ld [$c453], a  ; Tile col for first lookup
	ld a, b
	ld [$c454], a  ; Pixel row for first lookup
	ld a, c
	ld [$c455], a  ; Pixel col for first lookup
.skip_first_lookup_params:
	pop de
	pop bc
	pop af

	call QRLookupModule

	; QRLookupModule returns: carry set = dark, carry clear = light
	; We need to restore de (accumulators) and af (mask) without losing the carry

	jr c, .module_is_dark

	; Module is light - skip ORing the mask
	pop de                           ; Restore accumulators
	pop af                           ; Restore mask (don't need it)
	jr .increment_column

.module_is_dark:
	; Module is dark - OR the mask into accumulators
	pop de                           ; Restore accumulators
	pop af                           ; Restore mask in A
	; Fall through to dark module handling below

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
	pop hl                           ; Restore write position for this row
	ld a, d
	ld [hli], a
	ld a, e
	ld [hli], a

	inc b
	ld a, b
	cp QR_TILE_SIZE
	jr nz, .row_loop

	ret

; ORIGINAL VERSION (commented out for debugging):
; QRBuildTileFromMatrix::
;	; INSTRUMENTATION: Mark entry to this function
;	push af
;	ld a, $AA
;	ld [$c408], a
;	pop af
;
;	; Persist tile coordinates in scratch bytes
;	ld a, d
;	ld [wQRBitPosition], a
;	ld a, e
;	ld [wQRCharCount], a
;
;	ld hl, wQRTileBuffer             ; Initialize write pointer
;	ld b, 0                          ; row within tile (0-7)
;.row_loop:
;	push hl                          ; Save current write position
;	ld d, 0                          ; low plane accumulator
;	ld e, 0                          ; high plane accumulator
;	ld c, 0                          ; column within tile (0-7)
;.col_loop:
;	ld a, c
;	cp QR_TILE_SIZE
;	jr z, .store_row
;
;	; Get bit mask for current column from lookup table
;	push hl                          ; save HL (current write position)
;	ld a, c                          ; a = column number (0-7)
;	ld hl, QRMatrixBitMaskTable
;	add a, l
;	ld l, a
;	ld a, 0
;	adc a, h
;	ld h, a
;	ld a, [hl]                       ; a = bit mask from table
;	pop hl                           ; restore HL
;	push af                          ; save mask
;
;	; Preserve accumulators and offsets while querying matrix
;	push de
;	push bc
;	ld a, [wQRBitPosition]
;	ld d, a
;	ld a, [wQRCharCount]
;	ld e, a
;	call QRLookupModule
;	pop bc
;	pop de
;	pop af                           ; restore mask
;	jr nc, .increment_column
;
;	; Dark module → OR mask into both bitplanes
;	push af                          ; save mask again
;	or d
;	ld d, a
;	pop af                           ; restore mask
;	or e
;	ld e, a
;
;.increment_column:
;	inc c
;	jr .col_loop
;
;.store_row:
;	pop hl                           ; Restore write position for this row
;
;	; INSTRUMENTATION: Save HL before first write (unconditional)
;	push bc
;	ld a, [$c406]
;	or a
;	jr nz, .already_saved
;	ld a, h
;	ld [$c406], a
;	ld a, l
;	ld [$c407], a
;.already_saved:
;	pop bc
;
;	ld a, d
;	ld [hli], a
;	ld a, e
;	ld [hli], a
;
;	inc b
;	ld a, b
;	cp QR_TILE_SIZE
;	jr nz, .row_loop
;
;	; INSTRUMENTATION: Save first 8 bytes of first tile built
;	push hl
;	push bc
;	ld a, [$c420]  ; Check if we've already saved
;	or a
;	jr nz, .skip_tile_save
;
;	; Save first 8 bytes of wQRTileBuffer
;	ld hl, wQRTileBuffer
;	ld a, [hli]
;	ld [$c420], a
;	ld a, [hli]
;	ld [$c421], a
;	ld a, [hli]
;	ld [$c422], a
;	ld a, [hli]
;	ld [$c423], a
;	ld a, [hli]
;	ld [$c424], a
;	ld a, [hli]
;	ld [$c425], a
;	ld a, [hli]
;	ld [$c426], a
;	ld a, [hli]
;	ld [$c427], a
;.skip_tile_save:
;	pop bc
;	pop hl
;
;	ret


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
	jp c, .light
	sub QR_CANVAS_TOP_OFFSET
	cp QR_MATRIX_SIZE
	jp nc, .light
	ld d, a                  ; module row (0-28)

	; Compute canvas column (0-31)
	ld a, e
	add a, a
	add a, a
	add a, a
	add a, c
	cp QR_CANVAS_LEFT_OFFSET
	jp c, .light
	sub QR_CANVAS_LEFT_OFFSET
	cp QR_MATRIX_SIZE
	jp nc, .light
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

	; Look up mask from table (bit_offset 0-7 maps directly to table index)
	ld a, b          ; a = bit_offset (0-7)
	ld c, a
	ld b, 0          ; bc = bit_offset
	ld hl, QRMatrixBitMaskTable
	add hl, bc
	ld b, [hl]       ; b = bit mask ($80 for bit 0, $01 for bit 7)

	; INSTRUMENTATION: Capture first lookup details (only once)
	push af
	ld a, [$c440]
	or a
	jr nz, .skip_first_lookup_capture

	; Save byte index (de)
	ld a, d
	ld [$c440], a  ; High byte of byte index
	ld a, e
	ld [$c441], a  ; Low byte of byte index

	; Save mask (b)
	ld a, b
	ld [$c442], a  ; Bit mask

	; Save matrix byte value
	push hl
	push bc
	push de
	ld hl, wQRMatrix
	add hl, de
	ld a, [hl]
	ld [$c443], a  ; Matrix byte value
	pop de
	pop bc
	pop hl

	; Mark as captured
	ld a, $01
	ld [$c444], a

.skip_first_lookup_capture:
	pop af

	; Load matrix byte and test mask
	ld hl, wQRMatrix
	add hl, de
	ld a, [hl]

	; INSTRUMENTATION: Save what we're actually reading (only once)
	push bc
	ld c, a  ; Save matrix byte
	ld a, [$c445]
	or a
	jr nz, .skip_read_capture
	ld a, c
	ld [$c445], a  ; Save actual matrix byte read
	ld a, b
	ld [$c446], a  ; Save mask
.skip_read_capture:
	ld a, c  ; Restore matrix byte
	pop bc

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


; Test data - Payload for BuildQRURL
; This generates the same URL as the original hardcoded test:
; "HTTP://GBQR.US/GAME01/ABC4/001C4E"
; Where: operation='1', playerID=$ABC4, payload=$001C4E
TestPayload:
	db $00, $1C, $4E    ; 3-byte payload (hex: 001C4E)

; Note: Test matrix data still included for matrix validation
	INCLUDE "data/qr/test_qr_matrix.asm"
