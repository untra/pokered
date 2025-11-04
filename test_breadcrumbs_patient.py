#!/usr/bin/env python3
"""
Patient breadcrumb diagnostic - ticks ROM frame by frame until boot marker appears
"""

import sys
from tests.qr.gb_harness import GameBoyTestHarness

def check_breadcrumbs():
    """Run ROM and check all breadcrumb memory locations"""
    print("Starting ROM in PyBoy...")
    harness = GameBoyTestHarness('qr_test_v3.gbc', headless=True)

    # Tick frame by frame and wait for boot marker
    print("Waiting for boot marker (checking every frame for up to 600 frames / 10 seconds)...")
    boot_frame = None
    for frame in range(600):
        harness.tick(frames=1)

        if frame % 60 == 0:
            boot = harness.read_memory(0xC700)
            if boot == 0xAA:
                boot_frame = frame
                print(f"✓ Boot marker detected at frame {frame}")
                # Let it run a bit more
                print("Running 120 more frames (2 seconds) to let QR generation complete...")
                harness.tick(frames=120)
                break

    if boot_frame is None:
        print("✗ Boot marker NEVER appeared after 600 frames")
        print("   This suggests PyBoy compatibility issue or ROM doesn't execute properly")

    print("\nChecking all breadcrumb values:")
    print("=" * 70)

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
    last_reached_addr = None

    for addr, desc, expected in breadcrumbs:
        value = harness.read_memory(addr)

        # Format output
        status = ""
        if expected is not None:
            if value == expected:
                status = "✓"
                last_reached = desc
                last_reached_addr = addr
            elif value == 0x00:
                status = "✗"
            else:
                status = f"? (exp 0x{expected:02X})"
        else:
            if value != 0x00:
                status = f"0x{value:02X}"
                last_reached = desc
                last_reached_addr = addr
            else:
                status = "-"

        print(f"${addr:04X} = 0x{value:02X} {status:10s} {desc}")

    print("=" * 70)

    if last_reached:
        print(f"\n✓ Last breadcrumb reached: {desc} at ${last_reached_addr:04X}")
    else:
        print("\n✗ NO breadcrumbs were reached - ROM did not execute")

    print("\nDIAGNOSTIC:")
    print("-" * 70)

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
        print("❌ ROM DIDN'T BOOT in PyBoy")
        print("")
        print("   However, user reported ROM crashes in SameBoy with 'garbled tiles'.")
        print("   This suggests the issue is PyBoy-specific, NOT a ROM bug.")
        print("")
        print("   RECOMMENDATION: Use SameBoy debugger instead")
        print("   Command: /Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test_v3.gbc")
        print("   Then: Cmd+D to open debugger, check breadcrumbs manually:")
        print("   x $c700; x $c520; x $c521; x $c522; x $c510; x $c517; x $c519")
    elif startup_entry != 0xDD:
        print("❌ CRASHED AFTER BOOT, BEFORE STARTUP TEST")
        print("   Location: qr_test_rom_v3.asm line 103 (BankswitchTo call)")
    elif finder_entry != 0xB0:
        print("❌ CRASHED BEFORE PlaceFinderPatterns")
        print("   Location: GenerateQRMatrix early initialization")
    elif timing_entry != 0xC0:
        print("❌ CRASH IN PlaceFinderPatterns ← MOST LIKELY")
        print("   Location: engine/qr/qr_matrix.asm lines 185-280")
        print("   Suspect: PlaceSingleFinder nested loops (lines 235-280)")
    elif alignment_entry != 0xC5:
        print("❌ CRASH IN PlaceTimingPatterns")
        print("   Location: engine/qr/qr_matrix.asm lines 405-450")
    elif data_entry != 0xD0:
        print("❌ CRASH IN PlaceAlignmentPattern")
        print("   Location: engine/qr/qr_matrix.asm lines 454-551")
    elif data_exit != 0xDF:
        if watchdog_error == 0xEE:
            print("❌ WATCHDOG TIMEOUT IN PlaceDataModules")
            print("   Column loop exceeded 20 iterations")
        else:
            print("❌ INFINITE LOOP IN PlaceDataModules")
    else:
        print("✅ ALL TESTS PASSED!")
        matrix_done = harness.read_memory(0xC613)
        if matrix_done == 0xFF:
            print("   QR matrix generation completed successfully")

    print("-" * 70)

    harness.close()

if __name__ == '__main__':
    try:
        check_breadcrumbs()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
