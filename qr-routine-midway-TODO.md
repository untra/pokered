# QR Code Implementation - Midway Revised Plan

**Status**: Phase 4 Complete ✅ | Starting Phase 4.5
**Date**: October 18, 2025

## Progress Summary

### ✅ **Completed Phases**

#### Phase 1: Foundation (4 hours) - COMPLETE
- [x] File structure created
- [x] RAM buffers defined
- [x] Test infrastructure established
- [x] Python reference implementations

#### Phase 2: URL Builder (2 hours) - COMPLETE
- [x] `BuildQRURL` implemented
- [x] Configurable and reusable
- [x] URL length validation
- [x] Tests verify correctness

#### Phase 3: Alphanumeric Encoder (3 hours) - COMPLETE
- [x] Alphanumeric lookup table
- [x] Pair encoding algorithm
- [x] Padding implementation
- [x] Python tests passing

#### Phase 4: Reed-Solomon ECC (3 hours) - COMPLETE ✅
- [x] GF(256) table generator
- [x] Log/antilog multiplication method
- [x] GenerateECC implementation
- [x] 17/17 Python tests passing
- [x] ROM builds successfully
- [x] Test harness integrated
- **Pending**: Emulator validation

---

## 🎯 **REVISED IMPLEMENTATION ORDER**

The remaining phases have been reordered to validate ECC immediately and provide
a logical progression from validation through completion.

---

### **Phase 4.5: Startup QR Test Display** (2-3 hours) ⚡ **CURRENT**

**Purpose**: Prove ECC works by displaying a scannable QR code on game startup

**Why This First**:
- Visual validation of ECC implementation
- User can scan with phone to verify
- Builds confidence before implementing remaining components
- Provides testbed for tile rendering

**Tasks**:
1. **Generate Precomputed Test Data**
   - [x] Create `tools/qr_gen_startup_test.py`
   - [ ] Generate encoded data for "HTTP://GBQR.US/"
   - [ ] Generate complete QR matrix (29×29)
   - [ ] Output assembly include files

2. **Create Test Display Routine**
   - [ ] Implement `engine/qr/qr_startup_test.asm`
   - [ ] Copy test URL to `wQRURLBuffer`
   - [ ] Copy precomputed encoded data to `wQRCodewords`
   - [ ] **Call GenerateECC (THE ACTUAL TEST!)**
   - [ ] Copy precomputed QR matrix to buffer
   - [ ] Call stub tile converter
   - [ ] Call stub display routine
   - [ ] Wait 3 seconds, then continue boot

3. **Create Stub Functions**
   - [ ] `ConvertToTiles` (minimal/stub for now)
   - [ ] `DisplayQRToScreen` (minimal/stub for now)
   - Both can use precomputed data initially

4. **Integrate into Startup**
   - [ ] Modify `home/init.asm` line ~108
   - [ ] Add call to `DisplayStartupQRTest` before title screen
   - [ ] Ensure proper bank switching

5. **Test and Validate**
   - [ ] Build ROM
   - [ ] Boot in SameBoy
   - [ ] Verify QR displays
   - [ ] Screenshot QR code
   - [ ] **Scan with smartphone - VALIDATION COMPLETE!**

**Success Criteria**:
- ✅ ROM boots without crashing
- ✅ QR code visible on startup (3 seconds)
- ✅ QR code scannable with phone
- ✅ URL reads "HTTP://GBQR.US/"
- ✅ ECC implementation proven correct!

**Deliverables**:
- `tools/qr_gen_startup_test.py` - Test data generator
- `data/qr/test_url_encoded.asm` - Precomputed encoded URL
- `data/qr/test_qr_matrix.asm` - Precomputed QR matrix
- `engine/qr/qr_startup_test.asm` - Startup test display
- Modified `home/init.asm` - Integrated test call
- **Working, scannable QR code on game boot!** 🎉

---

### **Phase 5: QR Matrix Generation** (6-8 hours)

**Purpose**: Generate QR code matrix from codewords

**Prerequisites**: Phase 4.5 complete (ECC validated)

**Tasks**:

