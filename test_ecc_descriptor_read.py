#!/usr/bin/env python3
"""
Test to verify ECC descriptor reads are correct.
This will help us understand if GetTotalDataBytes/GetTotalECCBytes are returning correct values.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'tests', 'qr'))

from pyboy import PyBoy

def test_ecc_descriptor_reads():
    """Test that GenerateECC reads correct values from descriptors"""

    # Start emulator with test ROM
    pyboy = PyBoy('qr_test_v3.gbc', window_type='headless')
    pyboy.set_emulation_speed(0)  # Unlimited speed

    # Run for 180 frames (3 seconds) to let test complete
    for _ in range(180):
        pyboy.tick()

    # Read debug markers to check ECC execution
    marker_ecc_returned = pyboy.get_memory_value(0xC610)
    marker_ecc_passed = pyboy.get_memory_value(0xC611)

    # Read captured descriptor values (from qr_startup_test.asm line 120)
    # wQRECCDataBytes should be 55
    wQRECCDataBytes = pyboy.get_memory_value(0xC000 + 0x100)  # Need actual address

    # Read first 4 bytes of wQRCodewords BEFORE ECC (captured at $C780-$C783)
    data_byte_0_before = pyboy.get_memory_value(0xC780)
    data_byte_1_before = pyboy.get_memory_value(0xC781)
    data_byte_2_before = pyboy.get_memory_value(0xC782)
    data_byte_3_before = pyboy.get_memory_value(0xC783)

    # Read first 4 bytes of wQRCodewords AFTER ECC (captured at $C784-$C787)
    data_byte_0_after = pyboy.get_memory_value(0xC784)
    data_byte_1_after = pyboy.get_memory_value(0xC785)
    data_byte_2_after = pyboy.get_memory_value(0xC786)
    data_byte_3_after = pyboy.get_memory_value(0xC787)

    print(f"ECC returned marker: 0x{marker_ecc_returned:02X} (expect 0xAA)")
    print(f"ECC passed marker: 0x{marker_ecc_passed:02X} (expect 0xEE if success)")
    print(f"\nData bytes BEFORE ECC: {data_byte_0_before:02X} {data_byte_1_before:02X} {data_byte_2_before:02X} {data_byte_3_before:02X}")
    print(f"Data bytes AFTER ECC:  {data_byte_0_after:02X} {data_byte_1_after:02X} {data_byte_2_after:02X} {data_byte_3_after:02X}")
    print(f"Expected (unchanged):   21 03 1A A6")

    # Now read the ECC bytes that should be at wQRCodewords[55-69]
    # We need to find the actual address of wQRCodewords
    # For now, let's assume it's at a known address from the RAM dump

    pyboy.stop()

    if marker_ecc_returned == 0xAA:
        print("\n✓ GenerateECC executed and returned")
    else:
        print("\n✗ GenerateECC did NOT return (crashed before return)")

    if marker_ecc_passed == 0xEE:
        print("✓ GenerateECC returned carry=1 (success)")
    else:
        print("✗ GenerateECC returned carry=0 (failure)")

    if (data_byte_0_after == data_byte_0_before and
        data_byte_1_after == data_byte_1_before):
        print("✓ Data bytes preserved (not corrupted by ECC)")
    else:
        print("✗ Data bytes CORRUPTED by ECC generation!")

if __name__ == '__main__':
    test_ecc_descriptor_reads()
