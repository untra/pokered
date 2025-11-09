# Zigzag Traversal Debugging Guide

**Status:** Instrumentation complete, initialization verified ✅, but placement coordinates are incorrect ❌
**Last Updated:** 2025-11-09
**Priority:** HIGH - Blocking QR code scanning

---

## Executive Summary

The QR matrix data placement zigzag traversal produces **completely incorrect coordinates**. Initialization is perfect (module count, starting position, cached values all correct), but the actual placement loop generates coordinates that don't match the Python reference implementation.

**Expected first placement:** `(28, 28)`
**Actual first placement:** `(18, 2)` ❌

**All 20 test placements are wrong.** The pattern suggests a fundamental algorithmic issue, not just an off-by-one error.

---

## Known Working ✅

These components have been **verified correct** via instrumentation:

1. **Initialization (engine/qr/qr_matrix.asm:130-187)**
   - `LoadCurrentVersion` sets descriptor pointer correctly: `0x50E7` ✅
   - `GetModuleCount` returns 29 modules ✅
   - `wQRPairCount` correctly set to 29 ✅
   - Instrumentation buffer fully functional (all 13 bytes) ✅

2. **PlaceDataModules Entry (engine/qr/qr_matrix_data.asm:1-50)**
   - Entry marker `$01` written ✅
   - Module count cached in `e = 29` ✅
   - Initial column calculated: `c = 28` ✅
   - Sequence tracking reaches stage `0x06` (first call instrumented) ✅

3. **First try_place_bit Call Setup (lines 179-194)**
   - Register `b` (row): `28` ✅
   - Register `c` (col): `28` ✅
   - Register `d` (iter index): `0` ✅
   - Register `e` (cached count): `29` ✅

**Conclusion:** The bug is NOT in initialization. It's in the **placement loop itself**.

---

## Known Broken ❌

### Symptom: Coordinates Completely Wrong

| Placement | Python Expected | ASM Actual | Error |
|-----------|----------------|------------|-------|
| 0 | (28, 28) | (18, 2) | -10 rows, -26 cols |
| 1 | (28, 27) | (17, 3) | -11 rows, -24 cols |
| 2 | (27, 28) | (17, 2) | -10 rows, -26 cols |
| 3 | (27, 27) | (16, 3) | -11 rows, -24 cols |
| ... | ... | ... | ... |
| 19 | (19, 27) | (9, 1) | -10 rows, -26 cols |

**Pattern Analysis:**
- Row offset: ~10 rows too low
- Column offset: ~26 columns too low
- ASM rows decrement correctly (18→17→17→16...)
- ASM columns alternate correctly (2↔3, 2↔3...)
- **Shape of zigzag is correct, but starting position is wrong!**

---

## Root Cause Hypothesis

The zigzag **direction and alternation logic works**, but the **initial coordinates or offset calculation is broken**.

### Theory 1: Column Calculation Error
The initial column is reported as `28` in instrumentation, but actual placements start at column `2`. This suggests:
- The column might be getting corrupted between initialization and first placement
- OR the column calculation uses a different formula than expected
- OR there's a register clobber before the first placement

### Theory 2: Row Calculation Error
First row should be `28`, but actual is `18`. Difference = 10.
- Could be related to timing column (column 6) offset?
- Or direction calculation is inverted?

### Theory 3: Register Corruption
Between instrumentation capture and actual `try_place_bit` call, registers might be getting overwritten.

---

## Code Sections to Investigate

### Primary Suspect: engine/qr/qr_matrix_data.asm

#### Lines 51-75: .start_strip (Column Pair Initialization)
```asm
.start_strip:
    ; Decrement column by 2 (move to next column pair)
    dec c
    dec c

    ; Skip timing column (column 6)
    ld a, c
    cp 6
    jr nz, .skip_timing_column_check
    dec c  ; <-- SUSPICIOUS: Does this happen every strip?
```

**Questions:**
1. Is the timing column check happening when it shouldn't?
2. Does `c` start at 28 or get corrupted before this?
3. Should the first strip skip this entirely?

#### Lines 76-100: .skip_timing_column_check (Caching and Row Init)
```asm
.skip_timing_column_check:
    ; Cache module_count in register e (avoid repeated reads)
    ld a, [wQRPairCount]
    ld e, a  ; <-- Instrumentation shows this = 29 ✅

    ; Initialize row iteration index
    ld d, 0  ; d = iteration counter (0 to module_count-1)
```

**Instrumentation confirms `e = 29` here**, so caching works.

#### Lines 101-145: .row_index_loop (Row Calculation - CRITICAL)
```asm
.row_index_loop:
    ; Calculate actual row from iteration index
    ; row = (module_count - 1) - d  (for upward direction)
    ; row = d                       (for downward direction)

    ld a, [wQRTempBank]  ; Load direction flag
    or a
    jr z, .direction_up

.direction_down:
    ld a, d         ; row = d (downward)
    ld b, a
    jr .row_calculated

.direction_up:
    ld a, e         ; a = module_count (cached)
    dec a           ; a = module_count - 1
    sub d           ; a = (module_count - 1) - d
    ld b, a         ; row in b
```

