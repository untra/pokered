# QR Code Implementation Plan for Pokémon Red (Game Boy MBC1)

## Overview
Implement dynamic QR code generation to create shareable URLs from Pokédex entries. QR codes will encode URLs in format: `HTTP://GBQR.US/[CONST]/[TID]/[DATA]` with 47-character capacity using Version 3, Error Level L.

---

## Confirmed Specifications

### QR Code Parameters
- **Version**: 3 (29×29 modules)
- **Error Correction**: Level L (~7% recovery)
- **Encoding Mode**: Alphanumeric
- **Capacity**: **47 alphanumeric characters** ✅
- **Display**: 16 tiles (4×4 grid) = 256 bytes

### URL Structure
**Format**: `HTTP://GBQR.US/[6HEX]/[2HEX]/[ADDITIONAL]`
**Example**: `HTTP://GBQR.US/AABB12/01/001C4EX`

**Character Budget (47 char max)**:
```
HTTP://GBQR.US/  = 16 chars | Base URL
AABB12           =  6 chars | Constant value (game version identifier)
/                =  1 char  | Separator
01               =  2 chars | Trainer ID high byte
/                =  1 char  | Separator
001C4EX          =  7 chars | Species (3) + TID low (2) + extra (2)
───────────────────────────
Total: 33 chars (14 chars remaining for expansion)
```

---

## Research Summary

### ✅ **1. Alphanumeric Encoding** - EASY ⭐

**Algorithm** (from Thonky QR Tutorial):
```
1. Split URL into character pairs
2. For each pair (C1, C2):
   - value = (C1_index × 45) + C2_index
   - Encode as 11-bit binary
3. If odd character remains:
   - Encode as 6-bit binary
4. Add mode indicator (0010 = alphanumeric)
5. Add character count (9 bits for V3)
6. Pad to byte boundary with 0000
7. Fill remaining with $EC/$11 alternating bytes
```

**Alphanumeric Table** (45 characters):
```
0-9  → values 0-9
A-Z  → values 10-35
SP   → value 36
$%*+-./:  → values 37-44
```

**Implementation**:
- Lookup table: 45 bytes ROM
- Encode loop: ~100 bytes code
- No complex math (just multiply by 45 and add)

---

### ✅ **2. QR Version 3 Structure** - MODERATE ⭐⭐

