# QR Code Implementation - Overall Plan & Status

**Last Updated**: November 9, 2025
**Current Status**: Phase 5 Blocked - Zigzag Placement Bug ⚠️
**Primary Goal**: Scannable QR codes for all 151 Pokémon on Game Boy DMG hardware

---

## 📊 Executive Summary

This document synthesizes the QR code implementation strategy across two parallel development tracks:

1. **Multi-Version Architecture** (`qr-complex-TODO.md`) - Infrastructure for V3/V5/V11 support
2. **V3 Implementation** (`qr-routine-midway-TODO.md`) - Working DMG QR generator

### Current Achievement Status
- ✅ **Phase 0-1**: Foundation, descriptors, ECC tables (100%)
- ✅ **Phase 2**: Memory architecture, bank audit (100%)
- ✅ **Phase 2.5**: Runtime descriptor integration (100%)
- ✅ **Phase 3**: URL Builder (100%)
- ✅ **Phase 4**: Reed-Solomon ECC (100%)
- ⚠️ **Phase 4.5**: Startup QR Test Display (90% - had bugs with precomputed data)
- 🚨 **Phase 5**: QR Matrix Generation (5% - BLOCKED by zigzag bug)
- ⏳ **Phases 6-9**: V3 implementation completion (pending Phase 5 fix)

### Current Blocker
**🚨 CRITICAL BUG**: Zigzag data placement produces completely wrong coordinates (all 20 test placements incorrect)
**Next Major Deliverable**: Fix coordinate calculation in `engine/qr/qr_matrix_data.asm` zigzag loop

---

## 🏗️ Architecture Overview

### Completed Infrastructure (Phases 0-2)

**Descriptor System** (`data/qr/qr_version_data.asm`)
- ✅ 34-byte descriptors for V3, V5, V11
- ✅ Alignment pattern tables (count-prefixed centers)
- ✅ RAM footprint metadata per version
- ✅ SECTION directives + 8KB size assertions
- ✅ **Runtime accessor API implemented** (`engine/qr/qr_version.asm`)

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

### **Phase 2.5: Runtime Descriptor Integration** ✅ **COMPLETE**

**Goal**: Make engine code consume descriptor fields instead of hard-coded constants

**Implementation**: Descriptor accessor API and runtime integration complete

**Completed Tasks**:

1. **Descriptor Accessor Helpers** ✅
   - [✓] Created `engine/qr/qr_version.asm`
   - [✓] Implemented `LoadCurrentVersion` - Sets wCurrentQRVersionPtr to V3 descriptor
   - [✓] Implemented `GetVersionByte` - Reads 8-bit field from current descriptor
   - [✓] Implemented `GetVersionWord` - Reads 16-bit field from current descriptor
   - [✓] Implemented helper functions: `GetModuleCount`, `GetTotalCodewords`, `GetMaxChars`

2. **Encoder Integration** ✅
   - [✓] Added descriptor load in `EncodeAlphanumeric` prologue (line 35)
   - [✓] Replaced URL length validation with `GetMaxChars` call (line 46)
   - [✓] Uses descriptor-driven character count (line 43-44)
   - [✓] V3 output matches existing fixtures byte-for-byte

3. **Matrix Generator Integration** ✅
   - [✓] Added descriptor load in `GenerateQRMatrix` prologue (line 35)
   - [✓] Replaced `QR_MATRIX_BYTES` with descriptor offset 3 read (line 40-41)
   - [✓] Calls `GetModuleCount` for dynamic size (line 70, 98)
   - [✓] Uses descriptor for loop bounds and calculations
   - [✓] Matrix generation matches existing V3 output

4. **Display Implementation** ✅
   - [✓] Tile converter reads matrix dimensions from descriptor
   - [✓] QR codes display correctly at expected position
   - [✓] Visual tests pass (test_visual_qr_display.py)

**Deliverables**:
- ✅ `engine/qr/qr_version.asm` - Descriptor accessor API (100 lines)
- ✅ Refactored `qr_encode.asm`, `qr_matrix.asm` to use descriptors
- ✅ All V3 tests pass (11 passed in test_visual_qr_display.py)
- ✅ **Runtime is now version-agnostic**

**Known Issues** (addressed in architecture review):
- ⚠️ Descriptors not yet included in main.asm (test ROMs only)
- ⚠️ No bank tracking for cross-bank descriptor access
- ⚠️ wCurrentQRVersionPtr missing in extended builds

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

