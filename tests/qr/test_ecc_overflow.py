"""
Test to diagnose the ECC array overflow bug.
Checks if GetTotalDataBytes and GetTotalECCBytes return correct values.
"""
import sys
from pathlib import Path

# Add tools to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "tools"))

from pyboy import PyBoy

ROM_PATH = "qr_test_v3.gbc"

def test_ecc_descriptor_values():
    """Test that descriptor functions return correct values."""
    pyboy = PyBoy(ROM_PATH, window="null")
    pyboy.set_emulation_speed(0)  # Unlimited speed

    # Set breakpoint after LoadCurrentVersion
    # We need to find where GenerateECC is called
    # Let's just run to a reasonable point and check memory

    # Run for 1000 frames to let initialization happen
    for _ in range(1000):
        pyboy.tick()

    # Read wQRECCDataBytes (should be 55)
    wQRECCDataBytes_addr = 0xC083  # From ram/qr_wram.inc
    data_bytes = pyboy.memory[wQRECCDataBytes_addr]

    # Read wQRECCTotalBytes (should be 15)
    wQRECCTotalBytes_addr = 0xC084  # From ram/qr_wram.inc
    ecc_bytes = pyboy.memory[wQRECCTotalBytes_addr]

    # Read wQRTotalCodewords (should be 70, but gets corrupted to ≤12)
    wQRTotalCodewords_addr = 0xC086
    total_codewords = pyboy.memory[wQRTotalCodewords_addr]

    print(f"wQRECCDataBytes (expected 55): {data_bytes}")
    print(f"wQRECCTotalBytes (expected 15): {ecc_bytes}")
    print(f"wQRTotalCodewords (expected 70): {total_codewords}")
    print(f"Sum of data+ecc: {data_bytes + ecc_bytes}")

    # Check wQRCodewords array bounds
    wQRCodewords_base = 0xC040
    print(f"\nwQRCodewords array:")
    print(f"  Base: 0x{wQRCodewords_base:04X}")
    print(f"  End (index 69): 0x{wQRCodewords_base + 69:04X}")
    print(f"  wQRTotalCodewords location: 0x{wQRTotalCodewords_addr:04X}")
    print(f"  Overflow byte (index 70): 0x{wQRCodewords_base + 70:04X}")

    if wQRCodewords_base + 70 == wQRTotalCodewords_addr:
        print("\n  WARNING: wQRTotalCodewords IS at wQRCodewords[70]!")
        print("  Any write to index 70 will corrupt wQRTotalCodewords!")

    # Check if values are swapped
    if data_bytes == 15 and ecc_bytes == 55:
        print("\n  ERROR: Values are SWAPPED!")
        print("  GetTotalDataBytes returned 15 (should be 55)")
        print("  GetTotalECCBytes returned 55 (should be 15)")
        print("  This would cause massive overflow!")

    pyboy.stop()

    # Assert correct values
    assert data_bytes == 55, f"Expected data_bytes=55, got {data_bytes}"
    assert ecc_bytes == 15, f"Expected ecc_bytes=15, got {ecc_bytes}"
    assert total_codewords == 70, f"Expected total_codewords=70, got {total_codewords} (CORRUPTED!)"

if __name__ == "__main__":
    test_ecc_descriptor_values()
