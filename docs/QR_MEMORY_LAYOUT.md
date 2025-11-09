# QR Code Memory Layout & Constraints

**Last Updated**: 2025-11-09
**Status**: DMG V3-L Production

---

## Executive Summary

The QR code library uses **300 bytes of WRAM** on DMG (standard config with debug off), overlaying `wTileMapBackup` (480-byte budget). The URL buffer is limited to **64 bytes (63 chars + null)** as a **WRAM budget trade-off**, not due to QR spec limitations. V3-L QR codes support **77 alphanumeric characters** per ISO/IEC 18004, but the implementation is constrained by Game Boy RAM availability.

---

## Memory Layout (Standard DMG Configuration)

### Complete Buffer Map

```
Offset  Size   Buffer                Purpose
──────────────────────────────────────────────────────────────────
+0      64     wQRURLBuffer          Input URL string (63 chars + null)
+64     70     wQRCodewords          Data (44) + ECC (26) codewords
+134    106    wQRMatrix             29×29 bit matrix (packed MSB-first)
+240    32     wQRRowBuffer          Row buffer for penalty scoring
+272    16     wQRTileBuffer         Streaming tile converter (1 tile)

                 Scratch Variables (9 bytes)
+288    1      wQRBitPosition        Bit packing position (0-7)
+289    1      wQRECCLoopCounter     ECC generation loop counter
+290    1      wQRCharCount          Character count (encoding temp)
+291    1      wQRPairCount          Pair count (encoding temp)
+292    1      wQRCurrentByte        Current codeword byte index
+293    1      wQRByteIndex          Data placement byte index
+294    1      wQRTempRow            Pattern placement row temp
+295    1      wQRTempCol            Pattern placement col temp
+296    1      wQRTempBank           GetModuleAddress bank scratch

                 Version Pointer (3 bytes)
+297    2      wCurrentQRVersionPtr  Version descriptor pointer
+299    1      wCurrentQRVersionBank Version descriptor ROM bank
──────────────────────────────────────────────────────────────────
TOTAL:  300 bytes (standard config, debug off)
```

### Optional Debug Buffer

```
+300    40     wQRDebugCoords              Zigzag trace (20 row/col pairs)

                 Debug Instrumentation (13 bytes)
+340    2      wQRDebugDescriptorPtr       Captured descriptor pointer
+342    1      wQRDebugModuleCount         Module count (early capture)
+343    1      wQRDebugPairCountAfterSet   After GetModuleCount
+344    1      wQRDebugPairCountBeforeCall Before PlaceDataModules
+345    1      wQRDebugPairCountAtEntry    At PlaceDataModules entry
+346    1      wQRDebugInitialColumn       Initial column (early capture)
+347    1      wQRDebugInstrumentationMarker Marker byte ($BE)
+348    1      wQRDebugSequenceMarker      Flow stage (0x01-0x06)
+349    1      wQRDebugFirstCachedCount    e register (first strip)
+350    1      wQRDebugFirstCalcRow        b register (row calculated)
+351    1      wQRDebugFirstLoadedCol      c register (col valid)
+352    1      wQRDebugCounterBeforeCall   Counter before first call
──────────────────────────────────────────────────────────────────
TOTAL:  353 bytes (with QR_ENABLE_DEBUG_BUFFER = 1)
```

**Production builds use 300 bytes** (debug buffer disabled).

---

## WRAM Budget Analysis

### Container: wTileMapBackup UNION

The QR buffers overlay the `wTileMapBackup` buffer using RGBASM UNION directive:

```asm
SECTION "Tilemap", WRAM0
wTileMap:: ds SCREEN_AREA              ; 360 bytes (20×18 tiles)

UNION
wTileMapBackup:: ds SCREEN_AREA        ; 480 bytes (20×24 tiles)
NEXTU
INCLUDE "ram/qr_wram.inc"              ; QR buffers (300 bytes)
ENDU
```

**Available Space**: 480 bytes
**QR Footprint**: 300 bytes
**Headroom**: **180 bytes** (37.5% unused)

### Memory Overlay Strategy

**Constraint**: Game cannot use `wTileMapBackup` during QR generation.

**Why This Works**:
- Tilemap backup is only needed for menu transitions
- QR generation is a modal operation (user waits ~4-5 seconds)
- No menu overlays occur during QR display
- **Zero additional RAM cost** for QR feature

---

## URL Buffer Size Analysis

### Current Configuration

```asm
DEF QR_URL_BUFFER_SIZE EQU 64        ; data/qr/qr_config.asm
```

**Usable Characters**: 63 (leaving 1 byte for null terminator)

### URL Format Breakdown

```
{QR_BASE_URL}{op}/{player_hex}/{payload_hex}\0
```

