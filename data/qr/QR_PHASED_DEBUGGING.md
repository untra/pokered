⏺ QR Code Matrix Generation Debugging Summary

  Session Overview

  We implemented phase-by-phase visual debugging to identify and fix QR
  code matrix generation bugs by stopping at each major phase and
  displaying the partial matrix. we are generating a v3 QR code with L compression and bitmask 0 (checkerboard).

  ---
  Phase-by-Phase Testing Results

  Implementation: Debug Stop Points

  Added: QR_DEBUG_STOP_AFTER_PHASE configuration flag in
  data/qr/qr_config.asm
  - 0 = Run to completion
  - 1 = Stop after ClearMatrix
  - 2 = Stop after PlaceFinderPatterns
  - 3 = Stop after PlaceSeparators
  - 4 = Stop after PlaceTimingPatterns
  - 5 = Stop after PlaceAlignmentPattern
  - 6 = Stop after PlaceDataModules
  - 7 = Stop after ApplyFixedMask
  - 8 = Stop after PlaceFormatInfo

  Implementation: Conditional breakpoints in engine/qr/qr_matrix.asm
  (GenerateQRMatrix function)
  - Each phase ends with: IF QR_DEBUG_STOP_AFTER_PHASE == N ... jp 
  .debug_display_and_stop
  - .debug_display_and_stop calls ConvertToTiles and DisplayQRCode, then
  halts

  Phase 2: Finder Patterns ✅ PASS

  Phase 3: Separators ✅ PASS

  Phase 4: Timing Patterns ✅ PASS

  Phase 5: Alignment Pattern ✅ PASS 

  ---
  Remaining Phases to Test

  Phase 6: Data Module Placement

  What to test:
  - Data bits should be placed in zigzag pattern starting from bottom-right
   (28, 28)
  - Should scan right-to-left in vertical strips of 2 columns
  - Should skip all reserved modules (finders, separators, timing,
  alignment, format positions)

  Expected visual:
  - QR code should be mostly filled with data (mix of dark/light modules)
  - Reserved areas should remain untouched (no data overwriting patterns)
  - Data should follow zigzag pattern (visible as diagonal striping)

  Test command:
  # Edit data/qr/qr_config.asm: set QR_DEBUG_STOP_AFTER_PHASE EQU 6
  make clean && make test-rom-v3
  /Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test_v3.gbc

  Potential issues to watch for:
  - Data overwriting reserved areas (finders/timing/alignment corrupted)
  - Wrong starting position (not at 28, 28)
  - Data placed in wrong order (not following zigzag)
  - ~50% data inversion (mask bug bleeding into data placement)

  ---
  Phase 7: Mask Application

  What to test:
  - Mask pattern 0 (checkerboard: flip if (row+col)%2==0) applied to data
  areas only
  - Reserved modules (finders, timing, alignment) should NOT be masked
  - Format info areas should NOT be masked (format written after mask)

  Expected visual:
  - Checkerboard XOR pattern applied to data modules
  - Finders/timing/alignment should remain unchanged from Phase 5
  - Data area should show clear checkerboard influence

  Test command:
  # Edit data/qr/qr_config.asm: set QR_DEBUG_STOP_AFTER_PHASE EQU 7
  make clean && make test-rom-v3
  /Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test_v3.gbc

  Potential issues to watch for:
  - Finders/timing/alignment corrupted (mask applied to reserved areas)
  - Exactly 50% data wrong (mask inverted or applied to all modules)
  - No visible change from Phase 6 (mask not applied at all)
  - Double masking (mask applied twice)

  Critical bug from original test results:
  - Data area was 50.1% correct → mask polarity bug likely
  - Check ApplyFixedMask and IsModuleReserved interaction

  ---
  Phase 8: Format Information

  What to test:
  - Format info bits placed in two strips:
    - Copy 1: Row 8 (cols 0-8, 21-28) + Col 8 (rows 0-8, 22-28)
    - Copy 2: Mirrors of copy 1
  - Format encodes: error correction level (L) + mask pattern (0)
  - Dark module always at (8, 13)

  Expected visual:
  - Complete QR code ready to scan
  - Format info strips visible (specific bit pattern)
  - All patterns intact from Phase 7

  Test command:
  # Edit data/qr/qr_config.asm: set QR_DEBUG_STOP_AFTER_PHASE EQU 8
  make clean && make test-rom-v3
  /Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test_v3.gbc

  Potential issues to watch for:
  - Format bits missing or wrong pattern
  - Format bits overwriting data (should be marked as reserved)
  - QR code still doesn't scan (format info corrupted)

  ---
  Final Test: Complete QR Code (Phase 0)

  Once Phases 6-8 pass visual inspection:

  # Edit data/qr/qr_config.asm: set QR_DEBUG_STOP_AFTER_PHASE EQU 0
  make clean && make test-rom-v3
  /Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test_v3.gbc

  Run Python zone validator:
  python3 -m pytest tests/qr/test_zone_validator.py -v

  Expected results:
  - ✅ Finders: 147/147 modules correct (100%)
  - ✅ Timing: 13/13 modules correct (100%)
  - ✅ Alignment: 25/25 modules correct (100%)
  - ✅ Format: 30/30 bits correct (100%)
  - ✅ Data: >95% correct
  - ✅ QR code is scannable

  ---
  Files Modified This Session

  1. data/qr/qr_config.asm
    - Added QR_DEBUG_STOP_AFTER_PHASE configuration flag
  2. engine/qr/qr_matrix.asm
    - Added .debug_display_and_stop handler
    - Added 8 conditional breakpoints (one per phase)
    - Fixed PlaceSingleFinder: Replaced wQRTempRow + 1 with wQRTempBank (4
  locations)
    - Fixed PlaceAlignmentPattern: Removed push/pop stack ops, use
  wQRTempBank/wQRTempRow for temp storage

  ---
  Key Insights from Debugging

  1. Adjacent RAM variables are dangerous: wQRTempRow + 1 == wQRTempCol
  caused subtle memory corruption
  2. Register preservation is critical: pop de overwrote the E register
  (light/dark flag), causing wrong colors
  3. Visual debugging is powerful: Seeing partial QR codes revealed bugs
  that byte-by-byte comparison couldn't
  4. Similar bugs replicate: Finder and alignment patterns had analogous
  issues (both use nested loops with temp storage)
  5. Ask for post-generation memory inspection; you can build a clean rom and start sameboy,
  and I can run `x/16 $AAFF` commands to inspect memory after QR generation 