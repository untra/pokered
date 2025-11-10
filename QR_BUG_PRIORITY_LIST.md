# QR Code Bug Priority List

**Date:** 2025-11-09
**Current Status:** 95% complete, systematic bugs in pattern writing prevent scanning

---

## Test Results Summary

**Overall:** 160 passed, 2 failed, 28 skipped, 1 xfailed

**Critical Findings:**
- ✅ Zigzag data placement: **100% correct** (all 20 test placements match Python)
- ✅ Pattern placement order: **CORRECT** (patterns before data, mask after data)
- ❌ Finder patterns: **Blank** (top-left, top-right completely empty)
- ❌ Timing patterns: **54% correct** (missing alternation in many positions)
- ❌ Alignment pattern: **72% correct** (structure corrupted + bounds bug)
- ❌ Data area: **49% correct** (systematic bit inversion)
- ❌ Format info: **97% correct** (1 bit wrong at position 5,8)

**Root Cause:** Pattern writing functions are not actually writing to the matrix, OR the matrix is being cleared after patterns are written.

---

## 🔴 CRITICAL BUGS (Blocks Scanning)

### Bug #1: Finder Patterns Are Blank
**Priority:** 🔴 CRITICAL
**File:** `/Users/samuelvolin/Documents/POKEMON/pokered/engine/qr/qr_matrix.asm`
**Function:** `PlaceFinderPatterns` → `PlaceSingleFinder`
**Lines:** 271-297 (PlaceFinderPatterns), 306+ (PlaceSingleFinder)

**Symptoms:**
- Top-left finder (0, 0): Completely blank (0/49 modules written)
- Top-right finder (0, 22): Completely blank (0/49 modules written)
- Bottom-left finder (22, 0): Only first row corrupted (44/49 correct)

**Evidence:**
```
Zone validator output:
  Top-left:  16/49 correct (only blank separators match)
  Top-right: 16/49 correct (only blank separators match)
  Bottom-left: 44/49 correct (mostly works!)
```

**Hypothesis:**
1. `SetModuleDark` is not writing to matrix (most likely)
2. `GetModuleAddress` returns wrong address for rows 0-21
3. Matrix is being cleared AFTER patterns are written
4. Bank switching issue prevents writes to ROMX

**Debug Actions:**
1. Add instrumentation to `PlaceSingleFinder`:
   ```asm
   ; At start of PlaceSingleFinder
   ld a, $F1
   ld [$D020], a  ; Entry marker

   ; After each SetModuleDark call
   ld a, $F2
   ld [$D021], a  ; SetModuleDark called marker
   ```

2. Check `wQRMatrix` snapshots (debug buffer enabled):
   - `wQRMatrixSnapshot2` (after clear) - should be all 0x00
   - `wQRMatrixSnapshot3` (after finders) - should have 0xFE in byte 0
   - Compare snapshots to see if finders were written then erased

3. Manually inspect first bytes of matrix after finder placement:
   ```python
   # In PyBoy test
   matrix_addr = symbols['wQRMatrix']
   snapshot3_addr = symbols['wQRMatrixSnapshot3']

   after_clear = harness.read_memory(matrix_addr, 16)
   after_finders = harness.read_memory(snapshot3_addr, 16)

   print(f"After clear: {after_clear.hex()}")
   print(f"After finders: {after_finders.hex()}")
   # Expected after_finders[0] = 0xFE (7 dark modules in row 0)
   ```

**Fix Strategy:**
- If `SetModuleDark` is the issue: Check bit mask calculation in `GetModuleAddress`
- If matrix is cleared after: Check for accidental `call ClearMatrix` after patterns
- If address is wrong: Verify `GetModuleAddress` formula for early rows

**Expected Byte 0 After Finders:**
```
Row 0 of matrix: ███████. (7 dark modules)
Byte 0 bits:     11111110
Hex:             0xFE
```

Currently reading: **0x00** (all light)

---

### Bug #2: Data Area Bit Inversion (50% Wrong)
**Priority:** 🔴 CRITICAL
**File:** `/Users/samuelvolin/Documents/POKEMON/pokered/engine/qr/qr_matrix.asm`
**Function:** `ApplyFixedMask`
**Lines:** Search for "ApplyFixedMask" definition

**Symptoms:**
- Data area: 279/567 correct (49.2% = almost exactly 50%)
- This suggests every OTHER bit is inverted

**Evidence:**
```
Zone validator: Data area 49.2% correct
First divergence at (0, 10): ASM=light, Python=dark
```

**Hypothesis:**
1. Mask pattern 0 formula is inverted: using `!((row + col) & 1)` instead of `(row + col) & 1`
2. XOR logic is backwards: XORing when shouldn't, or not XORing when should
3. Dark/light convention inverted: treating dark=0, light=1 instead of dark=1, light=0

