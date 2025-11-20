#!/usr/bin/env python3
"""
Extract wQRMatrix snapshots before and after masking to isolate bug.

This script:
1. Builds ROM with QR_DEBUG_STOP_AFTER_PHASE=6 (after PlaceDataModules, before mask)
2. Extracts wQRMatrix snapshot 1
3. Builds ROM with QR_DEBUG_STOP_AFTER_PHASE=7 (after ApplyFixedMask)
4. Extracts wQRMatrix snapshot 2
5. Compares both with Python reference to identify where corruption occurs
"""

import subprocess
import sys
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.test_matrix import QRMatrixGenerator
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon
from tools.qr_version_metadata import get_version, DEFAULT_VERSION_ID


ROM_PATH = Path("qr_test_v3.gbc")
SYMBOL_PATH = ROM_PATH.with_suffix('.sym')
MATRIX_SIZE = 29
MATRIX_BYTES = 106


def modify_debug_stop_phase(phase):
    """Modify qr_config.asm to set QR_DEBUG_STOP_AFTER_PHASE."""
    config_path = Path("data/qr/qr_config.asm")

    with open(config_path, 'r') as f:
        lines = f.readlines()

    # Find and modify the QR_DEBUG_STOP_AFTER_PHASE line
    for i, line in enumerate(lines):
        if line.strip().startswith('DEF QR_DEBUG_STOP_AFTER_PHASE'):
            lines[i] = f'DEF QR_DEBUG_STOP_AFTER_PHASE EQU {phase}    ; Debug stop\n'
            break

    with open(config_path, 'w') as f:
        f.writelines(lines)

    print(f"   Set QR_DEBUG_STOP_AFTER_PHASE = {phase}")


