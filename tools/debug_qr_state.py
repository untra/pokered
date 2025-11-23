#!/usr/bin/env python3
"""
QR Debug State Dumper

Runs the test ROM in PyBoy and dumps the state of QR generation variables
to help diagnose the +3 bit shift issue.
"""

import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

try:
    from pyboy import PyBoy
except ImportError:
    print("Error: PyBoy not installed. Please install it with: pip install pyboy")
    sys.exit(1)

try:
    from PIL import Image, ImageDraw
    PIL_AVAILABLE = True
except ImportError:
    print("Warning: PIL/Pillow not installed. Image generation will be skipped.")
    PIL_AVAILABLE = False

# Constants
ROM_PATH = Path("qr_test_v3.gbc")
SYM_PATH = Path("qr_test_v3.sym")
FRAMES_TO_RUN = 800  # Enough time for QR generation to complete
MATRIX_SIZE = 29

# Symbols to track
TRACKED_SYMBOLS = [
    "wQRCodewords",
    "wQRMatrix",
    "wQRDataTempRow",
    "wQRDataTempCol",
    "wQRZigzagDirection",
    "wQRECCDataBytes",
    "wQRECCTotalBytes",
    "wQRTempRow",
    "wQRTempCol",
    "wQRTempBank",
    "wQRCurrentByte",
    "wQRByteIndex",
    "wQRBitPosition",
    "wQRBitstreamPosition",
    "wQRModuleCount",
    "wQRDebugSuccessfulWrites",
    "wQRDebugCoordsExtended",
    "wQRDebugBitPosCorruptionDetected",
    "wQRDebugCorruptedBitPosValue",
    "wQRDebugCorruptionAtByteIndex",
    "wCurrentQRVersionBank",
    "wCurrentQRVersionPtr",
    "wQRDebugFirstModuleCache",
    "wQRDebugRegisterESnapshot",
    "wQRDebugRegisterDSnapshot",
    "wQRDebugSkipLog",
    "wQRDebugSkipLogCount",
    "wQRDebugGetModuleAddressCalls",
    "wQRDebugGetModuleAddressCounter",
    "wCrashDump"
]

def load_symbols(sym_path: Path) -> Dict[str, int]:
    """Load symbol table from .sym file"""
    if not sym_path.exists():
        print(f"Error: Symbol file not found: {sym_path}")
        sys.exit(1)

    symbols = {}
    with open(sym_path) as f:
        for line in f:
            if ";" in line:
                continue
            parts = line.strip().split()
            if len(parts) >= 2:
                # Format: 00:4567 Symbol_Name
                addr_str = parts[0].split(':')[1]
                symbol = parts[1]
                try:
                    symbols[symbol] = int(addr_str, 16)
                except ValueError:
                    pass
    return symbols

def bytes_to_matrix(data: bytes) -> List[List[bool]]:
    """Convert packed byte array to 2D boolean matrix (29x29)"""
    matrix = []
    bit_index = 0

    for row in range(MATRIX_SIZE):
        matrix_row = []
        for col in range(MATRIX_SIZE):
            byte_index = bit_index // 8
            bit_offset = 7 - (bit_index % 8)  # MSB first

            if byte_index < len(data):
                bit_value = (data[byte_index] >> bit_offset) & 1
                matrix_row.append(bool(bit_value))
            else:
                matrix_row.append(False)

            bit_index += 1
        matrix.append(matrix_row)

    return matrix

def generate_qr_image(matrix: List[List[bool]], output_path: str):
    """Generate a PNG image of the QR matrix"""
    if not PIL_AVAILABLE:
        return

    scale = 10
    img_size = MATRIX_SIZE * scale
    img = Image.new('RGB', (img_size, img_size), 'white')
    draw = ImageDraw.Draw(img)

    for row in range(MATRIX_SIZE):
        for col in range(MATRIX_SIZE):
            if matrix[row][col]:
                x = col * scale
                y = row * scale
                draw.rectangle([x, y, x + scale - 1, y + scale - 1], fill='black')

    # Highlight specific debug zones if needed
    # Example: Highlight (0, 17)
    # x = 17 * scale
    # y = 0 * scale
    # draw.rectangle([x, y, x + scale - 1, y + scale - 1], outline='red', width=2)

    img.save(output_path)
    print(f"QR Image saved to {output_path}")

