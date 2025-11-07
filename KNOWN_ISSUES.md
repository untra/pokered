# Known Issues - QR Code Implementation

**Last Updated**: November 6, 2025

This document tracks all known bugs, workarounds, and compatibility issues for the QR code implementation.

---

## 🚨 Current/Active Bugs (BLOCKING RELEASE)

### 1. Matrix Generation - Corrupted QR Code Output
**Status**: 🔴 **CRITICAL** - Blocking all downstream work
**Severity**: High - QR codes do not scan
**Discovered**: November 6, 2025
**File**: `engine/qr/qr_matrix_data.asm`, `engine/qr/qr_matrix.asm`

**Symptoms**:
- Generated QR codes look visually different from Python reference
- QR codes do NOT scan with smartphone apps
- ASM matrix output does not match Python reference bytes (64/106 bytes differ)
- Generated matrix has corrupted data despite using same mask (mask 0)

**Expected**:
- First byte of matrix: `0xFE 0xFC 0xC3...` (using mask 0 - checkerboard pattern)
- Both Python and ASM use **fixed mask 0** (no mask selection)
- QR code should scan to `HTTP://GBQR.US/GAME01/AB/001C4EX`

**Actual**:
- First byte: `0xFE 0xEA 0x43...` (corrupted despite correct mask)
- Both implementations use mask 0, but output differs
- QR code does not scan (60.4% of bytes incorrect)

**Root Cause Hypotheses**:
1. **Data Placement Bug**: Zigzag column iteration may have errors
2. **Register Corruption**: BC register clobbering in `IsModuleReserved` (known issue)
3. **Memory Corruption**: Matrix may be overwritten after generation
4. **Mask Application Bug**: Mask 0 formula may have implementation errors
5. **Timing/Reserved Module Bug**: Reserved area checks may be incorrect

**Debug Strategy**:
1. Capture unmasked matrix (before ApplyFixedMask) and compare with Python
2. Verify BC register preservation in IsModuleReserved calls
3. Add breadcrumbs in PlaceDataModules to identify corruption point
4. Binary search: compare matrix after each stage (fixed patterns → data → mask → format)

**Workaround**: None currently - must be fixed

**References**:
- Debug Session: `docs/archive/debug-sessions/QR_MASK_SELECTION_DEBUG.md` (Nov 6)
- Analysis: `docs/archive/debug-sessions/FINAL_ANALYSIS.md`
- Test: `tests/qr/test_matrix_integrity.py`

---

### 2. Test ROM Crashes or Produces Garbled Tiles
**Status**: 🟡 **MEDIUM** - May be related to Issue #1
**Severity**: Medium - Blocks visual testing
**Discovered**: October 30, 2025
**File**: `qr_test_rom_v3.asm`, various QR engine files

**Symptoms**:
- ROM boots but crashes shortly after with "garbled tiles" (per user report)
- May crash at various points in matrix generation
- Breadcrumb debugging shows execution path

**Debug Infrastructure Added**:
- Breadcrumb markers at `$C700`, `$C520`, `$C521`, `$C522`, `$C510`, `$C517`, `$C519`
- Watchdog counters to prevent infinite loops
- SameBoy debugger commands documented

**Current State**:
- May be a symptom of Issue #1 (corrupted matrix causes display issues)
- OR may be separate bug in earlier pipeline stages
- Needs SameBoy debugging to identify crash location

**Workaround**: Use breadcrumb debugging to identify crash point

**References**:
- Debug Guide: `docs/archive/debug-sessions/QR_DEBUG_HANDOFF.md` (Oct 30)
- Breadcrumb Reference: `docs/archive/debug-sessions/QR_BREADCRUMB_QUICKREF.md`
- Matrix Debug: `docs/archive/debug-sessions/QR_MATRIX_DEBUG_SESSION.md` (Oct 30)

---

## ✅ Fixed Bugs (Historical Reference)

### 3. Shift Loop Underflow in PlaceDataModules
**Status**: ✅ **FIXED**
**Fixed Date**: October 29, 2025
**File**: `engine/qr/qr_matrix.asm` lines 671-690

**Problem**:
When `bit_pos = 7`, the shift count calculation resulted in `e = 0`. The loop then:
```asm
dec e       ; e = 0 → 255 (underflow)
jr nz, .shift_loop  ; Loops 255 times instead of 0
```
This caused extreme slowdown/apparent hang.