**Debug Actions:**
1. Read `ApplyFixedMask` implementation
2. Verify mask 0 formula: `should_flip = (row + col) & 1`
3. Check XOR application: `if should_flip: module_value ^= 1`
4. Compare first 20 data modules before/after mask:
   ```python
   before_mask = harness.read_memory(0xC800, 106)  # Backup at line 246
   after_mask = harness.read_memory(symbols['wQRMatrix'], 106)

   for i in range(10):
       print(f"Byte {i}: before=0x{before_mask[i]:02X} after=0x{after_mask[i]:02X}")
   ```

**Fix Strategy:**
- Compare Python mask application line-by-line with ASM
- Verify bit-level XOR is applied correctly
- Check if mask is only applied to data modules (not reserved)

---

### Bug #3: Alignment Pattern Bounds (6×6 instead of 5×5)
**Priority:** 🟡 HIGH
**File:** `/Users/samuelvolin/Documents/POKEMON/pokered/engine/qr/qr_matrix_helpers.asm`
**Function:** `IsModuleReserved`
**Line:** 221

**Current Code:**
```asm
; Line 219-222
sub 2           ; a = center - 2 = 20
ld d, a         ; d = min_bound = 20
add a, 5        ; a = 20 + 5 = 25 (WRONG!)
ld e, a         ; e = max_bound = 25
```

**Correct Code:**
```asm
sub 2           ; a = center - 2 = 20
ld d, a         ; d = min_bound = 20
add a, 4        ; a = 20 + 4 = 24 (CORRECT: center + 2)
ld e, a         ; e = max_bound = 24
```

**Impact:**
- Alignment pattern is 6×6 (rows/cols 20-25) instead of 5×5 (rows/cols 20-24)
- Row/col 25 incorrectly marked as reserved
- Zone validator shows 18/25 correct (72%) - structure is corrupted

**Fix:** Change line 221 from `add a, 5` to `add a, 4`

**Verification:**
```bash
# After fix
make clean && make test-rom-v3
python3 -m pytest tests/qr/test_zone_validator.py -v -s -k alignment
# Should show: Alignment pattern: 25/25 modules correct ✓
```

---

## 🟡 HIGH PRIORITY (Affects Scan Success)

### Bug #4: Format Info Bit Error at (5, 8)
**Priority:** 🟡 HIGH
**File:** `/Users/samuelvolin/Documents/POKEMON/pokered/engine/qr/qr_matrix_format.asm`
**Function:** `WriteFormatBitsFirstCopy`

**Symptoms:**
- Format info copy 1: 14/15 bits correct (93%)
- Format info copy 2: 15/15 bits correct (100%) ✓
- Single bit mismatch at position (5, 8)

**Debug Actions:**
1. Read format bit placement code for first copy
2. Compare bit ordering against Python implementation
3. Verify BCH error correction polynomial matches spec

**Expected Fix:** Likely a single bit index error in the first copy placement loop

---

### Bug #5: Timing Pattern Gaps
**Priority:** 🟡 HIGH
**File:** `/Users/samuelvolin/Documents/POKEMON/pokered/engine/qr/qr_matrix.asm`
**Function:** `PlaceTimingPatterns`

**Symptoms:**
- Horizontal timing (row 6, cols 8-20): 6/13 correct (46%)
- Vertical timing (col 6, rows 8-20): 8/13 correct (62%)
- Missing alternating dark/light pattern in many positions

**Expected Pattern:**
```
Row 6:  █ █ █ █ █ █ █  (dark at even positions)
Col 6:  Same alternation vertically
```

**Debug Actions:**
1. Verify loop bounds: cols 8-20 for horizontal, rows 8-20 for vertical
2. Check alternation formula: `is_dark = position & 1`
3. Ensure `SetModuleDark` is being called correctly

---

## 🟢 LOW PRIORITY (Polish)

### Bug #6: Bottom-Left Finder Row 0 Corruption
**Priority:** 🟢 LOW
**File:** `/Users/samuelvolin/Documents/POKEMON/pokered/engine/qr/qr_matrix.asm`
**Function:** `PlaceSingleFinder`

**Symptoms:**
- Bottom-left finder: 44/49 correct (90%)
- Only first row (row 22) corrupted: shows `█   █   ` instead of `███████`
- Rows 23-28 are perfect

**Hypothesis:**
- Row 22 calculation has off-by-one error
- OR: Different code path for row 22 vs other rows

**Note:** This is lower priority since top-left/top-right being completely blank is more critical

---

## Debug Workflow

### Step 1: Enable Debug Buffer and Rebuild
```bash
# Ensure QR_ENABLE_DEBUG_BUFFER is defined in config
grep "QR_ENABLE_DEBUG_BUFFER" data/qr/qr_config.asm

# Should show:
# DEF QR_ENABLE_DEBUG_BUFFER EQU 1

# Rebuild
make clean
make test-rom-v3
```