1. **Fixed Patterns** (2 hours)
   - [ ] Create `data/qr/qr_fixed_patterns.asm`
   - [ ] RLE-encode finder patterns (3 corners, 7×7 each)
   - [ ] Separators (8 pixels wide around finders)
   - [ ] Timing patterns (row 6, column 6)
   - [ ] Alignment pattern at (20,20)
   - [ ] Format info placeholder (15 bits)

2. **Module Placement** (2 hours)
   - [ ] Implement `PlaceFixedPatterns` in `engine/qr/qr_matrix.asm`
   - [ ] Initialize 29×29 module buffer
   - [ ] Place all fixed patterns
   - [ ] Mark reserved modules

3. **Data Zigzag** (2 hours)
   - [ ] Implement `PlaceDataZigzag`
   - [ ] Start at bottom-right (28,28)
   - [ ] Zigzag upward in 2-column strips
   - [ ] Skip column 6 (timing pattern)
   - [ ] Place codeword bits in available modules

4. **Masking** (2-3 hours)
   - [ ] Implement `TestMasks` (8 patterns)
   - [ ] Apply each mask to data region
   - [ ] Calculate penalty scores:
     - Adjacent modules (same color)
     - 2×2 blocks
     - 1:1:3:1:1 patterns
     - Dark module proportion
   - [ ] Choose mask with lowest penalty
   - [ ] Apply winning mask

5. **Format Information** (1 hour)
   - [ ] Implement `WriteFormatInfo`
   - [ ] Encode: Error Level L (01) + Mask Pattern (3 bits)
   - [ ] Generate BCH(15,5) error correction
   - [ ] Write to designated positions (around finders)

**Test Strategy**:
- Compare generated matrices with Python qrcode library
- Verify all test URLs generate scannable codes
- Validate mask selection matches reference

**Deliverables**:
- Complete QR matrix generation pipeline
- All 5 test fixtures generate correct matrices
- Replace precomputed matrix in Phase 4.5 test

---

### **Phase 6: Tile Converter & Display** (3-4 hours)

**Purpose**: Convert QR matrix to Game Boy tiles and display on screen

**Prerequisites**: Phase 5 complete (matrix generation works)

**Tasks**:

1. **Module to Tile Conversion** (2 hours)
   - [ ] Implement `ConvertToTiles` in `engine/qr/qr_display.asm`
   - [ ] Add 3-pixel white border to 29×29 matrix → 32×32 canvas
   - [ ] Divide into 4×4 grid of 8×8 tiles (16 tiles total)
   - [ ] For each tile:
     - Extract 8×8 module region
     - Convert modules to 2bpp format:
       - Black module = $FF (both bit planes)
       - White module = $00 (both bit planes)
     - Store in `wQRTileBuffer[tile_index * 16]`
   - [ ] Output: 256 bytes (16 tiles × 16 bytes each)

2. **VRAM Display** (1-2 hours)
   - [ ] Implement `DisplayQRCode`
   - [ ] Wait for VBlank
   - [ ] Copy tiles to VRAM:
     ```asm
     ld hl, wQRTileBuffer
     ld de, vChars2
     ld bc, 256
     call CopyVideoData
     ```
   - [ ] Set up tilemap (4×4 centered grid):
     - Center position: vBGMap0 + (6×32) + 8
     - Write tile indices 0-15 in row-major order
   - [ ] Add "SCAN TO SHARE" text above/below QR
   - [ ] Handle B button to exit

3. **Replace Stubs** (30 min)
   - [ ] Replace stub `ConvertToTiles` in Phase 4.5 test
   - [ ] Replace stub `DisplayQRToScreen` in Phase 4.5 test
   - [ ] Test that startup QR still works

**Test Strategy**:
- Display test QR on startup (replace Phase 4.5 stubs)
- Verify tiles render correctly
- Check alignment and centering
- Scan with phone to validate

**Deliverables**:
- Working tile conversion
- Clean QR display on screen
- Text prompts
- Button input handling

---

### **Phase 7: Complete URL Builder & Alphanumeric Encoder** (2-3 hours)

**Purpose**: Finish the data encoding pipeline (move from Python to Assembly)

**Prerequisites**: Phases 5-6 complete (display pipeline works)

**Note**: URL building was done in Phase 2, but encoding was done in Python.
Now we implement encoding in assembly.

**Tasks**:

