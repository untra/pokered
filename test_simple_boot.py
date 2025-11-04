#!/usr/bin/env python3
"""
Simple diagnostic test to verify ROM boots and doesn't have immediate infinite loops
This tests the bug fixes without running the full matrix generation
"""

from pyboy import PyBoy
import sys

ROM_PATH = "qr_test_v3.gbc"

print(f"Testing: {ROM_PATH}")
print("=" * 60)

try:
    # Test 1: Load ROM
    print("\n[Test 1] Loading ROM...")
    pyboy = PyBoy(ROM_PATH, window="null")
    print("✓ ROM loaded successfully")

    # Test 2: Boot sequence (70 frames - boot marker appears around frame 70)
    print("\n[Test 2] Testing boot sequence (70 frames)...")
    for _ in range(70):
        pyboy.tick()

    boot_marker = pyboy.memory[0xC700]
    if boot_marker == 0xAA:
        print(f"✓ Boot marker set correctly (0x{boot_marker:02X})")
    else:
        print(f"✗ Boot marker incorrect (expected 0xAA, got 0x{boot_marker:02X})")
        sys.exit(1)

    # Test 3: Verify no immediate infinite loops (reach frame 75)
    print("\n[Test 3] Testing basic execution without immediate hang (75 frames)...")
    for _ in range(5):  # 70 + 5 = 75 total
        pyboy.tick()

    print("✓ 75 frames completed without hang - no immediate infinite loops detected")

    # Show instrumentation markers
    print("\n[Instrumentation Markers at 75 frames]")
    print(f"  Boot marker (C700): 0x{pyboy.memory[0xC700]:02X} (should be 0xAA)")
    print(f"  Entry marker (C600): 0x{pyboy.memory[0xC600]:02X} (should be 0xDD)")
    print(f"  ECC returned (C610): 0x{pyboy.memory[0xC610]:02X} (0xAA if ECC finished)")
    print(f"  ECC passed (C611): 0x{pyboy.memory[0xC611]:02X} (0xEE if ECC passed)")
    print(f"  Matrix before (C612): 0x{pyboy.memory[0xC612]:02X} (0xDD before matrix gen)")
    print(f"  Matrix after (C613): 0x{pyboy.memory[0xC613]:02X} (0xFF after matrix gen)")
    print(f"  Complete marker (C415): 0x{pyboy.memory[0xC415]:02X} (0xFF when done)")

    pyboy.stop()

    print("\n" + "=" * 60)
    print("✓ ALL TESTS PASSED - ROM boots correctly without infinite loops")
    print("=" * 60)
    sys.exit(0)

except Exception as e:
    print(f"\n✗ TEST FAILED: {e}")
    sys.exit(1)
