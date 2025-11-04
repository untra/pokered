#!/usr/bin/env python3
"""
Simplest possible PyBoy test - just load and check memory
"""

from pyboy import PyBoy

rom_path = "qr_test_v3.gbc"
print(f"Loading {rom_path}...")

# Load ROM
pyboy = PyBoy(rom_path, window="null", sound=False)
print("ROM loaded successfully")

# Check memory before ticking
boot_marker_before = pyboy.memory[0xC700]
print(f"Boot marker before tick: ${boot_marker_before:02X}")

# Tick a few frames
print("Ticking 10 frames...")
for i in range(10):
    pyboy.tick()
    boot_marker = pyboy.memory[0xC700]
    print(f"Frame {i+1}: Boot marker = ${boot_marker:02X}")

# Check PC register if accessible
try:
    print(f"CPU state: {pyboy.cpu}")
except Exception as e:
    print(f"Cannot access CPU: {e}")

pyboy.stop(save=False)
print("Done")
