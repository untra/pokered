#!/usr/bin/env python3
from pyboy import PyBoy
import sys

print("Testing with boot ROM enabled (default)...")
pyboy = PyBoy("minimal_test.gb", window="null", sound=False)  # bootrom enabled by default

print("Ticking frames and checking periodically...")
for i in range(0, 1000, 100):
    pyboy.tick(100)
    value = pyboy.memory[0xC700]
    print(f"After {i+100} frames: $C700 = ${value:02X}")
    if value == 0xAA:
        print("✓ ROM booted!")
        break
else:
    print("✗ ROM never booted")

pyboy.stop(save=False)
