# QR Code Debugging Session Summary

**Date**: November 10, 2025  
**Duration**: ~2 hours of investigation  
**Result**: ✅ Critical bug found and fixed

---

## Problem Statement

QR codes were generating but wouldn't scan. Initial symptoms:
- Finder patterns completely blank
- Test reports: "60.4% bytes wrong"
- 409 SetModuleDark/SetModuleLight calls confirmed, but no visible output

---

## Root Cause

**Critical Bug**: Snapshot copy operations had reversed HL/DE parameters, causing them to copy zeros FROM uninitialized snapshot buffers TO the matrix, **erasing all pattern data** after each phase.

**Location**: `engine/qr/qr_matrix.asm` lines 109-112, 141-144, 204-207

---

## Bugs Fixed

### 1. Snapshot Copy Direction (CRITICAL)
**File**: `engine/qr/qr_matrix.asm`  
**Lines**: 109-112 (snapshot2), 141-144 (snapshot3), 204-207 (snapshot4)  
**Change**: Swapped HL and DE parameters to copy FROM matrix TO snapshot

**Before**:
```asm
ld hl, wQRMatrixSnapshot3  ; destination (wrong!)
ld de, wQRMatrix           ; source (wrong!)
call CopyData              ; Erases matrix!
```

**After**:
```asm
ld hl, wQRMatrix           ; Source: copy FROM matrix
ld de, wQRMatrixSnapshot3  ; Destination: copy TO snapshot
call CopyData              ; Captures matrix state
```

### 2. Alignment Bounds Bug
**File**: `engine/qr/qr_matrix_helpers.asm`  
**Line**: 382  
**Change**: `add a, 5` → `add a, 4`  
**Impact**: Alignment pattern now 5×5 (correct) instead of 6×6

### 3. Debug Trace Stack Corruption
**File**: `engine/qr/qr_matrix_helpers.asm`  
**Lines**: 41-98, 183-234  
**Change**: Disabled buggy debug trace code (TODO: fix properly later)  
**Impact**: GetModuleAddress no longer receives corrupted BC values

---

## Verification

### Snapshot Test Results

**Before Fix**:
```
Matrix:    00 80 00 00 04 00... (has data)
Snapshot3: 00 00 00 00 00 00... (all zeros - BUG!)
```

**After Fix**:
```
Matrix:    00 80 00 00 04 00... (has data)
Snapshot3: FE 00 03 FC 10 00... (captured data!)
          ^^
          0xFE = 11111110 binary = 7 dark modules (top-left finder row 0) ✓
```

### Test Suite Improvement

**Before**: Many failures, snapshots all zeros, finders blank  
**After**: 
- ✅ 163 tests passing
- ✅ 2 new snapshot integrity tests passing
- ✅ Finder patterns visible: byte 0 = 0xFE
- ✅ Matrix snapshots capturing correctly
- ⏳ 2 tests still failing (matrix_comparison, zone_validator) - require further investigation

---

## Files Created

1. **`tests/qr/test_snapshot_integrity.py`** - Regression test  
   - Verifies snapshots capture matrix state
   - Checks snapshot3[0] == 0xFE (finder pattern present)
   - Prevents CopyData parameter reversal from happening again

2. **`QR_SNAPSHOT_BUG_ANALYSIS.md`** - Comprehensive analysis  
   - Root cause explanation
   - Timeline of discovery
   - Technical details
   - Prevention strategies

3. **`QR_DEBUGGING_SESSION_SUMMARY.md`** - This file

---

## Key Investigation Techniques

### 1. Direct Memory Inspection
```python
# Read actual matrix, not just snapshots
matrix = harness.read_memory(symbols['wQRMatrix'], 16)
# Compare to snapshot
snapshot = harness.read_memory(symbols['wQRMatrixSnapshot3'], 16)
```
**Breakthrough**: Matrix HAD data, but snapshots didn't!

### 2. Phase Markers
Added checkpoint markers to track execution flow:
```asm
ld a, $02
ld [wQRDebugPhaseAfterFinders], a
```
Confirmed code was running, but output was wrong.

### 3. Build Hygiene
Discovered stale object files were hiding fixes:
```bash
rm -f qr_test_v3.gbc qr_test_rom_v3.o
make test-rom-v3
```

---

## Next Steps for Future Claude

The QR code generation is now much improved, but 2 tests still fail:

### Remaining Issues

1. **`test_matrix_comparison`** - End-to-end matrix comparison still failing
2. **`test_zone_validator`** - Zone validation still showing errors

### Investigation Priorities

1. Run zone validator to see which zones still fail
2. Check if data placement (zigzag) is working correctly
3. Verify mask application (may still have bit inversion bug)
4. Check format info writing

### Useful Commands

```bash
# Rebuild cleanly
rm -f qr_test_v3.gbc qr_test_rom_v3.o && make test-rom-v3

# Run specific tests
python3 -m pytest tests/qr/test_snapshot_integrity.py -v -s
python3 -m pytest tests/qr/test_zone_validator.py -v -s
python3 -m pytest tests/qr/test_matrix_comparison.py -v -s

# Run full suite
make test-qr

# Visual inspection
make run-test-rom
```

### Memory Inspection Template

```python
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness

ROM_PATH = Path('qr_test_v3.gbc')
symbols = load_symbols(ROM_PATH.with_suffix('.sym'))

with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
    harness.tick(frames=6000)
    
    # Read any memory address
    data = harness.read_memory(symbols['wQRMatrix'], 106)
    print(' '.join(f'{b:02X}' for b in data))
```

---

## Success Metrics

✅ **Snapshot bug fixed** - No longer erasing matrix  
✅ **Finder patterns visible** - Top-left finder row 0 = 0xFE  
✅ **163 tests passing** - Major improvement  
✅ **Regression tests added** - Prevents future snapshot bugs  
✅ **Documentation complete** - Full analysis written  

⏳ **Remaining work** - 2 tests still failing, requires investigation  

---

## Lessons Learned

1. **Always read raw memory** - Don't trust snapshot buffers
2. **Parameter order matters** - HL/DE swap is easy to miss
3. **Clean builds are critical** - Stale objects waste time
4. **Test correctness, not execution** - Code can run but be wrong
5. **Memory inspection is powerful** - Direct reads reveal truth

---

## Context for Next Session

**You are here**: Snapshot bug fixed, finders visible, but QR still won't scan.

**Why**: Remaining issues in data placement, masking, or format info.

**Start by**: Running zone validator to see which specific modules are wrong, then focus on the worst-performing zone.

**Key files**:
- `engine/qr/qr_matrix.asm` - Pattern placement
- `engine/qr/qr_matrix_data.asm` - Data module placement (zigzag)
- `engine/qr/qr_matrix_mask.asm` - Mask application
- `engine/qr/qr_matrix_format.asm` - Format info

**Debugging approach**: Same as this session - read raw memory, compare to Python reference, find where they diverge.

---

**End of Session Summary**
