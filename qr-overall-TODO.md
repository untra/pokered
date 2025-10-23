# QR Code Implementation - Overall Plan & Status

**Last Updated**: October 20, 2025
**Current Status**: Phase 2 Infrastructure Complete (75%) | Starting Phase 2.5 Runtime Integration
**Primary Goal**: Scannable QR codes for all 151 Pokémon on Game Boy DMG hardware

---

## 📊 Executive Summary

This document synthesizes the QR code implementation strategy across two parallel development tracks:

1. **Multi-Version Architecture** (`qr-complex-TODO.md`) - Infrastructure for V3/V5/V11 support
2. **V3 Implementation** (`qr-routine-midway-TODO.md`) - Working DMG QR generator

### Current Achievement Status
- ✅ **Phase 0-1**: Foundation, descriptors, ECC tables (100%)
- ✅ **Phase 2**: Memory architecture, bank audit (75%)
- ⚠️ **Phase 2.5-2.7**: Runtime integration (0% - NEXT)
- ⏳ **Phases 4.5-9**: V3 implementation (32%)

### Key Milestone
**Next Major Deliverable**: Descriptor-driven runtime + scannable startup QR code

---

## 🏗️ Architecture Overview

### Completed Infrastructure (Phases 0-2)

**Descriptor System** (`data/qr/qr_versions.asm`)
- ✅ 34-byte descriptors for V3, V5, V11
- ✅ Alignment pattern tables (count-prefixed centers)
- ✅ RAM footprint metadata per version
- ✅ SECTION directives + 8KB size assertions
- ⚠️ **Not yet consumed by runtime code**

**ECC Tables** (`data/qr/qr_ecc_tables.asm`)
- ✅ GF(256) log/antilog tables (768 bytes)
- ✅ Generator polynomials for V3/V5/V11 (75 bytes)
- ✅ SECTION directive + 16KB size assertion
- ✅ Python generator (`tools/qr_gen_gf256_tables.py`)

**Memory Architecture** (`ram/wram.asm`, `engine/qr/dmg/memory.asm`)
- ✅ V3 buffers in `wTileMapBackup` union (243B / 480B budget)
- ✅ Conditional layouts for extended versions (`IF DEF(QR_ENABLE_EXTENDED_VERSIONS)`)
- ✅ Streaming tile pipeline (16-byte staging buffer)
- ✅ DMG budget assertions enforced

**Bank-Switching Infrastructure** (`macros/qr.asm`)
- ✅ Audit of existing ROM helpers (farcall, homecall sufficient)
- ✅ CGB WRAM/VRAM banking macro stubs for Phase 4+
- ✅ Documentation of banking requirements

**Python Tooling**
- ✅ `qr_version_metadata.py` - Mirrors ASM descriptors
- ✅ `qr_gen_fixtures.py` - Parameterized test generation
- ✅ `qr_gen_gf256_tables.py` - ECC table generator
- ⚠️ **No generator for descriptor ASM tables (Python/ASM can drift)**

---

## 🎯 Implementation Roadmap

### **Phase 2.5: Runtime Descriptor Integration** (4-6 hours) ⚡ **NEXT**

**Goal**: Make engine code consume descriptor fields instead of hard-coded constants

**Problem**: Runtime still uses V3-specific constants:
```asm
; data/qr/qr_constants.asm (current state)
QR_SIZE EQU QR_V3_MODULE_COUNT  ; Hard-coded 29
QR_DATA_CAPACITY EQU QR_V3_TOTAL_DATA  ; Hard-coded 44
```

**Solution**: Load from descriptor table at runtime

**Tasks**:

1. **Create Descriptor Accessor Helpers** (1 hour)
   - [ ] Create `engine/qr/qr_version.asm`
   - [ ] Implement `LoadCurrentVersion` - Set wCurrentQRVersionPtr to V3 descriptor
   - [ ] Implement `GetVersionField` - HL=descriptor, A=offset → result in A/BC
   - [ ] Test: Can load module_count (29) from descriptor

