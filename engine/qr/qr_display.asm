SECTION "QR Display", ROMX

; QR Code Generator - Display & Tile Conversion
; ==============================================
;
; Converts QR code matrix to Game Boy tiles and displays on screen
;
; Game Boy Tile Format (2bpp):
;   - Each tile: 8×8 pixels = 16 bytes
;   - 2 bits per pixel (4 colors)
;   - Byte 0-1: row 0 (low/high bits)
;   - Byte 2-3: row 1, etc.
;
; QR Code Display (DMG prototype):
;   - 29×29 modules rendered into a 32×32 canvas (quiet zone padded)
;   - 32×32 / 8×8 = 4×4 grid = 16 tiles
;   - Streaming pipeline stages one tile (16 bytes) at a time

INCLUDE "data/qr/qr_constants.asm"

QR_MATRIX_SIZE        EQU 29
QR_CANVAS_SIZE        EQU 32
QR_TILE_SIZE          EQU 8
QR_CANVAS_TOP_OFFSET  EQU 1
QR_CANVAS_LEFT_OFFSET EQU 1

; Screen dimensions
SCREEN_WIDTH  EQU 20  ; tiles
SCREEN_HEIGHT EQU 18  ; tiles


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Convert QR matrix to Game Boy tiles
; Input:
;   - wQRMatrix: 106 bytes (29×29 packed bits)
; Output:
;   - Tiles streamed directly into vChars2 (single-tile staging buffer)
;   - Carry flag set on success
; Destroys: all registers, staging buffer contents undefined on return
ConvertToTiles::
	call QRStreamMatrixToVRAM
	ret


; Display QR code on screen
; Input: none (assumes tiles already streamed to vChars2)
; Output: Tilemap set up with QR code
; Destroys: all registers
DisplayQRCode::
	; 0. Load current version descriptor
	call LoadCurrentVersion

	; 1. Get tilemap position from descriptor
	call GetTilemapRow       ; a = tilemap_row
	cp $FF
	jr z, .auto_center_row
	ld b, a                  ; b = row from descriptor
	jr .got_row

.auto_center_row:
	; Auto-center: (SCREEN_HEIGHT - tile_height) / 2
	call GetTileHeight       ; a = tile_height
	ld c, a
	ld a, SCREEN_HEIGHT
	sub c
	srl a                    ; a = (SCREEN_HEIGHT - tile_height) / 2
	ld b, a                  ; b = centered row

.got_row:
	call GetTilemapCol       ; a = tilemap_col
	cp $FF
	jr z, .auto_center_col
	ld c, a                  ; c = col from descriptor
	jr .got_col

.auto_center_col:
	; Auto-center: (SCREEN_WIDTH - tile_width) / 2
	push bc                  ; Save row
	call GetTileWidth        ; a = tile_width
	ld c, a
	ld a, SCREEN_WIDTH
	sub c
	srl a                    ; a = (SCREEN_WIDTH - tile_width) / 2
	pop bc                   ; Restore row
	ld c, a                  ; c = centered col

.got_col:
	; Now b = row, c = col
	; 2. Set up tilemap (vBGMap0)
	; Calculate tilemap address: vBGMap0 + (row * 32 + col) * 1
	push bc
	call GetTileWidth        ; a = tile_width
	ld [wQRCharCount], a     ; Store tile_width temporarily
	call GetTileHeight       ; a = tile_height
	ld [wQRPairCount], a     ; Store tile_height temporarily
	pop bc

	; Write tile indices to tilemap
	ld d, 0                  ; tile_index starts at 0
	ld e, b                  ; e = current row
	ld a, [wQRPairCount]     ; a = tile_height
	add a, e
	ld [wQRCurrentByte], a   ; Store end row

.tilemap_row_loop:
	ld a, e
	ld h, a                  ; h = current row
	ld a, [wQRCurrentByte]
	cp h
	jr z, .tilemap_done      ; If current_row == end_row, done

	; Calculate row start address: vBGMap0 + row * 32
	push bc
	push de
	ld a, h                  ; a = row
	ld h, 0
	ld l, a                  ; hl = row
	add hl, hl               ; * 2
	add hl, hl               ; * 4
	add hl, hl               ; * 8
	add hl, hl               ; * 16
	add hl, hl               ; * 32
	ld de, vBGMap0
	add hl, de               ; hl = vBGMap0 + row * 32
	pop de
	pop bc

	; Add column offset
	push de
	ld a, c
	ld e, a
	ld d, 0
	add hl, de               ; hl = vBGMap0 + row * 32 + col
	pop de

	; Write tile_width tiles
	push bc
	push de
	ld a, [wQRCharCount]     ; a = tile_width
	ld b, a
	ld a, d                  ; a = tile_index

.tilemap_col_loop:
	call QRDisplayWaitForVBlank
	ld [hli], a              ; Write tile index
	inc a                    ; Next tile
	dec b
	jr nz, .tilemap_col_loop

	pop de
	pop bc
	ld d, a                  ; Save next tile_index
	inc e                    ; Next row
	jr .tilemap_row_loop

