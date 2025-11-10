"""Test to trace column progression in zigzag data placement."""

import pytest
from pyboy import PyBoy


def test_trace_column_progression(tmp_path):
    """Trace which columns are processed during data placement."""

    # Build the test ROM
    import subprocess
    result = subprocess.run(['make', 'clean'], capture_output=True)
    result = subprocess.run(['make', 'test-rom-v3'], capture_output=True, cwd='/Users/samuelvolin/Documents/POKEMON/pokered')

    if result.returncode != 0:
        pytest.fail(f"Failed to build ROM: {result.stderr.decode()}")

    rom_path = '/Users/samuelvolin/Documents/POKEMON/pokered/qr_test_v3.gbc'

    pyboy = PyBoy(rom_path, window="null")
    pyboy.set_emulation_speed(0)  # Unlimited speed

    # Run until QR generation completes (let's say 10 seconds of frames)
    for _ in range(60 * 10):  # 10 seconds at 60 FPS
        pyboy.tick()

    # Read wQRByteIndex to see how many bytes were placed
    byte_index_addr = 0xC6A0  # wQRByteIndex (from ram/qr_wram.inc)
    byte_index = pyboy.memory[byte_index_addr]

    print(f"\nBytes placed: {byte_index}")
    print(f"Expected: 70")

    # Try to read column progression debug buffer if available
    # We'd need to add this instrumentation to the ASM first

    # For now, let's just check the byte count
    assert byte_index >= 70, f"Only {byte_index} bytes placed, expected 70"

    pyboy.stop()


if __name__ == "__main__":
    test_trace_column_progression(None)