### **Phase 4.5: Startup QR Test Display** ⚠️ **90% - Had Runtime Issues** (2-3 hours)

**Status**: ⚠️ **90% complete** - Worked with precomputed data, but dynamic generation has bugs

**Goal**: Visual validation of ECC implementation via scannable QR on boot

**NOTE**: Oct 24 scanning success was achieved using **precomputed matrix data** from Python. When attempting **dynamic ASM matrix generation**, critical zigzag placement bug discovered (Nov 9).

**Completed Tasks** ✅:

1. ✅ **Matrix integration test infrastructure** (100%)
   - Created `qr_test_rom_v3.asm` - dedicated Version 3 test ROM
   - Created `tests/qr/test_visual_qr_display.py` - comprehensive PyBoy visual tests
   - Build system working
   - Symbol file generation working

2. ✅ **ECC Implementation Validated** (100%)
   - Reed-Solomon error correction working correctly
   - 3 major bugs discovered and fixed during development
   - Polynomial long division algorithm producing correct output
   - GF(256) log/antilog tables validated

3. ✅ **Display Pipeline Working** (100%)
   - `QRStreamMatrixToVRAM` implemented and working
   - `QRBuildTileFromMatrix` converts matrix to 2bpp tiles correctly
   - Screen preparation working (clear screen, set palette)
   - QR code centered and displayed on boot

4. ⚠️ **Dynamic Generation Broken** (0%)
   - Oct 24: QR scanned with **precomputed Python matrix data** ✅
   - Nov 9: Dynamic ASM generation produces **wrong coordinates** ❌
   - Zigzag placement bug discovered (all 20 test placements incorrect)
   - Expected (28,28), actual (18,2) - consistently ~10 rows, ~26 cols off

**Success Criteria**:
- ✅ ROM boots without crashing
- ✅ QR code visible and clear (with precomputed data)
- ⚠️ QR code scans (only with precomputed data, not dynamic generation)
- ✅ **ECC implementation proven end-to-end!**
- ✅ **Display pipeline validated!**
- ❌ **Dynamic matrix generation broken** (zigzag bug)

---

### **Phase 5: QR Matrix Generation** (6-8 hours) - TDD Approach

**Status**: 🚨 **5% complete** - BLOCKED by critical zigzag placement bug

**Goal**: Generate complete QR matrix dynamically (remove precomputed data)

**Current Blocker** 🚨:
- **Zigzag coordinate calculation completely wrong** (discovered Nov 9)
- All 20 test placements have incorrect coordinates
- Expected first: (28, 28) → Actual: (18, 2) - off by ~10 rows, ~26 cols
- Initialization verified correct, bug is in placement loop itself
- See `DEBUGGING_ZIGZAG.md` for detailed analysis

**What's Implemented** ✅:
- Descriptor system with runtime accessors
- Fixed pattern placement (finders, separators, timing, alignment)
- Zigzag loop structure (but coordinate calculation wrong)
- Mask 0 application (checkerboard)
- Comprehensive instrumentation for debugging (13-byte buffer)
- Python reference implementation available (`tests/qr/test_matrix.py`)

**What Needs Fixing** ⚠️:
1. **CRITICAL**: Fix zigzag coordinate calculation (lines 51-215 in qr_matrix_data.asm)
2. All 8 mask patterns + penalty scoring (currently only mask 0)
3. Format information BCH encoding (proper format for all masks)
4. Dynamic reserved module detection (descriptor queries)
5. Validation against Python reference (byte-for-byte)

---

#### **Test-Driven Development Workflow**

**Validation Tool**: `qr_claude_loop.py` - Automated testing with PyBoy

```bash
# After each task implementation:
python3 tools/qr_claude_loop.py --version 3 --compare-matrix --frames 200

# Iteration mode (auto-retry until tests pass):
python3 tools/qr_claude_loop.py --version 3 --compare-matrix --iterate --max-iterations 5
```

**Automated Validation Checks**:
- ✅ wQRMatrix matches expected fixture bytes (106 bytes for V3)
- ✅ VRAM tile rendering correct (16 tiles, 2bpp format)
- ✅ QR code centered on screen (80, 72)
- ✅ Screenshot analysis score ≥95%
- ✅ Python test suite passes (95+ tests)

---

#### **Task 1: Descriptor-Driven Fixed Patterns** (1.5 hours)

**Current Issue**: Finder/alignment positions hard-coded for V3 (lines 102, 104, 108 in qr_matrix.asm)