2. **Refactor Encoder** (`qr_encode.asm`) (1.5 hours)
   - [ ] Replace `QR_CHARCOUNT_BITS` constant with descriptor offset 11 read
   - [ ] Replace `QR_DATA_CAPACITY` with descriptor offset 5 read (total_data)
   - [ ] Replace `QR_URL_MAX_LENGTH` with descriptor offset 12 read (max_chars)
   - [ ] Add descriptor load in `EncodeAlphanumeric` prologue
   - [ ] Test: V3 output matches existing fixtures byte-for-byte

3. **Refactor Matrix Generator** (`qr_matrix.asm`) (1.5 hours)
   - [ ] Replace `QR_SIZE` with descriptor offset 1 read (module_count)
   - [ ] Replace `QR_TOTAL_CODEWORDS` with descriptor offset 9 read
   - [ ] Replace `QR_ALIGNMENT_POS` with descriptor offset 29 pointer dereference
   - [ ] Update loop bounds to use dynamic module_count
   - [ ] Test: Matrix generation matches existing V3 output

4. **Implement Display with Descriptor** (`qr_display.asm`) (1-2 hours)
   - [ ] Read `tilemap_origin_row` (offset 18) and `tilemap_origin_col` (offset 19)
   - [ ] If `$FF`, compute centered position: `(SCREEN_HEIGHT - tile_height) / 2`
   - [ ] Otherwise use descriptor override values
   - [ ] Write 4×4 tilemap indices to vBGMap0 at computed position
   - [ ] Add "SCAN TO SHARE!" text below QR
   - [ ] Handle B button to exit display
   - [ ] Test: Visual display at row 6, col 8 (matches V3 descriptor)

**Deliverables**:
- `engine/qr/qr_version.asm` - Descriptor accessor API
- Refactored `qr_encode.asm`, `qr_matrix.asm`, `qr_display.asm`
- All V3 tests pass (no regressions)
- **Runtime is now version-agnostic**

**Validation**:
```bash
make clean
make qr_test.gbc
# All existing tests pass
# V3 QR generation identical to before refactor
```

---

### **Phase 2.6: Python Descriptor Generator** (2-3 hours)

**Goal**: Single source of truth for version metadata (Python → ASM)

**Problem**: Descriptors in `qr_versions.asm` manually maintained, can drift from `qr_version_metadata.py`

**Tasks**:

1. **Create Generator Script** (2 hours)
   - [ ] Create `tools/qr_gen_descriptors.py`
   - [ ] Read `QR_VERSION_METADATA` from `qr_version_metadata.py`
   - [ ] Emit alignment tables (`QRAlignment_V3`, etc.)
   - [ ] Emit RAM footprint tables (`QRV3RamFootprint`, etc.)
   - [ ] Emit descriptor table (`QRVersionTable`)
   - [ ] Emit size assertions (same as current manual version)
   - [ ] Preserve SECTION directives and comments

2. **Integrate with Build** (30 min)
   - [ ] Add Makefile rule: `data/qr/qr_versions.asm` depends on Python sources
   - [ ] Regenerate descriptor file
   - [ ] Verify ROM builds and tests pass

3. **Validate Round-Trip** (30 min)
   - [ ] Compare generated ASM with hand-written version
   - [ ] Ensure byte-for-byte ROM match
   - [ ] Document regeneration workflow in README

**Deliverables**:
- `tools/qr_gen_descriptors.py` - Automated descriptor generator
- Updated Makefile with generation rule
- **Python is source of truth** for metadata

**Benefits**:
- No manual sync between Python and ASM
- Version changes update both test fixtures and runtime tables
- Easier to add V5/V11 in future (just update Python dict)

---

### **Phase 4.5: Startup QR Test Display** (2-3 hours)

**Status**: 🔄 **75% complete** - Matrix integration test infrastructure ready, build issues remain

