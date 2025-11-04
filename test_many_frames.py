#!/usr/bin/env python3
"""
Test with many more frames to see if boot ROM needs to complete first
"""

from pyboy import PyBoy

print("Loading qr_test_v3.gbc...")
pyboy = PyBoy("qr_test_v3.gbc", window="null", sound=False)

# Tick many frames and check periodically
for frame_count in [10, 50, 100, 500, 1000, 5000]:
    pyboy.tick(frame_count - (frame_count // 10 if frame_count > 10 else 0))

    boot_marker = pyboy.memory[0xC700]
    print(f"After {frame_count} frames: Boot marker = ${boot_marker:02X}")

    if boot_marker == 0xAA:
        print("✓ ROM BOOTED!")
        break

pyboy.stop(save=False)