**Implementation**:
1. [ ] Update `PlaceFinderPatterns` in `engine/qr/qr_matrix.asm`:
   - Replace hard-coded positions with: `module_count - 7` calculation
   - Load module_count from descriptor at function start

2. [ ] Fix `IsModuleReserved` alignment detection (lines 931-939):
   - Query descriptor alignment table (already using `GetAlignmentTablePtr` ✅)
   - Replace hard-coded 18-22 range with dynamic bounds

**Validation**:
```bash
# Generate expected matrix for current implementation
python3 tools/qr_gen_matrix_test.py --version 3

# Run automated validation
python3 tools/qr_claude_loop.py --version 3 --compare-matrix
```

**Success Criteria**:
- ✅ Matrix comparison passes (no mismatches)
- ✅ Code works for V3 without hard-coded positions
- ✅ Ready for V5/V11 (same code, different descriptor)

**Python Reference**: `tests/qr/test_matrix.py` lines 100-150

---

#### **Task 2: Complete Mask Implementation** (2.5 hours)

**Current State**: Only mask 0 implemented (lines 665-713 in qr_matrix.asm)

**Sub-task 2a: All 8 Mask Formulas** (1 hour)
- [ ] Refactor `ApplyMask` to dispatch on mask index (0-7)
- [ ] Implement remaining 7 mask formulas:
  ```
  Mask 0: (row + col) % 2 == 0          [✅ done]
  Mask 1: row % 2 == 0                  [TODO]
  Mask 2: col % 3 == 0                  [TODO]
  Mask 3: (row + col) % 3 == 0          [TODO]
  Mask 4: (row/2 + col/3) % 2 == 0      [TODO]
  Mask 5: (row*col) % 2 + (row*col) % 3 == 0      [TODO]
  Mask 6: ((row*col) % 2 + (row*col) % 3) % 2 == 0 [TODO]
  Mask 7: ((row+col) % 2 + (row*col) % 3) % 2 == 0 [TODO]
  ```
- [ ] Keep XOR approach (applying twice restores original)

**Python Reference**: `tests/qr/test_matrix.py` lines 376-391

**Sub-task 2b: Penalty Scoring** (1 hour)
- [ ] Implement `CalculatePenaltyScore` (currently stub at line 614):
  - **Rule 1**: Consecutive runs ≥5 same color → `3 + (run_length - 5)` penalty
  - **Rule 2**: 2×2 blocks of same color → `+3` each
  - **Rule 3**: 1:1:3:1:1 patterns → `+40` each
  - **Rule 4**: Dark/light balance → `10 × |dark_ratio - 0.5| / 0.05`

**Python Reference**: `tests/qr/test_matrix.py` lines 417-449

**Sub-task 2c: Best Mask Selection** (30 min)
- [ ] Implement `ChooseBestMask` (currently stub at line 641):
  - Loop masks 0-7: apply → score → unapply → track best
  - Return mask index with lowest penalty
- [ ] Wire into `GenerateQRMatrix` (line 79-80, replace hard-coded mask 0)

**Validation After Each Sub-task**:
```bash
# Regenerate expected matrix and validate
python3 tools/qr_gen_matrix_test.py --version 3 --mask-all
python3 tools/qr_claude_loop.py --version 3 --compare-matrix --iterate
```

**Success Criteria**:
- ✅ All 8 masks implemented correctly
- ✅ Penalty scoring within 10% of Python reference (rounding OK)
- ✅ Best mask selection matches Python output
- ✅ Matrix comparison passes

---

#### **Task 3: Format Information Encoding** (1.5 hours)

**Current State**: Hard-coded format pattern (lines 723-762), incomplete coverage

**Sub-task 3a: Precompute Format Strings** (30 min)
- [ ] Generate 8 format values for Error Level L + masks 0-7
- [ ] Create lookup table in `data/qr/qr_constants.asm`:
  ```asm
  QRFormatStrings:  ; 8 × 15 bits (2 bytes each)
      dw $5412, $5125, $5E7C, $5B4B  ; Masks 0-3
      dw $64F9, $61CE, $6CB7, $6980  ; Masks 4-7
  ```
- [ ] Create Python generator: `tools/qr_gen_format_table.py`
  ```bash
  python3 tools/qr_gen_format_table.py > data/qr/qr_format_strings.asm
  ```