**Goal**: Visual validation of ECC implementation via scannable QR on boot

**What's Done** ✅:
1. ✅ **Matrix integration test infrastructure** (90% complete)
   - Created `qr_test_rom_matrix.asm` - dedicated test ROM for matrix generation
   - Created `tests/qr/test_asm_matrix_generation.py` - comprehensive PyBoy test
   - Generated `data/qr/test_matrix_fixtures.asm` - 5 test cases with expected matrices
   - Added Makefile targets (`test-rom-matrix`, `test-matrix-asm`)
   - **Reorganized include architecture** - split constants from data for clean tree structure
   - Created `data/qr/qr_version_constants.asm` and `data/qr/qr_version_data.asm`
   - Reduced build errors from 5000+ to ~355 (93% reduction)

**Remaining Tasks** ⚠️:

1. **Fix Build Issues** (1-2 hours) 🔴 **BLOCKING**
   - [ ] Debug remaining ~355 RGBASM errors
   - [ ] Verify main pokered ROM still builds
   - [ ] Get `qr_test_matrix.gbc` to compile successfully
   - **Issue**: RGBASM "Macro not defined" errors despite `-P includes.asm` flag
   - **Next**: Investigate RGBDS version compatibility or missing macro definitions

2. **Generate Startup Test Data** (30 min) - Can do in parallel
   - [ ] Run `tools/qr_gen_startup_test.py`
   - [ ] Verify `data/qr/test_url_encoded.asm` created
   - [ ] Verify `data/qr/test_qr_matrix.asm` created

3. **Create Startup Test** (1 hour)
   - [ ] Implement `engine/qr/qr_startup_test.asm`
   - [ ] Load precomputed URL and codewords
   - [ ] Call `GenerateECC` (THE ACTUAL TEST!)
   - [ ] Compare ECC output with precomputed expected bytes
   - [ ] Load precomputed matrix
   - [ ] Call `ConvertToTiles` (Phase 2.5 will implement)
   - [ ] Call `DisplayQRCode` (Phase 2.5 will implement)
   - [ ] Wait 3 seconds, continue boot

4. **Integrate into Startup** (30 min)
   - [ ] Modify `home/init.asm` around line 108
   - [ ] Add call to `DisplayStartupQRTest` before title screen
   - [ ] Ensure proper bank switching

5. **Test and Validate** (30 min)
   - [ ] Build ROM
   - [ ] Boot in SameBoy emulator
   - [ ] **Scan QR with smartphone**
   - [ ] Verify URL reads "HTTP://GBQR.US/"

**Success Criteria**:
- ✅ ROM boots without crashing
- ✅ QR code visible for 3 seconds
- ✅ QR code scans correctly
- ✅ **ECC implementation proven!**

**Dependencies**: Phase 2.5 Task 4 (`DisplayQRCode` implementation)

---

### **Phase 5: QR Matrix Generation** (6-8 hours)

**Status**: 0% (stub exists, full implementation needed)

**Goal**: Generate complete QR matrix from codewords (not precomputed)

**Current State**:
- `engine/qr/qr_matrix.asm` has stub `GenerateQRMatrix` function
- Initializes matrix to zeros
- Calls unimplemented helpers

**Tasks**:

1. **Fixed Patterns** (2 hours)
   - [ ] Create `data/qr/qr_fixed_patterns.asm` (RLE-encoded patterns)
   - [ ] Implement `PlaceFinderPatterns` (3 corners, 7×7 each)
   - [ ] Implement `PlaceSeparators` (1-pixel border around finders)
   - [ ] Implement `PlaceTimingPatterns` (row 6, col 6, alternating)
   - [ ] Implement `PlaceAlignmentPattern` (use descriptor alignment table)
   - [ ] Test: Fixed patterns match QR spec

