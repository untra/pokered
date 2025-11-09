# QR Code Project - Current Status

**Last Updated**: November 9, 2025
**Status**: 🚨 **BLOCKED** - Critical zigzag placement bug prevents QR code scanning
**Overall Progress**: 42% (adjusted for zigzag bug severity)

---

## TL;DR - What's Happening Now

We're debugging a critical bug in the zigzag data placement algorithm that produces completely incorrect module coordinates. The placement loop generates coordinates that are consistently ~10 rows and ~26 columns off from expected values.

**Current Problem**: All 20 test placements produce wrong coordinates (e.g., expected (28,28), actual (18,2)). Initialization is verified correct, but the placement loop itself is broken.

**Next Action**: Fix zigzag traversal coordinate calculation. See `DEBUGGING_ZIGZAG.md` for detailed analysis and debugging strategy.

---

## What Works ✅

### Completed Phases (100%)

1. **Phase 0-1**: Foundation & Descriptors
   - Version descriptor system implemented
   - Python metadata → ASM table generation working
   - ECC tables (GF(256) log/antilog) generated and validated

2. **Phase 2**: Memory Architecture
   - V3 buffers fit in 480-byte budget (243 bytes used)
   - WRAM overlay with wTileMapBackup working
   - Bank switching strategy documented

3. **Phase 2.5**: Runtime Descriptor Integration
   - Descriptor accessor API (`LoadCurrentVersion`, `GetVersionByte`, etc.)
   - Matrix/encoder functions use descriptors (not hard-coded constants)

4. **Phase 3**: URL Builder
   - Generates URLs: `HTTP://GBQR.US/001-12345` format
   - Pokédex number + Trainer ID encoding working
   - All tests passing

5. **Phase 4**: Reed-Solomon ECC
   - GF(256) polynomial math working
   - Error correction codewords generated correctly
   - Validated against Python reference byte-for-byte

### Partially Working Components

- **Data Encoding**: Alphanumeric encoding implementation exists (50% complete)
- **Tile Converter**: Streaming matrix→2bpp tile conversion implemented (50% complete)
- **Display Pipeline**: Screen preparation and VRAM writes working (90% complete)

---

## What's Broken ⚠️

### Phase 4.5: Startup QR Test Display (90% - Has Bugs)

**Status**: Code is written, ROM builds successfully, but has runtime issues:
- ROM may crash with garbled tiles (per `QR_DEBUG_HANDOFF.md` from Oct 30)
- Matrix generation bugs make QR codes unscannable

### Phase 5: QR Matrix Generation (10% - CRITICAL ZIGZAG BUG) 🚨

**Status**: Zigzag data placement produces completely wrong coordinates

**Symptoms** (as of Nov 9, 2025):
1. **All 20 test placements have incorrect coordinates**
   - Expected first: `(28, 28)` → Actual: `(18, 2)` (off by -10 rows, -26 cols)
   - Pattern persists: all coordinates consistently wrong
2. Initialization verified **correct** (module count=29, initial column=28, row=28)
3. Bug is in the **placement loop itself**, not initialization
4. QR codes do NOT scan with smartphone apps

**Root Cause** (confirmed via instrumentation):
- **Zigzag Traversal Bug**: Coordinate calculation in `.row_index_loop` produces wrong values
- Suspected issues: Column decrementation timing, direction flag, or register corruption
- Shape of zigzag is correct (alternating pattern works), but starting position is wrong

**Evidence** (from test_debug_trace.py and DEBUGGING_ZIGZAG.md):
- Instrumentation buffer working correctly (all 13 bytes validated)
- Module count cached correctly: `e = 29` ✅
- Initial column calculated correctly: `c = 28` ✅
- First calculated row: `b = 28` ✅
- **BUT**: First actual placement: `(18, 2)` ❌

**What's Implemented**:
- ✅ Fixed pattern placement (finders, timing, alignment, separators)
- ✅ Data module placement loop structure
- ✅ Mask application (mask 0 checkerboard)
- ✅ Format information BCH encoding
- ✅ Descriptor-driven (uses runtime accessors)
- ✅ Comprehensive instrumentation for debugging

**What's Broken**:
- ⚠️ Zigzag coordinate calculation completely wrong
- ⚠️ All data codewords placed at incorrect matrix positions
- ⚠️ QR codes do not scan (data in wrong locations)

---

## Recent Debugging History

### Oct 29, 2025: Loop Bug Fixes
- Fixed infinite loop in `PlaceDataModules` column iteration
- Added watchdog counters to prevent hangs
- Fixed stack corruption in nested loops
- See: `docs/archive/debug-sessions/BUG_FIXES_SUMMARY.md`

### Oct 30, 2025: Breadcrumb Debugging
- Added breadcrumb markers throughout matrix generation
- Identified potential crash locations
- ROM still crashes with "garbled tiles" in SameBoy
- See: `docs/archive/debug-sessions/QR_DEBUG_HANDOFF.md`

