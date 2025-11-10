⏺ QR Code Matrix Generation Debugging Summary

  Session Overview

  We implemented phase-by-phase visual debugging to identify and fix QR
  code matrix generation bugs by stopping at each major phase and
  displaying the partial matrix.

  ---
  Bugs Found & Fixed

  Bug #1: Finder Pattern 3×3 Interior Shift ✅ FIXED

  - Location: engine/qr/qr_matrix.asm lines 361, 366, 385, 390
  (PlaceSingleFinder)
  - Root Cause: wQRTempRow + 1 and wQRTempCol are adjacent in RAM, so
  writing to wQRTempRow + 1 was actually overwriting wQRTempCol with
  base_col + 1
  - Symptom: 3×3 black interior of finder patterns shifted right by 1 pixel
   (touching right border)
  - Fix: Replaced all wQRTempRow + 1 references with wQRTempBank (dedicated
   temp variable)
  - Files Modified:
    - engine/qr/qr_matrix.asm (4 locations)

  Bug #2: Alignment Pattern 3×3 Interior Overcrowding ✅ FIXED

  - Location: engine/qr/qr_matrix.asm lines 578-592 (PlaceAlignmentPattern
  inner loop)
  - Root Cause #1: Loop termination was using ld a, e (column) instead of
  ld a, d (row)
  - Root Cause #2: pop de was overwriting E register (light/dark flag=0)
  with column value, causing subsequent iterations to draw dark instead of
  light
  - Symptom: Alignment pattern had 6 black modules in center instead of 1
  - Fix:
    a. Changed to use wQRTempBank for starting column (consistency with
  finder fix)
    b. Changed to use wQRTempRow for starting row (stored in WRAM instead
  of stack)
    c. Removed push/pop operations that corrupted E register
  - Files Modified:
    - engine/qr/qr_matrix.asm (lines 578-592)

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

  - Expected: Three 7×7 finder patterns in corners with centered 3×3 black
  interiors
  - Initial Result: ❌ 3×3 interiors shifted right by 1 pixel
  - Fix Applied: wQRTempRow+1 → wQRTempBank substitution
  - Final Result: ✅ All three finders display correctly with proper
  bullseye pattern

  Phase 3: Separators ✅ PASS

  - Expected: White strips around each finder pattern
  - Result: ✅ Separators display correctly
  - No bugs found

  Phase 4: Timing Patterns ✅ PASS

  - Expected: Alternating dark/light lines at row 6 and col 6
  - Result: ✅ Timing patterns display correctly
  - No bugs found

  Phase 5: Alignment Pattern ✅ PASS (after fixes)

  - Expected: 5×5 pattern at (20,20) with single black center dot
  - Initial Result: ❌ 6 black modules in center instead of 1
  - Fixes Applied:
    a. Use wQRTempBank for column storage
    b. Use wQRTempRow for row storage
    c. Remove stack operations that corrupted E register
  - Final Result: ✅ Alignment pattern displays correctly with single
  center dot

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
  - ✅ QR code scans successfully with smartphone

  Scan test URL: HTTP://GBQR.US/001-12345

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

  ---
  Next Steps

  1. Test Phase 6 - Data placement (most complex, likely has bugs)
  2. Test Phase 7 - Mask application (known 50% inversion issue from
  original tests)
  3. Test Phase 8 - Format info (minor issues expected)
  4. Final validation - Run complete QR code generation and scan test
  5. Clean up - Set QR_DEBUG_STOP_AFTER_PHASE EQU 0 for production
  6. Document - Update status files with final results

  Current Status: Phases 2-5 complete and verified ✅Next Phase: Phase 6
  (Data Module Placement)