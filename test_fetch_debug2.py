"""Check all debug markers"""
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
    
    c7f4 = h.read_memory(0xC7F4, length=1)[0]
    c7f5 = h.read_memory(0xC7F5, length=1)[0]
    c7f6 = h.read_memory(0xC7F6, length=1)[0]
    c7f7 = h.read_memory(0xC7F7, length=1)[0]
    
    byte_index = h.read_memory(symbols['wQRByteIndex'], length=1)[0]
    
    print(f"Debug trace of last fetch_next_byte call:")
    print(f"  $C7F4 (original wQRByteIndex): {c7f4}")
    print(f"  $C7F5 (after inc a): {c7f5}")
    print(f"  wQRByteIndex (after write): {byte_index}")
    print(f"  $C7F6 (value in l for comparison): {c7f6}")
    print(f"  $C7F7 (total_codewords in c): {c7f7}")
    print(f"\nAnalysis:")
    print(f"  Original: {c7f4} → Incremented: {c7f5} → Stored: {byte_index}")
    if c7f5 != byte_index:
        print(f"  ❌ BUG: Incremented value ({c7f5}) != stored value ({byte_index})")
    if c7f6 != byte_index:
        print(f"  ❌ BUG: Comparison used ({c7f6}) != stored value ({byte_index})")
    print(f"  Comparison: {c7f6} >= {c7f7}? {c7f6 >= c7f7}")
