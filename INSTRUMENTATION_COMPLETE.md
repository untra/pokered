# Instrumentation Buffer Extension - COMPLETE ✅

**Date:** 2025-11-09
**Status:** All tasks completed successfully
**Next Phase:** Fix zigzag traversal bug (see DEBUGGING_ZIGZAG.md)

---

## What Was Done

### 1. Extended Instrumentation Buffer (8 → 13 bytes)

**Problem:** Sequence tracking markers were being written to undeclared RAM (offsets +48 to +52), causing zeroes to be read back during tests.

**Solution:** Formalized the full 13-byte instrumentation buffer structure in `ram/qr_wram.inc`.

**New Fields Added:**
```asm
wQRDebugSequenceMarker:: ds 1      ; +48: Execution flow stage (0x01-0x06)
wQRDebugFirstCachedCount:: ds 1    ; +49: e register (cached module count)
wQRDebugFirstCalcRow:: ds 1        ; +50: b register (first calculated row)
wQRDebugFirstLoadedCol:: ds 1      ; +51: c register (first loaded column)
wQRDebugCounterBeforeCall:: ds 1   ; +52: Counter before first try_place_bit
```

**Verification:**
```
Sequence reached: 0x06 - First call instrumented ✅
First cached count (e): 29 (expected: 29) ✅
First calculated row (b): 28 (expected: 28) ✅
First loaded column (c): 28 (expected: 28) ✅
```

---

### 2. Fixed Documentation Across 7 Files

Corrected **26 locations** with incorrect memory footprint values:

| Metric | Old (Incorrect) | New (Correct) |
|--------|----------------|---------------|
| Debug buffer | 40 bytes | **53 bytes** (40 coords + 13 instrumentation) |
| Scratch vars | 10 or 13 bytes | **9 bytes** (+ 3-byte version ptr) |
| RAM range | 285-340 bytes | **284-353 bytes** |
| Minimal config | 285 bytes | **284 bytes** |
| Pokemon config | 301 bytes | **300 bytes** |
| Debug enabled | 340 bytes | **353 bytes** |

**Files Updated:**
1. `ram/qr_wram.inc` - Added 5 symbols, removed marker line
2. `tests/qr/test_debug_trace.py` - Clarified 13-byte comment
3. `docs/QR_MEMORY_LAYOUT.md` - 4 locations (scratch vars, debug buffer breakdown, totals)
4. `docs/QR_LIBRARY_INTEGRATION.md` - 10 locations (ranges, buffer descriptions, examples)
5. `CLAUDE.md` - 5 locations (memory claims, ranges, checklist)
6. `README.md` - 2 locations (feature summary, example config)
7. `data/qr/qr_config.asm` - 2 locations (comments)
8. `examples/qr_config_pokemon.asm` - 2 locations (scratch vars, total)

---

### 3. Fixed Build Issue

**Problem:** JR instruction at `engine/qr/qr_matrix_data.asm:222` exceeded -128 byte range after debug buffer expansion.

**Solution:** Changed `jr nz, .row_index_loop` → `jp nz, .row_index_loop`

**Why It Happened:** The debug instrumentation code added between the JR target and source pushed the distance over the 127-byte forward jump limit.

---

## Build Verification

```bash
$ make clean && make test-rom-v3
# ... successful build ...

$ grep "wQRDebugSequence\|wQRDebugFirst" qr_test_v3.sym
00:c15c wQRDebugSequenceMarker
00:c15d wQRDebugFirstCachedCount
00:c15e wQRDebugFirstCalcRow
00:c15f wQRDebugFirstLoadedCol
00:c160 wQRDebugCounterBeforeCall

$ python3 -m pytest tests/qr/test_debug_trace.py -v
# ... all instrumentation fields read correctly ...
```

---

## Current Debug Buffer Layout

```
Offset  Size  Symbol                          Purpose
───────────────────────────────────────────────────────────────────
+0      40    wQRDebugCoords                  20 (row, col) pairs
+40     2     wQRDebugDescriptorPtr           Captured descriptor pointer
+42     1     wQRDebugModuleCount             Module count (early capture)
+43     1     wQRDebugPairCountAfterSet       After GetModuleCount
+44     1     wQRDebugPairCountBeforeCall     Before PlaceDataModules
+45     1     wQRDebugPairCountAtEntry        At PlaceDataModules entry
+46     1     wQRDebugInitialColumn           Initial column (early)
+47     1     wQRDebugInstrumentationMarker   Marker byte ($BE)
+48     1     wQRDebugSequenceMarker          Flow stage (NEW) ✅
+49     1     wQRDebugFirstCachedCount        e register (NEW) ✅
+50     1     wQRDebugFirstCalcRow            b register (NEW) ✅
+51     1     wQRDebugFirstLoadedCol          c register (NEW) ✅
+52     1     wQRDebugCounterBeforeCall       Counter (NEW) ✅
───────────────────────────────────────────────────────────────────
Total:  53 bytes (when QR_ENABLE_DEBUG_BUFFER = 1)
```

---

## What We Learned

### The Mystery of the Zeroes 🕵️

**Before:**
```
Sequence reached: 0x00 - Not started ❌
First cached count: 0 (expected: 29) ❌
```

**The Issue:**
- RAM layout only declared 8 bytes (+40 to +47)
- Assembly code wrote to +48 through +52 (5 additional bytes)
- These writes went to **undeclared RAM** that happened to exist
- Earlier build used **cached object file** from before RAM changes
- Cached build "worked" because old layout was compiled in
- Force rebuild revealed the truth: buffer was too small

