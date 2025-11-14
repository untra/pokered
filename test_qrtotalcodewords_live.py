"""Quick test to check wQRTotalCodewords value during execution"""
import sys
sys.path.insert(0, 'tests/qr')
from tests.qr.gb_harness import GameBoyTestHarness
from pathlib import Path

rom_path = Path("qr_test_v3.gbc")
sym_path = rom_path.with_suffix('.sym')

# Load symbols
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
    # Run for 3 seconds
    h.tick(frames=60 * 3)
    
    byte_index_addr = symbols['wQRByteIndex']
    total_addr = symbols['wQRTotalCodewords']
    
    byte_index = h.read_memory(byte_index_addr, length=1)[0]
    total = h.read_memory(total_addr, length=1)[0]
    
    print(f"After 3 seconds:")
    print(f"  wQRByteIndex = {byte_index}")
    print(f"  wQRTotalCodewords = {total}")
    
    # Run longer
    h.tick(frames=60 * 7)
    
    byte_index = h.read_memory(byte_index_addr, length=1)[0]
    total = h.read_memory(total_addr, length=1)[0]
    
    print(f"\nAfter 10 seconds:")
    print(f"  wQRByteIndex = {byte_index}")
    print(f"  wQRTotalCodewords = {total}")
    
    # Read the actual codewords
    codewords_addr = symbols['wQRCodewords']
    codewords = h.read_memory(codewords_addr, length=70)
    
    print(f"\nFirst 20 bytes of wQRCodewords:")
    for i in range(0, 20, 10):
        print(f"  [{i:2d}-{i+9:2d}]: " + " ".join(f"{b:02X}" for b in codewords[i:i+10]))
    
    print(f"\nBytes around index {byte_index}:")
    start = max(0, byte_index - 2)
    end = min(70, byte_index + 5)
    print(f"  [{start:2d}-{end-1:2d}]: " + " ".join(f"{b:02X}" for b in codewords[start:end]))