2. **Data Placement** (2 hours)
   - [ ] Implement `PlaceDataZigzag` in `qr_matrix.asm`
   - [ ] Start at bottom-right (28, 28)
   - [ ] Zigzag upward in 2-column strips
   - [ ] Skip column 6 (timing pattern)
   - [ ] Skip reserved modules (finders, alignment)
   - [ ] Place 70 codeword bytes (560 bits) into available modules
   - [ ] Test: Data placement matches Python reference

3. **Masking** (2-3 hours)
   - [ ] Implement 8 mask pattern functions (`ApplyMask0` through `ApplyMask7`)
   - [ ] Implement `CalculatePenaltyScore`:
     - Adjacent modules penalty
     - 2×2 block penalty
     - 1:1:3:1:1 pattern penalty
     - Dark module proportion penalty
   - [ ] Implement `SelectBestMask` (try all 8, choose lowest penalty)
   - [ ] Apply winning mask to data region only
   - [ ] Test: Mask selection matches Python qrcode library

4. **Format Information** (1 hour)
   - [ ] Implement `WriteFormatInfo`
   - [ ] Encode: Error Level L (01) + Mask Pattern (3 bits) = 5 data bits
   - [ ] Generate BCH(15,5) error correction (10 parity bits)
   - [ ] XOR with mask pattern `101010000010010`
   - [ ] Write to 15 designated positions (around top-left/top-right finders)
   - [ ] Test: Format bits match QR spec

**Deliverables**:
- Complete `GenerateQRMatrix` implementation
- All 5 test fixtures generate correct matrices
- **Can replace precomputed matrix in Phase 4.5 test**

**Validation**:
```python
# tests/qr/test_matrix_integration.py
# Compare ASM output with Python qrcode library byte-for-byte
```

---

### **Phase 6: Tile Converter** (3-4 hours)

**Status**: 50% complete (streaming converter exists, tilemap setup needed)

**Current State**:
- ✅ `QRStreamMatrixToVRAM` implemented (streams tiles to VRAM)
- ✅ `QRBuildTileFromMatrix` converts matrix bits to 2bpp tile format
- ✅ 16-byte staging buffer (1 tile at a time)
- ⚠️ `DisplayQRCode` is stub (Phase 2.5 will complete)

**Remaining Tasks**:

1. **Complete Display Function** (covered in Phase 2.5 Task 4)
   - Already planned in descriptor integration

2. **Add Text Display** (1 hour)
   - [ ] Implement `DisplayScanText` function
   - [ ] Position "SCAN TO SHARE!" text below QR code
   - [ ] Use existing `PrintText` function
   - [ ] Define text string in data section
   - [ ] Test: Text displays correctly

3. **Screen Preparation** (1 hour)
   - [ ] Implement `PrepareScreen` function
   - [ ] Clear vBGMap0
   - [ ] Set up palette (black/white)
   - [ ] Ensure LCD is off during VRAM writes
   - [ ] Re-enable LCD after setup
   - [ ] Test: Screen clears without artifacts

4. **Input Handling** (30 min)
   - [ ] Wait for B button press in `DisplayQRCode`
   - [ ] Restore previous screen state on exit
   - [ ] Return to caller cleanly

**Deliverables**:
- Complete tile rendering pipeline
- Text and UI polish
- Button handling

---

### **Phase 7: Alphanumeric Encoder (Assembly)** (2-3 hours)

**Status**: 50% complete (Python exists, needs ASM port)

**Current State**:
- ✅ Python reference in `tests/qr/test_alphanumeric.py`
- ✅ `AlphanumericTable` in `data/qr/qr_constants.asm`
- ⚠️ `EncodeAlphanumeric` partially implemented (hard-coded V3 values)

**Tasks**:

1. **Complete Encoder Implementation** (1.5 hours)
   - [ ] Use descriptor for character count bits (offset 11)
   - [ ] Use descriptor for data capacity (offset 5)
   - [ ] Implement character pair encoding: `value = c1*45 + c2` (11 bits)
   - [ ] Handle odd character (6 bits)
   - [ ] Add terminator `0000` (up to 4 bits)
   - [ ] Pad to byte boundary
   - [ ] Fill with `$EC $11` pattern to capacity
   - [ ] Test: Output matches Python byte-for-byte