def main():
    if not ROM_PATH.exists():
        print(f"Error: ROM not found: {ROM_PATH}")
        print("Please run 'make test-rom-v3' first.")
        sys.exit(1)

    print(f"Loading symbols from {SYM_PATH}...")
    symbols = load_symbols(SYM_PATH)
    symbols["wCrashDump"] = 0xC000
    
    # Verify we found all tracked symbols
    missing = [s for s in TRACKED_SYMBOLS if s not in symbols]
    if missing:
        print(f"Warning: Could not find symbols: {missing}")

    print(f"Running {ROM_PATH} for {FRAMES_TO_RUN} frames...")
    
    pyboy = PyBoy(str(ROM_PATH), window="null", sound=False)
    
    # Monitor wQRDebugSuccessfulWrites
    prev_writes = 0
    writes_addr = symbols["wQRDebugSuccessfulWrites"]
    
    for frame in range(FRAMES_TO_RUN):
        pyboy.tick()
        
        # Read 16-bit value
        low = pyboy.memory[writes_addr]
        high = pyboy.memory[writes_addr + 1]
        curr_writes = low + (high << 8)
        
        if curr_writes < prev_writes:
            print(f"ALERT: wQRDebugSuccessfulWrites decreased! Frame {frame}")
            print(f"  {prev_writes} -> {curr_writes}")
            # Dump registers if possible (PyBoy API varies)
            break
            
        if curr_writes > prev_writes + 10: # Jump detection
             print(f"ALERT: wQRDebugSuccessfulWrites jumped! Frame {frame}")
             print(f"  {prev_writes} -> {curr_writes}")
        
        prev_writes = curr_writes

    print("\n=== Memory Dump ===")
    
    memory_state = {}
    
    for symbol in TRACKED_SYMBOLS:
        if symbol not in symbols:
            continue
            
        addr = symbols[symbol]
        
        # Determine size to read
        if symbol == "wQRMatrix":
            size = 106
        elif symbol == "wQRCodewords":
            size = 70
        elif symbol == "wQRDebugCoordsExtended":
            size = 30
        elif symbol == "wQRDebugSuccessfulWrites":
            size = 2
        elif symbol == "wCurrentQRVersionPtr":
            size = 2
        elif symbol == "wQRDebugRegisterESnapshot":
            size = 10
        elif symbol == "wQRDebugRegisterDSnapshot":
            size = 10
        elif symbol == "wQRDebugSkipLog":
            size = 60
        elif symbol == "wQRDebugGetModuleAddressCalls":
            size = 60
        elif symbol == "wCrashDump":
            size = 6
        else:
            size = 1
            
        data = [pyboy.memory[addr + i] for i in range(size)]
        memory_state[symbol] = data
        
        # Print formatted output
        if size == 1:
            print(f"{symbol:<20} @ ${addr:04X}: ${data[0]:02X} ({data[0]})")
        else:
            print(f"{symbol:<20} @ ${addr:04X}: {size} bytes")
            # Print first few bytes
            hex_str = " ".join(f"{b:02X}" for b in data[:16])
            print(f"  Data: {hex_str} ...")

    pyboy.stop()

    # Analyze specific values
    print("\n=== Analysis ===")

    if "wQRBitPosition" in memory_state:
        bit_pos = memory_state["wQRBitPosition"][0]
        print(f"wQRBitPosition: ${bit_pos:02X} (encoding bit counter, 0-7)")

    if "wQRBitstreamPosition" in memory_state:
        bitstream_pos = memory_state["wQRBitstreamPosition"][0]
        print(f"wQRBitstreamPosition: ${bitstream_pos:02X} (data placement bitmask, $80/$40/$20...)")

    if "wQRModuleCount" in memory_state:
        mod_count = memory_state["wQRModuleCount"][0]
        print(f"wQRModuleCount: {mod_count} (Expected: 29)")

    if "wQRMatrix" in memory_state:
        matrix_data = bytes(memory_state["wQRMatrix"])
        matrix = bytes_to_matrix(matrix_data)
        generate_qr_image(matrix, "qr_debug_state.png")
        
        # Check (0, 17)
        val_0_17 = matrix[0][17]
        print(f"Matrix value at (0, 17): {'DARK' if val_0_17 else 'LIGHT'}")

    if "wQRDebugSuccessfulWrites" in memory_state:
        writes = memory_state["wQRDebugSuccessfulWrites"]
        count = writes[0] + (writes[1] << 8)
        print(f"wQRDebugSuccessfulWrites: {count}")

    if "wQRDebugCoordsExtended" in memory_state:
        coords = memory_state["wQRDebugCoordsExtended"]
        print("wQRDebugCoordsExtended (Placements 145-159):")
        for i in range(0, 30, 2):
            row = coords[i]
            col = coords[i+1]
            idx = 145 + (i // 2)
            print(f"  #{idx}: ({row}, {col})")

    if "wQRDebugBitPosCorruptionDetected" in memory_state:
        corrupt = memory_state["wQRDebugBitPosCorruptionDetected"][0]
        if corrupt:
            val = memory_state["wQRDebugCorruptedBitPosValue"][0]
            idx = memory_state["wQRDebugCorruptionAtByteIndex"][0]
            print(f"CORRUPTION DETECTED! BitPos=${val:02X} at ByteIndex={idx}")
        else:
            print("No wQRBitstreamPosition corruption detected.")

    if "wCurrentQRVersionBank" in memory_state:
        bank = memory_state["wCurrentQRVersionBank"][0]
        print(f"wCurrentQRVersionBank: ${bank:02X}")

    if "wCurrentQRVersionPtr" in memory_state:
        ptr = memory_state["wCurrentQRVersionPtr"]
        addr = ptr[0] + (ptr[1] << 8)
        print(f"wCurrentQRVersionPtr: ${addr:04X}")

    if "wQRDebugFirstModuleCache" in memory_state:
        cache = memory_state["wQRDebugFirstModuleCache"][0]
        print(f"wQRDebugFirstModuleCache: {cache} (Expected: 29)")

    if "wQRDebugRegisterESnapshot" in memory_state:
        snaps = memory_state["wQRDebugRegisterESnapshot"]
        print("wQRDebugRegisterESnapshot (every 25 placements):")
        for i, val in enumerate(snaps):
            idx = (i + 1) * 25
            print(f"  #{idx}: {val} (Expected: 29)")

    if "wQRDebugRegisterDSnapshot" in memory_state:
        snaps = memory_state["wQRDebugRegisterDSnapshot"]
        print("wQRDebugRegisterDSnapshot (SP Low Byte, every 25 placements):")
        for i, val in enumerate(snaps):
            idx = (i + 1) * 25
            print(f"  #{idx}: ${val:02X}")

    if "wQRDebugSkipLog" in memory_state and "wQRDebugSkipLogCount" in memory_state:
        count = memory_state["wQRDebugSkipLogCount"][0]
        log_data = memory_state["wQRDebugSkipLog"]
        print(f"\nwQRDebugSkipLog (Count: {count}):")
        for i in range(count):
            offset = i * 3
            if offset + 2 < len(log_data):
                row = log_data[offset]
                col = log_data[offset+1]
                reason = log_data[offset+2]
                print(f"  #{i}: ({row}, {col}) Reason={reason}")

    if "wCrashDump" in memory_state:
        dump = memory_state["wCrashDump"]
        print(f"\nCRASH DUMP @ C000:")
        print(f"  d: {dump[0]:02X}")
        print(f"  writes: {dump[1]:02X}{dump[2]:02X}")
        print(f"  SP: {dump[4]:02X}{dump[3]:02X}")
        print(f"  BitPos: {dump[5]:02X}")


if __name__ == "__main__":
    main()