**Fix**:
Added zero-check before loop:
```asm
ld a, e
or a
jr z, .no_shift_needed  ; Skip loop if e = 0
```

**Impact**: CRITICAL - Caused near-infinite loop when processing MSB
**Status**: Verified fixed, no longer reproduces

**References**:
- Bug Report: `docs/archive/debug-sessions/BUG_FIXES_SUMMARY.md` (Oct 29)

---

### 4. Stack Corruption in IsModuleReserved
**Status**: ✅ **FIXED**
**Fixed Date**: October 29, 2025
**File**: `engine/qr/qr_matrix.asm` lines 1883-1895

**Problem**:
Function pushed 2 registers, popped them, then jumped to `.is_reserved_pop` which popped 2 MORE registers, corrupting the call stack.

**Fix**:
Removed premature pops before conditional jump:
```asm
.not_bl_finder:
    ; Check timing patterns (don't pop yet)
    ld a, b
    cp 6
    jr z, .is_reserved_pop  ; Let .is_reserved_pop handle pops
    ; ... continue ...

    ; Only pop if NOT reserved
    pop hl
    pop de
```

**Impact**: CRITICAL - Caused unpredictable behavior, crashes, infinite loops
**Status**: Verified fixed

**References**:
- Bug Report: `docs/archive/debug-sessions/BUG_FIXES_SUMMARY.md` (Oct 29)

---

### 5. Python Packing Bug in test_matrix_integrity.py
**Status**: ✅ **FIXED**
**Fixed Date**: November 6, 2025
**File**: `tests/qr/test_matrix_integrity.py`

**Problem**:
Python test used incorrect bit packing with per-row padding:
- Packed each 29-bit row into 4 bytes (with 3 bits padding)
- Total: 29 rows × 4 bytes = 116 bytes (should be 106)

**Fix**:
Changed to continuous packing without per-row padding:
```python
# Pack all 841 bits continuously
for row in range(version.module_count):
    for col in range(version.module_count):
        if matrix_2d[row][col]:
            current_byte |= (1 << bit_pos)
        bit_pos -= 1
        if bit_pos < 0:
            packed_bits.append(current_byte)
            current_byte = 0
            bit_pos = 7
```

**Result**: Now generates correct 106 bytes matching `qr_gen_startup_test.py`

**Impact**: MEDIUM - Caused false test failures (ASM was correct, Python test was wrong)
**Status**: Fixed and verified

**References**:
- Analysis: `docs/archive/debug-sessions/FINAL_ANALYSIS.md`
- Fix Details: `docs/archive/debug-sessions/QR_PACKING_BUG_FIXED.md`

---

## ⚠️ Workarounds & Limitations

### 6. PyBoy Cannot Run qr_test_v3.gbc
**Status**: ⚠️ **KNOWN LIMITATION**
**Severity**: Low - Use different emulator
**Discovered**: October 30, 2025
**Affects**: Automated testing only

**Problem**:
- PyBoy emulator hangs indefinitely when trying to boot `qr_test_v3.gbc`
- ROM binary is correct (verified hex dump)
- Entry point is correct (`jp $0150` at `$0100`)
- Boot marker code is present
- PyBoy simply cannot emulate this specific ROM

**Root Cause**:
Likely PyBoy emulation issue with `WaitVBlank` or `ClearVRAM` functions in test ROM.

**Workaround**:
**REQUIRED**: Use SameBoy for all `qr_test_v3.gbc` testing:
```bash
/Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test_v3.gbc
```

**Alternative**:
Use main `pokered.gbc` ROM for automated testing (works in PyBoy).

**Impact**: LOW - Does not affect real hardware or SameBoy
**Status**: Won't fix - not a bug in our code

**References**:
- Investigation: `docs/archive/debug-sessions/QR_PYBOY_INCOMPATIBILITY.md` (Oct 30)

---

### 7. Halt Instruction in Test ROM
**Status**: ✅ **FIXED**
**Fixed Date**: October 29, 2025
**File**: `qr_test_rom_v3.asm` line 117

**Problem**:
Original code used `halt` instruction which can hang if VBlank interrupts aren't configured correctly:
```asm
.loop:
    halt  ; Waits for interrupt - can hang in emulators
    nop
    jr .loop
```