### Nov 6, 2025: Mask Selection Investigation
- Discovered ASM matrix output completely wrong (0x7C vs expected 0xFE)
- Fixed Python packing bug (116 bytes → 106 bytes correct)
- Identified mask selection/application as likely culprit
- See: `docs/archive/debug-sessions/QR_MASK_SELECTION_DEBUG.md`

### Nov 9, 2025: Zigzag Placement Bug Discovery (MOST RECENT)
- Extended instrumentation buffer from 8 → 13 bytes
- Verified initialization completely correct (module count, columns, rows)
- Discovered all 20 placement coordinates are wrong
- First placement: expected (28,28), actual (18,2) - consistently ~10 rows, ~26 cols off
- Shape of zigzag correct, but starting position/calculation wrong
- See: `DEBUGGING_ZIGZAG.md` and `INSTRUMENTATION_COMPLETE.md`

---

## Blocking Issues

### CRITICAL: Zigzag Placement Bug Must Be Fixed First

**Impact**: ALL downstream work is blocked:
- Phase 6 (Tile Converter) - Needs correctly placed data in matrix
- Phase 7 (Encoder) - Needs validation against working QR codes
- Phase 8 (Pokédex Integration) - Can't integrate broken feature
- Phase 9 (Testing) - Nothing to test until QR codes scan

**Estimated Fix Time**: 1-2 hours (instrumentation complete, just need to fix coordinate calculation)
- Bug location identified: `engine/qr/qr_matrix_data.asm` lines 51-215
- Suspected: Column decrementation timing or direction flag issue
- Debugging strategy documented in `DEBUGGING_ZIGZAG.md`

---

## Known Workarounds & Limitations

### Emulator Compatibility
- **PyBoy**: Cannot run `qr_test_v3.gbc` (hangs at boot)
- **Workaround**: Use SameBoy for all visual testing
- See: `docs/archive/debug-sessions/QR_PYBOY_INCOMPATIBILITY.md`

### Test Infrastructure
- Python reference implementation works perfectly
- ASM implementation does not match Python output
- Test fixtures exist but ASM fails validation

---

## Next Steps (Priority Order)

### Immediate (Must Do Now)
1. **Add row/col capture instrumentation** (see DEBUGGING_ZIGZAG.md Step 1-4):
   - Capture b/c immediately after `.row_calculated` (before any calls)
   - Capture b/c at `try_place_bit` entry point
   - Capture direction flag at initialization
   - This will pinpoint exactly where coordinate corruption happens

2. **Identify corruption point**:
   - Compare: row at `.row_calculated` vs. row at `try_place_bit`
   - Compare: col at `.row_calculated` vs. col at `try_place_bit`
   - If registers match → bug is in `try_place_bit` or `IsModuleReserved`
   - If registers differ → bug is between `.row_calculated` and call

3. **Fix the specific bug**:
   - Likely candidates (ranked by confidence):
     - Column decrementation timing (lines 52-75) - 80%
     - Direction flag initialization - 60%
     - Register clobber in call setup - 40%
     - IsModuleReserved side effects - 20%

### After Fix
4. Verify all 20 placements match Python reference
5. Validate QR code scans with smartphone
6. Run full test suite (130+ tests)
7. Continue to Phase 6-9 implementation

---

## How to Help / Where to Start

### If You're New to This Codebase
1. Read `CLAUDE.md` for project overview
2. Read `qr-overall-TODO.md` for full roadmap
3. Read `KNOWN_ISSUES.md` for current bug details
4. Check `docs/archive/debug-sessions/` for debugging history

### If You're Debugging the Zigzag Bug
1. Start with `DEBUGGING_ZIGZAG.md` (Nov 9) - comprehensive analysis and debugging strategy
2. Review `INSTRUMENTATION_COMPLETE.md` (Nov 9) - what instrumentation is already working
3. Check `engine/qr/qr_matrix_data.asm` lines 51-215 (zigzag placement loop)
4. Run test: `python3 -m pytest tests/qr/test_debug_trace.py -v -s`
5. Compare with Python reference: `tests/qr/test_zigzag_reference.py`

### If You Want to Run Tests
```bash
# Build test ROM
make clean && make test-rom-v3

# Run in SameBoy (not PyBoy!)
/Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test_v3.gbc

# Run Python tests
make test-qr
```

---

## Resources

- **Master Plan**: `qr-overall-TODO.md`
- **Known Issues**: `KNOWN_ISSUES.md`
- **Debug Sessions**: `docs/archive/debug-sessions/`
- **Code**: `engine/qr/*.asm`
- **Tests**: `tests/qr/*.py`
- **Project Instructions**: `CLAUDE.md`

---

## Success Criteria (When We're Done)

- [ ] QR code matrix matches Python reference byte-for-byte
- [ ] QR codes scan successfully with smartphone apps
- [ ] All 130+ Python tests pass
- [ ] ROM boots without crashes
- [ ] Visual output matches expected pattern
- [ ] Can generate QR for all 151 Pokémon

**Current Score**: 0/6 ❌

We have a solid foundation (Phases 1-4 complete), but the core QR generation is broken. Once Phase 5 bugs are fixed, the rest should fall into place quickly.
