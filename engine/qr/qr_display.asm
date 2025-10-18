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
; QR Code Display:
;   - 29×29 modules + 3-pixel border = 32×32 canvas
;   - 32×32 / 8×8 = 4×4 grid = 16 tiles
;   - Total: 256 bytes for wQRTileBuffer


; ============================================================
; PUBLIC INTERFACE
; ============================================================

; Convert QR matrix to Game Boy tiles
; Input:
;   - wQRMatrix: 106 bytes (29×29 packed bits)
; Output:
;   - wQRTileBuffer: 256 bytes (16 tiles)
;   - Carry flag set on success
; Destroys: all registers
ConvertToTiles::
	; TODO: Convert matrix to 2bpp tile format
	;
	; Steps:
	;   1. Clear wQRTileBuffer to white (all zeros)
	;   2. Add 3-pixel border (or center within 32×32)
	;   3. For each of 16 tiles (4×4 grid):
	;      a. Extract 8×8 region from QR matrix
	;      b. Convert to 2bpp format:
	;         - Each QR module becomes 1 pixel
	;         - Dark module -> both bitplanes = 1 (color 3)
	;         - Light module -> both bitplanes = 0 (color 0)
	;      c. Write 16 bytes to wQRTileBuffer
	;
	; Test:
	;   Convert test matrix, verify tile data
	;   Compare with expected tile patterns

	; Placeholder
	xor a
	ret


; Display QR code on screen
; Input:
;   - wQRTileBuffer: 256 bytes of tile data
; Output:
;   - Tiles copied to VRAM
;   - Tilemap set up for 4×4 display
;   - Screen shows QR code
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

; Copy tiles to VRAM
; Input:
;   - wQRTileBuffer: source tiles (256 bytes)
; Output:
;   - vChars2: tiles in VRAM
; Destroys: all registers
CopyTilesToVRAM::
	; TODO: Copy during VBlank
	;
	; Using existing pokered functions:
	;   ld hl, wQRTileBuffer
	;   ld de, vChars2
	;   ld bc, 256
	;   call CopyVideoData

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
