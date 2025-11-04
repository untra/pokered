#!/usr/bin/env python3
from pyboy import PyBoy

print("Testing qr_test_v3.gbc with boot ROM enabled...")
pyboy = PyBoy("qr_test_v3.gbc", window="null", sound=False)  # bootrom enabled

print("Ticking frames and checking breadcrumbs...")
for i in range(0, 1000, 100):
    pyboy.tick(100)
    boot = pyboy.memory[0xC700]
    before_test = pyboy.memory[0xC701]
    matrix_entry = pyboy.memory[0xC500]
    finder = pyboy.memory[0xC520]
    timing = pyboy.memory[0xC521]
    alignment = pyboy.memory[0xC522]
    data = pyboy.memory[0xC510]

    print(f"After {i+100} frames:")
    print(f"  Boot=$C700: ${boot:02X}  BeforeTest=$C701: ${before_test:02X}")
    print(f"  Matrix=$C500: ${matrix_entry:02X}  Finder=$C520: ${finder:02X}")
    print(f"  Timing=$C521: ${timing:02X}  Align=$C522: ${alignment:02X}  Data=$C510: ${data:02X}")

    if boot == 0xAA:
        print(f"✓ ROM booted!")
        if data == 0xD0:
            print("✓ Reached PlaceDataModules!")
            break
    else:
        print("✗ ROM not booted yet...")

pyboy.stop(save=False)