2. **Integration Testing** (30 min)
   - [ ] Test with Phase 2 URL builder
   - [ ] Verify all 5 test fixtures encode correctly
   - [ ] Compare with `test_alphanumeric.py` output

3. **Replace Precomputed Data** (30 min)
   - [ ] Remove precomputed encoded data from Phase 4.5 test
   - [ ] Call `BuildQRURL` + `EncodeAlphanumeric` dynamically
   - [ ] Verify QR still scans correctly

**Deliverables**:
- Complete URL → Codewords pipeline
- Dynamic encoding (no precomputed data)
- All Python tests validate ASM output

---

### **Phase 8: Pokédex Integration** (2-3 hours)

**Goal**: User-facing feature - QR code menu in Pokédex

**Tasks**:

1. **Menu Modification** (1 hour)
   - [ ] Research `engine/menus/pokedex.asm` structure
   - [ ] Locate `HandlePokedexSideMenu` function
   - [ ] Change max menu items from 3 to 4
   - [ ] Add "QR CODE" menu text string
   - [ ] Add selection handler jump table entry

2. **QR Screen Flow** (1-2 hours)
   - [ ] Create `ShowQRCodeScreen` in `engine/qr/qr_main.asm`
   - [ ] Display "GENERATING..." message
   - [ ] Pipeline:
     1. `BuildQRURL(wPlayerID, wPokedexNum)` ← Phase 2 complete
     2. `EncodeAlphanumeric` ← Phase 7
     3. `GenerateECC` ← Phase 4 complete ✅
     4. `GenerateQRMatrix` ← Phase 5
     5. `ConvertToTiles` ← Phase 6
     6. `DisplayQRCode` ← Phase 2.5/6
   - [ ] Wait for B button
   - [ ] Restore Pokédex screen
   - [ ] Handle errors gracefully

