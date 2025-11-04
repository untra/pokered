#!/usr/bin/env python3
"""
Test if pokered.gbc works in PyBoy
"""

from pyboy import PyBoy
import os.path

if os.path.exists("pokered.gbc"):
    print("Testing pokered.gbc...")
    pyboy = PyBoy("pokered.gbc", window="null", sound=False)
    print("pokered.gbc loaded successfully")

    # Tick a few frames
    for i in range(10):
        pyboy.tick()

    print("pokered.gbc runs in PyBoy ✓")
    pyboy.stop(save=False)
else:
    print("pokered.gbc not found, skipping test")

# Now test qr_test_v3
print("\nTesting qr_test_v3.gbc...")
pyboy = PyBoy("qr_test_v3.gbc", window="null", sound=False)
print("qr_test_v3.gbc loaded")

# Check a few memory locations
print(f"Memory at $0100: ${pyboy.memory[0x0100]:02X}")
print(f"Memory at $0150: ${pyboy.memory[0x0150]:02X}")

# Tick
for i in range(10):
    pyboy.tick()

print("qr_test_v3.gbc completed 10 ticks")
pyboy.stop(save=False)