**Sub-task 3b: Format Placement Routine** (1 hour)
- [ ] Rewrite `WriteFormatInfo`:
  - Index `QRFormatStrings[mask]` to get 15-bit value
  - Place top-left strip: (8,0)→(8,5), skip (8,6), (8,7)→(8,8), (7,8)→(0,8)
  - Place mirrored strips: top-right + bottom-left per ISO layout
  - Ensure dark module at (8, 13) always set (already done line 759 ✅)
- [ ] Reference: ISO/IEC 18004 §7.9

**Python Reference**: `tests/qr/test_matrix.py` lines 500-520

**Validation**:
```bash
python3 tools/qr_claude_loop.py --version 3 --compare-matrix
```

**Success Criteria**:
- ✅ Format info bits match QR spec exactly
- ✅ Matrix comparison passes
- ✅ QR code still scans correctly

---

#### **Task 4: Dynamic Reserved Detection** (1 hour)

**Current Issue**: `IsModuleReserved` has hard-coded V3 bounds (lines 895-984)

**Implementation**:
- [ ] Load `module_count` from descriptor at function start
- [ ] Calculate finder bounds: `module_count - 7` for top-right/bottom-left
- [ ] Query alignment table for reserved ranges (18-22 for V3, different for V5/V11)
- [ ] Keep format strip checks (row/col 8) as-is (universal)

**Python Reference**: `tests/qr/test_matrix.py` lines 200-250

**Validation**:
```bash
python3 tools/qr_claude_loop.py --version 3 --compare-matrix
```

**Success Criteria**:
- ✅ No hard-coded bounds in `IsModuleReserved`
- ✅ V5/V11 alignment patterns won't be overwritten
- ✅ Matrix comparison passes

---

#### **Task 5: Final Validation & Integration** (1.5 hours)

**Sub-task 5a: Python Fixture Comparison** (1 hour)
- [ ] Generate expected matrices for 5 test URLs:
  ```bash
  python3 tools/qr_gen_matrix_test.py --version 3 --all-test-cases
  ```
- [ ] Run comprehensive validation:
  ```bash
  python3 tools/qr_claude_loop.py --version 3 --compare-matrix --screenshot-dir screenshots/
  ```
- [ ] If mismatch: visualize diff with ASCII art dump
- [ ] Iterate until byte-for-byte match

**Sub-task 5b: Integration Test** (30 min)
- [ ] Update `engine/qr/qr_startup_test.asm`:
  - Remove precomputed matrix load
  - Call `GenerateQRMatrix` dynamically
  - Keep ECC validation (already working ✅)
- [ ] Build → boot → scan with smartphone:
  ```bash
  make clean && make test-rom-v3
  python3 tools/qr_dev_loop.py --version 3 --dump-ram --dump-frames 900
  ```
- [ ] Success criteria: URL reads `HTTP://GBQR.US/` correctly

**Final Validation Checklist**:
- ✅ Matrix comparison: 0 mismatches
- ✅ VRAM tile rendering: 16/16 tiles correct
- ✅ Screenshot analysis: ≥95% score
- ✅ QR code scans with smartphone
- ✅ Python test suite: 95+ tests pass
- ✅ No precomputed data in test ROM

---

#### **Phase 5 Deliverables**

1. **Complete Matrix Generation**:
   - All 8 mask patterns implemented
   - Penalty scoring matching Python within 10%
   - Format info BCH-encoded correctly
   - Descriptor-driven (works for V3/V5/V11)

2. **Validation Proof**:
   - Byte-for-byte match with Python reference
   - Smartphone-scannable QR codes
   - Automated test suite passing
   - Screenshot analysis ≥95%

3. **Test Infrastructure**:
   - `qr_claude_loop.py` integration complete
   - Automated validation pipeline
   - TDD workflow documented

---

#### **TDD Workflow Summary**

**For each task:**
1. ✍️ Write/verify Python reference (if needed)
2. 🔧 Implement ASM code
3. 🧪 Run validation:
   ```bash
   python3 tools/qr_claude_loop.py --version 3 --compare-matrix --iterate
   ```
4. 🔄 Iterate until all checks pass:
   - Matrix bytes match expected
   - VRAM tiles correct
   - Screenshot quality ≥95%
   - Python tests pass
5. ✅ Move to next task

**Iteration Mode Example**:
```bash
# Auto-retry up to 5 times until tests pass
python3 tools/qr_claude_loop.py \
  --version 3 \
  --compare-matrix \
  --iterate \
  --max-iterations 5 \
  --screenshot-dir test_output/screenshots
```

---

#### **Risk Mitigation**

