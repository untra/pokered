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
; Output: (TODO) tilemap/text initialisation
; Destroys: all registers
DisplayQRCode::
	; TODO: Copy tiles to VRAM and set up display
	;
	; Steps:
	;   1. Wait for VBlank
	;   2. Copy tiles from wQRTileBuffer to vChars2
	;      - Use existing CopyVideoData function
	;      - 256 bytes = 16 tiles
	;   3. Set up tilemap (vBGMap0):
	;      - Center 4×4 grid on screen
	;      - Screen is 20×18 tiles
	;      - Position: (8, 6) for centering
	;      - Write tile indices 0-15
	;   4. Add "SCAN TO SHARE!" text below QR code
	;   5. Wait for B button to exit
	;
	; Test:
	;   Visual inspection on emulator
	;   Scan with smartphone QR reader

	ret


; Convert single 8×8 region to tile format
; Input:
;   - b: QR matrix row offset (top of 8×8 region)
;   - c: QR matrix column offset (left of 8×8 region)
;   - de: destination tile buffer pointer
; Output:
;   - [de]: 16 bytes of 2bpp tile data
;   - de: advanced by 16
; Destroys: a, hl
ConvertRegionToTile::
	; TODO: Extract and convert 8×8 region
	;
	; For each of 8 rows:
	;   1. Extract 8 module values from QR matrix
	;   2. Convert to two bytes (low/high bitplanes)
	;   3. Write to destination
	;
	; 2bpp conversion:
	;   Dark module (1): low=$FF, high=$FF (color 3)
	;   Light module (0): low=$00, high=$00 (color 0)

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

	; Clear staging buffer (placeholder: all white pixels for now)
	push bc
	call QRPrepTileStaging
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


; Clear the single-tile staging buffer (16 bytes)
QRPrepTileStaging::
	ld hl, wQRTileBuffer
	ld c, 16
	xor a
.clear_loop
	ld [hli], a
	dec c
	jr nz, .clear_loop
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

	ld hl, vChars2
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
