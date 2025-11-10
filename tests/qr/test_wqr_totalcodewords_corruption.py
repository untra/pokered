"""
Test to trace when and how wQRTotalCodewords gets corrupted from 70 to 28.

This test samples wQRTotalCodewords at multiple points during execution to find
exactly when it gets overwritten.
"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness


# Test ROM path
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


@pytest.fixture
def symbols():
    """Load symbol table from .sym file"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}. Run 'make test-rom-v3'")

    symbols = {}
    with open(sym_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(';'):
                continue
            parts = line.split()
            if len(parts) >= 2:
                addr_bank = parts[0].split(':')
                if len(addr_bank) == 2:
                    addr = int(addr_bank[1], 16)
                    name = parts[1]
                    symbols[name] = addr
    return symbols


@pytest.fixture
def harness(symbols):
    """PyBoy emulator harness"""
    try:
        from pyboy import PyBoy
    except ImportError:
        pytest.skip("PyBoy not installed. Install with: pip install pyboy")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}. Run 'make test-rom-v3'")

    with GameBoyTestHarness(ROM_PATH, headless=True) as h:
        yield h


def test_wqr_totalcodewords_corruption_timeline(harness, symbols):
    """Sample wQRTotalCodewords at multiple time points to find when it gets corrupted"""

    print("\n" + "="*60)
    print("wQRTotalCodewords CORRUPTION TIMELINE TEST")
    print("="*60)

    if 'wQRTotalCodewords' not in symbols:
        pytest.skip("wQRTotalCodewords symbol not found")

    total_addr = symbols['wQRTotalCodewords']
    codewords_addr = symbols['wQRCodewords'] if 'wQRCodewords' in symbols else None

    # Sample at multiple time points
    time_points = [
        (60 * 1, "1 second (after initialization)"),
        (60 * 2, "2 seconds (after ECC)"),
        (60 * 3, "3 seconds (during matrix generation)"),
        (60 * 5, "5 seconds (middle of data placement)"),
        (60 * 8, "8 seconds (late in data placement)"),
        (60 * 10, "10 seconds (complete)"),
    ]

    print(f"\nwQRTotalCodewords address: ${total_addr:04X}")
    if codewords_addr:
        print(f"wQRCodewords address: ${codewords_addr:04X}")
        print(f"wQRCodewords[70] address: ${codewords_addr + 70:04X}")
        if codewords_addr + 70 == total_addr:
            print("✓ Confirmed: wQRTotalCodewords is at wQRCodewords[70]")

    previous_value = None
    corruption_detected = False

    for frames, description in time_points:
        harness.tick(frames=frames - (0 if previous_value is None else time_points[time_points.index((frames, description)) - 1][0]))

        total_value = harness.read_memory(total_addr, length=1)[0]

        # Read $D0FF (debug capture of wQRTotalCodewords right after it's set)
        d0ff_value = harness.read_memory(0xD0FF, length=1)[0]

        # Read surrounding bytes to see if there's a pattern
        if codewords_addr:
            byte_68 = harness.read_memory(codewords_addr + 68, length=1)[0]
            byte_69 = harness.read_memory(codewords_addr + 69, length=1)[0]
            byte_70 = harness.read_memory(codewords_addr + 70, length=1)[0]  # Should be wQRTotalCodewords

        status = ""
        if total_value == 70:
            status = "✓ CORRECT"
        elif total_value != 70 and not corruption_detected:
            status = "❌ CORRUPTED!"
            corruption_detected = True
        else:
            status = "❌ STILL CORRUPTED"

        print(f"\n{description}:")
        print(f"  wQRTotalCodewords = {total_value} {status}")
        print(f"  $D0FF (debug capture) = {d0ff_value}")

        if codewords_addr:
            print(f"  wQRCodewords[68] = ${byte_68:02X}")
            print(f"  wQRCodewords[69] = ${byte_69:02X}")
            print(f"  wQRCodewords[70] = ${byte_70:02X} (should match wQRTotalCodewords)")

        if previous_value is not None and previous_value != total_value:
            print(f"  ⚠️  VALUE CHANGED: {previous_value} → {total_value}")

            # Check what might have written this value
            if total_value == 28:
                print(f"  💡 28 = starting zigzag column (29 - 1)")
                print(f"     Possible source: wQRDataTempCol or column variable overflow")

        previous_value = total_value

    # Final analysis
    print("\n" + "="*60)
    print("ANALYSIS:")
    if corruption_detected:
        print("✓ Successfully identified when corruption occurs")
        print("  Check the timeline above to see which phase caused it")
    else:
        print("⚠️  No corruption detected - wQRTotalCodewords stayed at 70 throughout")

    print("="*60)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