**Fix**:
Replaced with simple busy loop:
```asm
.loop:
    nop
    nop
    nop
    nop
    jr .loop
```

**Impact**: MINOR - Only affected emulator testing, not real hardware
**Status**: Fixed

**References**:
- Bug Report: `docs/archive/debug-sessions/BUG_FIXES_SUMMARY.md` (Oct 29)

---

## 📋 Testing Infrastructure Issues

### 8. ASM Matrix Integration Tests Failing
**Status**: ⚠️ **EXPECTED** - Due to Issue #1
**Severity**: Low - Tests are correct, ASM implementation is wrong
**Files**: `tests/qr/test_asm_matrix_generation.py`, `tests/qr/test_matrix_integrity.py`

**Current Results**:
- Python tests: 130 passed, 27 skipped
- ASM integration tests: 2 failed (expected - ASM output wrong)
- Failure: ASM matrix bytes do not match Python reference

**Root Cause**: Issue #1 (mask selection bug) causes ASM to produce wrong matrix

**Status**: Tests are working as designed - they correctly identify the bug

**Action**: Fix Issue #1, then tests will pass

---

## 🔬 Debugging Tools & Resources

### Available Debugging Infrastructure

1. **Breadcrumb Markers** (in ROM):
   - `$C700`: Boot marker (0xAA)
   - `$C520`: PlaceFinderPatterns entry (0xB0)
   - `$C521`: PlaceTimingPatterns entry (0xC0)
   - `$C522`: PlaceAlignmentPattern entry (0xC5)
   - `$C510`: PlaceDataModules entry (0xD0)
   - `$C517`: PlaceDataModules complete (0xDF)
   - `$C519`: Watchdog timeout indicator (0xEE if triggered)

2. **SameBoy Debugger Commands**:
   ```
   x $c700; x $c520; x $c521; x $c522; x $c510; x $c517; x $c519
   ```

3. **Python Reference Implementation**:
   - `tests/qr/test_matrix.py` - Matrix generation reference
   - `tests/qr/test_ecc.py` - ECC reference (all tests passing)
   - `tests/qr/test_url.py` - URL builder reference (working)

4. **Visual Comparison Tools**:
   - Screenshot analysis (can compare QR visual output)
   - Smartphone QR scanner (end-to-end validation)

### Debug Session Archive

All debug sessions archived in `docs/archive/debug-sessions/`:
- Most recent: `QR_MASK_SELECTION_DEBUG.md` (Nov 6, 2025)
- All sessions indexed in `docs/archive/debug-sessions/INDEX.md`

---

## 🎯 Priority Order for Fixes

### CRITICAL (Must Fix Before Release)
1. **Issue #1**: Mask selection/application bug - BLOCKING ALL WORK
2. **Issue #2**: Test ROM crashes - BLOCKS VISUAL VALIDATION

### MEDIUM (Can Work Around)
6. **PyBoy incompatibility** - Use SameBoy instead
8. **ASM integration tests** - Will pass after Issue #1 fixed

### LOW (Historical/Fixed)
3-5, 7: All fixed, keep for reference

---

## 📞 Getting Help

### If You Encounter a New Bug

1. **Check this document** - Bug may already be known
2. **Check debug sessions** - `docs/archive/debug-sessions/`
3. **Run tests** - `make test-qr` to see if Python reference works
4. **Add breadcrumbs** - Use memory markers to track execution
5. **Document findings** - Create new debug session file
6. **Update this document** - Add new bug to appropriate section

### For Active Debugging

- **Current Status**: See `CURRENT_STATUS.md`
- **Master Plan**: See `qr-overall-TODO.md`
- **Project Overview**: See `CLAUDE.md`
- **Code Location**: `engine/qr/*.asm`
- **Tests**: `tests/qr/*.py`

---

## 📊 Bug Statistics

**Total Bugs**: 8
**Critical**: 2 (Issues #1, #2)
**Medium**: 2 (Issues #6, #8)
**Fixed**: 4 (Issues #3, #4, #5, #7)

**Blocking Release**: 2 bugs (Issues #1, #2)
**Can Work Around**: 2 limitations (Issues #6, #8)

**Success Criteria**: Fix Issues #1 and #2, then proceed to Phase 6-9.

---

**Last Review**: November 6, 2025
**Next Review**: After fixing Issue #1 (mask selection bug)