**V3 Specifications**:
- **Dimensions**: 29×29 modules
- **Data capacity**: 44 bytes (alphanumeric encoded)
- **ECC codewords**: 26 bytes (Error Level L)
- **Total codewords**: 70 bytes
- **Blocks**: 1 (simpler than V11's 5 blocks!)
- **Alignment patterns**: 1 (at position 20,20)

**Fixed Patterns**:
```
┌─────────────────────────┐
│ ███████ ░░░░░░ ███████ │  Finder patterns (3 corners, 7×7 each)
│ █░░░░░█ ░░░░░░ █░░░░░█ │
│ █░███░█ ░░░░░░ █░███░█ │
│ █░███░█ ░░░░░░ █░███░█ │
│ █░███░█ ░░░░░░ █░███░█ │
│ █░░░░░█ ░Align █░░░░░█ │  Alignment at (20,20)
│ ███████ ░█████ ███████ │
│         ░░█░█░          │  Timing patterns (row 6, col 6)
│ Fmt Info └─────         │  Format info (15 bits)
│                         │
│      [Data area]        │  Data zigzag from bottom-right
│                         │
└─────────────────────────┘
```

**Implementation**:
- RLE-compressed fixed patterns: ~150 bytes ROM (learned from qrc1)
- Module placement logic: ~200 bytes code
- Mask testing (8 patterns): ~150 bytes code

---

### ✅ **3. Error Correction Level L vs M** - MODERATE ⭐⭐

**Comparison**:
| Aspect | Level L (Target) | Level M (qrc1 uses) |
|--------|------------------|---------------------|
| Error recovery | ~7% | ~15% |
| Data capacity (V3) | 44 bytes | 35 bytes |
| ECC codewords (V3) | 26 bytes | 35 bytes |
| Reed-Solomon polynomial | Degree 26 | Degree 30 |

**Key Insight**: The **algorithm is identical**, only the generator polynomial changes!

**Generator Polynomial for V3-L**:
- Degree: 26
- Can be **precomputed** and stored as ROM data
- qrc1 stores V11-M polynomial as 31 bytes (qrc11_ram.asm:4-6)
- V3-L would be 27 bytes ROM

**Implementation**:
- **Reuse qrc1's GF(256) multiplication approach** (qrc11_rom.asm:209-227)
- Just swap the generator polynomial
- Code size: ~400-500 bytes
- RAM workspace: ~100 bytes

**Reference Implementation**: `/Users/samuelvolin/Documents/POKEMON/qrc1/`
- `src/qrc11_rom.asm` - ECC algorithm (lines 151-263)
- `src/qrc11_ram.asm` - Generator polynomial + buffers

---

### ✅ **4. Game Boy Tile Rendering** - EASY ⭐

**Game Boy 2bpp Tile Format**:
```
Each 8×8 tile = 16 bytes
- 8 rows of 2 bytes each
- Byte 0 = low bit plane (row 0)
- Byte 1 = high bit plane (row 0)
- Bytes 2-3 = row 1, etc.

Pixel colors:
  00 = white (both planes 0)
  11 = black (both planes 1)
```

**QR to Tiles Conversion**:
```
Input: 29×29 QR modules (106 bytes packed bits)
Process:
  1. Add 3-pixel border → 32×32 canvas
  2. Divide into 4×4 grid of 8×8 tiles (16 tiles total)
  3. For each tile:
     - Extract 8×8 pixels from QR module matrix
     - Convert to 2bpp format (16 bytes)
     - Store in wQRTileBuffer

Output: wQRTileBuffer (256 bytes = 16 tiles)
```

**VRAM Display**:
```asm
; Copy tiles to VRAM (during VBlank)
ld hl, wQRTileBuffer        ; Source: RAM buffer (256 bytes)
ld de, vChars2              ; Dest: VRAM tile area
ld bc, 256                  ; 16 tiles × 16 bytes
call CopyVideoData          ; Existing pokered function!

; Set up tilemap (4×4 grid, centered)
ld hl, vBGMap0 + (6×32) + 8 ; Center position
; Write tile indices 0-15 in 4×4 grid
```

**Implementation**:
- Bit extraction: simple shifts and masks
- 2bpp conversion: duplicate bits to both planes
- Code size: ~200-300 bytes
- **Can reuse existing pokered VRAM copy functions!** (home/vcopy.asm)

---

## Memory Storage Strategy (MBC1)

### **ROM Bank Allocation**

**MBC1 Overview**:
- First 16KB (bank 00): $0000-$3FFF (fixed, cannot switch)
- Switchable banks: $4000-$7FFF (16KB window)
- Pokémon Red uses banks 1-63

**Proposed**: Create new bank for QR code
```asm
SECTION "QR Code Generator", ROMX  ; Auto-assigned to available bank
```

**ROM Space Needed**:
```
Alphanumeric encoder:     ~100 bytes
Reed-Solomon ECC:         ~500 bytes
Matrix generator:         ~400 bytes
Tile converter:           ~300 bytes
Display routine:          ~100 bytes
Fixed patterns (RLE):     ~150 bytes
Generator polynomial:      ~27 bytes
Alphanumeric table:        ~45 bytes
URL builder:              ~150 bytes
────────────────────────────────────
TOTAL ROM:              ~1,772 bytes (~1.7KB)
```

**Verdict**: ✅ **FITS EASILY** in one ROM bank

---

### **RAM Buffer Allocation**

**Strategy**: Use UNION overlay with `wTileMapBackup` (480 bytes available)

**Optimized Layout**:
```asm
; In ram/wram.asm
UNION
wTileMapBackup:: ds SCREEN_AREA  ; 480 bytes (existing)

NEXTU
; QR Code buffers (only used during QR generation)
wQRURLBuffer:: ds 47           ; Input URL string
wQRCodewords:: ds 70           ; Data (44) + ECC (26)
wQRTileBuffer:: ds 256         ; 16 tiles for VRAM
wQRRowBuffer:: ds 32           ; Temp for one row (reused)
────────────────────────────────
TOTAL RAM:              405 bytes ✅ FITS!
ENDU
```

---

### **Memory Flow During Generation**

```
1. Build URL
   wPlayerID (existing) ─┐
   wPokedexNum (existing)─┼─→ [URL Builder] → wQRURLBuffer (47 bytes)

2. Encode
   wQRURLBuffer ──→ [Alphanumeric Encoder] → wQRCodewords (44 bytes data)

3. Error Correction
   wQRCodewords (44) ──→ [Reed-Solomon] → wQRCodewords+44 (26 bytes ECC)
                                           └─→ Total: 70 bytes

4. Matrix & Tile Generation
   wQRCodewords ──→ [Matrix Builder] → [Tile Converter] → wQRTileBuffer (256 bytes)

5. Display
   wQRTileBuffer ──→ [VRAM Copy] → vChars2 → [Tilemap Setup] → DISPLAY!
```

---

## Implementation Difficulty Assessment

| Component | Complexity | Effort | ROM | RAM | Notes |
|-----------|-----------|--------|-----|-----|-------|
| **1. Alphanumeric Encoding** | ⭐ Easy | 2-3 hours | 150B | 47B | Well-documented algorithm |
| **2. QR V3 Structure** | ⭐⭐ Moderate | 6-8 hours | 400B | 0B | RLE patterns from research |
| **3. Error Level L (Reed-Solomon)** | ⭐⭐ Moderate | 8-10 hours | 550B | 100B | Port from qrc1, swap polynomial |
| **4. Tile Rendering** | ⭐ Easy | 3-4 hours | 300B | 256B | 2bpp conversion, use vcopy.asm |
| **5. URL Builder** | ⭐ Easy | 2 hours | 150B | 0B | String formatting |
| **6. Pokédex Integration** | ⭐ Easy | 2 hours | 100B | 0B | Menu modification |
| **7. Testing & Debug** | ⭐⭐ Moderate | 4-6 hours | - | - | Python validator, hardware test |

**Total Estimated Time**: 27-35 hours (1 week of focused work)

---

## Step-by-Step Implementation Plan

### **Phase 1: Foundation** (4 hours)
- [x] Create file structure:
  ```
  engine/qr/
  ├── qr_main.asm           # Entry point & coordinator
  ├── qr_encode.asm         # Alphanumeric encoding
  ├── qr_ecc.asm            # Reed-Solomon error correction
  ├── qr_matrix.asm         # Module matrix generation
  ├── qr_display.asm        # Tile rendering & VRAM
  └── qr_url.asm            # URL builder

  data/qr/
  ├── qr_constants.asm      # V3 parameters, alphanumeric table
  ├── qr_ecc_poly.asm       # Generator polynomial for V3-L
  └── qr_fixed_patterns.asm # RLE data for finder/timing/format
  ```
- [ ] Define RAM buffers in `ram/wram.asm` (UNION overlay)
- [ ] Create stub functions with documented interfaces
- [ ] Build Python QR validator for testing

### **Phase 2: URL Builder** (2 hours)
- [x] Implement `BuildQRURL` in `engine/qr/qr_url.asm`
  - make this configurable and reusable in other contexts, outside this first implementation
  - should have an implementation to verify url fits under 47 characters
  - write test to verify implementation correctness
- [x] Use `BuildQRURL` with game specific values
  - Read wPlayerID (2 bytes) at ram/wram.asm:1768
  - Read wPokedexNum (1 byte)
  - Format as hex/decimal
  - Concatenate URL string
  - **Testable without QR generation!**

### **Phase 3: Alphanumeric Encoder** (3 hours)
- [ ] Research feasibility of html-safe base64 conversion utility (a-z A-Z 0-9 - _)
- [ ] Identify means to base64 encode 9 bytes of data into 12 url-safe characters
- [ ] Create alphanumeric lookup table in `data/qr/qr_constants.asm`
- [ ] Implement `EncodeAlphanumeric` in `engine/qr/qr_encode.asm`
  - Mode indicator (0010) + character count (9 bits)
  - Pair encoding: (C1 × 45 + C2) as 11 bits
  - Remainder handling (6 bits)
  - Padding with $EC/$11
- [ ] Test with known URLs → compare with Python QR library

### **Phase 4: Reed-Solomon ECC** ✅ COMPLETE (3 hours)
- [x] Created GF(256) table generator (`tools/qr_gen_gf256_tables.py`)
  - Generates log/antilog tables for efficient multiplication
  - Generates generator polynomial for V3-L (27 bytes)
  - Uses log/antilog method instead of qrc1's shift-and-XOR
- [x] Generated tables stored in `data/qr/qr_ecc_tables.asm`
  - GF log table: 256 bytes
  - GF exp table: 512 bytes (extended for efficiency)
  - Generator polynomial: 27 bytes
- [x] Implemented `GF256Multiply` in `engine/qr/qr_ecc.asm`
  - Fast log/antilog method (~40-50 cycles)
  - Cleaner than qrc1's inline implementation
- [x] Implemented `GenerateECC` in `engine/qr/qr_ecc.asm`
  - Polynomial division in GF(256)
  - Single-block algorithm (simpler than qrc1)
  - ~30,000 cycles (~28ms at 1.05MHz)
- [x] Test: All 5 fixtures validated with Python
  - Python tests: 17/17 passing
  - ROM builds successfully
  - **Pending**: Emulator/hardware validation

**See**: `PHASE4_COMPLETE.md` for detailed documentation

### **Phase 5: QR Matrix Generation** (8 hours)
- [ ] Create RLE-compressed fixed patterns in `data/qr/qr_fixed_patterns.asm`
  - Finder patterns (3×7×7)
  - Separators
  - Timing patterns
  - Alignment pattern (20,20)
  - Format info placeholder
- [ ] Implement `PlaceFixedPatterns` in `engine/qr/qr_matrix.asm`
- [ ] Implement `PlaceDataZigzag` (bottom-right upward pattern)
- [ ] Implement `TestMasks` (try 8 masks, choose best penalty score)
- [ ] Implement `WriteFormatInfo` (15-bit format string)

### **Phase 6: Reflection of Effort** (1 hour)
- [ ] Run all tests and verify they pass. Run the gb_harness.py test and verify with user visually
- [ ] Review size and memory specifications; assess within expected constraint targets
- [ ] Assess and estimate size constraints of Hall of Fame data uploading (extra work)
- [ ] Review current plan and consider unanticipated pitfalls to completion
- [ ] Update the README.md with any lessons learned around TDD strategy and iteration with tests

### **Phase 7: Tile Converter & Display** (4 hours)
- [ ] Implement `ConvertToTiles` in `engine/qr/qr_display.asm`
  - Extract 8×8 regions from 29×29 QR matrix
  - Convert to 2bpp format (16 bytes per tile)
  - Generate 16 tiles
- [ ] Implement `DisplayQRCode`
  - Call `CopyVideoData` (existing pokered function!)
  - Set up tilemap (4×4 centered grid)
  - Add "SCAN TO SHARE" text

### **Phase 8: Pokédex Integration** (2 hours)
- [ ] Modify `HandlePokedexSideMenu` in `engine/menus/pokedex.asm`
  - Change max items from 3 to 4 (line 89)
  - Add "QR CODE" menu option handler
- [ ] Create `ShowQRCodeScreen` routine
  - Display "GENERATING..." message
  - Call QR generation pipeline
  - Display QR code + wait for B button

### **Phase 9: Testing & Optimization** (6 hours)
- [ ] Build Python reference implementation for validation
- [ ] Test all 151 Pokémon species
- [ ] Verify scan-ability with smartphone QR apps
- [ ] Profile performance (target: <3 seconds generation time)
- [ ] Optimize hot paths if needed
  - urls all have similar prefixes, does that imply anticipated generated QR codes will be consistent in shape on certain sides of the generated QR codes.
  - if so, identify how to capitalize on this optionally, as a separate advantageous utility

---

## Key Files to Reference

### Pokémon Red Codebase
- `ram/wram.asm:1768` - wPlayerID (2 bytes)
- `ram/wram.asm:163` - wTileMapBackup (480 bytes for UNION overlay)
- `ram/vram.asm:1-34` - VRAM layout
- `engine/menus/pokedex.asm:60-100` - Pokédex side menu
- `home/vcopy.asm` - CopyVideoData and VRAM utilities
- `constants/charmap.asm` - Text encoding (for player name if needed)

### QR Code Reference (qrc1)
- `/Users/samuelvolin/Documents/POKEMON/qrc1/README.md` - Usage guide
- `/Users/samuelvolin/Documents/POKEMON/qrc1/src/qrc11_rom.asm` - V11 encoder
  - Lines 5-263: Message encoding and ECC generation
  - Lines 209-227: GF(256) multiplication (gf_mod)
  - Lines 361-763: Module placement and RLE patterns
- `/Users/samulevolin/Documents/POKEMON/qrc1/src/qrc11_ram.asm` - RAM buffers
  - Lines 4-6: Generator polynomial storage

### External Resources
- **Thonky QR Tutorial**: https://www.thonky.com/qr-code-tutorial/
  - Alphanumeric encoding: https://www.thonky.com/qr-code-tutorial/alphanumeric-mode-encoding
  - Module placement: https://www.thonky.com/qr-code-tutorial/module-placement-matrix
- **QR Specification**: ISO/IEC 18004
- **Game Boy 2bpp format**: https://www.huderlem.com/demos/gameboy2bpp.html

---

## Technical Specifications Summary

**QR Code V3-L**:
```
Dimensions: 29×29 modules
Data capacity: 44 bytes (alphanumeric mode)
ECC codewords: 26 bytes
Total codewords: 70 bytes
Blocks: 1
Remainder bits: 0
Format info: 15 bits (ECC-L + mask pattern)
Alignment pattern: 1 at (20, 20)
```

**Game Boy Constraints**:
```
ROM: ~1.7KB needed (fits in one 16KB bank)
RAM: ~405 bytes needed (fits in 480-byte UNION)
VRAM: 256 bytes (16 tiles)
Performance target: < 6 seconds generation time
```

---

## Example URL Breakdown

**Scenario**: Bulbasaur (#001), Trainer ID = 0xABC4

**URL**: `HTTP://GBQR.US/GAME01/AB/001C4EX`

**Breakdown**:
```
HTTP://GBQR.US/  = 16 chars | Base URL
GAME01           =  6 chars | Constant (e.g., game version)
/                =  1 char  | Separator
AB               =  2 chars | Trainer ID high byte (0xAB)
/                =  1 char  | Separator
001              =  3 chars | Species (Bulbasaur)
C4               =  2 chars | Trainer ID low byte (0xC4)
EX               =  2 chars | Extra data (checksum, flags, etc.)
───────────────────────────
Total: 33 chars (14 chars remaining for expansion)
```

---

## Next Steps

  🏗️ Begin Phase 2: Implement URL builder (first testable milestone!)

**Ready to implement!** 🚀