3. **Testing** (30 min)
   - [ ] Test with starters (#1, #4, #7)
   - [ ] Test with all 151 Pokémon
   - [ ] Verify QR codes scan correctly
   - [ ] Check for crashes or glitches

**Deliverables**:
- Working Pokédex QR menu
- Full generation pipeline integrated
- User can generate QR for any Pokémon

---

### **Phase 9: Testing & Optimization** (3-4 hours)

**Goal**: Production-ready quality

**Tasks**:

1. **Comprehensive Testing** (1-2 hours)
   - [ ] Test all 151 Pokémon QR codes
   - [ ] Scan each with smartphone (sample 20+)
   - [ ] Verify URL format correct
   - [ ] Test edge cases (Trainer ID 0x0000, 0xFFFF)
   - [ ] Memory validation (RAM ≤ 480B, ROM within bank)

2. **Performance Profiling** (1 hour)
   - [ ] Measure generation time per component
   - [ ] Target: Total < 3 seconds
   - [ ] Optimize bottlenecks if needed (loop unrolling, caching)

3. **QR Validation** (30 min)
   - [ ] Test with multiple phones/scanner apps
   - [ ] Verify error correction works (partially damaged codes)
   - [ ] Check readability under different lighting

4. **Documentation** (1 hour)
   - [ ] Update README with QR feature usage
   - [ ] Document technical implementation
   - [ ] Write user guide
   - [ ] Create troubleshooting section

**Deliverables**:
- Complete test results
- Performance metrics
- User documentation
- **Production-ready ROM**

---

## 📈 Progress Tracking

### Overall Completion: **~40%**

| Phase | Effort | Status | Progress |
|-------|--------|--------|----------|
| 0: Requirements | 2 hours | ✅ Complete | 100% |
| 1: Foundation & Descriptors | 6 hours | ✅ Complete | 100% |
| 2: Memory Architecture | 4 hours | ✅ Complete | 75% |
| **2.5: Runtime Integration** | **4-6 hours** | **⚡ NEXT** | **0%** |
| 2.6: Python Generator | 2-3 hours | ⏳ Pending | 0% |
| 2.7: Documentation | 1 hour | ⏳ Pending | 0% |
| 3: URL Builder | 2 hours | ✅ Complete | 100% |
| 4: Reed-Solomon ECC | 3 hours | ✅ Complete | 100% |
| 4.5: Startup QR Test | 2-3 hours | 🔄 In Progress | 75% |
| 5: Matrix Generation | 6-8 hours | 🔄 Test Infrastructure | 10% |
| 6: Tile Converter | 3-4 hours | 🔄 In Progress | 50% |
| 7: Encoder (ASM) | 2-3 hours | 🔄 In Progress | 50% |
| 8: Pokédex Integration | 2-3 hours | ⏳ Pending | 0% |
| 9: Testing & Polish | 3-4 hours | ⏳ Pending | 0% |
| **TOTAL** | **42-54 hours** | | **~40%** |

### Time Remaining: **~25-30 hours** (3-4 days of focused work)

---

## 🎯 Critical Path

```
Phase 2.5 (Runtime Integration)
    ↓
Phase 2.6 (Python Generator) [parallel with 4.5]
    ↓
Phase 4.5 (Startup Test) ← Validates ECC + Display
    ↓
Phase 5 (Matrix Generation) ← Core algorithm
    ↓
Phase 6 (Complete Tile Display) ← Finalize rendering
    ↓
Phase 7 (Complete Encoder) ← Dynamic encoding
    ↓
Phase 8 (Pokédex Integration) ← User-facing feature
    ↓
Phase 9 (Testing & Polish) ← Production ready
```

**Key Insight**: Phase 2.5 unblocks everything by making runtime descriptor-driven. Phase 4.5 provides early visual validation. Phases 5-7 complete the generation pipeline. Phase 8 delivers the feature. Phase 9 polishes for release.

---

## 🔧 Technical Debt & Future Work

### Identified Gaps (from Phase 2 audit)
1. ⚠️ **No V5/V11 runtime support** - Descriptors exist but CGB builds not implemented
2. ⚠️ **Manual descriptor maintenance** - Phase 2.6 will fix (Python generator)
3. ⚠️ **Hard-coded constants remain** - Phase 2.5 will migrate to descriptors
4. ⚠️ **No tree-shaking of unused helpers** - V3 DMG could be smaller
5. ⚠️ **Display position hard-coded** - Phase 2.5 will use descriptor overrides

### Deferred Features (Post-Phase 9)
- **V5 support** (CGB, 81 characters, 5×5 tiles) - Requires WRAM banking
- **V11 support** (tooling-only, 162 characters, 16×16 tiles) - Requires banked WRAM
- **Hall of Fame export** - Larger payloads, persistence strategy needed
- **Compression** - URL shortening for longer data
- **Backend integration** - Live server for QR data collection

### Phase 4+ Preparation (CGB Multi-Version)
When implementing V5/V11 in future:
1. Define `QR_ENABLE_EXTENDED_VERSIONS` build flag
2. Allocate WRAMX sections for large buffers (V5: 791B, V11: 5132B)
3. Use `switch_wram_bank` macro (already stubbed in `macros/qr.asm`)
4. Guard all banked access with `IF DEF(_CGB)`
5. No engine changes needed (descriptors already abstract version)

---

## 📚 Documentation Index

### Planning Documents
- **This file** (`qr-overall-TODO.md`) - Comprehensive roadmap
- `qr-complex-TODO.md` - Multi-version architecture plan (Phases 0-7)
- `qr-routine-midway-TODO.md` - V3 implementation plan (Phases 1-9)
- `qr-phase2-plan.md` - Memory architecture decisions

### Technical Documentation
- `docs/qr-phase0-requirements.md` - Spec analysis, memory budgets
- `docs/qr-phase1-migration.md` - V3 → descriptor migration audit
- `docs/qr-phase2-completion.md` - Phase 2 wrap-up (to be written)

### Code Documentation
- `data/qr/qr_versions.asm` - Version descriptor tables
- `data/qr/qr_ecc_tables.asm` - GF(256) tables, generator polynomials
- `data/qr/qr_constants.asm` - Shared constants
- `engine/qr/dmg/memory.asm` - DMG budget assertions
- `macros/qr.asm` - CGB banking helpers

### Tooling
- `tools/qr_version_metadata.py` - Python descriptor mirror
- `tools/qr_gen_fixtures.py` - Test fixture generator
- `tools/qr_gen_gf256_tables.py` - ECC table generator
- `tools/qr_gen_descriptors.py` - Descriptor ASM generator (Phase 2.6)

### Tests
- `tests/qr/test_alphanumeric.py` - Encoder reference
- `tests/qr/test_ecc.py` - Reed-Solomon reference
- `tests/qr/test_url.py` - URL builder tests

---

## 🚀 Quick Start Guide

### For New Contributors

**To understand the codebase:**
1. Read `qr-phase2-plan.md` (memory architecture decisions)
2. Review `data/qr/qr_versions.asm` (descriptor schema)
3. Check `tools/qr_version_metadata.py` (Python mirror)

**To run tests:**
```bash
pytest tests/qr/ -v                  # Python reference tests
make qr_test.gbc                     # Build test ROM
open qr_test.gbc -a SameBoy.app      # Run in emulator
```

**To modify version metadata:**
1. Edit `tools/qr_version_metadata.py`
2. Run `python3 tools/qr_gen_descriptors.py` (Phase 2.6)
3. Rebuild: `make clean && make`

### For Continuing Work

**Current priority**: Phase 2.5 Runtime Integration
- Start with Task 1: Create `engine/qr/qr_version.asm`
- Then refactor encode/matrix/display to use descriptors
- Validate: All V3 tests pass, no regressions

**After Phase 2.5**: Choose path
- **Option A**: Phase 2.6 (Python generator) for clean foundation
- **Option B**: Phase 4.5 (startup test) for visual validation

---

## 🎓 Lessons Learned

### What Worked Well
1. **Descriptor-driven architecture** - Prepared for multi-version from day 1
2. **Python reference implementations** - Caught bugs before ASM coding
3. **TDD approach** - Test fixtures provided byte-for-byte validation
4. **Log/antilog ECC** - Cleaner than shift-and-XOR polynomial division
5. **Streaming tile pipeline** - Kept DMG RAM budget under 480B

### What Needs Improvement
1. **Runtime doesn't use descriptors yet** - Phase 2.5 will fix
2. **Python/ASM drift risk** - Phase 2.6 generator will prevent
3. **Display code stubbed** - Phase 2.5 Task 4 and Phase 6 will complete
4. **No visual validation yet** - Phase 4.5 will provide scannable proof

### Technical Highlights
- **GF(256) tables**: 768 bytes (5% of 16KB bank)
- **V3 RAM footprint**: 243 bytes (51% of 480B budget)
- **Bank audit**: No cross-bank dependencies, existing macros sufficient
- **CGB preparation**: Macro stubs ready, WRAM banking strategy documented

---

## 📞 Support & References

### QR Code Specification
- ISO/IEC 18004:2015 standard
- [Thonky QR Tutorial](https://www.thonky.com/qr-code-tutorial/)
- Python `qrcode` library (reference implementation)

### Game Boy Development
- [GB ASM Tutorial](https://gbdev.io/gb-asm-tutorial/)
- [Pan Docs](https://gbdev.io/pandocs/)
- RGBDS documentation

### Testing
- PyBoy emulator (Python testing)
- SameBoy emulator (visual validation)
- Smartphone QR scanner apps (end-to-end validation)

---

**Next Action**: Begin Phase 2.5 Task 1 - Create descriptor accessor helpers in `engine/qr/qr_version.asm`
