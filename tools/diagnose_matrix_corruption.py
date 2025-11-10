#!/usr/bin/env python3
"""
Matrix Corruption Diagnostic Tool

Reads debug buffer from qr_test_v3.gbc emulation and traces exactly
where the matrix corruption occurs during generation.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from tests.qr.gb_harness import GameBoyTestHarness


def load_symbols(rom_path):
    """Load symbol table from .sym file"""
    sym_path = Path(rom_path).with_suffix('.sym')
    if not sym_path.exists():
        raise FileNotFoundError(f"Symbol file not found: {sym_path}")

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


def bytes_to_hex(data, max_bytes=16):
    """Format bytes as hex string"""
    return ' '.join(f'{b:02X}' for b in data[:max_bytes])


def analyze_matrix_phases(rom_path):
    """Run ROM and analyze matrix state at each debug checkpoint"""

    print("=" * 80)
    print("QR MATRIX CORRUPTION DIAGNOSTIC")
    print("=" * 80)

    # Load symbols
    symbols = load_symbols(rom_path)

    # Required symbols
    required = [
        'wQRMatrix',
        'wQRMatrixSnapshot2',  # After clear
        'wQRMatrixSnapshot3',  # After finders
        'wQRMatrixSnapshot4',  # After data placement
        'wQRDebugPhaseAfterClear',
        'wQRDebugPhaseAfterFinders',
        'wQRDebugPhaseAfterAlignment',
        'wQRDebugPhaseAfterDataPlacement',
    ]

    for sym in required:
        if sym not in symbols:
            print(f"⚠️  Missing symbol: {sym}")
            return

    print(f"\n✓ All required symbols found")
    print(f"  wQRMatrix: 0x{symbols['wQRMatrix']:04X}")
    print(f"  wQRMatrixSnapshot2 (after clear): 0x{symbols['wQRMatrixSnapshot2']:04X}")
    print(f"  wQRMatrixSnapshot3 (after finders): 0x{symbols['wQRMatrixSnapshot3']:04X}")
    print(f"  wQRMatrixSnapshot4 (after data placement): 0x{symbols['wQRMatrixSnapshot4']:04X}")

    # Run emulator
    print("\n" + "=" * 80)
    print("RUNNING EMULATOR")
    print("=" * 80)

    with GameBoyTestHarness(rom_path, headless=True) as harness:
        # Run for sufficient time to complete matrix generation
        wait_frames = 6000
        print(f"Running {wait_frames} frames (~{wait_frames//60}s)...")
        harness.tick(wait_frames)
        print("✓ Execution complete")

        # Read phase markers
        print("\n" + "=" * 80)
        print("PHASE MARKERS")
        print("=" * 80)

        phase_clear = harness.read_memory(symbols['wQRDebugPhaseAfterClear'], 1)[0]
        phase_finders = harness.read_memory(symbols['wQRDebugPhaseAfterFinders'], 1)[0]
        phase_alignment = harness.read_memory(symbols['wQRDebugPhaseAfterAlignment'], 1)[0]
        phase_data = harness.read_memory(symbols['wQRDebugPhaseAfterDataPlacement'], 1)[0]

        print(f"After Clear:          0x{phase_clear:02X} {'✓ REACHED' if phase_clear == 0x01 else '✗ NOT REACHED'}")
        print(f"After Finders:        0x{phase_finders:02X} {'✓ REACHED' if phase_finders == 0x02 else '✗ NOT REACHED'}")
        print(f"After Alignment:      0x{phase_alignment:02X} {'✓ REACHED' if phase_alignment == 0x05 else '✗ NOT REACHED'}")
        print(f"After Data Placement: 0x{phase_data:02X} {'✓ REACHED' if phase_data == 0x06 else '✗ NOT REACHED'}")

        # Read matrix snapshots
        print("\n" + "=" * 80)
        print("MATRIX SNAPSHOTS (first 16 bytes)")
        print("=" * 80)

        snapshot_clear = bytes(harness.read_memory(symbols['wQRMatrixSnapshot2'], 16))
        snapshot_finders = bytes(harness.read_memory(symbols['wQRMatrixSnapshot3'], 16))
        snapshot_data = bytes(harness.read_memory(symbols['wQRMatrixSnapshot4'], 16))
        matrix_current = bytes(harness.read_memory(symbols['wQRMatrix'], 16))

        print(f"\nAfter Clear (snapshot2):         {bytes_to_hex(snapshot_clear)}")
        print(f"After Finders (snapshot3):       {bytes_to_hex(snapshot_finders)}")
        print(f"After Data Placement (snapshot4): {bytes_to_hex(snapshot_data)}")
        print(f"Current Matrix (final):          {bytes_to_hex(matrix_current)}")

        # Analysis
        print("\n" + "=" * 80)
        print("ANALYSIS")
        print("=" * 80)

        # Check if clear worked
        if all(b == 0 for b in snapshot_clear):
            print("\n✓ Clear phase: Matrix successfully cleared to all zeros")
        else:
            print(f"\n✗ Clear phase: Matrix not all zeros! First non-zero: {next((i for i, b in enumerate(snapshot_clear) if b != 0), None)}")

        # Check if finders were placed
        # Byte 0 should be 0xFE (11111110) for top-left finder top row
        # Row 0: modules 0-7, finder covers 0-6 (all dark), separator at 7 (light)
        expected_byte0 = 0xFE

        if snapshot_finders[0] == expected_byte0:
            print(f"\n✓ Finder phase: Top-left finder present (byte 0 = 0x{snapshot_finders[0]:02X})")
        elif snapshot_finders[0] == 0x00:
            print(f"\n✗ Finder phase: Top-left finder MISSING (byte 0 = 0x00)")
            print("   → PlaceFinderPatterns did not write, or snapshot was taken before finders")
        else:
            print(f"\n⚠️  Finder phase: Unexpected pattern (byte 0 = 0x{snapshot_finders[0]:02X}, expected 0x{expected_byte0:02X})")

        # Check data placement phase
        if snapshot_data[0] == snapshot_finders[0]:
            print(f"\n⚠️  Data placement phase: Matrix unchanged from finders")
            print(f"   → PlaceDataModules may not be writing to the matrix")
        elif snapshot_data[0] == 0x00:
            print(f"\n✗ Data placement phase: Matrix was CLEARED during data placement!")
            print(f"   → PlaceDataModules or a helper is clearing the buffer")
        else:
            print(f"\n✓ Data placement phase: Matrix modified (byte 0 = 0x{snapshot_data[0]:02X})")

        # Check current matrix state (after mask)
        if all(b == 0 for b in matrix_current):
            print(f"\n✗ Current matrix (after mask): ALL ZEROS - matrix was cleared after masking!")
            print("   → Bug: ApplyMask or WriteFormatInfo is clearing the buffer")
        elif matrix_current == snapshot_data:
            print(f"\n⚠️  Current matrix: Matches 'after data' snapshot (mask/format may have failed)")
        else:
            print(f"\n✓ Current matrix: Contains data (byte 0 = 0x{matrix_current[0]:02X})")

            # Count how many bytes differ from all-zeros
            nonzero_count = sum(1 for b in matrix_current if b != 0)
            print(f"   → {nonzero_count}/16 bytes non-zero in first 16 bytes")

            # Compare with data placement snapshot to see mask effect
            bytes_changed = sum(1 for i in range(16) if matrix_current[i] != snapshot_data[i])
            print(f"   → {bytes_changed}/16 bytes changed by mask/format info")

        # Read additional debug info
        if 'wQRDebugMatrixBaseAddress' in symbols:
            print("\n" + "=" * 80)
            print("DEBUG MARKERS")
            print("=" * 80)

            matrix_base_hi = harness.read_memory(symbols['wQRDebugMatrixBaseAddress'], 1)[0]
            matrix_base_lo = harness.read_memory(symbols['wQRDebugMatrixBaseAddress'] + 1, 1)[0]
            recorded_base = (matrix_base_hi << 8) | matrix_base_lo
            actual_base = symbols['wQRMatrix']

            print(f"\nMatrix base address:")
            print(f"  Recorded in debug: 0x{recorded_base:04X}")
            print(f"  Actual symbol:     0x{actual_base:04X}")

            if recorded_base == actual_base:
                print("  ✓ Addresses match - no buffer corruption")
            else:
                print("  ✗ ADDRESS MISMATCH - buffer corruption detected!")

        # Check for specific corruption markers
        if 'wQRDebugInstrumentationMarker' in symbols:
            marker = harness.read_memory(symbols['wQRDebugInstrumentationMarker'], 1)[0]
            print(f"\nInstrumentation marker: 0x{marker:02X}")
            if marker == 0xBE:
                print("  ✓ PlaceDataModules instrumentation reached")

        # Final diagnosis
        print("\n" + "=" * 80)
        print("DIAGNOSIS")
        print("=" * 80)

        if all(b == 0 for b in matrix_current):
            print("\n🔴 CRITICAL: Matrix is ALL ZEROS after generation")
            print("\nPossible causes:")
            print("  1. Matrix buffer is being cleared by another function after generation")
            print("  2. wQRMatrix pointer is wrong, and we're clearing a different buffer")
            print("  3. Bank switching issue causing writes to wrong bank")
            print("  4. Stack corruption overwriting the matrix buffer")
            print("\nRecommended fixes:")
            print("  - Add breakpoint at end of GenerateQRMatrix and inspect wQRMatrix")
            print("  - Check if any function clears wTileMapBackup after QR generation")
            print("  - Verify no UNION overlap is causing buffer reuse")

        elif snapshot_finders[0] == 0x00:
            print("\n🔴 CRITICAL: Finders never placed")
            print("\nPossible causes:")
            print("  1. PlaceFinderPatterns never executes")
            print("  2. GetModuleAddress returns wrong addresses")
            print("  3. SetModuleDark/Light are broken")
            print("\nRecommended fixes:")
            print("  - Add debug markers in PlaceSingleFinder")
            print("  - Verify GetModuleAddress with known coordinates (0,0)")

        else:
            print("\n🟡 PARTIAL: Patterns placed but current matrix differs")
            print("\nLikely issues:")
            print("  - Data placement corrupting earlier patterns")
            print("  - Mask application bug")
            print("  - Format info overwriting data")
            print("\nRecommended fixes:")
            print("  - Compare snapshot3 vs current matrix byte-by-byte")
            print("  - Add snapshot after PlaceDataModules")
            print("  - Add snapshot after ApplyMask")


if __name__ == "__main__":
    rom_path = "qr_test_v3.gbc"

    if not Path(rom_path).exists():
        print(f"Error: ROM not found: {rom_path}")
        print("Run 'make test-rom-v3' first")
        sys.exit(1)

    analyze_matrix_phases(rom_path)