1. **Alphanumeric Encoder** (2-3 hours)
   - [ ] Create lookup table in `data/qr/qr_constants.asm`:
     - Map characters '0'-'9', 'A'-'Z', space, and symbols to 0-44
     - Table: 45 bytes
   - [ ] Implement `EncodeAlphanumeric` in `engine/qr/qr_encode.asm`:
     - Add mode indicator: 0010 (4 bits)
     - Add character count (9 bits for V3)
     - Encode character pairs:
       - value = (C1_index × 45) + C2_index
       - Store as 11 bits
     - Handle odd character (6 bits)
     - Pad to byte boundary with 0000
     - Fill remainder with $EC, $11 alternating
   - [ ] Output to `wQRCodewords[0-43]`

2. **Integration** (30 min)
   - [ ] Test with Phase 2's URL builder
   - [ ] Verify output matches Python reference
   - [ ] Replace precomputed encoded data in Phase 4.5 test

**Test Strategy**:
- Compare assembly output with Python byte-for-byte
- Test all 5 fixture URLs
- Validate against test_alphanumeric.py

**Deliverables**:
- Assembly alphanumeric encoder
- URL → Codewords pipeline complete
- Python tests validate assembly output

---

### **Phase 8: Pokédex Integration** (2-3 hours)

**Purpose**: Add QR code option to Pokédex menu

**Prerequisites**: All generation components complete (Phases 4-7)

**Tasks**:

1. **Menu Modification** (1 hour)
   - [ ] Research `engine/menus/pokedex.asm`:
     - Locate `HandlePokedexSideMenu`
     - Find menu item handling code
     - Understand cursor and selection logic
   - [ ] Modify menu:
     - Change max items from 3 to 4
     - Add "QR CODE" menu text
     - Add selection handler

2. **QR Screen Flow** (1-2 hours)
   - [ ] Create `ShowQRCodeScreen` in `engine/qr/qr_main.asm`
   - [ ] Pipeline:
     1. Display "GENERATING..." message
     2. Call `BuildQRURL` (wPlayerID + wPokedexNum)
     3. Call `EncodeAlphanumeric`
     4. Call `GenerateECC` ← **Already validated!**
     5. Call `GenerateQRMatrix`
     6. Call `ConvertToTiles`
     7. Call `DisplayQRCode`
     8. Wait for B button
     9. Return to Pokédex
   - [ ] Handle errors gracefully
   - [ ] Restore screen state on exit

**Test Strategy**:
- Test with all 3 starters
- Test with all Pokémon #1-151
- Verify URLs are correct format
- Scan multiple QR codes

**Deliverables**:
- Working Pokédex QR menu
- Full generation pipeline integrated
- All 151 Pokémon generate scannable QR codes

---

### **Phase 9: Testing & Optimization** (3-4 hours)

**Purpose**: Validate, optimize, and document

**Prerequisites**: Full implementation complete

**Tasks**:

1. **Comprehensive Testing** (1-2 hours)
   - [ ] Test all 151 Pokémon:
     - Generate QR code
     - Scan with phone
     - Verify URL format
     - Check for crashes
   - [ ] Test edge cases:
     - Trainer ID 0x0000
     - Trainer ID 0xFFFF
     - All species
   - [ ] Memory validation:
     - Check RAM usage ≤ 480 bytes
     - Verify no stack overflow
     - Check VRAM doesn't corrupt

2. **Performance Profiling** (1 hour)
   - [ ] Measure generation time:
     - URL building: ?
     - Encoding: ?
     - ECC: ~28ms (estimated)
     - Matrix: ?
     - Tiles: ?
     - Display: ?
     - **Total: < 3 seconds** (target)
   - [ ] Optimize if needed:
     - Unroll tight loops
     - Cache frequent lookups
     - Reduce memory copies

3. **QR Code Validation** (1 hour)
   - [ ] Scan QR codes with multiple phones
   - [ ] Test different QR scanner apps
   - [ ] Test partially damaged codes (verify error correction)
   - [ ] Verify URLs load correctly (if backend exists)

4. **Documentation** (1 hour)
   - [ ] Update README with:
     - How to use QR feature
     - Technical implementation details
     - TDD lessons learned
   - [ ] Create user guide
   - [ ] Document any known limitations
   - [ ] Add troubleshooting section