**Fixed Overhead** (28 characters):
- Base URL: 21 chars (`HTTP://GBQR.US/GAME0`)
- Operation: 1 char (ASCII `0-9`, `A-F`)
- Separator: 1 char (`/`)
- Player ID: 4 chars (2 bytes hex-encoded)
- Separator: 1 char (`/`)
- **Total: 28 characters**

**Payload Capacity**:
- Available: 63 - 28 = **35 characters**
- Hex encoding: 2 chars per byte
- **Max payload: 17 bytes** (17.5 rounded down)

### Example URL (Maximum Length)

```
HTTP://GBQR.US/GAME01/ABCD/0123456789ABCDEF01234567ABCDEF01\0
|─────base_21──────||o|s|pid4|s|────────payload_35_chars───────|
                    1   2  4   7  (28 fixed) + 35 payload = 63 chars
```

---

## QR Code Specification vs. Implementation

### ISO/IEC 18004 Standard

**V3-L (Version 3, Level L error correction):**
- Module size: 29×29
- Total codewords: 70 (44 data + 26 ECC)
- **Alphanumeric capacity: 77 characters**

### Implementation Constraint

**WRAM Budget Limitation:**
- Allocating 77+ bytes for URL buffer would consume more headroom
- Current config leaves 180 bytes for future expansion
- **Trade-off: 63 chars (82% of spec capacity) for balanced RAM usage**

### Why Not Use Full 77 Characters?

| Buffer Size | Payload Bytes | QR Footprint | Headroom | Notes |
|-------------|---------------|--------------|----------|-------|
| **64 bytes** (current) | **17 bytes** | 300 bytes | 180 bytes | Balanced |
| 77 bytes | 24 bytes | 313 bytes | 167 bytes | Matches spec |
| 80 bytes | 25 bytes | 316 bytes | 164 bytes | Round number |
| 48 bytes (minimum) | 9 bytes | 284 bytes | 196 bytes | Minimal RAM |

**Design Decision**: 64 bytes provides sufficient payload capacity for most use cases while maintaining significant headroom for future features.

---

## Configuration Options

### Increasing URL Buffer Size

To support longer URLs, edit `data/qr/qr_config.asm`:

```asm
; Standard config (17-byte payload)
DEF QR_URL_BUFFER_SIZE EQU 64

; Extended config (24-byte payload, matches spec)
DEF QR_URL_BUFFER_SIZE EQU 77

; Maximum config (25-byte payload)
DEF QR_URL_BUFFER_SIZE EQU 80
```

**Constraints**:
1. Must not exceed 480 bytes total QR footprint
2. Must account for all buffers: `64 + 70 + 106 + 32 + 16 + 12 = 300` base
3. Increasing URL buffer increases footprint by `(new_size - 64)` bytes
4. **Max URL buffer: 180 + 64 = 244 bytes** (before exceeding 480-byte budget)

### Decreasing URL Buffer Size

For RAM-constrained games:

```asm
; Minimal config (9-byte payload)
DEF QR_URL_BUFFER_SIZE EQU 48
```

**Savings**: 16 bytes (300 → 284 bytes total)
**Payload capacity**: 48 - 28 - 1 = 19 chars = 9 bytes

---

## Payload Capacity Calculator

```
Available_Chars = QR_URL_BUFFER_SIZE - 1 (null terminator)
Fixed_Overhead  = QR_BASE_URL_LENGTH + 7 (op + separators + player ID)
Payload_Chars   = Available_Chars - Fixed_Overhead
Payload_Bytes   = floor(Payload_Chars / 2)
```

### Examples

| Base URL Length | Buffer Size | Payload Capacity |
|-----------------|-------------|------------------|
| 10 chars | 64 bytes | (63 - 10 - 7) / 2 = **23 bytes** |
| 15 chars | 64 bytes | (63 - 15 - 7) / 2 = **20 bytes** |
| 21 chars (default) | 64 bytes | (63 - 21 - 7) / 2 = **17 bytes** |
| 25 chars | 64 bytes | (63 - 25 - 7) / 2 = **15 bytes** |
| 21 chars | 77 bytes | (76 - 21 - 7) / 2 = **24 bytes** |
| 10 chars | 77 bytes | (76 - 10 - 7) / 2 = **29 bytes** |

**Optimization Strategy**: Use shorter base URLs to maximize payload capacity.

---

## Assembly Code Constraints

### Buffer Overflow Protection

`engine/qr/qr_url.asm` must enforce URL length limits:

```asm
BuildQRURL::
    ; Calculate total URL length before writing
    ; total_len = base_len + 1 (op) + 1 (/) + 4 (player) + 1 (/) + (payload*2)
    ld a, [wQRRowBuffer + 1]  ; payload length in bytes
    sla a                      ; multiply by 2 (hex encoding)
    add a, QR_BASE_URL_LENGTH + 7

    ; Check against buffer limit (63 chars)
    cp QR_URL_BUFFER_SIZE
    jr nc, .bufferOverflow     ; URL too long, return error

    ; Proceed with URL building...
```

