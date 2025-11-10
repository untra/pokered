"""
Debug the fetch_next_byte logic to understand why it's exiting early
"""
import sys
sys.path.insert(0, 'tests/qr')
from qr_test_harness import GameBoyTestHarness
import pytest

def test_fetch_next_byte_logic():
    """Trace the fetch_next_byte comparison logic"""
    
    harness = GameBoyTestHarness('qr_test_v3.gbc', ticks=600)
    
    # Run for 5 seconds
    harness.tick(frames=60 * 5)
    
    # Read the symbols
    symbols = harness.symbols
    
    if 'wQRByteIndex' in symbols:
        byte_index_addr = symbols['wQRByteIndex']
        byte_index = harness.read_memory(byte_index_addr, length=1)[0]
        print(f"\nwQRByteIndex = {byte_index}")
    
    if 'wQRTotalCodewords' in symbols:
        total_addr = symbols['wQRTotalCodewords']
        total = harness.read_memory(total_addr, length=1)[0]
        print(f"wQRTotalCodewords = {total}")
    
    # Simulate the logic from lines 146-160
    print(f"\nSimulating fetch_next_byte logic:")
    print(f"  bc = 0x00{total:02X} (wQRTotalCodewords)")
    print(f"  hl = 0x00{byte_index:02X} (wQRByteIndex after inc)")
    
    # Line 154-157:
    # ld a, c      ; a = total
    # sub l        ; a = total - byte_index
    # ld a, b      ; a = 0 (OVERWRITES!)
    # sbc h        ; a = 0 - 0 = 0
    
    a = total
    print(f"  After 'ld a, c': a = {a}")
    
    result_low = (a - byte_index) & 0xFF
    carry_from_low = 1 if byte_index > a else 0
    print(f"  After 'sub l': a = {result_low}, carry = {carry_from_low}")
    
    a = 0  # BUG: This overwrites the result!
    print(f"  After 'ld a, b': a = {a} ← BUG: OVERWRITES PREVIOUS RESULT!")
    
    result_high = (a - 0 - carry_from_low) & 0xFF
    carry_final = 1 if (0 + carry_from_low) > a else 0
    print(f"  After 'sbc h': a = {result_high}, carry = {carry_final}")
    
    print(f"\n  Line 159 'jr c': Will jump if carry = 1: {carry_final == 1}")
    print(f"  Line 160 'jr z': Will jump if a = 0: {result_high == 0}")
    
    if carry_final or result_high == 0:
        print(f"\n  ❌ BUG CONFIRMED: Code will jump to .no_data_available")
        print(f"     Even though {total} - {byte_index} = {total - byte_index} (should continue!)")
    else:
        print(f"\n  ✓ Code will continue")

if __name__ == '__main__':
    test_fetch_next_byte_logic()
