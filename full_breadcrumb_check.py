#!/usr/bin/env python3
from pyboy import PyBoy

print("Full breadcrumb check for qr_test_v3.gbc...")
pyboy = PyBoy("qr_test_v3.gbc", window="null", sound=False)

print("Running ROM for 500 frames...")
pyboy.tick(500)

# Check all breadcrumbs
breadcrumbs = {
    "Boot": (0xC700, 0xAA),
    "Before test": (0xC701, 0xBB),
    "After test": (0xC702, 0xCC),
    "Matrix entry": (0xC500, 0xAA),
    "After clear": (0xC505, 0xBB),
    "After Finders": (0xC506, 0xC1),
    "After Separators": (0xC507, 0xC2),
    "After Timing": (0xC508, 0xC3),
    "After Alignment": (0xC509, 0xC4),
    "After Data": (0xC50A, 0xC5),
    "After Mask": (0xC50B, 0xC6),
    "After Format": (0xC50C, 0xC7),
    "Finder entry": (0xC520, 0xB0),
    "Timing entry": (0xC521, 0xC0),
    "Align entry": (0xC522, 0xC5),
    "Data entry": (0xC510, 0xD0),
    "Data exit": (0xC517, 0xDF),
    "Watchdog timeout": (0xC519, 0xEE),
}

print("\nBreadcrumb Status:")
print("=" * 60)

last_success = None
first_failure = None

for name, (addr, expected) in breadcrumbs.items():
    value = pyboy.memory[addr]
    if value == expected:
        status = "✓"
        last_success = name
    elif value == 0x00:
        status = "✗ NOT REACHED"
        if first_failure is None:
            first_failure = name
    else:
        status = f"? UNEXPECTED (${value:02X})"

    print(f"  {name:20s} @ ${addr:04X}: ${value:02X} (expect ${expected:02X}) {status}")

print("=" * 60)
print(f"Last successful: {last_success}")
if first_failure:
    print(f"First failure: {first_failure}")

# Check PlaceDataModules details
print("\nPlaceDataModules details:")
print(f"  Entry: ${pyboy.memory[0xC510]:02X}")
print(f"  Initial column: ${pyboy.memory[0xC511]:02X}")
print(f"  Current column: ${pyboy.memory[0xC512]:02X}")
print(f"  Direction: ${pyboy.memory[0xC513]:02X}")
print(f"  After decrement: ${pyboy.memory[0xC514]:02X}")
print(f"  After skip: ${pyboy.memory[0xC515]:02X}")
print(f"  Before check: ${pyboy.memory[0xC516]:02X}")
print(f"  Exit: ${pyboy.memory[0xC517]:02X}")
print(f"  Watchdog: ${pyboy.memory[0xC518]:02X}")
print(f"  Timeout: ${pyboy.memory[0xC519]:02X}")

pyboy.stop(save=False)
