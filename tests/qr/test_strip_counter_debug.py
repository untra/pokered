#!/usr/bin/env python3
"""
Test script to analyze strip counter debug data from qr_test_v3.gbc

This script runs the QR test ROM and extracts debug instrumentation data
to diagnose why the zigzag data placement loop is terminating prematurely.

Expected behavior:
- ~15 strips should execute (28→26→24→...→2→0, skipping 6→5)
- Column values should progress: 28, 26, 24, 22, 20, 18, 16, 14, 12, 10, 8, 5, 3, 1
  (Note: 7→5 skips column 6 which is timing pattern)
- Final column after sub 2 should be -1 ($FF), triggering underflow exit

Debug Variables:
- wQRDebugStripCounter ($C67D): Number of strips completed
- wQRDebugLastStripColumn ($C67E): Column at last strip completion
- wQRDebugColumnAfterSub ($C67F): Column after 'sub 2' operation
- wQRDebugUnderflowDetected ($C680): $FF if underflow triggered, $00 otherwise
"""

import sys
import os

# Add parent directory to path for shared utilities
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

try:
    from pyboy import PyBoy
except ImportError:
    print("ERROR: PyBoy not installed. Install with: pip install pyboy")
    sys.exit(1)


def run_qr_test_rom():
    """Run qr_test_v3.gbc and extract debug data"""
    rom_path = "qr_test_v3.gbc"

    if not os.path.exists(rom_path):
        print(f"ERROR: {rom_path} not found. Build with: make test-rom-v3")
        return False

    print(f"Running {rom_path}...")

    # Initialize emulator
    pyboy = PyBoy(rom_path, window="null")

    # Run for 10 seconds (enough time for QR generation to complete)
    # QR generation takes ~4-5 seconds on DMG
    target_frames = 60 * 10  # 10 seconds at 60 FPS

    for frame in range(target_frames):
        pyboy.tick()
        if frame % 60 == 0:
            print(f"  Frame {frame}/{target_frames}...", end='\r')

    print(f"\n  Emulation complete!")

    # Extract debug data from WRAM
    # These addresses are from qr_test_v3.sym
    strip_counter = pyboy.memory[0xC175]  # wQRDebugStripCounter
    last_strip_column = pyboy.memory[0xC176]  # wQRDebugLastStripColumn
    column_after_sub = pyboy.memory[0xC177]  # wQRDebugColumnAfterSub
    underflow_detected = pyboy.memory[0xC178]  # wQRDebugUnderflowDetected

    # Additional context: initial column and direction
    initial_column = pyboy.memory[0xC15E]  # wQRDebugInitialColumn
    initial_direction = pyboy.memory[0xC172]  # wQRDebugInitialDirection

    # First capture data
    first_row = pyboy.memory[0xC167]  # wQRDebugFirstRow
    first_col = pyboy.memory[0xC168]  # wQRDebugFirstCol

    # Sequence markers (check which phases executed)
    seq_start = pyboy.memory[0xC160]  # wQRDebugSequenceStart
    seq_start_strip = pyboy.memory[0xC161]  # wQRDebugSequenceStartStrip
    seq_strip_complete = pyboy.memory[0xC16A]  # wQRDebugSequenceStripComplete

    # Placement counter
    placement_counter = pyboy.memory[0xC174]  # wQRDebugPlacementCounter

    # Row iteration counter (NEW)
    row_iteration_count = pyboy.memory[0xC179]  # wQRDebugRowIterationCount

    pyboy.stop()

    # Print results
    print("\n" + "="*70)
    print("STRIP PROGRESSION DEBUG REPORT")
    print("="*70)

    print("\n### Initialization")
    print(f"  Initial column:    {initial_column} (expected: 28)")
    print(f"  Initial direction: {initial_direction} (0=UP, 1=DOWN, expected: 0)")

    print("\n### First Data Placement")
    print(f"  First row:         {first_row} (expected: 28)")
    print(f"  First column:      {first_col} (expected: 28)")

    print("\n### Strip Execution")
    print(f"  Strips completed:  {strip_counter} (expected: ~15)")
    print(f"  Rows in strip:     {row_iteration_count} (expected: 29)")
    print(f"  Last strip column: {last_strip_column}")
    print(f"  Column after sub:  {column_after_sub} ({column_after_sub:02X}h)")
    print(f"  Underflow flag:    {underflow_detected:02X}h (FFh=detected)")

    print("\n### Data Placement Progress")
    print(f"  Placements made:   {placement_counter} (expected: ~560)")

    print("\n### Sequence Markers (execution flow)")
    print(f"  Started:           {seq_start:02X}h (should be 01h)")
    print(f"  First strip:       {seq_start_strip:02X}h (should be 02h)")
    print(f"  Strip complete:    {seq_strip_complete:02X}h (should be 07h)")

    # Analysis
    print("\n" + "="*70)
    print("ANALYSIS")
    print("="*70)

    issues = []

    if strip_counter == 0:
        issues.append("❌ CRITICAL: No strips executed! Loop never started.")
    elif strip_counter == 1:
        issues.append("❌ CRITICAL: Only ONE strip executed! Premature exit after first strip.")
    elif strip_counter < 14:
        issues.append(f"⚠️  WARNING: Only {strip_counter} strips executed (expected 14-15).")
    else:
        issues.append(f"✅ Strip count looks good: {strip_counter} strips")

    if placement_counter == 0:
        issues.append("❌ CRITICAL: No data placements! try_place_bit never succeeded.")
    elif placement_counter < 100:
        issues.append(f"❌ CRITICAL: Only {placement_counter} placements (expected ~560).")
    elif placement_counter < 500:
        issues.append(f"⚠️  WARNING: Only {placement_counter} placements (expected ~560).")
    else:
        issues.append(f"✅ Placement count looks good: {placement_counter}")

    if column_after_sub > 128:  # Negative value (bit 7 set)
        issues.append(f"✅ Underflow correctly detected: column {column_after_sub:02X}h is negative")
    elif strip_counter > 0:
        issues.append(f"❌ BUG: Loop exited but column {column_after_sub} is NOT underflow!")

    print()
    for issue in issues:
        print(f"  {issue}")

    # Diagnosis
    print("\n" + "="*70)
    print("DIAGNOSIS")
    print("="*70)

    if strip_counter == 1 and column_after_sub >= 0 and column_after_sub < 128:
        print("\n  ⚠️  BUG IDENTIFIED: Premature exit after first strip")
        print(f"     - Column after sub 2: {column_after_sub} (not underflow!)")
        print(f"     - Expected: should be 26 and continue looping")
        print(f"     - Likely cause: Column underflow check (bit 7, c) is wrong")
        print(f"                     OR column register 'c' is being corrupted")
        print("\n  RECOMMENDATION: Check if 'c' register is preserved across strip")
        print(f"                  Or check if wQRDataTempCol is being corrupted")

    elif strip_counter == 0:
        print("\n  ⚠️  BUG IDENTIFIED: Loop never executed")
        print("     - Likely cause: Entry condition failed or immediate exit")
        print("\n  RECOMMENDATION: Check column initialization and first loop entry")

    elif strip_counter > 0 and placement_counter < 100:
        print("\n  ⚠️  BUG IDENTIFIED: Strips execute but no data placed")
        print("     - Likely cause: IsModuleReserved always returns reserved")
        print("                     OR fetch_next_byte immediately exhausts data")
        print("\n  RECOMMENDATION: Check wQRTotalCodewords and wQRByteIndex")

    elif strip_counter >= 14 and placement_counter >= 500:
        print("\n  ✅ EXECUTION LOOKS NORMAL!")
        print("     - Strip count and placement count are in expected range")
        print("     - If QR still doesn't scan, bug is likely in:")
        print("       • Zigzag direction logic (UP vs DOWN)")
        print("       • Row calculation")
        print("       • Bit extraction or module setting")

    print("\n" + "="*70)

    return strip_counter >= 14


if __name__ == "__main__":
    success = run_qr_test_rom()
    sys.exit(0 if success else 1)
