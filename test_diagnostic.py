#!/usr/bin/env python3
"""Quick diagnostic to find where the ROM hangs"""

from pyboy import PyBoy

ROM_PATH = "qr_test_v3.gbc"

print(f"Loading ROM: {ROM_PATH}")
pyboy = PyBoy(ROM_PATH, window="null")

print("Ticking 10 frames...")
for i in range(10):
    pyboy.tick()
    marker = pyboy.memory[0xC700]
    entry = pyboy.memory[0xC600]
    ecc_ret = pyboy.memory[0xC610]
    matrix_before = pyboy.memory[0xC612]
    matrix_after = pyboy.memory[0xC613]
    completion = pyboy.memory[0xC415]
    print(f"Frame {i+1:3d}: Boot={marker:02X}, Entry={entry:02X}, ECC={ecc_ret:02X}, MatrixB4={matrix_before:02X}, MatrixAfter={matrix_after:02X}, Complete={completion:02X}")

print("\nTicking 50 more frames...")
for i in range(50):
    pyboy.tick()
    if (i + 1) % 10 == 0:
        completion = pyboy.memory[0xC415]
        print(f"Frame {i+11:3d}: Completion marker = {completion:02X}")

print("\nTicking 100 more frames...")
for i in range(100):
    pyboy.tick()
    if (i + 1) % 20 == 0:
        completion = pyboy.memory[0xC415]
        print(f"Frame {i+61:3d}: Completion marker = {completion:02X}")

print("\nTicking 100 more frames (total 260)...")
for i in range(100):
    pyboy.tick()
    if (i + 1) % 20 == 0:
        completion = pyboy.memory[0xC415]
        print(f"Frame {i+161:3d}: Completion marker = {completion:02X}")

print("\nTest completed successfully!")
pyboy.stop()
