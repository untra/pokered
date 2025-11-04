#!/usr/bin/env python3
"""
Diagnostic script to check breadcrumb values in qr_test_v3.gbc
This helps identify where the ROM crashes.
"""

import sys
import signal
from tests.qr.gb_harness import GameBoyTestHarness

class TimeoutError(Exception):
    pass

def timeout_handler(signum, frame):
    raise TimeoutError("ROM execution timed out")

def check_breadcrumbs():
    """Run ROM and check all breadcrumb memory locations"""
    print("Starting ROM in PyBoy...")
    harness = GameBoyTestHarness('qr_test_v3.gbc', headless=True)

    # Set 3-second timeout for ROM execution
    print("Running ROM with 3-second timeout...")
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(3)

    try:
        harness.tick(frames=180)  # 3 seconds at 60 fps
        signal.alarm(0)  # Cancel alarm
        print("ROM execution completed within timeout")
    except TimeoutError:
        signal.alarm(0)  # Cancel alarm
        print("⚠️  ROM execution TIMED OUT - likely hanging or infinite loop")

    print("\nChecking breadcrumb values:")
    print("=" * 60)

    # Define all breadcrumb locations
    breadcrumbs = [
        (0xC700, "ROM boot marker", 0xAA),
        (0xC701, "Before DisplayStartupQRTest call", 0xBB),
        (0xC702, "After DisplayStartupQRTest return", 0xCC),
        (0xC100, "Bank number during switch", None),
        (0xC600, "DisplayStartupQRTest entry", 0xDD),
        (0xC610, "GenerateECC complete", 0xAA),
        (0xC612, "Before GenerateQRMatrix", 0xDD),
        (0xC613, "After GenerateQRMatrix", 0xFF),
        (0xC520, "PlaceFinderPatterns entry", 0xB0),
        (0xC521, "PlaceTimingPatterns entry", 0xC0),
        (0xC522, "PlaceAlignmentPattern entry", 0xC5),
        (0xC510, "PlaceDataModules entry", 0xD0),
        (0xC511, "PlaceDataModules initial column", 28),
        (0xC512, "PlaceDataModules current column", None),
        (0xC513, "PlaceDataModules direction", None),
        (0xC514, "Column after decrement", None),
        (0xC515, "Column after timing skip", None),
        (0xC516, "Column before negative check", None),
        (0xC517, "PlaceDataModules exit", 0xDF),
        (0xC518, "Watchdog counter", None),
        (0xC519, "Watchdog timeout error", 0xEE),
    ]

    last_reached = None

    for addr, desc, expected in breadcrumbs:
        value = harness.read_memory(addr)

        # Format output
        status = ""
        if expected is not None:
            if value == expected:
                status = "✓ PASS"
                last_reached = desc
            elif value == 0x00:
                status = "✗ NOT REACHED"
            else:
                status = f"✗ UNEXPECTED (expected 0x{expected:02X})"
        else:
            if value != 0x00:
                status = f"= 0x{value:02X}"
                last_reached = desc
            else:
                status = "= 0x00"

        print(f"${addr:04X}: {desc:40s} = 0x{value:02X} {status}")

    print("=" * 60)
    print("\nDIAGNOSTIC SUMMARY:")
    print("-" * 60)

    # Analyze crash location
    rom_boot = harness.read_memory(0xC700)
    startup_entry = harness.read_memory(0xC600)
    finder_entry = harness.read_memory(0xC520)
    timing_entry = harness.read_memory(0xC521)
    alignment_entry = harness.read_memory(0xC522)
    data_entry = harness.read_memory(0xC510)
    data_exit = harness.read_memory(0xC517)
    watchdog_error = harness.read_memory(0xC519)

    if rom_boot != 0xAA:
        print("❌ ROM DIDN'T BOOT")
        print("   Problem: Crash before ROM initialization")
        print("   Check: qr_test_rom_v3.asm lines 62-67")
    elif startup_entry != 0xDD:
        print("❌ CRASHED BEFORE STARTUP TEST")
        print("   Problem: Crash after boot, before DisplayStartupQRTest")
        print("   Check: qr_test_rom_v3.asm bank switching (line 102)")
    elif finder_entry != 0xB0:
        print("❌ CRASHED BEFORE FINDER PATTERNS")
        print("   Problem: Crash in early QR setup or before PlaceFinderPatterns")
        print("   Check: qr_matrix.asm GenerateQRMatrix (before line 185)")
    elif timing_entry != 0xC0:
        print("❌ CRASH IN PlaceFinderPatterns")
        print("   Problem: Infinite loop or crash in finder pattern placement")
        print("   Location: engine/qr/qr_matrix.asm lines 185-280")
        print("   Likely culprit: PlaceSingleFinder nested loops (lines 235-280)")
        print("\n   RECOMMENDED FIX:")
        print("   - Add breadcrumbs to PlaceSingleFinder row/column loops")
        print("   - Add watchdog counter similar to PlaceDataModules fix")
        print("   - Check for 'dec d; jr nz' underflow bugs")
    elif alignment_entry != 0xC5:
        print("❌ CRASH IN PlaceTimingPatterns")
        print("   Problem: Infinite loop or crash in timing pattern placement")
        print("   Location: engine/qr/qr_matrix.asm lines 405-450")
        print("   Likely culprit: Horizontal or vertical timing loops")
        print("\n   RECOMMENDED FIX:")
        print("   - Add breadcrumbs after each timing loop")
        print("   - Verify loop counters (should be 13 for both)")
        print("   - Check for off-by-one errors")
    elif data_entry != 0xD0:
        print("❌ CRASH IN PlaceAlignmentPattern")
        print("   Problem: Infinite loop or crash in alignment pattern placement")
        print("   Location: engine/qr/qr_matrix.asm lines 454-551")
        print("   Likely culprit: 5×5 pattern drawing loops (lines 475-551)")
        print("\n   RECOMMENDED FIX:")
        print("   - Add breadcrumbs inside 5×5 drawing loops")
        print("   - Check for stack corruption (mismatched push/pop)")
        print("   - Similar nested loop pattern to PlaceSingleFinder")
    elif data_exit != 0xDF:
        if watchdog_error == 0xEE:
            print("❌ WATCHDOG TIMEOUT IN PlaceDataModules")
            print("   Problem: Column loop exceeded 20 iterations")
            print("   Location: engine/qr/qr_matrix.asm lines 587-683")
            print("   The fix was applied but loop still doesn't terminate correctly")
            print("\n   Column progression values:")
            for addr, name in [(0xC511, "Initial"), (0xC512, "Current"),
                              (0xC514, "After -2"), (0xC515, "After skip"),
                              (0xC516, "Before check")]:
                val = harness.read_memory(addr)
                print(f"   ${addr:04X} ({name:12s}): {val:3d} (0x{val:02X})")
        else:
            print("❌ INFINITE LOOP IN PlaceDataModules")
            print("   Problem: PlaceDataModules hanging (watchdog didn't fire)")
            print("   Location: engine/qr/qr_matrix.asm lines 587-683")
            print("   This should have been fixed but ROM may be frozen")
    else:
        print("✅ ALL PATTERN PLACEMENT COMPLETED!")
        print("   All functions executed successfully")
        print("   QR matrix generation completed")

        if watchdog_error == 0xEE:
            print("\n   ⚠️  Warning: Watchdog timeout occurred but loop completed")

        matrix_done = harness.read_memory(0xC613)
        if matrix_done == 0xFF:
            print("   ✅ GenerateQRMatrix returned successfully")
        else:
            print("   ⚠️  GenerateQRMatrix may not have completed")

    print("-" * 60)

    if last_reached:
        print(f"\nLast breadcrumb reached: {last_reached}")

    print("\nFor more details, see:")
    print("  - QR_DEBUG_HANDOFF.md (quick reference)")
    print("  - QR_BREADCRUMB_QUICKREF.md (SameBoy debugger guide)")
    print("  - QR_MATRIX_DEBUG_SESSION.md (full investigation)")

if __name__ == '__main__':
    try:
        check_breadcrumbs()
    except Exception as e:
        print(f"\n❌ Error: {e}", file=sys.stderr)
        sys.exit(1)
