#!/usr/bin/env python3
"""
Quick breadcrumb check with timeout protection
"""

import sys
from pathlib import Path
import signal

# Add tests/qr to path
sys.path.insert(0, str(Path(__file__).parent / "tests" / "qr"))

def timeout_handler(signum, frame):
    raise TimeoutError("Emulation timed out")

def check_breadcrumbs_quick():
    """Run ROM briefly and check breadcrumbs"""
    from gb_harness import GameBoyTestHarness

    rom_path = Path(__file__).parent / "qr_test_v3.gbc"
    print(f"Loading ROM: {rom_path}")

    # Set 10 second timeout
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(10)

    try:
        with GameBoyTestHarness(str(rom_path), headless=True) as harness:
            print("Running ROM for 60 frames (~1 second)...")
            harness.tick(60)

            # Quick check of key breadcrumbs
            boot = harness.read_memory(0xC700)
            before_test = harness.read_memory(0xC701)
            matrix_entry = harness.read_memory(0xC500)
            finder_entry = harness.read_memory(0xC520)
            timing_entry = harness.read_memory(0xC521)
            alignment_entry = harness.read_memory(0xC522)
            data_entry = harness.read_memory(0xC510)

            print(f"\nKey Breadcrumbs:")
            print(f"  Boot ($C700):       ${boot:02X} (expect $AA)")
            print(f"  Before test ($C701): ${before_test:02X} (expect $BB)")
            print(f"  Matrix entry ($C500): ${matrix_entry:02X} (expect $AA)")
            print(f"  Finder entry ($C520): ${finder_entry:02X} (expect $B0)")
            print(f"  Timing entry ($C521): ${timing_entry:02X} (expect $C0)")
            print(f"  Align entry ($C522):  ${alignment_entry:02X} (expect $C5)")
            print(f"  Data entry ($C510):   ${data_entry:02X} (expect $D0)")

            # Diagnosis
            if boot != 0xAA:
                print("\n✗ ROM did not boot!")
            elif before_test != 0xBB:
                print("\n✗ Crash before DisplayStartupQRTest call")
            elif matrix_entry != 0xAA:
                print("\n✗ Crash before GenerateQRMatrix")
            elif finder_entry != 0xB0:
                print("\n✗ Crash before PlaceFinderPatterns")
            elif timing_entry != 0xC0:
                print("\n✗ Crash IN PlaceFinderPatterns")
            elif alignment_entry != 0xC5:
                print("\n✗ Crash IN PlaceTimingPatterns")
            elif data_entry != 0xD0:
                print("\n✗ Crash IN PlaceAlignmentPattern")
            else:
                print("\n✓ Reached PlaceDataModules")

        signal.alarm(0)  # Cancel alarm

    except TimeoutError:
        print("\n⚠️  TIMEOUT: Emulation took too long (ROM likely hanging)")
        signal.alarm(0)

if __name__ == "__main__":
    try:
        check_breadcrumbs_quick()
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