.tilemap_done:
	; 3. Add "SCAN TO SHARE!" text below QR code (TODO: Phase 6)
	; For now, just return

	; 4. Wait for B button to exit (TODO: Phase 6)
	ret


; ============================================================
; VRAM OPERATIONS
; ============================================================

; Prototype streaming converter
; -----------------------------
; Converts the packed QR matrix into tiles one at a time and writes them
; directly into vChars2 during VBlank. The current implementation emits
; placeholder (white) tiles; matrix sampling will be added in Phase 4.

QRStreamMatrixToVRAM::
	ld b, 0                      ; tile row (0-3)
.row_loop
	ld a, b
	cp 4
	jr z, .done

	ld c, 0                      ; tile column (0-3)
.col_loop
	ld a, c
	cp 4
	jr z, .next_row

		; Build tile data from matrix into staging buffer
		push bc
		ld d, b                      ; tile row
		ld e, c                      ; tile column
		call QRBuildTileFromMatrix
		pop bc

		; Stream the prepared tile into VRAM
		push bc
		call QRWriteStagingTileToVRAM
		pop bc

	inc c
	jr .col_loop

.next_row
	inc b
	jr .row_loop

.done
	scf
	ret


; Copy the staging tile into vChars2 for the current tile position
; Input:
;   - b: tile row (0-3)
;   - c: tile column (0-3)
; Uses: a, d, e, hl
QRWriteStagingTileToVRAM::
	; Wait for the next VBlank window
	call QRDisplayWaitForVBlank

	; Compute tile index = row * 4 + col
	ld a, b
	add a, a
	add a, a                    ; a = row * 4
	add a, c                    ; a = tile index (0-15)

	; Convert tile index to byte offset (tile * 16)
	swap a                      ; multiply by 16 for indices 0-15
	and $F0

	; Use vChars0 ($8000) when LCDCF_BG8000 is set (standard mode)
	; The tilemap references tiles 0-15, which map to $8000-$80F0
	ld hl, vChars0
	ld e, a
	ld d, 0
	add hl, de

	; Copy 16 bytes from staging buffer to VRAM
	ld de, wQRTileBuffer
	ld c, 16
.copy_loop
	ld a, [de]
	ld [hli], a
	inc de
	dec c
	jr nz, .copy_loop
	ret


; Build tile data for the given tile position into wQRTileBuffer
; Input:
;   - d: tile row (0-3)
;   - e: tile column (0-3)
;   - b: row offset within tile (preserved)
;   - c: column offset within tile (preserved)
; Output:
;   - wQRTileBuffer filled with 16 bytes for the tile
;   - Carry unaffected
; Destroys: a, hl, bc (within helper), preserves d/e via helper
QRBuildTileFromMatrix::
	; Preserve tile coordinates before reusing de for staging pointer
	ld a, d
	ld [wQRBitPosition], a       ; tile row
	ld a, e
	ld [wQRCharCount], a         ; tile column

	ld hl, wQRTileBuffer
	ld b, 0                      ; row counter (0-7)
.row_loop
	ld d, 0                      ; low bitplane accumulator
	ld e, 0                      ; high bitplane accumulator
	ld c, 0                      ; column counter (0-7)
.col_loop
	ld a, c
	cp QR_TILE_SIZE
	jr z, .store_row

	; Get bit mask for current column from lookup table
	; Column 0 = bit 7 (0x80), Column 1 = bit 6 (0x40), ..., Column 7 = bit 0 (0x01)
	push hl                      ; save tile buffer pointer
	ld a, c                      ; a = column number (0-7)
	ld hl, QRDisplayBitMaskTable
	add a, l
	ld l, a
	ld a, 0
	adc a, h
	ld h, a
	ld a, [hl]                   ; a = bit mask from table
	pop hl                       ; restore tile buffer pointer
	push af                      ; save mask

	; Look up module value for current pixel
	push de
	push bc
	ld a, [wQRBitPosition]
	ld d, a
	ld a, [wQRCharCount]
	ld e, a
	call QRLookupModule
	pop bc
	pop de
	pop af                       ; restore mask
	jr nc, .next_pixel

	; Dark module → OR mask into both bitplanes
	push af                      ; save mask again
	or d
	ld d, a
	pop af                       ; restore mask
	or e
	ld e, a

.next_pixel
	inc c
	jr .col_loop

.store_row
		; Write the two bitplane bytes for this row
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

	; Look up mask from table (bit_offset 0-7 maps directly to table index)
	ld a, b          ; a = bit_offset (0-7)
	ld c, a
	ld b, 0          ; bc = bit_offset
	ld hl, QRDisplayBitMaskTable
	add hl, bc
	ld b, [hl]       ; b = bit mask ($80 for bit 0, $01 for bit 7)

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

; Wait for the start of the next VBlank period
QRDisplayWaitForVBlank::
	; Wait until we are out of the current VBlank
