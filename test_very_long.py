#!/usr/bin/env python3
from pyboy import PyBoy
import signal
import sys

signal.alarm(30)

print("Testing with MANY frames...")
pyboy = PyBoy("qr_test_v3.gbc", window="null", sound=False)

for batch in [100, 500, 1000, 2000, 5000, 10000]:
    print(f"\nTicking to {batch} total frames...", end="", flush=True)
    pyboy.tick(batch if batch == 100 else (batch - sum([100, 500, 1000, 2000, 5000][:([100, 500, 1000, 2000, 5000, 10000].index(batch))])))

    entry = pyboy.memory[0xC5E0]
    mask = pyboy.memory[0xC5E1]
    done = pyboy.memory[0xC5EF]

    print(f" Entry=${entry:02X} Mask={mask} Done=${done:02X}")

    if done == 0xCF:
        print("✓ COMPLETED!")
        break

pyboy.stop(save=False)
signal.alarm(0)
