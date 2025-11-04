#!/usr/bin/env python3
from pyboy import PyBoy

print("Testing minimal ROM...")
pyboy = PyBoy("minimal_test.gb", window="null", sound=False, bootrom=False)

print(f"Before tick: $C700 = ${pyboy.memory[0xC700]:02X}")

pyboy.tick(100)

value = pyboy.memory[0xC700]
print(f"After 100 ticks: $C700 = ${value:02X}")

if value == 0xAA:
    print("✓ Minimal ROM works!")
else:
    print("✗ Minimal ROM failed")

pyboy.stop(save=False)
