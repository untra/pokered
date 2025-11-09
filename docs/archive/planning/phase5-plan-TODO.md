# Phase 5: QR Matrix Generation Implementation Plan

## Current State Analysis
✅ **Strong foundation already in place:**
- Descriptor system complete with runtime accessors (`qr_version.asm`)
- Fixed pattern placement working (finders, separators, timing, alignment)
- Data placement zigzag logic implemented
- Basic mask 0 application functional
- Python reference implementation available (`test_matrix.py`)
- qrc1 reference available for zigzag intuition

⚠️ **What needs completion:**
1. **Fixed Patterns**: Hard-coded V3 positions → descriptor-driven
2. **Reserved Module Detection**: Hard-coded bounds → descriptor-driven alignment query
3. **Masking**: Only mask 0 → all 8 masks with penalty scoring
4. **Format Information**: Simplified stub → proper BCH-encoded format strips
5. **Validation**: No testing harness → Python comparison fixtures

## Implementation Plan (6-8 hours)

### **Task 1: Descriptor-Driven Fixed Patterns** (1.5 hours)
**Files**: `engine/qr/qr_matrix.asm`, `data/qr/qr_fixed_patterns.asm` (new)

**Current issue**: Finder positions hard-coded (lines 102, 104, 108), alignment at 20,20 hard-coded
**Solution**:
- Replace `PlaceFinderPatterns` top-right/bottom-left with descriptor-driven calc: `module_count - 7`
- Already using `GetAlignmentTablePtr` (line 334) ✅ — keep this approach
- Fix `IsModuleReserved` alignment check (lines 931-939) to query descriptor table instead of hard-coded 18-22 range
- Create `data/qr/qr_fixed_patterns.asm` with RLE-encoded pattern templates (optional optimization for later)

**Deliverable**: Finders/alignment work for V3/V5/V11 with same code

---

### **Task 2: Complete Mask Implementation** (2.5 hours)
**Files**: `engine/qr/qr_matrix.asm`

**Current state**: Only mask 0 implemented (lines 665-713)
**Target**: All 8 masks + penalty scoring

#### 2a. Implement All 8 Mask Formulas (1 hour)
- Refactor `ApplyMask` to dispatch on mask index 0-7
- Implement mask formulas per spec (test_matrix.py:376-391):
  ```
  0: (row + col) % 2 == 0          [✅ done]
  1: row % 2 == 0
  2: col % 3 == 0
  3: (row + col) % 3 == 0
  4: (row/2 + col/3) % 2 == 0
  5: (row*col) % 2 + (row*col) % 3 == 0
  6: ((row*col) % 2 + (row*col) % 3) % 2 == 0
  7: ((row+col) % 2 + (row*col) % 3) % 2 == 0
  ```
- Keep XOR approach (applying twice = restore) for testing

#### 2b. Implement Penalty Scoring (1 hour)
- Implement `TestMaskPattern` (currently stub at line 614)
- **Rule 1**: Consecutive runs ≥5 same color → `3 + (run_length - 5)` penalty
- **Rule 2**: 2x2 blocks of same color → `+3` each
- **Rule 3**: 1:1:3:1:1 patterns (simplified) → `+40` each
- **Rule 4**: Dark/light balance → `10 x |dark_ratio - 0.5| / 0.05`
- Reference: `test_matrix.py:417-449` for Python logic

#### 2c. Best Mask Selection (30 min)
- Implement `ChooseBestMask` (currently stub at line 641)
- Loop masks 0-7: apply → score → unapply → track best
- Return mask index with lowest penalty
- Wire into `GenerateQRMatrix` line 79-80

**Deliverable**: Optimal mask selection matching Python output

---

### **Task 3: Format Information Encoding** (1.5 hours)
**Files**: `engine/qr/qr_matrix.asm`, `data/qr/qr_constants.asm`

**Current state**: Hard-coded pattern (lines 723-762), incomplete coverage
**Target**: Proper BCH(15,5) encoding for all 8 masks

#### 3a. Precompute Format Strings (30 min)
- Generate 8 format values for Level L + mask 0-7
- Formula: `format = ((error_level << 3) | mask) ^ 0x5412` after BCH
- Create lookup table in `qr_constants.asm`:
  ```asm
  QRFormatStrings:  ; 8 x 15 bits (2 bytes each)
      dw $5412, $5125, $5E7C, ...  ; Mask 0-7
  ```
- Use Python to generate: `tools/qr_gen_format_table.py` (or hand-compute)

#### 3b. Format Placement Routine (1 hour)
- Rewrite `WriteFormatInfo` to:
  - Index `QRFormatStrings[mask]` to get 15-bit value
  - Place top-left strip: (8,0)-(8,5), skip (8,6), continue (8,7)-(8,8), then (7,8)-(0,8)
  - Place mirrored: top-right + bottom-left per ISO layout
  - Ensure dark module at (8,13) always set (already done line 759 ✅)
- Reference: ISO/IEC 18004 §7.9, test_matrix.py:500-520

**Deliverable**: Scannable format info for all masks

---

### **Task 4: Dynamic Reserved Detection** (1 hour)
**Files**: `engine/qr/qr_matrix.asm`

**Current issue**: `IsModuleReserved` has hard-coded V3 bounds (lines 895-984)
**Solution**:
- Load `module_count` from descriptor at function start
- Calculate finder bounds: `module_count - 7` for top-right/bottom-left
- Query alignment table to build reserved ranges (18-22 for V3, but 4-8/28-32 for V5)
- Keep format strip checks (row/col 8) as-is (universal across versions)

**Deliverable**: V5/V11 alignment patterns won't be stomped by data placement

---

### **Task 5: Validation & Testing** (1.5 hours)

#### 5a. Python Fixture Comparison (1 hour)
- Use `tools/qr_gen_matrix_test.py` to generate expected matrices for 5 test URLs
- Dump `wQRMatrix` from ASM after `GenerateQRMatrix`
- Byte-for-byte comparison script
- If mismatch: visualize diff (ASCII art)

#### 5b. Integration Test (30 min)
- Update `engine/qr/qr_startup_test.asm` line 34:
  - Remove precomputed matrix load
  - Call `GenerateQRMatrix` dynamically
  - Keep ECC validation (already done in Phase 4)
- Build → boot → scan QR code with smartphone
- Success criteria: URL reads "HTTP://GBQR.US/" correctly

**Deliverable**: Working end-to-end matrix generation

---

## Task Dependencies & Order
```
1. Descriptor-driven patterns (unlocks V5/V11)
   ↓
2. Complete masking (core correctness)
   ↓
3. Format info (scannability)
   ↓
4. Reserved detection (data integrity)
   ↓
5. Validation (proof of correctness)
```

## Risk Mitigation
- **Timing**: DMG Z80 @ 4MHz is slow — mask testing may take 1-2 seconds. Acceptable for now, optimize in Phase 9 if needed.
- **Memory**: No new buffers required (all in-place operations on `wQRMatrix`)
- **Correctness**: Python reference provides ground truth for every step

## Success Metrics
✅ All 8 mask patterns implemented
✅ Penalty scoring matches Python within 10% (rounding differences OK)
✅ Format info bits match QR spec exactly
✅ V3 test URLs scan correctly
✅ Code is version-agnostic (module_count from descriptor)

## Next Steps After Phase 5
- Phase 4.5: Replace precomputed matrix in startup test
- Phase 6: Complete tile converter display
- Phase 7: Dynamic URL encoding (remove precomputed data)