.wait_end
	ldh a, [rLY]
	cp 144
	jr nc, .wait_end
	; Wait for VBlank to begin
.wait_start
	ldh a, [rLY]
	cp 144
	jr c, .wait_start
	ret


; Row lookup tables for packed matrix access
QRDisplayBitMaskTable::
	db $80, $40, $20, $10, $08, $04, $02, $01

; Set up tilemap for QR code display
; Input: none
; Output: vBGMap0 configured
; Destroys: a, bc, de, hl
SetupQRTilemap::
	; TODO: Write tile indices to tilemap
	;
	; QR code grid (4×4 = 16 tiles):
	;   Tile IDs: 0-15
	;   Position: centered on screen
	;
	; Screen layout (20×18):
	;   Top padding: 6 rows
	;   Left padding: 8 columns
	;
	; Tilemap position: vBGMap0 + (6*32) + 8
	;
	; Write pattern:
	;   Row 0: tiles 0,  1,  2,  3
	;   Row 1: tiles 4,  5,  6,  7
	;   Row 2: tiles 8,  9, 10, 11
	;   Row 3: tiles 12, 13, 14, 15

	ret


; ============================================================
; TEXT DISPLAY
; ============================================================

; Display "SCAN TO SHARE!" text below QR code
; Input: none
; Output: Text displayed below QR code
; Destroys: a, hl
DisplayScanText::
	; TODO: Print text
	;
	; Position: below QR code
	; Center text on screen
	; Use existing PrintText function

	ld hl, .scanText
	call PrintText
	ret

.scanText:
	; TODO: Define text string
	text_far _ScanToShareText
	text_end


; Display "GENERATING..." message
; Used while QR code is being generated
; Input: none
; Output: Message displayed
; Destroys: a, hl
DisplayGeneratingMessage::
	ld hl, .generatingText
	call PrintText
	ret

.generatingText:
	text_far _GeneratingText
	text_end


; ============================================================
; SCREEN SETUP
; ============================================================

; Clear screen and prepare for QR display
; Input: none
; Output: Screen cleared, ready for QR code
; Destroys: all registers
PrepareScreen::
	; TODO: Clear screen
	;
	; Steps:
	;   1. Turn off LCD (if needed)
	;   2. Clear vBGMap0
	;   3. Clear OAM (sprites)
	;   4. Set up palette (white/black)
	;   5. Turn on LCD

	ret


; ============================================================
; HELPER FUNCTIONS
; ============================================================

; Get module value from QR matrix
; Input:
;   - b: row (0-28)
;   - c: column (0-28)
; Output:
;   - a: module value (0 or 1)
; Destroys: de, hl
GetModuleValue::
	; TODO: Read bit from packed matrix
	;
	; Matrix is 29×29 bits packed into bytes
	; Bit index = row * 29 + column
	; Byte index = bit_index / 8
	; Bit position = bit_index % 8

	xor a  ; Placeholder
	ret


; ============================================================
; CONSTANTS
; ============================================================

; QR code display position (centered)
QR_DISPLAY_ROW EQU 6   ; Top row (in tiles)
QR_DISPLAY_COL EQU 8   ; Left column (in tiles)

; QR code size
QR_TILE_WIDTH EQU 4    ; 4 tiles wide
QR_TILE_HEIGHT EQU 4   ; 4 tiles high

; Border size (pixels)
QR_BORDER_SIZE EQU 3   ; 3-pixel white border around QR code

; Tile buffer size
QR_TILE_BUFFER_SIZE EQU 256  ; 16 tiles × 16 bytes


; ============================================================
; USAGE EXAMPLE
; ============================================================
;
; Complete flow:
;
;   ; Generate QR code matrix
;   call GenerateQRMatrix
;
;   ; Convert to tiles
;   call ConvertToTiles
;
;   ; Prepare screen
;   call PrepareScreen
;
;   ; Display QR code
;   call DisplayQRCode
;
;   ; Wait for user input
;   call WaitForTextScrollButtonPress
;
;   ; Return to Pokédex
;   ret
;
; ============================================================


; ============================================================
; PERFORMANCE NOTES
; ============================================================
; - Tile conversion: ~200 cycles per tile × 16 = 3200 cycles
; - VRAM copy: ~4 cycles per byte × 256 = 1024 cycles
; - Tilemap setup: ~500 cycles
; - Total: ~5000 cycles (~0.3 seconds)
;
; This is very fast compared to matrix generation.
; ============================================================


; ============================================================
; VISUAL TESTING
; ============================================================
;
; Test procedure:
;   1. Generate QR code for known URL
;   2. Display on Game Boy screen
;   3. Take screenshot with emulator
;   4. Scan with QR code reader app
;   5. Verify decoded URL matches expected
;
; Python test can automate this:
;   - Use PyBoy to generate screenshot
;   - Use pyzbar to decode QR code
;   - Assert URL matches expected
;
; See test_assembly_integration.py for example
;
; ============================================================
