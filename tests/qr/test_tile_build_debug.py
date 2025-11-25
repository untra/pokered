#!/usr/bin/env python3
"""Debug QRBuildTileFromMatrix - check if modules are being found."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, '.')

from tests.qr.gb_harness import GameBoyTestHarness

def test_tile_build_debug():
    """Check debug markers in tile building."""
    rom_path = Path("qr_test_v3.gbc")
    if not rom_path.exists():
        pytest.skip("qr_test_v3.gbc not found - run 'make test-rom-v3' to generate it")

    harness = GameBoyTestHarness(rom_path)

    # Run enough frames for matrix generation + tile conversion
    harness.tick(1600)

    print("=== Earlier debug markers ===")
    # From qr_intro.asm
    print(f"$D010 (intro entry): ${harness.read_memory(0xD010)[0]:02X}")
    print(f"$D011 (after version): ${harness.read_memory(0xD011)[0]:02X}")
    print(f"$D012 (GenerateQRMatrix carry): ${harness.read_memory(0xD012)[0]:02X}")
    print(f"$D013 (ConvertToTiles called): ${harness.read_memory(0xD013)[0]:02X}")
    print(f"$D014 (display_failure): ${harness.read_memory(0xD014)[0]:02X}")

    # From qr_matrix.asm
    print(f"\n$D020 (matrix entry): ${harness.read_memory(0xD020)[0]:02X}")
    print(f"$D021 (after reserve): ${harness.read_memory(0xD021)[0]:02X}")
    print(f"$D022 (after finder): ${harness.read_memory(0xD022)[0]:02X}")
    print(f"$D023 (after timing): ${harness.read_memory(0xD023)[0]:02X}")
    print(f"$D024 (after align): ${harness.read_memory(0xD024)[0]:02X}")
    print(f"$D025 (after dark): ${harness.read_memory(0xD025)[0]:02X}")
    print(f"$D026 (after data): ${harness.read_memory(0xD026)[0]:02X}")
    print(f"$D027 (after mask): ${harness.read_memory(0xD027)[0]:02X}")
    print(f"$D028 (after format): ${harness.read_memory(0xD028)[0]:02X}")
    print(f"$D015 (after finder refresh): ${harness.read_memory(0xD015)[0]:02X}")
    print(f"$D016 (after separator refresh): ${harness.read_memory(0xD016)[0]:02X}")
    print(f"$D017 (after WriteFormatInfo): ${harness.read_memory(0xD017)[0]:02X}")
    print(f"$D018 (just before scf/ret): ${harness.read_memory(0xD018)[0]:02X}")

    print("\n=== Tile building markers ===")
    # $D030 = QRStreamMatrixToVRAM entry marker
    stream_entry = harness.read_memory(0xD030)[0]
    tile_count = harness.read_memory(0xD031)[0]
    tile_has_data = harness.read_memory(0xD032)[0]
    stream_done = harness.read_memory(0xD033)[0]
    last_tile_row = harness.read_memory(0xD040)[0]
    last_tile_col = harness.read_memory(0xD041)[0]
    dark_modules = harness.read_memory(0xD042)[0]
    light_modules = harness.read_memory(0xD043)[0]
    nonzero_rows = harness.read_memory(0xD044)[0]

    print(f"Stream entry marker ($D030): ${stream_entry:02X}")
    print(f"Tile build count ($D031): {tile_count}")
    print(f"Tile has data marker ($D032): ${tile_has_data:02X}")
    print(f"Stream done marker ($D033): ${stream_done:02X}")
    print(f"Last tile row ($D040): {last_tile_row}")
    print(f"Last tile col ($D041): {last_tile_col}")
    print(f"Dark module count ($D042): {dark_modules}")
    print(f"Light module count ($D043): {light_modules}")
    print(f"Non-zero bitplane rows ($D044): {nonzero_rows}")

    # Check matrix data
    matrix_base = 0xC6B0  # wQRMatrix
    matrix_bytes = harness.read_memory(matrix_base, 8)
    print(f"\nMatrix bytes 0-7: {' '.join(f'{b:02X}' for b in matrix_bytes)}")

    # Check tile buffer
    tile_buffer = 0xC6A0  # wQRTileBuffer
    tile_buffer_data = harness.read_memory(tile_buffer, 16)
    print(f"Tile buffer: {' '.join(f'{b:02X}' for b in tile_buffer_data)}")

    # Check VRAM at $86F0
    print(f"\nVRAM $86F0-$86FF:")
    vram_data = harness.read_memory(0x86F0, 16)
    for i, b in enumerate(vram_data):
        print(f"  ${0x86F0+i:04X}: ${b:02X}")

    harness.close()

if __name__ == "__main__":
    test_tile_build_debug()
