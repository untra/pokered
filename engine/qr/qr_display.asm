; SECTION "QR Display", ROMX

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
INCLUDE "constants/hardware.inc"

; These constants are now version-agnostic - matrix size comes from wQRModuleCount
DEF QR_TILE_SIZE          EQU 8
DEF QR_CANVAS_TOP_OFFSET  EQU 1
DEF QR_CANVAS_LEFT_OFFSET EQU 1

; ============================================================
; PUBLIC INTERFACE
; ============================================================

; SetQRDisplayConfig - Configure where QR tiles are written
; Must be called before ConvertToTiles/DisplayQRCode.
; Input:
;   hl = VRAM tile base address (e.g., $86F0)
;   e  = tile ID offset for tilemap (e.g., $6F)
;   b  = display row (0-14)
;   c  = display column (0-16)
; Output: Runtime config WRAM variables set
; Destroys: a
SetQRDisplayConfig::
	ld a, l
	ld [wQRVRAMTileBase], a
	ld a, h
	ld [wQRVRAMTileBase + 1], a
	ld a, e
	ld [wQRTileIDOffset], a
	ld a, b
	ld [wQRDisplayRow], a
	ld a, c
	ld [wQRDisplayCol], a
	ret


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
; Input:
;   - wQRDisplayRow, wQRDisplayCol: screen position (set by SetQRDisplayConfig)
;   - wQRTileIDOffset: starting tile ID (set by SetQRDisplayConfig)
; Output: Tilemap set up with QR code
; Destroys: all registers
DisplayQRCode::
	; 0. Load current version descriptor
	call EnsureQRVersionLoaded

	; 1. Get tilemap position from RUNTIME configuration
	ld a, [wQRDisplayRow]
	ld b, a                  ; b = configured row
	ld a, [wQRDisplayCol]
	ld c, a                  ; c = configured column
	; Now b = row, c = col
	; 2. Set up tilemap (configurable base address)
	; Calculate tilemap address: {tilemap_base} + (row * 32 + col)
	push bc
	call GetTileWidth        ; a = tile_width
	ld [wQRCharCount], a     ; Store tile_width temporarily
	; DEBUG: Verify wQRCharCount was written correctly
	push af
	ld a, [wQRCharCount]
	ld [$D071], a            ; Should be same as D070 (4)
	pop af
	call GetTileHeight       ; a = tile_height
	ld [wQRTempRow], a       ; Store tile_height temporarily (FIX: don't corrupt wQRPairCount!)
	; DEBUG: Verify wQRCharCount not corrupted by GetTileHeight
	push af
	ld a, [wQRCharCount]
	ld [$D072], a            ; Should still be 4
	pop af
	pop bc

	; Write tile indices to tilemap - use RUNTIME tile ID offset
	ld a, [wQRTileIDOffset]
	ld d, a                  ; tile_index starts at runtime offset (e.g., $70)
	ld e, b                  ; e = current row
	ld a, [wQRTempRow]       ; a = tile_height
	add a, e
	ld [wQRCurrentByte], a   ; Store end row

.tilemap_row_loop:
	ld a, e
	ld h, a                  ; h = current row
	ld a, [wQRCurrentByte]
	cp h
	jr z, .tilemap_done      ; If current_row == end_row, done

	; Calculate row start address: {tilemap_base} + row * 32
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
	ld de, QR_VRAM_TILEMAP_BASE  ; Configurable tilemap address
	add hl, de               ; hl = {tilemap_base} + row * 32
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
	; push de ; REMOVED: We want d (tile index) to increment!
	ld a, [wQRCharCount]     ; a = tile_width
	ld b, a
	ld a, d                  ; a = tile_index

.tilemap_col_loop:
	; CRITICAL: Disable interrupts to prevent VBlank handler from
	; stealing our VBlank time during tilemap writes.
	di
	call QRDisplayWaitForVBlank
	ld a, d                  ; RELOAD tile index (clobbered by WaitForVBlank)
	ld [hli], a              ; Write tile index to VRAM
	ei                       ; Re-enable interrupts

	inc d                    ; Increment tile index for next tile
	dec b
	jr nz, .tilemap_col_loop

	; pop de ; REMOVED
	pop bc
	; ld d, a ; REMOVED: d is already updated
	inc e                    ; Next row
	jr .tilemap_row_loop

.tilemap_done:
	; DEBUG: Check wQRCharCount at end
	push af
	ld a, [wQRCharCount]
	ld [$D074], a            ; Should still be 4
	pop af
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
	; DEBUG: Mark entry
	ld a, $A0
	ld [$D030], a

	; Get tile dimensions from descriptor
	call GetTileHeight
	ld [wQRTempBank], a          ; Store tile_height for row comparison
	call GetTileWidth
	ld [wQRPairCount], a         ; Store tile_width for col comparison

	ld b, 0                      ; tile row (0 to tile_height-1)
.row_loop
	ld a, [wQRTempBank]          ; tile_height
	cp b
	jr z, .done

	ld c, 0                      ; tile column (0 to tile_width-1)
.col_loop
	ld a, [wQRPairCount]         ; tile_width
	cp c
	jr z, .next_row

		; DEBUG: Count tile builds
		push hl
		ld hl, $D031
		inc [hl]
		pop hl

		; Build tile data from matrix into staging buffer
		push bc
		ld d, b                      ; tile row
		ld e, c                      ; tile column
		call QRBuildTileFromMatrix
		pop bc

		; DEBUG: Check if tile buffer has data after building
		push hl
		push af
		ld hl, wQRTileBuffer
		ld a, [hli]
		or [hl]                      ; Check first 2 bytes
		jr z, .tile_empty
		ld a, $BB                    ; Mark tile has data
		ld [$D032], a
.tile_empty:
		pop af
		pop hl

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
	; DEBUG: Mark completion
	ld a, $AF
	ld [$D033], a

	scf
	ret


; Copy the staging tile into VRAM at runtime-configured location
; Input:
;   - b: tile row (0-3)
;   - c: tile column (0-3)
;   - wQRVRAMTileBase: VRAM base address (set by SetQRDisplayConfig)
; Uses: a, d, e, hl
QRWriteStagingTileToVRAM::
	; Compute tile index = row * tile_width + col BEFORE disabling interrupts
	push bc
	ld a, [wQRPairCount]        ; tile_width (stored by QRStreamMatrixToVRAM)
	ld d, a                     ; d = tile_width
	ld a, b                     ; a = row
	; Multiply row by tile_width
	ld e, 0                     ; e = result
.mult_loop:
	or a
	jr z, .mult_done
	ld h, a                     ; Save remaining row count
	ld a, e
	add d                       ; result += tile_width
	ld e, a
	ld a, h                     ; Restore row count
	dec a
	jr .mult_loop
.mult_done:
	ld a, e
	add a, c                    ; a = row * tile_width + col = tile index
	pop bc

	; Convert tile index to byte offset (tile * 16)
	; Use 16-bit arithmetic for indices > 15 (V5: up to 24, V7: up to 35)
	ld e, a
	ld d, 0                     ; de = tile index
	; de = de * 16 = de << 4
	sla e
	rl d                        ; * 2
	sla e
	rl d                        ; * 4
	sla e
	rl d                        ; * 8
	sla e
	rl d                        ; * 16
	push de                     ; Save byte offset for readback

	; Load runtime VRAM base and add offset (honors SetQRDisplayConfig)
	ld a, [wQRVRAMTileBase]
	ld l, a
	ld a, [wQRVRAMTileBase + 1]
	ld h, a
	add hl, de                  ; hl = VRAM base + byte offset

	; DEBUG: Mark VRAM write attempt - store target address high byte
	ld a, h
	ld [$D050], a               ; High byte of target VRAM address
	ld a, l
	ld [$D051], a               ; Low byte of target VRAM address

	; CRITICAL: Disable interrupts to prevent VBlank handler from
	; stealing our VBlank time. Without this, the handler runs after
	; we detect VBlank, and our copy might happen outside VBlank.
	di

	; Wait for VBlank with interrupts disabled
	call QRDisplayWaitForVBlank

	; DEBUG: Check LCDC state during VRAM write
	ldh a, [rLCDC]
	ld [$D053], a               ; Store LCDC value

	; Copy 16 bytes from staging buffer to VRAM
	; Must complete within VBlank (~4560 cycles, copy takes ~640)
	ld de, wQRTileBuffer
	ld c, 16
.copy_loop
	ld a, [de]
	ld [hli], a
	; DEBUG: Store first byte written to verify
	push af
	ld a, [$D054]
	or a
	jr nz, .skip_first
	pop af
	push af
	ld [$D054], a               ; Store first byte of first tile
.skip_first
	pop af
	inc de
	dec c
	jr nz, .copy_loop

	; Re-enable interrupts after VRAM copy is complete
	ei

	; DEBUG: Read back VRAM to verify write worked
	pop de                      ; Restore byte offset
	ld a, [wQRVRAMTileBase]
	ld l, a
	ld a, [wQRVRAMTileBase + 1]
	ld h, a
	add hl, de                  ; hl = VRAM base + byte offset
	ld a, [hl]
	ld [$D055], a               ; Read back first byte written

	; DEBUG: Mark copy complete - count successful VRAM writes
	ld hl, $D052
	inc [hl]                    ; Increment VRAM write counter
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
	; DEBUG: Mark entry with tile coordinates
	push af
	ld a, d
	ld [$D040], a                ; tile row passed in
	ld a, e
	ld [$D041], a                ; tile col passed in
	pop af

	; Preserve tile coordinates before reusing de for staging pointer
	ld a, d
	ld [wQRBitPosition], a       ; tile row
	ld a, e
	ld [wQRCurrentByte], a       ; tile column (use wQRCurrentByte instead of wQRCharCount)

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
		push af                      ; stack: mask

		; Look up module value for current pixel
		push hl                      ; CRITICAL: Save tile buffer pointer (QRLookupModule destroys hl!)
		push de
		push bc
		ld a, [wQRBitPosition]
	ld d, a
		ld a, [wQRCurrentByte]       ; Restore tile column (use wQRCurrentByte)
		ld e, a
		call QRLookupModule
		; DEBUG: Track if any dark modules found
		jr nc, .lookup_light
		push hl
		ld hl, $D042
		inc [hl]                     ; Count dark modules
		pop hl
		jr .lookup_done
.lookup_light
		push hl
		ld hl, $D043
		inc [hl]                     ; Count light modules
		pop hl
.lookup_done
		pop bc
		pop de
		pop hl                       ; Restore tile buffer pointer
		jr nc, .light_module

		pop af                       ; retrieve mask
		push af                      ; keep a copy for second plane
		or d
		ld d, a
		pop af                       ; restore mask
		or e
		ld e, a
		jr .next_pixel

.light_module
		pop af                       ; discard mask

.next_pixel
	inc c
	jr .col_loop

.store_row
		; DEBUG: Track bitplane values before write
		push af
		ld a, d
		or a
		jr z, .row_zero
		push hl
		ld hl, $D044
		inc [hl]                     ; Count non-zero low bitplane rows
		pop hl
.row_zero
		pop af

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
;   - bc, de restored on return
;   - WARNING: hl is destroyed (caller must preserve if needed)
QRLookupModule::
	push de
	push bc

	; Compute canvas row (0-31/39/47 depending on version)
	ld a, d
	add a, a
	add a, a
	add a, a
	add a, b
	cp QR_CANVAS_TOP_OFFSET
	jr c, .light
	sub QR_CANVAS_TOP_OFFSET
	; Compare against module_count
	push bc
	ld b, a                  ; Save canvas row - offset
	ld a, [wQRModuleCount]
	cp b                     ; module_count > adjusted_row?
	ld a, b                  ; Restore value
	pop bc
	jr c, .light             ; If module_count <= adjusted_row, it's quiet zone
	jr z, .light
	ld d, a                  ; module row (0 to module_count-1)

	; Compute canvas column (0-31/39/47 depending on version)
	ld a, e
	add a, a
	add a, a
	add a, a
	add a, c
	cp QR_CANVAS_LEFT_OFFSET
	jr c, .light
	sub QR_CANVAS_LEFT_OFFSET
	; Compare against module_count
	push bc
	ld b, a                  ; Save canvas col - offset
	ld a, [wQRModuleCount]
	cp b                     ; module_count > adjusted_col?
	ld a, b                  ; Restore value
	pop bc
	jr c, .light             ; If module_count <= adjusted_col, it's quiet zone
	jr z, .light
	ld e, a                  ; module column (0 to module_count-1)

	; Compute bit index = row * module_count + column
	; Use GetModuleAddress helper (b=row, c=col, returns hl=address, a=mask)
	push de
	ld b, d                  ; b = row
	ld c, e                  ; c = col
	call GetModuleAddress    ; hl = byte address, a = bit mask
	ld b, a                  ; b = bit mask
	ld a, [hl]               ; a = matrix byte
	and b                    ; Test if bit is set
	pop de
	jr z, .light
	; Fall through to .dark

.dark
	scf                      ; Set carry = dark module
	jr .return

.light
	or a                     ; clear carry

.return
	pop bc
	pop de
	ret

; Wait for the start of the next VBlank period
QRDisplayWaitForVBlank::
	; If the LCD is off, there is no VBlank - return immediately so streaming
	; writes can proceed while the display is disabled.
	ldh a, [rLCDC]
	and LCDC_ON
	ret z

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
; SCREEN SETUP
; ============================================================
; Note: Text display functions removed to eliminate Pokemon-specific
; dependencies. Host games should implement their own UI/text systems.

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
