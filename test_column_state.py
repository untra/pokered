"""Check column state when execution stops"""
import sys
sys.path.insert(0, 'tests/qr')
from tests.qr.gb_harness import GameBoyTestHarness
from pathlib import Path

rom_path = Path("qr_test_v3.gbc")
sym_path = rom_path.with_suffix('.sym')

symbols = {}
with open(sym_path) as f:
    for line in f:
        if ':' in line:
            parts = line.strip().split()
            if len(parts) >= 2:
                addr_str = parts[0].split(':')[1]
                symbol = parts[1]
                symbols[symbol] = int(addr_str, 16)

with GameBoyTestHarness(rom_path, headless=True) as h:
    h.tick(frames=60 * 10)
    
    byte_index = h.read_memory(symbols['wQRByteIndex'], length=1)[0]
    
    # Check column state
    if 'wQRDataTempCol' in symbols:
        temp_col = h.read_memory(symbols['wQRDataTempCol'], length=1)[0]
        # Check if it's negative (>= 128)
        is_negative = temp_col >= 128
        signed_val = temp_col if temp_col < 128 else temp_col - 256
        print(f"wQRDataTempCol = {temp_col} (${temp_col:02X}) = {signed_val} signed")
        if is_negative:
            print(f"  Column is NEGATIVE - this triggers .done exit")
    
    # Check direction flag
    if 'wQRTempBank' in symbols:
        direction = h.read_memory(symbols['wQRTempBank'], length=1)[0]
        print(f"wQRTempBank (direction) = {direction} ({'UP' if direction == 0 else 'DOWN'})")
    
    # Check pair count
    if 'wQRPairCount' in symbols:
        pair_count = h.read_memory(symbols['wQRPairCount'], length=1)[0]
        print(f"wQRPairCount = {pair_count}")
    
    print(f"\nwQRByteIndex = {byte_index}")
    print(f"\nExpected: Should place 70 bytes (0-69)")
    print(f"Actual: Only placed {byte_index + 1} bytes")