**After Fix:**
```
Sequence reached: 0x06 - First call instrumented ✅
First cached count: 29 (expected: 29) ✅
```

### Build System Gotcha

**Always** use `make clean` before rebuilding after RAM layout changes! Object files cache the old memory map.

```bash
# ❌ WRONG - Uses cached .o file with old RAM layout
make test-rom-v3

# ✅ CORRECT - Forces full rebuild with new RAM layout
make clean && make test-rom-v3

# ✅ ALSO CORRECT - Explicitly delete object file
rm -f qr_test_rom_v3.o && make test-rom-v3
```

---

## Known Issues Remaining

### 1. Zigzag Placement Completely Wrong ❌ (PRIORITY)

**Status:** All initialization correct, but placement coordinates are way off.

**Evidence:**
```
Expected: (28, 28), (28, 27), (27, 28)...
Actual:   (18, 2),  (17, 3),  (17, 2)...

Offset: ~10 rows low, ~26 columns low
Result: 20/20 placements incorrect
```

**Diagnosis:** See `DEBUGGING_ZIGZAG.md` for full analysis.

**Next Steps:**
1. Add row/col capture immediately after `.row_calculated`
2. Add row/col capture at `try_place_bit` entry
3. Compare to find where corruption happens
4. Fix the specific bug (likely timing column or direction flag)

### 2. IsModuleReserved Call Count Suspicious

**Observation:** Test shows 254 calls to `IsModuleReserved` for first 20 placements.

**Expected:** Should be ~20-40 calls (1-2 per placement if some are reserved).

**Implication:** Loop might be iterating far more than expected, suggesting the iteration logic is also broken.

---

## Memory Footprint Summary (Final)

| Configuration | URL Buffer | Total RAM | Debug Buffer |
|--------------|------------|-----------|--------------|
| **Minimal** | 48 bytes | **284 bytes** | 0 bytes (off) |
| **Standard** | 64 bytes | **300 bytes** | 0 bytes (off) |
| **Extended** | 77 bytes | **313 bytes** | 0 bytes (off) |
| **Debug (Standard)** | 64 bytes | **353 bytes** | 53 bytes (on) |

**Breakdown (Standard 300-byte config):**
```
64  bytes  wQRURLBuffer (URL input)
70  bytes  wQRCodewords (data + ECC)
106 bytes  wQRMatrix (29×29 packed bits)
32  bytes  wQRRowBuffer (penalty scoring)
16  bytes  wQRTileBuffer (streaming converter)
9   bytes  Scratch variables
3   bytes  Version descriptor pointer
────────
300 bytes  TOTAL (production config)

+53 bytes  Debug buffer (optional, disabled in prod)
────────
353 bytes  TOTAL (with debug enabled)
```

---

## Files Changed

```
Modified:
  ram/qr_wram.inc                          (added 5 symbols, removed marker)
  tests/qr/test_debug_trace.py             (updated comment)
  engine/qr/qr_matrix_data.asm             (JR→JP fix)
  docs/QR_MEMORY_LAYOUT.md                 (4 corrections)
  docs/QR_LIBRARY_INTEGRATION.md           (10 corrections)
  CLAUDE.md                                (5 corrections)
  README.md                                (2 corrections)
  data/qr/qr_config.asm                    (2 comment updates)
  examples/qr_config_pokemon.asm           (2 corrections)

Created:
  DEBUGGING_ZIGZAG.md                      (comprehensive debug guide)
  INSTRUMENTATION_COMPLETE.md              (this file)
```

---

## Testing Commands

```bash
# Full rebuild and test
make clean && make test-rom-v3
python3 -m pytest tests/qr/test_debug_trace.py -v -s

# Quick verification (instrumentation only)
python3 -m pytest tests/qr/test_debug_trace.py -v -s 2>&1 | grep -A 5 "Execution Flow"

# Check placement coordinates
python3 -m pytest tests/qr/test_debug_trace.py -v -s 2>&1 | grep -A 25 "Comparison"

# Visual test in emulator
/Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test_v3.gbc
```

---

## Success Metrics

✅ **Completed:**
- [x] Debug buffer extended to 13 bytes
- [x] All 5 new symbols properly exported
- [x] Sequence markers read correctly (0x06)
- [x] Initialization verified (module count, columns, rows all correct)
- [x] Documentation corrected across 7 files
- [x] Build system works with new layout
- [x] Test ROM compiles successfully

❌ **Remaining (Next Session):**
- [ ] Fix zigzag placement coordinates
- [ ] Verify data codewords match Python fixtures
- [ ] QR code scans correctly
- [ ] All matrix integrity tests pass

---

## For Next Claude Instance

1. **Read** `DEBUGGING_ZIGZAG.md` first - it has the complete analysis
2. **Verify** instrumentation still works: `make clean && make test-rom-v3 && pytest tests/qr/test_debug_trace.py`
3. **Follow** Step 1-4 in debugging guide to add row/col corruption checks
4. **Identify** exact point where coordinates get corrupted
5. **Fix** the bug (likely in column decrementation or direction logic)
6. **Verify** all 20 placements match Python reference

**Estimated time to fix:** 1-2 hours (most time will be adding instrumentation and analyzing results)

**Good luck!** The finish line is close - just need to fix the placement loop! 🚀
