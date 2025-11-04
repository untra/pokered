#!/usr/bin/env python3
from pyboy import PyBoy
import signal

signal.alarm(15)

print("Testing ChooseBestMask breadcrumbs...")
pyboy = PyBoy("qr_test_v3.gbc", window="null", sound=False)

print("Ticking 200 frames...")
pyboy.tick(200)

print("\nChooseBestMask breadcrumbs:")
entry = pyboy.memory[0xC5E0]
current_mask = pyboy.memory[0xC5E1]
completion = pyboy.memory[0xC5EF]

print(f"  Entry: ${entry:02X} (expect $CB)")
print(f"  Current mask: ${current_mask:02X} (0-7)")
print(f"  Completion: ${completion:02X} (expect $CF)")

if entry == 0xCB:
    print("✓ ChooseBestMask was entered")
    if completion == 0xCF:
        print("✓ ChooseBestMask completed!")
    else:
        print(f"✗ ChooseBestMask did not complete (stuck on mask {current_mask})")
else:
    print("✗ ChooseBestMask was never called")

pyboy.stop(save=False)
signal.alarm(0)
