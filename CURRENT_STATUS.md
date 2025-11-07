# QR Code Project - Current Status

**Last Updated**: November 6, 2025
**Status**: 🚨 **BLOCKED** - Critical bugs in Phase 5 matrix generation
**Overall Progress**: 48% (adjusted for bugs)

---

## TL;DR - What's Happening Now

We're debugging critical bugs in the QR matrix generation code that prevent QR codes from scanning consistently. The code is written, but the mask selection/application logic corrupts the matrix output.

**Current Problem**: Generated QR codes look visually different from Python reference and do not scan reliably with smartphones.

**Next Action**: Debug mask application logic to fix matrix corruption. See `KNOWN_ISSUES.md` and `docs/archive/debug-sessions/QR_MASK_SELECTION_DEBUG.md`.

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

### Phase 5: QR Matrix Generation (70% - CRITICAL BUGS) 🚨

**Status**: Implemented but producing incorrect output

**Symptoms** (as of Nov 6, 2025):
1. Generated QR code looks fundamentally different from Python reference
2. Visual pattern shows data corruption (both implementations use mask 0 - checkerboard)
3. QR codes do NOT scan with smartphone apps
4. ASM matrix bytes do NOT match Python reference bytes

**Suspected Root Causes**:
1. **Data Placement Bug**: Zigzag column iteration may have errors
2. **Register Corruption**: BC register clobbering in `IsModuleReserved`
3. **Memory Corruption**: Matrix may be overwritten after generation
4. **Mask Application Bug**: Mask 0 formula may have implementation errors

**Evidence** (from test_matrix_integrity.py):
- Expected first bytes: `0xFE 0xFC 0xC3...` (mask 0 - checkerboard)
- Actual first bytes: `0xFE 0xEA 0x43...` (corrupted)
- Both Python and ASM use **fixed mask 0** (no mask selection)
- 64/106 bytes differ (60.4% mismatch)

**What's Implemented**:
- ✅ Fixed pattern placement (finders, timing, alignment, separators)
- ✅ Data module placement (zigzag column iteration)
- ✅ Mask application (ShouldInvertMask for masks 0-1)
- ✅ Format information BCH encoding
- ✅ Descriptor-driven (works for V3, ready for V5/V11)

**What's Broken**:
- ⚠️ Matrix generation produces corrupted output (60.4% bytes wrong)
- ⚠️ Output does not match Python reference (both use mask 0)
- ⚠️ QR codes do not scan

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

### Nov 6, 2025: Mask Selection Investigation (MOST RECENT)
- Discovered ASM matrix output completely wrong (0x7C vs expected 0xFE)
- Fixed Python packing bug (116 bytes → 106 bytes correct)
- Identified mask selection/application as likely culprit
- See: `docs/archive/debug-sessions/QR_MASK_SELECTION_DEBUG.md`

---

## Blocking Issues

### CRITICAL: Phase 5 Must Be Fixed First

**Impact**: ALL downstream work is blocked:
- Phase 6 (Tile Converter) - Needs working matrix
- Phase 7 (Encoder) - Needs validation against working QR codes
- Phase 8 (Pokédex Integration) - Can't integrate broken feature
- Phase 9 (Testing) - Nothing to test until QR codes scan

**Estimated Fix Time**: Unknown - depends on root cause
- If simple mask selection bug: 1-2 hours
- If data placement bug: 2-4 hours
- If fundamental architecture issue: 1-2 days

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
1. **Capture unmasked matrix**:
   - Save matrix after data placement, before ApplyFixedMask(0)
   - Compare with Python unmasked matrix (both use mask 0)
   - Identify if bug is in data placement or mask application

2. **Debug register corruption**:
   - Verify BC register preservation in IsModuleReserved calls
   - Add breadcrumbs in PlaceDataModules column iteration
   - Check if column counter gets corrupted

3. **Binary search the bug**:
   - Compare matrix after fixed patterns (finders, timing, alignment)
   - Compare matrix after data placement
   - Compare matrix after mask application
   - Compare matrix after format info

### After Fix
4. Validate QR code scans with smartphone
5. Run full test suite (130+ tests)
6. Continue to Phase 6-9 implementation

---

## How to Help / Where to Start

### If You're New to This Codebase
1. Read `CLAUDE.md` for project overview
2. Read `qr-overall-TODO.md` for full roadmap
3. Read `KNOWN_ISSUES.md` for current bug details
4. Check `docs/archive/debug-sessions/` for debugging history

### If You're Debugging the Matrix Bug
1. Start with `docs/archive/debug-sessions/QR_MASK_SELECTION_DEBUG.md` (Nov 6)
2. Review `docs/archive/debug-sessions/FINAL_ANALYSIS.md` debugging strategy
3. Check `engine/qr/qr_matrix_mask.asm` mask selection logic
4. Compare with Python reference: `tests/qr/test_matrix.py`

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