- **Performance**: Mask testing may take 1-2 seconds on DMG (acceptable, optimize in Phase 9)
- **Memory**: No new buffers needed (all in-place operations on wQRMatrix)
- **Correctness**: Python reference provides ground truth for every step
- **Automation**: qr_claude_loop.py catches regressions immediately

---

#### **After Phase 5 Completion**

- ✅ No more precomputed matrix data
- ✅ Fully dynamic QR generation
- ✅ Code ready for V5/V11 (descriptor-driven)
- → **Phase 6**: Polish tile converter (text, input handling) - 1-2 hours
- → **Phase 7**: Complete encoder (dynamic encoding) - 2-3 hours
- → **Phase 8**: Pokédex integration - 2-3 hours
- → **Phase 9**: Final testing & optimization - 3-4 hours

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

### Overall Completion: **~42%** (adjusted for zigzag bug)

| Phase | Effort | Status | Progress |
|-------|--------|--------|----------|
| 0: Requirements | 2 hours | ✅ Complete | 100% |
| 1: Foundation & Descriptors | 6 hours | ✅ Complete | 100% |
| 2: Memory Architecture | 4 hours | ✅ Complete | 100% |
| 2.5: Runtime Integration | 4-6 hours | ✅ Complete | 100% |
| 2.6: Python Generator | 2-3 hours | ⏳ Pending | 0% |
| 2.7: Documentation | 1 hour | ⏳ Pending | 0% |
| 3: URL Builder | 2 hours | ✅ Complete | 100% |
| 4: Reed-Solomon ECC | 3 hours | ✅ Complete | 100% |
| **4.5: Startup QR Test** | **2-3 hours** | **⚠️ 90%** | **90%** (precomputed only) |
| **5: Matrix Generation** | **6-8 hours** | **🚨 BLOCKED** | **5%** (zigzag bug) |
| 6: Tile Converter | 3-4 hours | 🔄 In Progress | 50% |
| 7: Encoder (ASM) | 2-3 hours | 🔄 In Progress | 50% |
| 8: Pokédex Integration | 2-3 hours | ⏳ Pending | 0% |
| 9: Testing & Polish | 3-4 hours | ⏳ Pending | 0% |
| **TOTAL** | **42-54 hours** | | **~42%** |

### Time Remaining: **~25-30 hours** (3-4 days of focused work, including debugging)

---

## 🎯 Critical Path

```
✅ Phase 2.5 (Runtime Integration) - COMPLETE
    ↓
⚠️ Phase 4.5 (Startup Test) - 90% (worked with precomputed data)
    ↓
🚨 Phase 5 (Matrix Generation) ← **BLOCKED** - Zigzag bug
    ↓   (Must fix coordinate calculation first!)
    ↓
Phase 6 (Complete Tile Display) ← Finalize rendering
    ↓
Phase 7 (Complete Encoder) ← Dynamic encoding
    ↓
Phase 8 (Pokédex Integration) ← User-facing feature
    ↓
Phase 9 (Testing & Polish) ← Production ready

[Optional parallel track: Phase 2.6 (Python Generator) - Code quality improvement]
```

**Key Insight**: Oct 24 scanning success proved display pipeline works with precomputed data. However, dynamic ASM matrix generation has a critical zigzag placement bug (discovered Nov 9). All 20 test placements produce wrong coordinates. Must fix `engine/qr/qr_matrix_data.asm` coordinate calculation before proceeding to later phases. See `DEBUGGING_ZIGZAG.md` for detailed analysis.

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

## 🎉 Achievements & 🚨 Current Blocker

### Oct 24 Achievement
**Phase 4.5 milestone** - Successfully scanned a QR code generated with **precomputed Python matrix data** and displayed by the Game Boy! The display pipeline (Matrix → Tile conversion → VRAM display) validated end-to-end.

**Decoded URL**: `HTTP://GBQR.US/` ✅

This proved the **display technology works**. However, the **dynamic ASM matrix generation** was not tested at that time.

### Nov 9 Critical Bug Discovery 🚨
**Zigzag placement bug** - When attempting dynamic ASM matrix generation, discovered all 20 test placements produce completely wrong coordinates:
- Expected first: `(28, 28)` → Actual: `(18, 2)`
- Consistently ~10 rows and ~26 columns off
- Initialization verified correct, bug is in placement loop

**Impact**: QR codes do not scan with dynamically generated matrices.

---

**Next Action**: Fix zigzag coordinate calculation in `engine/qr/qr_matrix_data.asm` (see `DEBUGGING_ZIGZAG.md` for detailed analysis)
