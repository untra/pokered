#!/usr/bin/env python3
"""
Extract ASM zigzag placement log from test ROM.

Boots qr_test_v3.gbc in PyBoy, runs for 120 frames, then reads the
wQRDebugLog buffer (400 bytes = 100 entries * 4 bytes each).

Each entry format: [index, row, col, bit_value]
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'tests' / 'qr'))

try:
    from pyboy import PyBoy
    PYBOY_AVAILABLE = True
except ImportError:
    print("ERROR: PyBoy not installed. Run: pip install pyboy")
    sys.exit(1)

ROM_PATH = project_root / 'qr_test_v3.gbc'
SYM_PATH = project_root / 'qr_test_v3.sym'

def load_symbols(sym_path):
    """Load symbol addresses from .sym file"""
    symbols = {}
    with open(sym_path) as f:
        for line in f:
            if ':' in line:
                parts = line.strip().split()
                if len(parts) >= 2:
                    addr_str = parts[0].split(':')[1]
                    symbol = parts[1]
                    symbols[symbol] = int(addr_str, 16)
    return symbols

def main():
    if not ROM_PATH.exists():
        print(f"ERROR: ROM not found: {ROM_PATH}")
        print("Run: make test-rom-v3")
        sys.exit(1)

    if not SYM_PATH.exists():
        print(f"ERROR: Symbol file not found: {SYM_PATH}")
        print("Run: make test-rom-v3")
        sys.exit(1)

    # Load symbols
    print("Loading symbols...")
    symbols = load_symbols(SYM_PATH)

    # Calculate debug buffer addresses manually
    # From ram/qr_wram.inc:
    #   wCurrentQRVersionPtr = 0xC129 (2 bytes)
    #   wCurrentQRVersionBank = 0xC12B (1 byte)
    #   wQRDebugLog = 0xC12C (400 bytes)
    #   wQRDebugPlacementCount = 0xC2BC (1 byte)

    if 'wCurrentQRVersionBank' in symbols:
        # Calculate from last known symbol
        debug_log_addr = symbols['wCurrentQRVersionBank'] + 1  # 0xC12B + 1 = 0xC12C
        count_addr = debug_log_addr + 400  # 0xC12C + 400 = 0xC2BC
        print(f"Calculated from wCurrentQRVersionBank (0x{symbols['wCurrentQRVersionBank']:04X})")
    else:
        # Hardcode fallback
        debug_log_addr = 0xC12C
        count_addr = 0xC2BC
        print("Using hardcoded addresses (symbols not found)")

    print(f"wQRDebugLog address: 0x{debug_log_addr:04X}")
    print(f"wQRDebugPlacementCount address: 0x{count_addr:04X}")
    print()

    # Boot ROM in PyBoy
    print(f"Booting ROM: {ROM_PATH}")
    pyboy = PyBoy(str(ROM_PATH), window='null')

    # Run for 120 frames (2 seconds)
    print("Running for 120 frames...")
    for _ in range(120):
        pyboy.tick()

    # Read placement count
    placement_count = pyboy.memory[count_addr]
    print(f"Placements logged: {placement_count}")
    print()

    if placement_count == 0:
        print("WARNING: No placements logged!")
        print("Check that PlaceDataModules is being called and logging code is executing")
        pyboy.stop()
        sys.exit(1)

    # Read debug log (400 bytes = 100 entries * 4 bytes)
    log_bytes = []
    for i in range(400):
        log_bytes.append(pyboy.memory[debug_log_addr + i])

    pyboy.stop()

    # Parse entries
    entries = []
    for i in range(min(placement_count, 100)):
        offset = i * 4
        index = log_bytes[offset + 0]
        row = log_bytes[offset + 1]
        col = log_bytes[offset + 2]
        bit = log_bytes[offset + 3]
        entries.append({'index': index, 'row': row, 'col': col, 'bit': bit})

    # Save to file
    output_path = project_root / 'test_output' / 'asm_zigzag_log.txt'
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w') as f:
        f.write(f"ASM Zigzag Placement Log (from Game Boy)\n")
        f.write(f"{'='*70}\n")
        f.write(f"ROM: {ROM_PATH.name}\n")
        f.write(f"Frames run: 120\n")
        f.write(f"Placements logged: {placement_count}\n")
        f.write(f"\n")
        f.write(f"Format: index row col bit\n")
        f.write(f"{'='*70}\n\n")

        for entry in entries:
            f.write(f"{entry['index']:3d}  {entry['row']:2d}  {entry['col']:2d}  {entry['bit']}\n")

    print(f"✓ Extracted {len(entries)} entries from ASM")
    print(f"✓ Saved to: {output_path}")
    print()

    # Print first 20 for preview
    print("First 20 placements:")
    print("Index  Row  Col  Bit")
    print("-" * 25)
    for entry in entries[:20]:
        print(f"{entry['index']:3d}    {entry['row']:2d}   {entry['col']:2d}    {entry['bit']}")

if __name__ == '__main__':
    main()