### Encoding Validation

`engine/qr/qr_encode.asm` must validate URL length:

```asm
EncodeAlphanumeric::
    ; Check URL length against buffer size
    ld a, [wQRCharCount]
    cp QR_URL_BUFFER_SIZE
    jr nc, .urlTooLong

    ; Check against QR spec limit (77 for V3-L)
    cp 77 + 1
    jr nc, .urlExceedsSpec
```

---

## Error Handling Strategy

### URL Too Long Scenarios

1. **Payload too large**: User tries to encode more data than buffer allows
   - **Solution**: Return carry clear, display error message
   - **User action**: Reduce payload or increase buffer size

2. **Base URL too long**: Configuration error
   - **Solution**: Compile-time assertion in `qr_config.asm`
   - **Build failure**: "Base URL exceeds buffer capacity"

3. **URL exceeds QR spec**: Buffer allows but QR encoder rejects
   - **Solution**: Encoding returns carry clear
   - **User action**: Should never occur with proper config

### Compile-Time Checks

Add to `data/qr/qr_config.asm`:

```asm
; Verify base URL + fixed overhead fits in buffer
IF QR_BASE_URL_LENGTH + 7 >= QR_URL_BUFFER_SIZE
    FAIL "Base URL too long for buffer size"
ENDC

; Verify total QR footprint fits in overlay
IF QR_URL_BUFFER_SIZE + 236 > 480
    FAIL "QR buffers exceed wTileMapBackup (480 bytes)"
ENDC
```

---

## Future Expansion Considerations

### Headroom Allocation (180 bytes available)

Potential uses for remaining space:

1. **Larger URL buffer**: Increase to 77-80 bytes for spec-compliant capacity
2. **Multiple QR buffers**: Support batch generation (limited use case)
3. **Enhanced debugging**: Enable debug buffer (53 bytes: 40 coords + 13 instrumentation) in test builds
4. **CGB color data**: Store palette information (16 bytes)
5. **Version 5 prep**: Begin allocating space for V5 expansion (not DMG-compatible)

### V5/V11 Expansion Path

**NOT compatible with DMG** (requires CGB banked WRAM):

- V5 (37×37): ~791 bytes total (exceeds 480-byte budget)
- V11 (61×61): ~5132 bytes total (requires WRAMX Bank 1)

**Recommendation**: Keep DMG implementation at V3-L with current constraints.

---

## Performance Impact

### Memory Access Patterns

- URL building: Sequential writes (optimal)
- Encoding: Sequential reads (optimal)
- Matrix generation: Random access to wQRMatrix (106 bytes, fast)
- Tile conversion: Sequential reads with streaming (16-byte chunks)

**No performance penalty** from current buffer sizes.

### Cache Considerations

Game Boy has no data cache, so buffer size doesn't affect access speed beyond addressing overhead (negligible).

---

## Debugging Memory Issues

### Common Problems

1. **Buffer overflow**: URL exceeds 63 characters
   - **Symptom**: Corrupted wQRCodewords or wQRMatrix
   - **Fix**: Add length checks in BuildQRURL

2. **Union conflict**: Game uses wTileMapBackup during QR generation
   - **Symptom**: Corrupted QR data or screen glitches
   - **Fix**: Ensure game doesn't call tilemap backup functions

3. **Stack overflow**: Deep call chains during QR generation
   - **Symptom**: Random crashes, corrupted registers
   - **Fix**: Reduce nested calls, use scratch memory instead of stack

### Verification Tools

```bash
# Check memory layout in linker map
make clean && make
grep "wQR" pokered.map

# Verify buffer sizes match config
grep "QR_URL_BUFFER_SIZE" data/qr/qr_config.asm
grep "wQRURLBuffer::" pokered.sym
```

---

## Summary

| Metric | Value | Notes |
|--------|-------|-------|
| **Total RAM** | 300 bytes | Standard DMG config |
| **URL Buffer** | 64 bytes | 63 chars + null |
| **Max URL Length** | 63 characters | WRAM budget constraint |
| **QR Spec Capacity** | 77 characters | ISO/IEC 18004 V3-L |
| **Payload Capacity** | 17 bytes | With 21-char base URL |
| **Available Headroom** | 180 bytes | For future expansion |
| **Overlay Budget** | 480 bytes | wTileMapBackup UNION |

**Design Philosophy**: Balance between payload capacity, RAM efficiency, and future extensibility.

---

## References

- `ram/qr_wram.inc` - Buffer allocation
- `ram/wram.asm` - UNION overlay structure
- `data/qr/qr_config.asm` - Configuration constants
- `engine/qr/qr_url.asm` - URL building implementation
- `engine/qr/qr_encode.asm` - Alphanumeric encoding
- ISO/IEC 18004:2015 - QR Code specification
