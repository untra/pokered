#!/usr/bin/env python3
"""Test if stack corruption fix works"""
import pyboy
import sys

try:
    print("Loading ROM...")
    gb = pyboy.PyBoy('qr_test_v3.gbc', window='null')

    print("Running 5000 frames...")
    for i in range(5000):
        gb.tick()
        if i % 1000 == 0:
            print(f"  Frame {i}...")

    print("\n=== BREADCRUMB RESULTS ===")
    results = {
        "ChooseMask done": (0xC5EF, 0xCE),
        "Returned": (0xC5FA, 0xCA),
        "**ApplyMask ENTRY**": (0xC5F0, 0xD5),
        "ApplyMask done": (0xC5F4, 0xD6),
        "After ApplyMask": (0xC50B, 0xC6),
        "GenerateQRM done": (0xC613, 0xFF),
    }

    for name, (addr, expected) in results.items():
        actual = gb.memory[addr]
        status = "✓" if actual == expected else "✗"
        print(f"{status} {name:20s}: 0x{actual:02X} (expect 0x{expected:02X})")

    # Check matrix
    matrix = bytes(gb.memory[0xC300:0xC300+106])
    filled = sum(1 for b in matrix if b != 0)
    print(f"\nMatrix: {filled}/106 bytes filled (expect ~70)")

    gb.stop()

    # Exit code based on success
    if gb.memory[0xC5F0] == 0xD5:
        print("\n SUCCESS: ApplyMask was entered!")
        sys.exit(0)
    else:
        print("\n✗ FAILURE: ApplyMask was NOT entered")
        sys.exit(1)

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(2)
