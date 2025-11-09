# Game Boy QR Code Library - Integration Guide

**Version:** 1.0 (V3-L DMG)
**Target Platform:** Game Boy (DMG), Game Boy Color (CGB in DMG mode)
**QR Support:** Version 3, Level L, Mask 0 (29×29 modules, 77 char QR capacity, 63 char practical limit)

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Configuration Reference](#configuration-reference)
3. [URL Format Specification](#url-format-specification)
4. [BuildQRURL Interface](#buildqrurl-interface)
5. [RAM Requirements](#ram-requirements)
6. [VRAM Layout](#vram-layout)
7. [Integration Checklist](#integration-checklist)
8. [Example Configurations](#example-configurations)
9. [Troubleshooting](#troubleshooting)

---

## Quick Start

### 6-Step Integration (~15 minutes)

#### Step 1: Copy Library Files

Copy the QR library to your project:

```bash
# Core engine
cp -r engine/qr/ your_project/engine/
cp -r data/qr/ your_project/data/

# Configuration (copy and customize)
cp examples/qr_config_pokemon.asm your_project/data/qr/qr_config.asm
```

#### Step 2: Configure for Your Game

Edit `data/qr/qr_config.asm`:

```asm
; Customize these 10 constants for your game:
DEF QR_VRAM_TILE_BASE     EQU vChars0          ; Where to write tiles
DEF QR_VRAM_TILEMAP_BASE  EQU vBGMap0          ; Tilemap address
DEF QR_DISPLAY_ROW        EQU 6                ; Screen row (0-14)
DEF QR_DISPLAY_COL        EQU 8                ; Screen column (0-16)
DEF QR_BASE_URL           EQUS "HTTP://YOURGAME.COM/QR"  ; Your base URL
DEF QR_BASE_URL_LENGTH    EQU 23               ; Length of base URL
DEF QR_BG_PALETTE         EQU %11100100        ; DMG palette
DEF QR_URL_BUFFER_SIZE    EQU 64               ; URL buffer (48-64)
DEF QR_ENABLE_DEBUG_BUFFER EQU 0               ; Debug off for production
```

#### Step 3: Allocate RAM

In your `ram/wram.asm`, add the QR buffer allocation:

```asm
SECTION "QR Buffers", WRAM0
; QR buffers overlay with tile backup (or use dedicated space)
UNION
wTileMapBackup:: ds 480      ; Your existing buffer (optional)
NEXTU
INCLUDE "ram/qr_wram.inc"    ; QR buffers (284-353 bytes range)
ENDU
```

#### Step 4: Include in Build

In your `main.asm` or equivalent:

```asm
SECTION "QR Code Engine", ROMX

; IMPORTANT: Include config first (defines constants)
INCLUDE "data/qr/qr_config.asm"

; Data tables
INCLUDE "data/qr/qr_version_data.asm"
INCLUDE "data/qr/qr_format_info.asm"
INCLUDE "data/qr/qr_ecc_tables.asm"

; Engine code
INCLUDE "engine/qr/qr_version.asm"
INCLUDE "engine/qr/qr_url.asm"
INCLUDE "engine/qr/qr_encode.asm"
INCLUDE "engine/qr/qr_ecc.asm"
INCLUDE "engine/qr/qr_matrix_helpers.asm"
INCLUDE "engine/qr/qr_matrix_data.asm"
INCLUDE "engine/qr/qr_matrix_mask.asm"
INCLUDE "engine/qr/qr_matrix_format.asm"
INCLUDE "engine/qr/qr_matrix.asm"
INCLUDE "engine/qr/qr_display.asm"
INCLUDE "engine/qr/qr_main.asm"
```

#### Step 5: Create Game Wrapper

Create a wrapper function for your game's specific data:

```asm
; Example: Share high score
GenerateHighScoreQR::
    ; Operation 'H' = High Score
    ld b, 'H'

    ; Player ID from save data
    ld a, [wPlayerIDLow]
    ld e, a
    ld a, [wPlayerIDHigh]
    ld d, a

    ; Payload: score (2 bytes) + level (1 byte)
    ld hl, wPayloadBuffer
    ld a, [wHighScoreHigh]
    ld [hli], a
    ld a, [wHighScoreLow]
    ld [hli], a
    ld a, [wCurrentLevel]
    ld [hl], a

    ; Build URL
    ld hl, wPayloadBuffer
    ld c, 3                    ; 3 bytes payload
    call BuildQRURL
    ret
```

#### Step 6: Generate and Display QR Code

```asm
ShowQRCode::
    call LoadCurrentVersion     ; Initialize V3 descriptor
    call GenerateHighScoreQR    ; Build URL (your wrapper)
    call EncodeAlphanumeric     ; Encode to QR codewords
    call GenerateECC            ; Add error correction
    call GenerateQRMatrix       ; Create QR matrix
    call ConvertToTiles         ; Stream to VRAM tiles
    call DisplayQRCode          ; Show on screen

    ; Wait for button press
    call WaitForButtonPress
    ret
```

**Done!** Your game now generates QR codes.

---

## Configuration Reference

### VRAM Configuration

#### `QR_VRAM_TILE_BASE`
- **Type:** Address constant
- **Valid Values:** `vChars0` ($8000), `vChars1` ($8800), `vChars2` ($9000)
- **Default:** `vChars0`
- **Description:** Base address where 16 QR tiles (256 bytes) are written. Choose a region that won't conflict with your game's graphics.
- **ROM Usage:** 16 tiles = 256 bytes VRAM

#### `QR_VRAM_TILEMAP_BASE`
- **Type:** Address constant
- **Valid Values:** `vBGMap0` ($9800), `vBGMap1` ($9C00)
- **Default:** `vBGMap0`
- **Description:** Tilemap base address. The QR code uses a 4×4 tile area (16 tile references).
- **Tilemap Usage:** 16 bytes (4×4 tile indices)

### Screen Position Configuration

#### `QR_DISPLAY_ROW`
- **Type:** Integer (0-14)
- **Default:** `6` (vertically centered)
- **Description:** Starting row for 4×4 QR tile grid. Valid range: 0-14 (leaves room for 4-tile height).
- **Calculation:** For centering: `(18 - 4) / 2 = 7` (using 6 for slight upward bias)

#### `QR_DISPLAY_COL`
- **Type:** Integer (0-16)
- **Default:** `8` (horizontally centered)
- **Description:** Starting column for 4×4 QR tile grid. Valid range: 0-16 (leaves room for 4-tile width).
- **Calculation:** For centering: `(20 - 4) / 2 = 8`

**Screen Layout:**
```
Game Boy Screen: 20×18 tiles (160×144 pixels)
QR Code Size: 4×4 tiles (32×32 pixels)

┌────────────────────┐
│ (0,0)              │ ← Top-left corner
│                    │
│        ┌────┐      │
│        │ QR │      │ ← Default position (6, 8)
│        │Code│      │
│        └────┘      │
│                    │
│              (19,17)│ ← Bottom-right corner
└────────────────────┘
```

### URL Configuration

#### `QR_BASE_URL`
- **Type:** String literal (EQUS)
- **Default:** `"HTTP://GBQR.US/GAME0"`
- **Length:** Typically 10-25 characters
- **Description:** Base URL including your game identifier. Shorter URLs allow more payload data.

**URL Length Impact on Payload (Default 64-byte Buffer = 63 chars max):**

| Base URL Length | Fixed Chars | Payload Chars | Payload Bytes |
|----------------|-------------|---------------|---------------|
| 10 chars       | 17          | 46            | **23 bytes**  |
| 15 chars       | 22          | 41            | 20 bytes      |
| 21 chars (default) | 28      | 35            | **17 bytes**  |
| 25 chars       | 32          | 31            | 15 bytes      |

**Fixed characters:** Op (1) + `/` (1) + Player ID (4) + `/` (1) = 7 chars
**Buffer limit:** 63 chars (QR_URL_BUFFER_SIZE - 1 for null, default 64 bytes)
**QR spec limit:** 77 chars (V3-L capacity, achievable by increasing QR_URL_BUFFER_SIZE)

#### `QR_BASE_URL_LENGTH`
- **Type:** Integer
- **Default:** `21`
- **Description:** Length of `QR_BASE_URL` string. **Must match exactly** or URL will be truncated/corrupted.

### Display Settings

#### `QR_BG_PALETTE`
- **Type:** 8-bit value (DMG palette)
- **Default:** `%11100100`
- **Format:** `%33221100` (2 bits per color)
- **Description:** Background palette register value for DMG.
- **Encoding:**
  - Bits 7-6: Color 3 (11 = black)
  - Bits 5-4: Color 2 (10 = dark gray)
  - Bits 3-2: Color 1 (01 = light gray)
  - Bits 1-0: Color 0 (00 = white)
- **Default Palette:** 3=black, 2=dark gray, 1=light gray, 0=white (high contrast for QR scanning)

### RAM Configuration

#### `QR_URL_BUFFER_SIZE`
- **Type:** Integer (48-77+)
- **Default:** `64` (63 chars + null terminator)
- **Minimum:** `48` (47 chars + null, minimal payload)
- **Maximum recommended:** `77` (76 chars + null, matches V3-L QR spec)
- **Description:** Size of `wQRURLBuffer` in bytes. Reduce to 48 to save 16 bytes RAM if using tight URLs. Increase to 77+ to use full QR spec capacity (costs +13 bytes RAM).
- **Trade-off:** Smaller = less RAM but smaller payload. Larger = more payload but higher RAM cost.

#### `QR_ENABLE_DEBUG_BUFFER`
- **Type:** Boolean (0 or 1)
- **Default:** `0` (disabled)
- **Description:** Enable 53-byte debug buffer (40-byte coordinate tracing + 13-byte instrumentation) for debugging.
- **Production:** Always set to `0` (saves 53 bytes RAM).
- **Development:** Set to `1` to enable debug tracing (useful for matrix generation bugs).

---

## URL Format Specification

### Format Structure

```
{QR_BASE_URL}{operation}/{player_hex}/{payload_hex}
```

### Components

#### Base URL
- **Source:** `QR_BASE_URL` configuration constant
- **Length:** Variable (10-25 chars typical)
- **Purpose:** Identifies your game+hack+version , and the service endpoint
- **Examples:** `HTTP://GBQR.US/GAME0`

#### Operation Character
- **Length:** 1 ASCII character
- **Valid Range:** `0x30-0x46` (ASCII '0'-'9', 'A'-'F')
- **Purpose:** Game-defined operation code
- **Examples:**
  - `'1'` - Share Pokemon
  - `'H'` - High score
  - `'P'` - Player profile
  - `'5'` - Save data export
  - `'R'` - Replay data

#### Player ID (4 hex characters)
- **Length:** 4 hex characters (2 bytes encoded)
- **Format:** `{high_byte}{low_byte}` in hex
- **Purpose:** Unique identifier per player/save
- **Examples:**
  - Player ID `$ABC4` → `ABC4`
  - Player ID `$0096` → `0096`
  - Player ID `$FFFF` → `FFFF`
- **Uniqueness:** 65,536 unique player IDs (0x0000 - 0xFFFF)

#### Payload (variable hex-encoded data)
- **Length:** Variable (depends on base URL length)
- **Format:** Hex-encoded bytes (2 chars per byte)
- **Purpose:** Game-specific data (score, Pokemon stats, level codes, etc.)
- **Max Length:** `(47 - base_url_len - 7) / 2` bytes
  - With 21-char base: 9 bytes max
  - With 10-char base: 15 bytes max

### Character Budget Calculation

```
Total chars available: 47 (V3-L limit)

Used by format:
  Base URL:      QR_BASE_URL_LENGTH chars
  Operation:     1 char
  Separator 1:   1 char
  Player ID:     4 chars
  Separator 2:   1 char
  ─────────────────────────────────
  Fixed chars:   QR_BASE_URL_LENGTH + 7

Remaining for payload:
  Payload chars: 47 - (QR_BASE_URL_LENGTH + 7)
  Payload bytes: (47 - (QR_BASE_URL_LENGTH + 7)) / 2
```

### Example URL

| Config | Base URL | Op | Player | Payload | Full URL | Bytes |
|--------|----------|----|----|---------|----------|-------|
| Pokemon | `HTTP://GBQR.US/GAME0` | `1` | `ABC4` | `001C4E` | `HTTP://GBQR.US/GAME01/ABC4/001C4E` | 3 |

---

## BuildQRURL Interface

### Function Signature

```asm
BuildQRURL::
  ; Input:
  ;   b:  Operation byte (ASCII character 0x30-0x46 = '0'-'9','A'-'F')
  ;   de: Player ID (2 bytes, little-endian: e=low, d=high)
  ;   hl: Pointer to payload byte array
  ;   c:  Payload length (number of bytes to hex-encode)
  ;
  ; Output:
  ;   wQRURLBuffer: Null-terminated URL string
  ;   a: URL length (not including null terminator)
  ;   Carry flag: Set on success
  ;
  ; Destroys: bc, de, hl
```

### Parameters

#### Input: `b` - Operation Byte
- **Type:** ASCII character (0x30-0x46)
- **Range:** '0'-'9' (0x30-0x39), 'A'-'F' (0x41-0x46)
- **Purpose:** Identifies the operation type
- **Note:** Already ASCII-encoded (don't add '0')

#### Input: `de` - Player ID
- **Type:** 16-bit value (little-endian)
- **Format:** `e` = low byte, `d` = high byte
- **Example:** For player ID 0xABC4:
  ```asm
  ld de, $ABC4  ; de = $ABC4
  ; d = $AB (high byte)
  ; e = $C4 (low byte)
  ; URL output: "ABC4"
  ```

#### Input: `hl` - Payload Pointer
- **Type:** 16-bit address
- **Points to:** Byte array to hex-encode
- **Note:** Data is read sequentially (hl, hl+1, hl+2, ...)

#### Input: `c` - Payload Length
- **Type:** 8-bit integer
- **Range:** 0-15 bytes (depends on base URL length)
- **Purpose:** Number of bytes to encode from payload buffer

### Return Values

#### Output: `wQRURLBuffer`
- **Location:** WRAM buffer (size = `QR_URL_BUFFER_SIZE`)
- **Format:** Null-terminated ASCII string
- **Example:** `"HTTP://GBQR.US/GAME01/ABC4/001C4E\0"`

#### Output: `a` - URL Length
- **Type:** 8-bit integer
- **Value:** String length (excluding null terminator)
- **Range:** 0-47 (V3-L max capacity)

#### Output: Carry Flag
- **Set (1):** Success
- **Clear (0):** Error (not currently implemented, always succeeds)

### Usage Examples

#### Example 1: Pokemon Sharing (3-byte payload)

```asm
; Share a Pokemon with trainer
;   Operation: '1' (Share Pokemon)
;   Player: Trainer ID from save
;   Payload: Pokedex# (1) + Level (1) + Nature (1)

BuildPokemonQR::
    ; Operation '1'
    ld b, '1'                  ; ASCII '1' = 0x31

    ; Player ID from save file
    ld a, [wPlayerID]          ; Low byte
    ld e, a
    ld a, [wPlayerID + 1]      ; High byte
    ld d, a

    ; Build payload in scratch buffer
    ld hl, wPayloadBuffer
    ld a, [wPokedexNum]        ; Byte 0: Pokedex number
    ld [hli], a
    ld a, [wCurEnemyLVL]       ; Byte 1: Level
    ld [hli], a
    ld a, [wPokemonNature]     ; Byte 2: Nature
    ld [hl], a

    ; Call BuildQRURL
    ld hl, wPayloadBuffer
    ld c, 3                    ; 3 bytes of payload
    call BuildQRURL
    jr nc, .error

    ; Success: wQRURLBuffer contains URL
    ; Example: "HTTP://GBQR.US/GAME01/5A3C/011C4E"
    ret

.error:
    ; Handle error (not currently used)
    ret
```

#### Example 2: High Score Sharing (4-byte payload)

```asm
; Share high score
;   Operation: 'H' (High Score)
;   Player: Save slot + device ID
;   Payload: Score high (1) + Score low (1) + Lines (1) + Level (1)

BuildHighScoreQR::
    ; Operation 'H'
    ld b, 'H'                  ; ASCII 'H' = 0x48

    ; Player ID: save slot (high) + device variant (low)
    ld de, $1234               ; Example: Slot 1, variant 0x34

    ; Build payload
    ld hl, wScoreBuffer
    ld a, [wHighScoreHigh]     ; Byte 0: Score high byte
    ld [hli], a
    ld a, [wHighScoreLow]      ; Byte 1: Score low byte
    ld [hli], a
    ld a, [wTotalLines]        ; Byte 2: Lines cleared
    ld [hli], a
    ld a, [wCurrentLevel]      ; Byte 3: Level reached
    ld [hl], a

    ; Call BuildQRURL
    ld hl, wScoreBuffer
    ld c, 4                    ; 4 bytes of payload
    call BuildQRURL

    ; Result: "HTTP://GBQR.US/GAME0H/1234/09C4C414"
    ret
```

#### Example 3: Save Data Export (15-byte payload, minimal config)

```asm
; Export save data with minimal URL
;   Operation: '5' (Save Export)
;   Player: Unique save identifier
;   Payload: 15 bytes of compressed save data

BuildSaveExportQR::
    ; Operation '5'
    ld b, '5'                  ; ASCII '5' = 0x35

    ; Player ID from save file checksum
    ld a, [wSaveChecksumLow]
    ld e, a
    ld a, [wSaveChecksumHigh]
    ld d, a

    ; Payload: 15 bytes of save data
    ld hl, wCompressedSaveBuffer  ; Pre-compressed data
    ld c, 15                   ; Max payload with minimal config
    call BuildQRURL

    ; Result with minimal config (base="GBQR.US/MG"):
    ; "GBQR.US/MG5/ABCD/{30 hex chars}"
    ret
```

---

## RAM Requirements

### Buffer Allocation Summary

#### Standard Configuration (Pokemon)
```
wQRURLBuffer:     64 bytes   (URL input, configurable)
wQRCodewords:     70 bytes   (44 data + 26 ECC)
wQRMatrix:       106 bytes   (29×29 packed bits)
wQRRowBuffer:     32 bytes   (matrix penalty scoring)
wQRTileBuffer:    16 bytes   (streaming tile converter)
Scratch vars:      9 bytes   (9 single-byte counters/temps)
Version pointer:   3 bytes   (far pointer to descriptor)
Debug buffer:      0 bytes   (disabled)
────────────────────────────
TOTAL:           300 bytes
```

#### Minimal Configuration (16 bytes saved)
```
wQRURLBuffer:     48 bytes   (minimum for V3-L)
wQRCodewords:     70 bytes
wQRMatrix:       106 bytes
wQRRowBuffer:     32 bytes
wQRTileBuffer:    16 bytes
Scratch vars:      9 bytes
Version pointer:   3 bytes
Debug buffer:      0 bytes
────────────────────────────
TOTAL:           284 bytes
```

### Buffer Details

#### `wQRURLBuffer` (Configurable: 48-77+ bytes)
- **Purpose:** Input URL string
- **Format:** Null-terminated ASCII
- **Default:** 64 bytes (63 chars + null)
- **QR Spec Max:** 77 chars + null for V3-L (requires QR_URL_BUFFER_SIZE = 77+)
- **Optimization:** Reduce to 48 bytes if using short base URLs (saves 16 bytes RAM)

#### `wQRCodewords` (Fixed: 70 bytes)
- **Purpose:** QR codewords (data + ECC)
- **Format:** 44 data bytes + 26 ECC bytes
- **Usage:** Written by `EncodeAlphanumeric`, read by `GenerateECC`

#### `wQRMatrix` (Fixed: 106 bytes)
- **Purpose:** QR code matrix (29×29 modules)
- **Format:** Packed bits (MSB-first, 841 bits = 106 bytes)
- **Usage:** Written by `GenerateQRMatrix`, read by `ConvertToTiles`

#### `wQRRowBuffer` (Fixed: 32 bytes)
- **Purpose:** Row buffer for matrix penalty scoring
- **Format:** 29 modules + 3 bytes alignment
- **Usage:** Internal to matrix generation (currently unused for fixed mask 0)

#### `wQRTileBuffer` (Fixed: 16 bytes)
- **Purpose:** Streaming tile converter (1 tile at a time)
- **Format:** 8×8 pixels, 2bpp (16 bytes per tile)
- **Usage:** Streams QR matrix → VRAM tiles (avoids 256-byte double buffer)

#### Debug Buffers (Optional: 0 or 53 bytes)

**wQRDebugCoords:** 40 bytes
- **Purpose:** Zigzag coordinate tracing (20 row/col pairs)
- **Format:** Sequential (row, col) pairs from data placement

**wQRDebugInstrumentation:** 13 bytes
- **Purpose:** Matrix generation diagnostics
- **Fields:** 12 diagnostic values + marker (descriptor ptr, module count, pair counts, cached values)

**Control:** `QR_ENABLE_DEBUG_BUFFER` (0=off, 1=on)
**Production:** Always disabled (saves 53 bytes)

### Memory Overlay Strategy

The QR library is designed to **reuse existing game buffers** via WRAM UNION overlays:

```asm
SECTION "Shared Buffers", WRAM0

UNION
; Your game's existing buffer
wTileMapBackup:: ds 480         ; 480-byte tilemap backup

NEXTU
; QR buffers overlay the same space
INCLUDE "ram/qr_wram.inc"       ; 284-353 bytes depending on config

ENDU
```

**Benefits:**
- **Zero additional RAM cost** if you have existing 480+ byte buffers
- QR generation temporarily uses the overlay space
- Game must not use overlaid buffers during QR generation

**Alternative (Dedicated Allocation):**
```asm
SECTION "QR Buffers", WRAM0
INCLUDE "ram/qr_wram.inc"       ; Dedicated 284-353 bytes
```

---

## VRAM Layout

### Tile Data (256 bytes)

The QR library writes **16 tiles** (4×4 grid) to VRAM:

```
Tile Index:  0   1   2   3
           ┌───┬───┬───┬───┐
       0   │ 0 │ 1 │ 2 │ 3 │  Tiles 0-3
           ├───┼───┼───┼───┤
       1   │ 4 │ 5 │ 6 │ 7 │  Tiles 4-7
           ├───┼───┼───┼───┤
       2   │ 8 │ 9 │10 │11 │  Tiles 8-11
           ├───┼───┼───┼───┤
       3   │12 │13 │14 │15 │  Tiles 12-15
           └───┴───┴───┴───┘

Each tile: 8×8 pixels, 2bpp format (16 bytes)
Total: 16 tiles × 16 bytes = 256 bytes VRAM
```

**Tile Data Address:**
- Base: `QR_VRAM_TILE_BASE` (default: vChars0 = $8000)
- Range: Base + $00 to Base + $FF
- **Important:** Ensure this region doesn't overlap with your game's graphics

### Tilemap References (16 bytes)

The QR library writes **16 tile indices** to the background tilemap:

```
Screen Position: (QR_DISPLAY_ROW, QR_DISPLAY_COL)
Tilemap Address: QR_VRAM_TILEMAP_BASE + (row × 32 + col)

Example (default: row=6, col=8):
  vBGMap0 + (6 × 32 + 8) = $9800 + $C8 = $98C8

Tilemap Layout (4×4 area):
  Row 6:  Tile 0,  Tile 1,  Tile 2,  Tile 3
  Row 7:  Tile 4,  Tile 5,  Tile 6,  Tile 7
  Row 8:  Tile 8,  Tile 9,  Tile 10, Tile 11
  Row 9:  Tile 12, Tile 13, Tile 14, Tile 15
```

### VRAM Timing

**Critical:** The library handles VBlank timing internally.

- `ConvertToTiles`: Streams tiles during VBlank (safe VRAM writes)
- `DisplayQRCode`: Writes tilemap references during VBlank
- **You must:** Ensure LCD is on or properly timed when calling these functions

---

## Integration Checklist

### Pre-Integration

- [ ] Review [Configuration Reference](#configuration-reference)
- [ ] Choose VRAM regions that don't conflict with game graphics
- [ ] Decide on base URL (shorter = more payload capacity)
- [ ] Plan operation codes for your game's use cases
- [ ] Identify player ID source (save checksum, trainer ID, etc.)

### File Setup

- [ ] Copy `engine/qr/` directory to your project
- [ ] Copy `data/qr/` directory to your project
- [ ] Copy `ram/qr_wram.inc` to your RAM includes
- [ ] Choose example config (`pokemon`, `tetris`, or `minimal`)
- [ ] Copy chosen config to `data/qr/qr_config.asm`

### Configuration

- [ ] Set `QR_VRAM_TILE_BASE` (check for conflicts)
- [ ] Set `QR_VRAM_TILEMAP_BASE` (vBGMap0 or vBGMap1)
- [ ] Set `QR_DISPLAY_ROW` and `QR_DISPLAY_COL` (0-14, 0-16)
- [ ] Define `QR_BASE_URL` (include game identifier)
- [ ] Set `QR_BASE_URL_LENGTH` (must match exactly)
- [ ] Verify `QR_URL_BUFFER_SIZE` (48-64 bytes)
- [ ] Disable debug buffer (`QR_ENABLE_DEBUG_BUFFER = 0`)

### Build Integration

- [ ] Include `data/qr/qr_config.asm` **first** in main.asm
- [ ] Include all QR data files (version_data, format_info, ecc_tables)
- [ ] Include all QR engine files (see Step 4 in Quick Start)
- [ ] Verify build succeeds (`make clean && make`)

### RAM Allocation

- [ ] Add `INCLUDE "ram/qr_wram.inc"` to WRAM section
- [ ] Choose overlay or dedicated allocation strategy
- [ ] Verify RAM budget (284-353 bytes available depending on config)
- [ ] Check for address conflicts (use linker map)

### Testing

- [ ] Build test ROM: `make test-rom-v3`
- [ ] Run in emulator: `make run-test-rom`
- [ ] Verify QR code displays correctly
- [ ] Scan QR code with smartphone (verify URL format)
- [ ] Test with different payload sizes
- [ ] Verify RAM usage (check linker map)

### Game Integration

- [ ] Write game-specific wrapper (see [Usage Examples](#buildqrurl-interface))
- [ ] Test QR generation in-game
- [ ] Verify VRAM doesn't conflict with game graphics
- [ ] Test across different game states (menus, battles, etc.)
- [ ] Optimize: reduce URL buffer if possible

---

## Example Configurations

### Pokemon (Standard)

**Use Case:** Share Pokemon with trainer ID and Pokemon data

```asm
DEF QR_VRAM_TILE_BASE     EQU vChars0
DEF QR_VRAM_TILEMAP_BASE  EQU vBGMap0
DEF QR_DISPLAY_ROW        EQU 6
DEF QR_DISPLAY_COL        EQU 8
DEF QR_BASE_URL           EQUS "HTTP://GBQR.US/GAME0"
DEF QR_BASE_URL_LENGTH    EQU 21
DEF QR_BG_PALETTE         EQU %11100100
DEF QR_URL_BUFFER_SIZE    EQU 64
DEF QR_ENABLE_DEBUG_BUFFER EQU 0
```

**RAM:** 300 bytes
**Payload:** 17 bytes max
**Example URL:** `HTTP://GBQR.US/GAME01/ABC4/001C4E`

### Tetris (Alternate VRAM)

**Use Case:** High score sharing with alternate VRAM regions

```asm
DEF QR_VRAM_TILE_BASE     EQU vChars1   ; $8800
DEF QR_VRAM_TILEMAP_BASE  EQU vBGMap1   ; $9C00
DEF QR_DISPLAY_ROW        EQU 2         ; Top-left
DEF QR_DISPLAY_COL        EQU 4
DEF QR_BASE_URL           EQUS "HTTP://GBQR.US/TETRIS"
DEF QR_BASE_URL_LENGTH    EQU 22
DEF QR_BG_PALETTE         EQU %11100100
DEF QR_URL_BUFFER_SIZE    EQU 48        ; Minimal
DEF QR_ENABLE_DEBUG_BUFFER EQU 0
```

**RAM:** 284 bytes
**Payload:** 9 bytes max
**Example URL:** `HTTP://GBQR.US/TETRISHH/1234/09C4C414`

### Minimal (Maximum Payload)

**Use Case:** ROM-constrained games, complex save data sharing

```asm
DEF QR_VRAM_TILE_BASE     EQU vChars0
DEF QR_VRAM_TILEMAP_BASE  EQU vBGMap0
DEF QR_DISPLAY_ROW        EQU 6
DEF QR_DISPLAY_COL        EQU 8
DEF QR_BASE_URL           EQUS "GBQR.US/MG"  ; Shortest!
DEF QR_BASE_URL_LENGTH    EQU 10
DEF QR_BG_PALETTE         EQU %11100100
DEF QR_URL_BUFFER_SIZE    EQU 48
DEF QR_ENABLE_DEBUG_BUFFER EQU 0
```

**RAM:** 284 bytes
**Payload:** **15 bytes max** (88% of Pokemon standard with shorter URL!)
**Example URL:** `GBQR.US/MG5/FFFF/DEADBEEFCAFE...`

**Trade-offs:**
- ✅ Maximum payload capacity
- ✅ Minimal RAM usage
- ❌ Shorter URL may require custom QR scanner
- ❌ Less descriptive (user may not know which game)

---

## Troubleshooting

### Build Errors

#### "Undefined symbol: QR_BASE_URL"
- **Cause:** Config file not included or included after other QR files
- **Fix:** Ensure `INCLUDE "data/qr/qr_config.asm"` is **first** in main.asm

#### "URL buffer overflow"
- **Cause:** `QR_URL_BUFFER_SIZE` too small for URL
- **Fix:** Increase to 64 bytes or shorten base URL

#### "Section overflow"
- **Cause:** QR code + other code exceeds 16KB ROMX bank
- **Fix:** Move QR code to dedicated bank or split code

### Runtime Issues

#### QR Code Doesn't Display
1. Check VRAM tile base doesn't conflict with game graphics
2. Verify LCD is on when calling `DisplayQRCode`
3. Check `QR_DISPLAY_ROW`/`COL` are within valid range (0-14, 0-16)
4. Verify tilemap base is correct (vBGMap0 vs vBGMap1)

#### QR Code Won't Scan
1. Test with multiple QR scanner apps
2. Verify URL format is correct (check wQRURLBuffer in debugger)
3. Ensure screen is stable (no scrolling/animations)
4. Check contrast (adjust `QR_BG_PALETTE` if needed)
5. Verify payload doesn't exceed capacity (63 char limit default, 77 char QR spec max)

#### Corrupted Graphics After QR
- **Cause:** VRAM tile region overlaps with game graphics
- **Fix:** Use different `QR_VRAM_TILE_BASE` or clear tiles after display

#### Wrong URL Generated
1. Verify `QR_BASE_URL_LENGTH` matches actual base URL length
2. Check operation byte is ASCII (e.g., `'1'` not `1`)
3. Verify player ID byte order (de = e:low, d:high)
4. Check payload pointer and length are correct

### Performance Issues

#### Slow QR Generation
- **Normal:** V3-L generation takes ~4-5 seconds on DMG
- **Optimization:** Disable penalty scoring (already disabled with mask 0)
- **Acceptable:** Users expect 3-5 second delay for QR generation

#### RAM Conflicts
- **Check:** Use linker map to verify no address overlaps
- **Fix:** Adjust UNION overlay or use dedicated allocation
- **Debug:** Ensure game doesn't use overlaid buffers during QR generation

---

## Advanced Topics

### Custom URL Parsers

If using minimal config with short URLs, you may need a custom QR scanner or companion app:

```javascript
// Example: Parse minimal QR code
function parseMinimalQR(scannedURL) {
  // Input: "GBQR.US/MG5/ABCD/DEADBEEF"
  const match = scannedURL.match(/^GBQR\.US\/MG(\w)\/(\w{4})\/(.+)$/);

  return {
    operation: match[1],        // "5"
    playerID: match[2],          // "ABCD"
    payload: hexDecode(match[3]) // [0xDE, 0xAD, 0xBE, 0xEF]
  };
}
```

### Compression Opportunities

For future optimization (not currently implemented):

1. **GFExp Table Deduplication:** Save 256 bytes ROM (+10 cycles)
2. **Alphanumeric Table Elimination:** Save 40 bytes ROM (+15 cycles)
3. **Code Deduplication:** Save 200 bytes ROM (macro-based)

See `CLAUDE.md` for compression implementation details.

### V5/V11 Future Support

The library structure supports future V5 (37×37) and V11 (61×61) expansion:

- Update `qr_version_metadata.py` (source of truth)
- Regenerate: `python3 tools/qr_gen_descriptors.py`
- Add generator polynomials (see comments in `qr_ecc_tables.asm`)
- Increase RAM allocation (V5: 791 bytes, V11: 5KB - requires WRAMX)

---

## Additional Resources

- **RGBDS Documentation:** https://rgbds.gbdev.io/
- **Pan Docs (GB Hardware):** https://gbdev.io/pandocs/
- **QR Code Spec:** https://www.thonky.com/qr-code-tutorial/
- **Project Repository:** https://github.com/pret/pokered
- **Example Configs:** `examples/qr_config_*.asm`

---

**Questions or Issues?** Check `CLAUDE.md` for implementation details or open an issue on GitHub.
