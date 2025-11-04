#!/usr/bin/env python3
from pyboy import PyBoy
import signal
import sys

# Set alarm to kill script after 10 seconds
signal.alarm(10)

print("Incremental breadcrumb check...")
pyboy = PyBoy("qr_test_v3.gbc", window="null", sound=False)

# Tick in smaller increments
for frame_batch in [100, 50, 50, 50, 50]:
    print(f"\nTicking {frame_batch} frames...")
    sys.stdout.flush()

    try:
        pyboy.tick(frame_batch)
    except KeyboardInterrupt:
        print("Interrupted!")
        break

    # Quick check
    boot = pyboy.memory[0xC700]
    data_entry = pyboy.memory[0xC510]
    data_exit = pyboy.memory[0xC517]
    watchdog_timeout = pyboy.memory[0xC519]

    print(f"  Boot: ${boot:02X}, DataEntry: ${data_entry:02X}, DataExit: ${data_exit:02X}, Watchdog: ${watchdog_timeout:02X}")
    sys.stdout.flush()

    if data_exit == 0xDF:
        print("✓ PlaceDataModules completed!")
        break
    elif watchdog_timeout == 0xEE:
        print("⚠️  WATCHDOG TIMEOUT!")
        break

print("\nFinal breadcrumb check:")
print(f"  PlaceDataModules entry: ${pyboy.memory[0xC510]:02X}")
print(f"  PlaceDataModules exit: ${pyboy.memory[0xC517]:02X}")
print(f"  Watchdog timeout: ${pyboy.memory[0xC519]:02X}")
print(f"  Current column: ${pyboy.memory[0xC512]:02X}")
print(f"  Watchdog counter: ${pyboy.memory[0xC518]:02X}")

pyboy.stop(save=False)
signal.alarm(0)