**❗ CRITICAL SECTION ❗**

**Instrumentation shows:** First calculated row `b = 28` ✅
**Actual placement:** First row = 18 ❌

**This proves:** Row calculation at line 136 is correct, but something corrupts `b` before the placement!

#### Lines 146-215: Column Selection & try_place_bit Call
```asm
.row_calculated:
    ; Try right column first (c is the right column of the pair)
    push bc  ; Save row/col
    ; ... try_place_bit call for right column ...
    pop bc

    ; Try left column (c-1)
    ; ... try_place_bit call for left column ...
```

**Questions:**
1. Are `b` and `c` getting corrupted during `try_place_bit`?
2. Is the push/pop stack balanced?
3. Does `IsModuleReserved` clobber registers it shouldn't?

---

## Debugging Strategy

### Step 1: Add Row/Col Capture AFTER Calculation
Add instrumentation **immediately after** line 138 (`.row_calculated`) and before any `try_place_bit` calls:

```asm
.row_calculated:
IF DEF(QR_ENABLE_DEBUG_BUFFER)
    ; Capture b/c at the moment of row calculation completion
    ld a, b
    ld [wQRDebugCoords + 53], a  ; New field: row after .row_calculated
    ld a, c
    ld [wQRDebugCoords + 54], a  ; New field: col after .row_calculated
ENDC
```

Then add these symbols to `ram/qr_wram.inc`:
```asm
wQRDebugRowAfterCalc:: ds 1     ; +53
wQRDebugColAfterCalc:: ds 1     ; +54
```

### Step 2: Trace First try_place_bit Entry
Add instrumentation at the **very first line** of `try_place_bit` (engine/qr/qr_matrix_helpers.asm):

```asm
try_place_bit:
IF DEF(QR_ENABLE_DEBUG_BUFFER)
    ld a, [wQRDebugCoords + 55]  ; Read call counter
    or a
    jr nz, .skip_first_capture
    inc a
    ld [wQRDebugCoords + 55], a  ; Mark first call captured
    ld a, b
    ld [wQRDebugCoords + 56], a  ; First b at try_place_bit entry
    ld a, c
    ld [wQRDebugCoords + 57], a  ; First c at try_place_bit entry
.skip_first_capture:
ENDC
```

Add to RAM:
```asm
wQRDebugTryPlaceBitCounter:: ds 1  ; +55
wQRDebugFirstTryPlaceBitRow:: ds 1 ; +56
wQRDebugFirstTryPlaceBitCol:: ds 1 ; +57
```

### Step 3: Verify Direction Flag
Check `wQRTempBank` (direction flag) at initialization:

```asm
; In PlaceDataModules, after module count cache (line ~87)
IF DEF(QR_ENABLE_DEBUG_BUFFER)
    ld a, [wQRTempBank]
    ld [wQRDebugCoords + 58], a  ; Initial direction (expect 0 = up)
ENDC
```

Add to RAM:
```asm
wQRDebugInitialDirection:: ds 1  ; +58
```

### Step 4: Compare Against Python Reference
Update `tests/qr/test_debug_trace.py` to read new fields:

```python
# After existing instrumentation reads (around line 194)
row_after_calc = harness.read_memory(instrumentation_base + 13, 1)[0]  # +53
col_after_calc = harness.read_memory(instrumentation_base + 14, 1)[0]  # +54
try_place_counter = harness.read_memory(instrumentation_base + 15, 1)[0]  # +55
try_place_row = harness.read_memory(instrumentation_base + 16, 1)[0]  # +56
try_place_col = harness.read_memory(instrumentation_base + 17, 1)[0]  # +57
initial_direction = harness.read_memory(instrumentation_base + 18, 1)[0]  # +58

print(f"\n=== Row/Col Corruption Check ===")
print(f"Row at .row_calculated: {row_after_calc} (expect: 28)")
print(f"Col at .row_calculated: {col_after_calc} (expect: 28)")
print(f"Row at try_place_bit entry: {try_place_row} (expect: 28)")
print(f"Col at try_place_bit entry: {try_place_col} (expect: 28)")
print(f"Initial direction flag: {initial_direction} (expect: 0 = up)")
```

**This will pinpoint EXACTLY where the corruption happens.**

---

## Alternative: Simplified Debugging via Breakpoints

If you have access to SameBoy debugger:

1. **Build with debug symbols:** `make DEBUG=1 test-rom-v3`
2. **Set breakpoint at `.row_calculated`:** `break engine/qr/qr_matrix_data.asm:138`
3. **Inspect registers at first hit:**
   ```
   print b  ; Should be 28
   print c  ; Should be 28
   print d  ; Should be 0
   print e  ; Should be 29
   ```
4. **Step through to first `try_place_bit` call**
5. **Re-check `b` and `c` before the call**