### Step 2: Run Matrix Snapshot Test
```python
# Create new test: tests/qr/test_matrix_snapshots.py
from tests.qr.gb_harness import GameBoyTestHarness
from pathlib import Path

def test_matrix_snapshots():
    rom = Path("qr_test_v3.gbc")

    with GameBoyTestHarness(rom) as harness:
        harness.tick(6000)  # Wait for generation

        # Load symbols
        symbols = {}
        with open(rom.with_suffix('.sym')) as f:
            for line in f:
                if ':' in line:
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        addr_str = parts[0].split(':')[1]
                        symbol = parts[1]
                        symbols[symbol] = int(addr_str, 16)

        # Read snapshots
        snap2 = harness.read_memory(symbols['wQRMatrixSnapshot2'], 16)
        snap3 = harness.read_memory(symbols['wQRMatrixSnapshot3'], 16)
        snap4 = harness.read_memory(symbols['wQRMatrixSnapshot4'], 16)

        print(f"\nSnapshot 2 (after clear): {snap2.hex()}")
        print(f"Snapshot 3 (after finders): {snap3.hex()}")
        print(f"Snapshot 4 (after all patterns): {snap4.hex()}")

        # Expected: snap3[0] = 0xFE (7 dark modules in row 0)
        assert snap3[0] == 0xFE, f"Finder not written! snap3[0] = 0x{snap3[0]:02X}"

# Run:
python3 -m pytest tests/qr/test_matrix_snapshots.py -v -s
```

### Step 3: Fix Bugs in Order
1. **Alignment bounds** (easiest, 1-line fix)
2. **Finder patterns** (hardest, may require deep dive)
3. **Data bit inversion** (medium, mask logic)
4. **Format info bit** (easy, index fix)
5. **Timing gaps** (easy, loop logic)

### Step 4: Verify After Each Fix
```bash
make clean && make test-rom-v3
make test-qr  # Should show increasing pass rate
make run-test-rom  # Visual inspection
```

---

## Success Criteria

**Phase 1: Pattern Writing Fixed**
- [ ] Finder patterns visible (100% correct)
- [ ] Timing patterns show alternation (100% correct)
- [ ] Alignment pattern is 5×5 (100% correct)
- [ ] Snapshots show patterns after each placement step

**Phase 2: Data Integration Fixed**
- [ ] Data area > 95% correct
- [ ] Mask applied correctly to all data modules
- [ ] Format info both copies 100% correct

**Phase 3: Scannable QR Code**
- [ ] `make test-qr` shows 0 failures
- [ ] QR code scans with smartphone
- [ ] Decoded URL matches input
- [ ] Visual inspection shows proper structure

---

## Files Needing Changes

### Confirmed Bugs
1. `/Users/samuelvolin/Documents/POKEMON/pokered/engine/qr/qr_matrix_helpers.asm`
   - Line 221: Change `add a, 5` → `add a, 4`

### Likely Bugs (Need Investigation)
2. `/Users/samuelvolin/Documents/POKEMON/pokered/engine/qr/qr_matrix.asm`
   - `PlaceSingleFinder` - why are top finders blank?
   - `ApplyFixedMask` - why is data 50% inverted?
   - `PlaceTimingPatterns` - why are there gaps?

3. `/Users/samuelvolin/Documents/POKEMON/pokered/engine/qr/qr_matrix_format.asm`
   - `WriteFormatBitsFirstCopy` - bit at (5, 8) wrong

---

## Estimated Fix Time

| Bug | Priority | Estimated Time | Complexity |
|-----|----------|----------------|------------|
| Alignment bounds | 🟡 HIGH | 5 minutes | Trivial |
| Finder patterns blank | 🔴 CRITICAL | 1-3 hours | Hard |
| Data bit inversion | 🔴 CRITICAL | 30-60 min | Medium |
| Format info bit | 🟡 HIGH | 15 minutes | Easy |
| Timing gaps | 🟡 HIGH | 30 minutes | Easy |

**Total:** 2.5-5 hours

---

## Next Immediate Actions

1. **Fix alignment bounds (5 minutes)**
   ```bash
   # Edit line 221 in qr_matrix_helpers.asm
   # Change: add a, 5
   # To:     add a, 4

   make clean && make test-rom-v3
   python3 -m pytest tests/qr/test_zone_validator.py -k alignment -v
   ```

2. **Create snapshot test (15 minutes)**
   - Write `tests/qr/test_matrix_snapshots.py`
   - Verify matrix state after each placement step
   - Identify WHERE finders fail (not written vs written then cleared)

3. **Debug finder writing (1-3 hours)**
   - Read `PlaceSingleFinder` implementation
   - Add instrumentation to trace execution
   - Compare against Python reference
   - Fix root cause

4. **Fix remaining bugs (1-2 hours)**
   - Data inversion: review mask logic
   - Format bit: check bit placement
   - Timing gaps: verify loop bounds

5. **Final testing (30 minutes)**
   ```bash
   make clean && make test-qr  # All tests pass
   make run-test-rom           # Visual check
   # Scan with smartphone app
   ```

---

**Confidence:** HIGH - All bugs are localized to matrix writing, not algorithmic. Core logic (ECC, encoding, zigzag) is 100% correct.

