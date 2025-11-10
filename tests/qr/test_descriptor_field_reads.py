"""
Test descriptor field reads: Verify GetTotalDataBytes, GetTotalECCBytes, GetTotalCodewords

This test checks if the descriptor accessor functions are reading the correct values.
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


def test_descriptor_field_reads(harness, symbols):
    """Test GetTotalDataBytes, GetTotalECCBytes, GetTotalCodewords"""

    # Run for a bit to let initialization complete
    harness.tick(frames=60 * 2)

    print("\n" + "="*60)
    print("DESCRIPTOR FIELD READ TEST")
    print("="*60)

    # Check wQRECCDataBytes (set by GenerateECC after calling GetTotalDataBytes)
    if 'wQRECCDataBytes' in symbols:
        addr = symbols['wQRECCDataBytes']
        data_bytes = harness.read_memory(addr, length=1)[0]
        print(f"\nwQRECCDataBytes = {data_bytes} (expected 55)")
        if data_bytes != 55:
            print(f"❌ CRITICAL: wQRECCDataBytes is wrong!")
            print(f"   This means GetTotalDataBytes returned {data_bytes} instead of 55")
    else:
        print("⚠️  wQRECCDataBytes symbol not found")

    # Check wQRECCTotalBytes (set by GenerateECC after calling GetTotalECCBytes)
    if 'wQRECCTotalBytes' in symbols:
        addr = symbols['wQRECCTotalBytes']
        ecc_bytes = harness.read_memory(addr, length=1)[0]
        print(f"wQRECCTotalBytes = {ecc_bytes} (expected 15)")
        if ecc_bytes != 15:
            print(f"❌ CRITICAL: wQRECCTotalBytes is wrong!")
            print(f"   This means GetTotalECCBytes returned {ecc_bytes} instead of 15")
    else:
        print("⚠️  wQRECCTotalBytes symbol not found")

    # Check wQRTotalCodewords (set by GenerateQRMatrix after calling GetTotalCodewords)
    if 'wQRTotalCodewords' in symbols:
        addr = symbols['wQRTotalCodewords']
        total_codewords = harness.read_memory(addr, length=1)[0]
        print(f"wQRTotalCodewords = {total_codewords} (expected 70)")
        if total_codewords != 70:
            print(f"❌ CRITICAL: wQRTotalCodewords is wrong!")
            print(f"   This means either:")
            print(f"   1. GetTotalCodewords returned {total_codewords} instead of 70")
            print(f"   2. OR it was overwritten after being set to 70")
    else:
        print("⚠️  wQRTotalCodewords symbol not found")

    # Calculate what the total should be
    if 'wQRECCDataBytes' in symbols and 'wQRECCTotalBytes' in symbols:
        data_addr = symbols['wQRECCDataBytes']
        ecc_addr = symbols['wQRECCTotalBytes']
        data_bytes = harness.read_memory(data_addr, length=1)[0]
        ecc_bytes = harness.read_memory(ecc_addr, length=1)[0]
        calculated_total = data_bytes + ecc_bytes

        print(f"\nCalculated total: {data_bytes} + {ecc_bytes} = {calculated_total}")

        if calculated_total != 70:
            print(f"❌ MISMATCH: Descriptor fields sum to {calculated_total}, not 70!")
            print(f"   This indicates GetTotalDataBytes or GetTotalECCBytes is reading wrong offset!")

    # Check the actual codewords buffer to see if ECC was written correctly
    if 'wQRCodewords' in symbols:
        codewords_addr = symbols['wQRCodewords']
        # Read byte 55 (first ECC byte) and byte 69 (last ECC byte)
        byte_55 = harness.read_memory(codewords_addr + 55, length=1)[0]
        byte_69 = harness.read_memory(codewords_addr + 69, length=1)[0]
        # Read byte 70 (should be wQRTotalCodewords if adjacent)
        byte_70 = harness.read_memory(codewords_addr + 70, length=1)[0]

        print(f"\nCodewords buffer inspection:")
        print(f"  wQRCodewords[55] (first ECC byte) = ${byte_55:02X}")
        print(f"  wQRCodewords[69] (last ECC byte) = ${byte_69:02X}")
        print(f"  wQRCodewords[70] (SHOULD BE wQRTotalCodewords) = ${byte_70:02X}")

        if 'wQRTotalCodewords' in symbols:
            total_addr = symbols['wQRTotalCodewords']
            total_value = harness.read_memory(total_addr, length=1)[0]

            if byte_70 == total_value:
                print(f"  ✓ wQRCodewords[70] matches wQRTotalCodewords ({total_value})")
            else:
                print(f"  ❌ wQRCodewords[70] = {byte_70}, but wQRTotalCodewords = {total_value}")
                print(f"     Memory layout issue!")

    print("="*60)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
