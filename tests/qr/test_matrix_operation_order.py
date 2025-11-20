"""
QR Matrix Operation Order Test

Verifies that the QR generation pipeline follows the correct operation order
as specified in ISO/IEC 18004:

1. Place fixed patterns (finders, separators, timing, alignment)
2. Place data modules in non-reserved areas
3. Apply mask (which SKIPS reserved modules)
4. Write format information

CRITICAL TEST: This verifies that finder patterns are NOT affected by masking.

Current Bug (lines 271-275 in engine/qr/qr_matrix.asm):
- Finders are re-placed AFTER data but BEFORE masking
- This causes mask to corrupt finder patterns (~50% modules inverted)
- Result: Top-left and top-right finders appear mostly blank

Expected Fix:
- Delete lines 271-275 (unnecessary finder refresh)
- PlaceDataModules already guards finder zones, so no stray writes occur
- Finders remain intact through masking

Test Status:
- FAILS before fix: Finders corrupted by mask
- PASSES after fix: Finders 100% correct
"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.test_matrix import QRMatrixGenerator
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon
from tools.qr_version_metadata import get_version, DEFAULT_VERSION_ID


# QR V3 parameters
MATRIX_SIZE = 29
MATRIX_BYTES = 106

# Test ROM path
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


def bytes_to_matrix(data: bytes) -> list:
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


def extract_finder(matrix: list, row_start: int, col_start: int) -> list:
    """Extract a 7x7 finder pattern from matrix"""
    finder = []
    for row in range(row_start, row_start + 7):
        finder_row = []
        for col in range(col_start, col_start + 7):
            if 0 <= row < MATRIX_SIZE and 0 <= col < MATRIX_SIZE:
                finder_row.append(matrix[row][col])
            else:
                finder_row.append(False)
        finder.append(finder_row)
    return finder


def count_matches(zone1: list, zone2: list) -> tuple:
    """Count matching modules between two zones, return (matches, total)"""
    matches = 0
    total = 0

    for row1, row2 in zip(zone1, zone2):
        for val1, val2 in zip(row1, row2):
            total += 1
            if val1 == val2:
                matches += 1

    return matches, total


def print_finder_comparison(asm_finder: list, py_finder: list, name: str):
    """Print side-by-side finder comparison"""
    print(f"\n{name} Finder Pattern:")
    print("ASM Output | Python Ref")
    print("-" * 23)

    for asm_row, py_row in zip(asm_finder, py_finder):
        asm_str = ''.join(['█' if bit else ' ' for bit in asm_row])
        py_str = ''.join(['█' if bit else ' ' for bit in py_row])
        match = '✓' if asm_row == py_row else '✗'
        print(f"{asm_str} | {py_str}  {match}")


def load_symbols(rom_path: Path) -> dict:
    """Load symbol table from .sym file"""
    sym_path = rom_path.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}. Run 'make test-rom-v3'")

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


def test_finders_survive_masking():
    """
    CRITICAL TEST: Verify finder patterns are NOT corrupted by mask application.

    The QR spec requires:
    1. Place finders (with reserved flag set)
    2. Place data (skip reserved modules)
    3. Apply mask (skip reserved modules) ← finders should be untouched here
    4. Write format info

    Current Bug (lines 271-275 in engine/qr/qr_matrix.asm):
    - Finders are re-placed AFTER data but BEFORE masking
    - Mask gets applied to these fresh finders, corrupting them
    - Checkerboard mask (0) inverts ~50% of finder modules

    This test FAILS before fix, PASSES after fix.
    """
    print("\n" + "="*70)
    print(" TESTING: Finder Patterns Survive Masking")
    print("="*70)

    # Test URL (matches qr_test_v3.gbc ROM default)
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"

    print(f"\nTest URL: {url}")

    # Generate Python reference matrix
    print("\n1. Generating Python reference matrix...")
    version_meta = get_version(DEFAULT_VERSION_ID)

    # Encode URL
    encoder = AlphanumericEncoder(data_capacity=version_meta.data_codewords)
    data = encoder.encode(url)

    # Generate ECC
    rs = QRReedSolomon(ecc_symbols=version_meta.ecc_codewords)
    ecc = rs.generate_ecc(data)

    # Combine codewords
    codewords = data + ecc

    # Generate matrix
    generator = QRMatrixGenerator(version_meta=version_meta)
    python_matrix = generator.generate(codewords)

    print(f"   ✓ Generated reference ({len(data)} data + {len(ecc)} ECC codewords)")

    # Run ASM matrix generation
    print("\n2. Running ASM matrix generation in emulator...")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}. Run 'make test-rom-v3'")

    symbols = load_symbols(ROM_PATH)

    with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
        # Run for sufficient frames to complete generation
        wait_frames = 6000  # ~100 seconds at 60 FPS
        timeout_seconds = 120  # 2-minute timeout
        print(f"   Running for {wait_frames} frames with {timeout_seconds}s timeout...")
        try:
            harness.tick(wait_frames, timeout_seconds=timeout_seconds)
        except TimeoutError as e:
            pytest.fail(f"ROM execution timed out: {e}")

        # Read ASM matrix from memory
        wQRMatrix_addr = symbols["wQRMatrix"]
        asm_bytes = bytes(harness.read_memory(wQRMatrix_addr, MATRIX_BYTES))
        asm_matrix = bytes_to_matrix(asm_bytes)

        print("   ✓ Matrix read from emulator")

    # Extract and compare all 3 finders
    print("\n3. Verifying finder patterns...")

    finder_locations = [
        ("Top-left", 0, 0),
        ("Top-right", 0, 22),
        ("Bottom-left", 22, 0)
    ]

    all_finders_pass = True
    results = {}

    for name, row, col in finder_locations:
        asm_finder = extract_finder(asm_matrix, row, col)
        py_finder = extract_finder(python_matrix, row, col)

        matches, total = count_matches(asm_finder, py_finder)
        pass_status = matches == total

        results[name] = {
            "matches": matches,
            "total": total,
            "pass": pass_status,
            "asm": asm_finder,
            "py": py_finder
        }

        status_icon = "✅" if pass_status else "❌"
        print(f"   {status_icon} {name:12} finder at ({row:2},{col:2}): {matches}/{total} modules correct")

        if not pass_status:
            all_finders_pass = False

    # Print detailed comparison if any finder fails
    if not all_finders_pass:
        print("\n" + "="*70)
        print(" DETAILED COMPARISON (Finders that failed)")
        print("="*70)

        for name, result in results.items():
            if not result["pass"]:
                print_finder_comparison(result["asm"], result["py"], name)

        print("\n" + "="*70)
        print(" DIAGNOSIS")
        print("="*70)
        print("\n⚠️  FINDER PATTERNS CORRUPTED")
        print("\nRoot Cause:")
        print("  Lines 271-275 in engine/qr/qr_matrix.asm re-place finders AFTER")
        print("  data placement but BEFORE masking. This causes the mask to be")
        print("  applied to the newly-placed finders, inverting ~50% of modules.")
        print("\nExpected Pattern (7x7 finder):")
        print("  █████████████")
        print("  █           █")
        print("  █  ██████  █")
        print("  █  ██████  █")
        print("  █  ██████  █")
        print("  █           █")
        print("  █████████████")
        print("\nCorrect Operation Order (per QR spec):")
        print("  1. Place fixed patterns (finders, separators, timing, alignment)")
        print("  2. Place data modules (skip reserved)")
        print("  3. Apply mask (skip reserved) ← finders should be untouched")
        print("  4. Write format info")
        print("\nFix:")
        print("  Delete lines 271-275 in engine/qr/qr_matrix.asm")
        print("  (The finder refresh is unnecessary and harmful)")
        print("="*70)

        pytest.fail(
            f"Finder patterns corrupted by mask application. "
            f"Top-left: {results['Top-left']['matches']}/49, "
            f"Top-right: {results['Top-right']['matches']}/49, "
            f"Bottom-left: {results['Bottom-left']['matches']}/49"
        )

    # Success
    print("\n" + "="*70)
    print(" ✅ SUCCESS: All finder patterns intact!")
    print("="*70)
    print("\nAll 3 finder patterns (7×7 each) are 100% correct.")
    print("This confirms the operation order is correct:")
    print("  1. Fixed patterns placed")
    print("  2. Data placed (skipping reserved)")
    print("  3. Mask applied (skipping reserved) ✓ Finders untouched!")
    print("  4. Format info written")
    print("="*70)


if __name__ == "__main__":
    test_finders_survive_masking()