def build_rom():
    """Build the test ROM."""
    print("   Building ROM...")
    result = subprocess.run(
        ['make', 'clean'],
        capture_output=True,
        text=True
    )

    result = subprocess.run(
        ['make', 'test-rom-v3'],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print(f"   ❌ Build failed:\n{result.stderr}")
        sys.exit(1)

    print("   ✓ ROM built successfully")


def load_symbols():
    """Load symbol table from .sym file."""
    if not SYMBOL_PATH.exists():
        print(f"❌ Symbol file not found: {SYMBOL_PATH}")
        sys.exit(1)

    symbols = {}
    with open(SYMBOL_PATH) as f:
        for line in f:
            if ':' in line:
                parts = line.strip().split()
                if len(parts) >= 2:
                    addr_str = parts[0].split(':')[1]
                    symbol = parts[1]
                    symbols[symbol] = int(addr_str, 16)

    return symbols


def extract_matrix_snapshot(phase_name):
    """Extract wQRMatrix from emulator."""
    print(f"   Running emulator (stop at {phase_name})...")

    symbols = load_symbols()
    wQRMatrix_addr = symbols.get('wQRMatrix')

    if wQRMatrix_addr is None:
        print("   ❌ wQRMatrix symbol not found")
        sys.exit(1)

    with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
        # Run for sufficient frames
        wait_frames = 6000
        harness.tick(wait_frames)

        # Extract matrix
        matrix_bytes = bytes(harness.read_memory(wQRMatrix_addr, MATRIX_BYTES))

    print(f"   ✓ Extracted {len(matrix_bytes)} bytes from 0x{wQRMatrix_addr:04X}")
    return matrix_bytes


def bytes_to_matrix(data):
    """Convert packed bytes to 29x29 boolean matrix."""
    matrix = []
    bit_index = 0

    for row in range(MATRIX_SIZE):
        matrix_row = []
        for col in range(MATRIX_SIZE):
            byte_index = bit_index // 8
            bit_offset = 7 - (bit_index % 8)

            if byte_index < len(data):
                bit_value = (data[byte_index] >> bit_offset) & 1
                matrix_row.append(bool(bit_value))
            else:
                matrix_row.append(False)

            bit_index += 1
        matrix.append(matrix_row)

    return matrix


def generate_python_reference():
    """Generate Python reference matrices (before and after masking)."""
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    version_meta = get_version(DEFAULT_VERSION_ID)

    # Encode URL
    encoder = AlphanumericEncoder(data_capacity=version_meta.data_codewords)
    data = encoder.encode(url)

    # Generate ECC
    rs = QRReedSolomon(ecc_symbols=version_meta.ecc_codewords)
    ecc = rs.generate_ecc(data)

    # Combine
    codewords = data + ecc

    # Generate matrix BEFORE masking (ground truth!)
    gen_before = QRMatrixGenerator(version_meta=version_meta)
    before_mask = gen_before.generate(codewords, stop_before_mask=True)

    # Generate complete matrix (with masking)
    gen_after = QRMatrixGenerator(version_meta=version_meta)
    after_mask = gen_after.generate(codewords)

    return before_mask, after_mask


def compare_matrices(name, asm_matrix, python_matrix):
    """Compare ASM vs Python matrices, return mismatch info."""
    mismatches = []

    for row in range(MATRIX_SIZE):
        for col in range(MATRIX_SIZE):
            if asm_matrix[row][col] != python_matrix[row][col]:
                mismatches.append((row, col))

    total_modules = MATRIX_SIZE * MATRIX_SIZE
    matches = total_modules - len(mismatches)
    percent = (matches / total_modules) * 100

    print(f"\n   {name}:")
    print(f"   Matches: {matches}/{total_modules} ({percent:.1f}%)")

    if mismatches:
        print(f"   ❌ {len(mismatches)} mismatches")
        print(f"   First 10: {mismatches[:10]}")
        return False
    else:
        print(f"   ✅ Perfect match!")
        return True


def main():
    print("="*70)
    print(" MATRIX SNAPSHOT EXTRACTION & COMPARISON")
    print("="*70)

    # Generate Python reference
    print("\n1. Generating Python reference matrices...")
    py_before_mask, py_after_mask = generate_python_reference()
    print("   ✓ Generated before-mask and after-mask references")

    # Snapshot 1: After PlaceDataModules, before mask
    print("\n2. Extracting Snapshot 1 (after data, before mask)...")
    modify_debug_stop_phase(6)  # Stop after PlaceDataModules
    build_rom()
    asm_snapshot1_bytes = extract_matrix_snapshot("PlaceDataModules")
    asm_snapshot1 = bytes_to_matrix(asm_snapshot1_bytes)

    # Snapshot 2: After ApplyFixedMask
    print("\n3. Extracting Snapshot 2 (after mask)...")
    modify_debug_stop_phase(7)  # Stop after ApplyFixedMask
    build_rom()
    asm_snapshot2_bytes = extract_matrix_snapshot("ApplyFixedMask")
    asm_snapshot2 = bytes_to_matrix(asm_snapshot2_bytes)

    # Reset debug stop (run to completion)
    print("\n4. Resetting config...")
    modify_debug_stop_phase(0)
    build_rom()

    # Compare
    print("\n" + "="*70)
    print(" COMPARISON RESULTS")
    print("="*70)

    snap1_ok = compare_matrices("Snapshot 1 (after data, before mask)",
                                 asm_snapshot1, py_before_mask)

    snap2_ok = compare_matrices("Snapshot 2 (after mask)",
                                 asm_snapshot2, py_after_mask)

    # Diagnosis
    print("\n" + "="*70)
    print(" DIAGNOSIS")
    print("="*70)

    if snap1_ok and snap2_ok:
        print("\n✅ BOTH SNAPSHOTS MATCH!")
        print("   The matrix generation is correct.")
        print("   Bug must be in tile conversion or display.")

    elif not snap1_ok and not snap2_ok:
        print("\n❌ SNAPSHOT 1 WRONG (before mask)")
        print("   Bug is in PlaceDataModules!")
        print("   IsModuleReserved is misfiring OR bit placement logic is wrong.")
        print("\n   Check:")
        print("   - IsModuleReserved function execution (not just isolated test)")
        print("   - Bit value extraction logic (.bit_is_zero at line 246-254)")
        print("   - SetModuleDark/SetModuleLight during actual execution")

    elif snap1_ok and not snap2_ok:
        print("\n❌ SNAPSHOT 2 WRONG (after mask)")
        print("   PlaceDataModules is CORRECT, but masking corrupts it!")
        print("\n   Bug is in ApplyFixedMask OR finder refresh (lines 271-275).")
        print("\n   Check:")
        print("   - ShouldInvertMask function for mask 0")
        print("   - ApplyMask loop logic")
        print("   - Finder refresh overwriting data (lines 271-275)")

    else:  # snap1 wrong but snap2 ok (impossible)
        print("\n⚠️  UNEXPECTED: Snap1 wrong, Snap2 correct")
        print("   This shouldn't happen. Re-run test.")

    print("\n" + "="*70)


if __name__ == "__main__":
    main()
