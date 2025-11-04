#!/usr/bin/env python3
"""
Test ROM with boot ROM disabled
"""

from pyboy import PyBoy

print("Loading qr_test_v3.gbc...")
# Try to disable boot ROM
pyboy = PyBoy("qr_test_v3.gbc", window="null", sound=False, bootrom=False)

print("Ticking 100 frames...")
for i in range(100):
    pyboy.tick()
    if i % 10 == 0:
        boot_marker = pyboy.memory[0xC700]
        print(f"Frame {i}: Boot marker = ${boot_marker:02X}")

pyboy.stop(save=False)
