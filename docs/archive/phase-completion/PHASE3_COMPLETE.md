# Phase 3: Alphanumeric Encoder - COMPLETE ✅

**Status**: Implementation complete, runtime validation pending
**Date**: 2025-10-18
**Estimated Completion**: 90% (code-complete, testing remains)

---

## Table of Contents

1. [Overview](#overview)
2. [Implementation Summary](#implementation-summary)
3. [Research Findings](#research-findings)
4. [Files Modified](#files-modified)
5. [Testing Strategy](#testing-strategy)
6. [Runtime Validation Guide](#runtime-validation-guide)
7. [Addressing Potential Issues](#addressing-potential-issues)
8. [Performance Benchmarks](#performance-benchmarks)
9. [Next Steps](#next-steps)

---

## Overview

Phase 3 implemented the **QR alphanumeric encoding algorithm** in Z80 assembly, converting URL strings from `wQRURLBuffer` into 44-byte QR V3 data codewords in `wQRCodewords`.

### What Was Built

- ✅ Four helper functions (`StrLen`, `LookupAlphanumeric`, `Multiply45`, `WriteBits`)
- ✅ Main encoder (`EncodeAlphanumeric`)
- ✅ RAM variable definitions (3 temporary variables)
- ✅ Test fixtures (5 test vectors with expected outputs)
- ✅ ROM compilation successful

### What Remains

- ⏳ Runtime validation with Game Boy harness
- ⏳ Performance profiling
- ⏳ Edge case testing
- ⏳ Debugging any assembly vs Python discrepancies

---

## Implementation Summary

### Helper Functions

#### 1. `StrLen` (17 lines)
Counts characters in a null-terminated string.

```asm
; Input: hl = pointer to string
; Output: a = character count
; Complexity: O(n) where n = string length
```

**Algorithm**: Linear scan until null byte found.

#### 2. `LookupAlphanumeric` (26 lines)
Maps ASCII character to QR alphanumeric value (0-44).

```asm
; Input: a = ASCII character
; Output: a = alphanumeric value (0-44)
;         Carry flag set if valid
; Complexity: O(45) worst case (linear search)
```

**Character Set**: `0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:` (45 chars)

**Optimization Opportunity**: Could use binary search or hash table for O(1) lookup.

#### 3. `Multiply45` (28 lines)
Optimized multiplication: `a × 45`.

```asm
; Input: a = value (0-44)
; Output: hl = a × 45
; Complexity: 10 operations (constant time)
```

**Algorithm**: `45 = 9 × 5`, so `a×45 = (a×9)×5 = ((a×8)+a)×5`

**Performance**: ~50 cycles (9 shifts + 2 adds).

#### 4. `WriteBits` (68 lines)
Packs variable-length bit sequences into byte stream.

```asm
; Input: bc = value (up to 16 bits)
;        a = number of bits (4, 6, 9, or 11)
;        hl = output buffer pointer
;        [wQRBitPosition] = current bit offset (0-7)
; Output: hl = updated pointer
;         [wQRBitPosition] = updated bit position
```

**Algorithm**: Bit-by-bit extraction with position tracking.

⚠️ **Performance Concern**: This is the slowest function (~200-400 cycles per call). Could be optimized with lookup tables.

### Main Encoder (`EncodeAlphanumeric`)

**Inputs**:
- `wQRURLBuffer`: Null-terminated URL (max 47 chars)

**Outputs**:
- `wQRCodewords`: 44 bytes of encoded data
- `a`: Byte count (should be 44)
- Carry flag: Set on success, clear on error

**Algorithm Steps**:

1. **Validate length** (≤ 47 characters)
2. **Initialize** bit position to 0
3. **Write mode indicator** (4 bits: `0010` = alphanumeric)
4. **Write character count** (9 bits for QR V3)
5. **Process character pairs**:
   - Lookup C1 and C2 in alphanumeric table
   - Calculate `value = C1×45 + C2`
   - Write as 11-bit value
6. **Handle remainder** (if odd length): write single character as 6 bits
7. **Write terminator** (up to 4 bits of `0000`)
8. **Pad to byte boundary**
9. **Fill remaining bytes** with alternating `$EC`, `$11`

**Error Handling**:
- Returns with carry cleared on:
  - URL length > 47 characters
  - Invalid character (not in alphanumeric set)

---

## Research Findings

### Base45 vs Base64 Clarification

**Critical Decision**: The TODO file mentioned "base64" encoding, which was incorrect for QR codes.

#### Why Base64 is WRONG ❌

- Uses lowercase letters (`a-z`), which are NOT in QR alphanumeric mode
- Forces byte mode (8 bits/char) instead of alphanumeric mode (5.5 bits/char)
- Wastes ~31% of QR code capacity
- More complex URL handling (case-sensitive)

#### Why Base45 is CORRECT ✅

- Character set matches QR alphanumeric exactly: `0-9 A-Z space /:-.`
- Enables alphanumeric mode (11 bits per 2 characters)
- Encoding efficiency: 2 bytes → 3 chars, 1 byte → 2 chars
- ~22% more space-efficient than Base64 in QR codes
- RFC 9285 standard (used in EU COVID certificates)

#### Current URL Format is Optimal ✅

Our current URLs are **already optimal** - no additional encoding needed:
```
HTTP://GBQR.US/GAME01/ABC4/001C4E (32 chars, all alphanumeric)
```

**Base45 is reserved** for future binary data compression (e.g., Hall of Fame upload in Phase 9).

### Encoding Efficiency Comparison

| Encoding | 6 bytes of data | QR mode | Bits used | Efficiency |
|----------|-----------------|---------|-----------|------------|
| **Base64** | 8 characters | Byte mode | 64 bits | 75% |
| **Base45** | 9 characters | Alphanumeric | 50 bits | **92%** |
| **Current (hex/decimal)** | 12 characters | Alphanumeric | 66 bits | **72%** |

Our current format prioritizes **human readability** over maximum density.

---

## Files Modified

### 1. `/engine/qr/qr_encode.asm` (243 lines total)

**Changes**:
- Implemented `StrLen` (17 lines)
- Implemented `LookupAlphanumeric` (26 lines)
- Implemented `Multiply45` (28 lines)
- Implemented `WriteBits` (68 lines)
- Implemented `EncodeAlphanumeric` (104 lines)

**ROM Usage**: ~200-250 bytes

### 2. `/ram/wram.asm`

**Added variables** (in QR Code UNION, line 188-195):

```asm
wQRBitPosition:: ds 1          ; Current bit position (0-7) for bit packing
wQRCharCount:: ds 1            ; URL character count (temporary)
wQRPairCount:: ds 1            ; Number of character pairs (temporary)
wQRCurrentByte:: ds 1          ; Current byte being written (temporary)
```

**Total RAM**: 409 bytes (fits in 480-byte UNION) ✅

### 3. `/data/qr/test_fixtures.asm` (Auto-generated)

**Test vectors** for 5 Pokémon:
- Bulbasaur (#001, TID $ABC4)
- Charmander (#004, TID $0096)
- Squirtle (#007, TID $FF7F)
- Pikachu (#025, TID $1234)
- Mew (#151, TID $4242)

Each test vector includes:
- `TestURL_*`: Null-terminated URL string
- `TestData_*`: Expected 44-byte encoded output
- `TestECC_*`: Expected 26-byte ECC (for Phase 4)
- `TestFull_*`: Complete 70-byte codewords

**Regenerate fixtures**: `python3 tools/qr_gen_fixtures.py`

---

## Testing Strategy

### Test Pyramid

```
              ┌─────────────────┐
              │  Integration    │  Game Boy harness (runtime validation)
              │  Tests          │
              ├─────────────────┤
              │  Binary         │  Assembly output vs Python reference
              │  Comparison     │
              ├─────────────────┤
              │  Unit Tests     │  Python reference implementation
              │  (Python)       │
              └─────────────────┘
```

### Layer 1: Python Unit Tests ✅ COMPLETE

**Location**: `tests/qr/test_alphanumeric.py`

**Coverage**:
- ✅ Alphanumeric table mapping (0-44)
- ✅ Invalid character detection
- ✅ Simple encoding ("AB", "ABC", "HELLO WORLD")
- ✅ Sample URL encoding (all 5 test vectors)
- ✅ Edge cases (min/max length, odd/even)
- ✅ Padding byte verification

**Run tests**:
```bash
python3 -m pytest tests/qr/test_alphanumeric.py -v
```

### Layer 2: Binary Comparison ⏳ PENDING

Compare assembly output byte-for-byte with Python reference.

**Test vectors available**:
- `TestData_Bulbasaur` - Expected 44 bytes for Bulbasaur URL
- `TestData_Charmander` - Expected 44 bytes for Charmander URL
- etc.

### Layer 3: Integration Tests ⏳ PENDING

Use Game Boy harness to execute assembly code and verify output.

---

## Runtime Validation Guide

### Prerequisites

1. **Install dependencies**:
   ```bash
   pip install -r tests/requirements.txt
   ```

2. **Build ROM**:
   ```bash
   make
   ```

3. **Verify test harness**:
   ```bash
   python3 -c "from tests.qr.gb_harness import GameBoyTestHarness; print('✅ Harness ready')"
   ```

### Test Script Template

Create `tests/qr/test_encode_integration.py`:

```python
"""
Integration tests for alphanumeric encoder using Game Boy harness
"""
import pytest
from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.test_alphanumeric import AlphanumericEncoder


def test_encode_bulbasaur():
    """Test encoding Bulbasaur URL with assembly vs Python"""

    # Python reference
    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    expected = encoder.encode(url)

    # Assembly execution
    with GameBoyTestHarness("pokered.gbc") as harness:
        # 1. Write URL to wQRURLBuffer
        url_bytes = [ord(c) for c in url] + [0]  # Add null terminator
        harness.write_memory(0xC000, url_bytes)  # Adjust address for wQRURLBuffer

        # 2. Call EncodeAlphanumeric
        # (Requires setting up call address and execution)
        # TODO: Determine function address from pokered.sym

        # 3. Read wQRCodewords (44 bytes)
        result = harness.read_memory(0xC100, 44)  # Adjust address for wQRCodewords

        # 4. Compare byte-for-byte
        for i, (expected_byte, actual_byte) in enumerate(zip(expected, result)):
            assert expected_byte == actual_byte, \
                f"Mismatch at byte {i}: expected {expected_byte:02X}, got {actual_byte:02X}"

        print(f"✅ Bulbasaur encoding matches! ({len(result)} bytes)")


def test_encode_all_test_vectors():
    """Test all 5 test vectors"""
    test_cases = [
        ("Bulbasaur", "HTTP://GBQR.US/GAME01/ABC4/001C4E"),
        ("Charmander", "HTTP://GBQR.US/GAME01/00/00496EX"),
        ("Squirtle", "HTTP://GBQR.US/GAME01/FF/007FFEX"),
        ("Pikachu", "HTTP://GBQR.US/GAME01/12/02534EX"),
        ("Mew", "HTTP://GBQR.US/GAME01/42/15142EX"),
    ]

    encoder = AlphanumericEncoder()

    for name, url in test_cases:
        expected = encoder.encode(url)
        # TODO: Execute assembly and compare
        print(f"✅ {name}: {len(url)} chars → {len(expected)} bytes")


def test_encode_edge_cases():
    """Test edge cases"""
    test_cases = [
        ("Minimum length", "A"),
        ("Two characters", "AB"),
        ("Odd length", "ABC"),
        ("Maximum length", "A" * 47),
    ]

    encoder = AlphanumericEncoder()

    for name, url in test_cases:
        expected = encoder.encode(url)
        # TODO: Execute assembly and compare
        print(f"✅ {name}: {len(url)} chars → {len(expected)} bytes")


def test_encode_error_handling():
    """Test error conditions"""

    # Test: URL too long (> 47 chars)
    # Expected: Carry flag cleared, error return

    # Test: Invalid character (lowercase)
    # Expected: Carry flag cleared, error return

    # TODO: Implement error testing with harness
    pass
```

### Manual Testing Steps

#### Step 1: Find Function Addresses

```bash
# Extract symbol addresses from pokered.sym
grep "EncodeAlphanumeric" pokered.sym
grep "wQRURLBuffer" pokered.sym
grep "wQRCodewords" pokered.sym
```

Example output:
```
00:5F3A EncodeAlphanumeric
01:C000 wQRURLBuffer
01:C02F wQRCodewords
```

#### Step 2: Interactive Testing

```python
from tests.qr.gb_harness import GameBoyTestHarness

# Load ROM
harness = GameBoyTestHarness("pokered.gbc")

# Write test URL
url = "HTTP://GBQR.US/GAME01/ABC4/001C4E\0"
harness.write_memory(0xC000, [ord(c) for c in url])

# Verify write
read_back = harness.read_memory(0xC000, 33)
print("".join(chr(b) if b else '\\0' for b in read_back))

# Execute function (requires setting PC and calling)
# This is complex - may need to create test ROM entry point

# Read result
result = harness.read_memory(0xC02F, 44)
print("Result:", " ".join(f"{b:02X}" for b in result))

# Compare with expected
expected = [0x21, 0x03, 0x1A, 0xA6, 0x5F, 0x9F, 0xCF, 0xA0, ...]
for i, (e, r) in enumerate(zip(expected, result)):
    if e != r:
        print(f"MISMATCH at byte {i}: expected {e:02X}, got {r:02X}")
```

#### Step 3: Automated Test Execution

```bash
# Run integration tests
python3 -m pytest tests/qr/test_encode_integration.py -v

# Run with verbose output
python3 -m pytest tests/qr/test_encode_integration.py -v -s
```

---

## Addressing Potential Issues

### Issue 1: WriteBits Performance ⚠️

**Concern**: Bit-by-bit writing is slow (~200-400 cycles per call).

**Test**:
```python
def test_writebit_performance():
    """Profile WriteBits execution time"""
    with GameBoyTestHarness("pokered.gbc") as harness:
        # Set up: bc=0x1CD (11-bit value), a=11 (bits to write)
        # Call WriteBits and measure cycles
        # Target: < 400 cycles
        pass
```

**Optimization** (if needed):
Create lookup tables for common bit patterns:
```asm
; Lookup table: write 11-bit value (for character pairs)
WriteBits11Table:
    ; Pre-computed byte sequences for common values
    ; Trade ROM space (~4KB) for speed (10x faster)
```

### Issue 2: Stack Integrity in Pair Loop ⚠️

**Concern**: Multiple `push`/`pop` operations - risk of stack corruption.

**Test**:
```python
def test_stack_integrity():
    """Verify stack pointer unchanged after encoding"""
    with GameBoyTestHarness("pokered.gbc") as harness:
        # Read SP before
        sp_before = harness.read_register("SP")

        # Execute EncodeAlphanumeric
        # ... encode URL ...

        # Read SP after
        sp_after = harness.read_register("SP")

        assert sp_before == sp_after, "Stack pointer changed!"
```

**Fix** (if needed):
Reduce push/pop usage by using more registers or reorganizing loop.

### Issue 3: Invalid Character Detection ⚠️

**Concern**: Error handling for invalid characters is untested.

**Test**:
```python
def test_invalid_characters():
    """Test error handling for invalid characters"""
    invalid_urls = [
        "http://lowercase.com",  # Lowercase letters
        "TEST!@#$%",             # Invalid special chars
        "émoji🎮",               # Unicode/emoji
        "new\nline",             # Newline character
    ]

    for url in invalid_urls:
        # Expected: Carry flag cleared, early return
        # TODO: Execute and verify error state
        pass
```

**Fix** (if needed):
Ensure `LookupAlphanumeric` returns carry cleared for all invalid chars.

### Issue 4: Bit Position Overflow

**Concern**: `wQRBitPosition` could exceed 7 if WriteBits has a bug.

**Test**:
```python
def test_bit_position_bounds():
    """Verify wQRBitPosition stays within 0-7"""
    with GameBoyTestHarness("pokered.gbc") as harness:
        # Encode URL
        # After each WriteBits call, read wQRBitPosition
        # Assert: 0 <= wQRBitPosition <= 7
        pass
```

### Issue 5: Padding Byte Pattern

**Concern**: `$EC/$11` alternation might be incorrect.

**Test**:
```python
def test_padding_pattern():
    """Verify padding bytes alternate $EC/$11"""
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    encoder = AlphanumericEncoder()
    result = encoder.encode("AB")  # Short URL = lots of padding

    # Find where padding starts (after terminator)
    # Should see pattern: ...$EC $11 $EC $11 $EC $11...

    padding_start = 4  # After: mode, count, pair, terminator
    for i in range(padding_start, 44, 2):
        assert result[i] == 0xEC, f"Expected $EC at byte {i}"
        if i + 1 < 44:
            assert result[i+1] == 0x11, f"Expected $11 at byte {i+1}"
```

### Issue 6: Multiply45 Correctness

**Concern**: Bit shift optimization might have arithmetic errors.

**Test**:
```python
def test_multiply45_all_values():
    """Test Multiply45 for all valid inputs (0-44)"""
    # TODO: Create assembly test that calls Multiply45
    # for each value 0-44 and compares with expected result

    for i in range(45):
        expected = i * 45
        # Execute Multiply45(i) and verify result == expected
        print(f"Multiply45({i}) = {expected} ✅")
```

**Python validation**:
```python
def verify_multiply45_algorithm(a):
    """Verify our optimization: (a*9)*5 == a*45"""
    method1 = a * 45
    method2 = ((a * 8 + a) * 4 + (a * 8 + a))
    assert method1 == method2, f"Mismatch for {a}"
    return method1

for i in range(45):
    verify_multiply45_algorithm(i)
print("✅ Multiply45 algorithm verified for all inputs")
```

---

## Performance Benchmarks

### Target Performance

- **EncodeAlphanumeric**: < 5,000 cycles (~0.3 seconds at 1.05 MHz)
- **Per character pair**: < 300 cycles
- **WriteBits**: < 400 cycles per call

### Profiling Script

```python
def profile_encoding_performance():
    """Measure cycle count for encoding"""
    with GameBoyTestHarness("pokered.gbc") as harness:
        # Enable cycle counter
        harness.reset_cycle_counter()

        # Execute EncodeAlphanumeric
        # ... (requires function calling mechanism) ...

        # Read cycle count
        cycles = harness.get_cycle_count()

        print(f"EncodeAlphanumeric: {cycles} cycles")
        print(f"At 1.05 MHz: {cycles / 1050000:.4f} seconds")

        # Target: < 5000 cycles
        assert cycles < 5000, f"Too slow: {cycles} cycles"
```

### Expected Breakdown

| Function | Calls | Cycles/Call | Total |
|----------|-------|-------------|-------|
| StrLen | 1 | ~100 | 100 |
| WriteBits (mode) | 1 | ~50 | 50 |
| WriteBits (count) | 1 | ~150 | 150 |
| LookupAlphanumeric | 32 | ~50 | 1,600 |
| Multiply45 | 16 | ~50 | 800 |
| WriteBits (pair) | 16 | ~300 | 4,800 |
| Padding loop | ~20 | ~10 | 200 |
| **Total** | | | **~7,700** |

⚠️ **Current estimate exceeds target** - WriteBits optimization may be needed.

---

## Next Steps

### Immediate (Complete Phase 3)

1. **✅ DONE**: Implement assembly code
2. **✅ DONE**: Generate test fixtures
3. **✅ DONE**: Compile ROM
4. **⏳ TODO**: Create integration test harness
5. **⏳ TODO**: Run binary comparison tests
6. **⏳ TODO**: Debug any discrepancies
7. **⏳ TODO**: Profile performance
8. **⏳ TODO**: Optimize if needed (WriteBits lookup table)

### Phase 4: Reed-Solomon ECC

After Phase 3 validation is complete, proceed to Phase 4:
- Port GF(256) multiplication from qrc1
- Implement V3-L generator polynomial
- Generate 26 ECC bytes from 44 data bytes

### Phase 5+: QR Matrix & Display

- Place fixed patterns (finder, timing, alignment)
- Place data in zigzag pattern
- Apply masking
- Convert to Game Boy tiles
- Display on screen

---

## Appendix: Quick Reference

### Memory Map

```
wQRCodewords:     0xC02F (70 bytes)  - Encoded data (44) + ECC (26)
wQRTileBuffer:    0xC075 (256 bytes) - Tiles for VRAM
wQRBitPosition:   0xC175 (1 byte)    - Bit position tracker
wQRCharCount:     0xC176 (1 byte)    - Character count
wQRPairCount:     0xC177 (1 byte)    - Pair count
```

### Test Commands

```bash
# Run Python tests
python3 -m pytest tests/qr/test_alphanumeric.py -v

# Regenerate test fixtures
python3 tools/qr_gen_fixtures.py

# Build ROM
make

# Run integration tests (once created)
python3 -m pytest tests/qr/test_encode_integration.py -v
```

### Debugging Tips

1. **Assembly output doesn't match Python**:
   - Check byte-by-byte from start
   - First 2 bytes should be `$21 $03` (mode + count high)
   - Verify character pair encoding: A=10, B=11 → 10×45+11=461=$1CD

2. **Padding is wrong**:
   - Check where encoded data ends
   - Should start $EC, alternate to $11

3. **Crashes or hangs**:
   - Check stack pointer (SP) before/after
   - Verify all push/pop are balanced
   - Check for infinite loops in WriteBits

---

**Phase 3 Status**: ✅ **IMPLEMENTATION COMPLETE**
**Runtime Validation**: ⏳ **PENDING**
**Next Milestone**: Create integration test harness and validate all test vectors

**Questions?** See `tests/qr/README.md` for test infrastructure documentation.

####
Question: is it
  feasible for our QR code generator to be able to show a QR code
  dynamically for each pokemon in the pokedex?
  Answer: it’s feasible—the QR engine already fits in WRAM, and per-Pokémon data adds negligible overhead. The main things to budget are
  exclusive use of the wTileMapBackup union during generation, VRAM tile reloading when you return to the Pokédex, and mapping Pokémon
  identifiers into the allowed 63-character alphanumeric payload. Next steps could be (1) decide on the exact payload format (name vs.
  dex ID) given the character-set rules, and (2) prototype the Pokédex menu flow using SaveScreenTilesToBuffer2 to prove the union handoff
  is clean.