If registers are correct at `.row_calculated` but wrong at `try_place_bit`, the bug is in between (likely in the push/pop or call setup).

---

## Likely Bug Locations (Ranked)

### 1. Column Decrementation Timing (Lines 52-75) - **80% Confidence**
The timing column check might be executing when it shouldn't, causing `c` to be decremented extra times before the first placement.

**Test:** Comment out lines 69-71 (timing column skip) and see if column offset changes.

### 2. Direction Flag Initialization (Line ~40) - **60% Confidence**
If `wQRTempBank` isn't initialized to 0, the direction could be wrong, causing row calculation to use `d` instead of `(29-1-d)`.

**Test:** Force `wQRTempBank = 0` at line 40 and retest.

### 3. Register Clobber in try_place_bit Call Setup (Lines 146-175) - **40% Confidence**
The push/pop or call mechanics might be corrupting `b`/`c`.

**Test:** Add instrumentation immediately before and after the first `call try_place_bit` to see if registers change.

### 4. IsModuleReserved Side Effects (engine/qr/qr_matrix_helpers.asm) - **20% Confidence**
`IsModuleReserved` might be clobbering registers it shouldn't touch.

**Test:** Check if `IsModuleReserved` preserves `b`, `c`, `d`, `e` as documented.

---

## Quick Win Tests (No Code Changes)

1. **Check Symbol Addresses**
   ```bash
   grep "wQRTempBank\|wQRPairCount\|wQRMatrix" qr_test_v3.sym
   ```
   Verify no overlap or unexpected addresses.

2. **Hex Dump wQRMatrix First 20 Bytes**
   ```python
   matrix_addr = symbols['wQRMatrix']
   matrix_data = harness.read_memory(matrix_addr, 20)
   print(f"wQRMatrix first 20 bytes: {matrix_data.hex()}")
   ```
   Check if data is being placed at all (vs. being skipped).

3. **Count IsModuleReserved Calls**
   Test output shows: "total: 254" calls.
   Expected: Should be much less for first 20 placements.
   **This suggests the loop is iterating way more than it should!**

---

## Expected Behavior (Python Reference)

From `tests/qr/test_debug_trace.py:get_python_reference_placements()`:

```python
# Zigzag starts at bottom-right, moves up
# First column pair: (28, 27)
# Direction: upward
# Placements alternate: right col (28), left col (27), right, left...
```

**First 6 placements:**
1. `(28, 28)` - Row 28, right column of pair (28,27)
2. `(28, 27)` - Row 28, left column of pair
3. `(27, 28)` - Row 27, right column
4. `(27, 27)` - Row 27, left column
5. `(26, 28)` - Row 26, right column
6. `(26, 27)` - Row 26, left column

After 29 placements (one full column pair), move to next pair (26, 25), flip direction to downward.

---

## Files to Review

| File | Lines | Purpose |
|------|-------|---------|
| `engine/qr/qr_matrix_data.asm` | 51-240 | **Main zigzag loop** (primary suspect) |
| `engine/qr/qr_matrix_helpers.asm` | 1-50 | `try_place_bit` implementation |
| `engine/qr/qr_matrix_helpers.asm` | 51-150 | `IsModuleReserved` (check for clobbers) |
| `tests/qr/test_zigzag_reference.py` | All | Python reference implementation |
| `tests/qr/test_debug_trace.py` | 100-250 | Current instrumentation test |

---

## Success Criteria

**Test passes when:**
```
=== Comparison ===
✓  Placement  0: (28,28)
✓  Placement  1: (28,27)
✓  Placement  2: (27,28)
...
✓  Placement 19: (19,27)

20/20 placements CORRECT ✅
```

**At that point:**
- Zigzag traversal matches Python reference
- Data codewords will be placed in correct matrix positions
- QR code should scan correctly (if ECC and format info are correct)

---

## Build & Test Commands

```bash
# Rebuild after code changes
make clean && make test-rom-v3

# Run debug trace test
python3 -m pytest tests/qr/test_debug_trace.py -v -s

# Check only sequence markers (fast verification)
python3 -m pytest tests/qr/test_debug_trace.py -v -s 2>&1 | grep -A 10 "Execution Flow"

# Visual inspection in emulator
/Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test_v3.gbc
```

---

## Next Steps

1. **Add instrumentation** from Step 1-4 above (extend debug buffer to +58)
2. **Rebuild** and run test
3. **Compare** row/col values at different capture points
4. **Identify** where corruption happens
5. **Fix** the specific line causing the issue
6. **Verify** all 20 placements match

Once zigzag is fixed, the QR code should **finally scan correctly**! 🎯

---

## Contact/References

- **QR Spec:** https://www.thonky.com/qr-code-tutorial/data-placement
- **Python Reference:** `tests/qr/test_zigzag_reference.py`
- **Instrumentation Guide:** `ram/qr_wram.inc` (lines 36-65)
- **Test Harness:** `tests/qr/gb_harness.py`