**Success Criteria**:
- ✅ All 151 Pokémon work
- ✅ Generation time < 3 seconds
- ✅ QR codes scan reliably
- ✅ ROM size within budget
- ✅ RAM usage within budget
- ✅ No crashes or glitches

**Deliverables**:
- Complete test results
- Performance metrics
- User documentation
- Final ROM ready for release

---

## Timeline & Estimates

| Phase | Effort | Status | Completion |
|-------|--------|--------|------------|
| 1: Foundation | 4 hours | ✅ Complete | 100% |
| 2: URL Builder | 2 hours | ✅ Complete | 100% |
| 3: Alphanumeric (Python) | 3 hours | ✅ Complete | 100% |
| 4: Reed-Solomon ECC | 3 hours | ✅ Complete | 100% |
| **4.5: Startup QR Test** | **2-3 hours** | **🔄 In Progress** | **20%** |
| 5: Matrix Generation | 6-8 hours | ⏳ Pending | 0% |
| 6: Tile Converter | 3-4 hours | ⏳ Pending | 0% |
| 7: Encoder (Assembly) | 2-3 hours | ⏳ Pending | 0% |
| 8: Pokédex Integration | 2-3 hours | ⏳ Pending | 0% |
| 9: Testing & Polish | 3-4 hours | ⏳ Pending | 0% |
| **TOTAL** | **30-37 hours** | **12/37 complete** | **32%** |

**Estimated Completion**: 3-4 more days of focused work

---

## Current Focus: Phase 4.5 Tasks

### ✅ Completed
1. Plan revision and reordering
2. Create `tools/qr_gen_startup_test.py`

### 🔄 In Progress
3. Run generator to create test data

### ⏳ Up Next
4. Create `engine/qr/qr_startup_test.asm`
5. Create stub tile/display functions
6. Modify `home/init.asm`
7. Build and test
8. **Scan QR with phone!** 📱

---

## Why This Approach Works

### Immediate Validation
- Phase 4.5 proves ECC works **right now**
- Visual confirmation before investing more time
- User participation (scan the QR!)

### Logical Progression
1. **Validate ECC** (Phase 4.5) ← Proves foundation is solid
2. **Build Matrix** (Phase 5) ← Core QR generation
3. **Render Tiles** (Phase 6) ← Display pipeline
4. **Encode Data** (Phase 7) ← Dynamic content
5. **Integrate** (Phase 8) ← User-facing feature
6. **Polish** (Phase 9) ← Production ready

### Risk Mitigation
- Each phase has clear deliverables
- Testable at every step
- Can stop/pivot if issues found
- Python reference for validation

### Incremental Complexity
- Start with precomputed data (simple)
- Replace stubs with real implementations (gradual)
- Build on proven components (safe)

---

## Success Metrics

### Phase 4.5 Success
- [ ] ROM boots without crashes
- [ ] QR code displays for 3 seconds
- [ ] QR code is scannable
- [ ] URL reads "HTTP://GBQR.US/"
- [ ] ECC proven to work!

### Final Success (Phase 9)
- [ ] All 151 Pokémon have working QR codes
- [ ] Each QR generates in < 3 seconds
- [ ] QR codes scan reliably on smartphones
- [ ] ROM size: ~1.7KB used (well under 16KB bank limit)
- [ ] RAM usage: ~405 bytes (under 480 byte limit)
- [ ] Zero crashes in normal use
- [ ] Documentation complete

---

## Notes & Lessons Learned

### TDD Approach
- Python reference implementation was invaluable
- Test fixtures caught bugs early
- Byte-for-byte comparison ensures correctness
- Emulator validation is the final proof

### Log/Antilog Tables
- Much cleaner than shift-and-XOR
- Faster execution
- Easier to understand and debug
- Table generation script is powerful

### Single-Block Simplicity
- V3-L's single block is much simpler than V11-M
- No interleaving complexity
- Straightforward implementation
- Good choice for Game Boy constraints

### What's Next
- Phase 4.5 will prove our foundation
- Confidence to complete remaining phases
- Clear path to working feature
- Scannable QR codes on a Game Boy! 🎮

---

**Last Updated**: October 18, 2025
**Current Phase**: 4.5 - Startup QR Test Display
**Next Milestone**: Scannable QR code on game boot
