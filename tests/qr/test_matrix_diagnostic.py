"""
Diagnostic test to pinpoint data placement bugs in ASM implementation.

This test compares ASM and Python matrix generation byte-by-byte to find
the first divergence point.
"""
import pytest
from pathlib import Path
from tests.qr.test_matrix import QRMatrixGenerator
from tools.qr_version_metadata import get_version, DEFAULT_VERSION_ID

try:
    from tests.qr.gb_harness import GameBoyTestHarness
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False


ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


def matrix_to_bytes(matrix):
    """Convert 2D matrix to packed byte array (matching ASM format)"""
    bits = []
    for row in matrix:
        for module in row:
            bits.append(module)

    # Pad to byte boundary (29x29 = 841 bits → 106 bytes = 848 bits)
    while len(bits) % 8 != 0:
        bits.append(0)

    # Pack into bytes (MSB first)
    bytes_data = []
    for i in range(0, len(bits), 8):
        byte = 0
        for j in range(8):
            if i + j < len(bits):
                byte |= (bits[i + j] << (7 - j))
        bytes_data.append(byte)

    return bytes_data


def bytes_to_matrix(bytes_data, size=29):
    """Convert packed bytes back to 2D matrix"""
    bits = []
    for byte in bytes_data:
        for i in range(8):
            bits.append((byte >> (7 - i)) & 1)

    # Unpack into 2D matrix
    matrix = []
    for row in range(size):
        matrix_row = []
        for col in range(size):
            bit_idx = row * size + col
            if bit_idx < len(bits):
                matrix_row.append(bits[bit_idx])
            else:
                matrix_row.append(0)
        matrix.append(matrix_row)

    return matrix


def print_matrix_comparison(asm_matrix, python_matrix, max_rows=10):
    """Print side-by-side matrix comparison"""
    print("\nASM Matrix (left) vs Python Matrix (right):")
    print("=" * 65)

    for i in range(min(max_rows, len(asm_matrix))):
        asm_row = ''.join('█' if m else ' ' for m in asm_matrix[i])
        py_row = ''.join('█' if m else ' ' for m in python_matrix[i])
        diff_marker = '' if asm_row == py_row else ' <<<'
        print(f"{asm_row} | {py_row}{diff_marker}")


def compare_matrices_detailed(asm_bytes, python_bytes):
    """Compare matrices byte-by-byte and module-by-module"""
    print(f"\n=== Byte-by-Byte Comparison ===")
    print(f"Total bytes: {len(python_bytes)}")

    mismatches = []
    for i in range(min(len(asm_bytes), len(python_bytes))):
        if asm_bytes[i] != python_bytes[i]:
            mismatches.append((i, asm_bytes[i], python_bytes[i]))

    if not mismatches:
        print("✓ All bytes match!")
        return True

    print(f"✗ {len(mismatches)} / {len(python_bytes)} bytes differ ({100*len(mismatches)/len(python_bytes):.1f}%)")
    print(f"\nFirst 10 mismatches:")
    for i, (byte_idx, asm_val, py_val) in enumerate(mismatches[:10]):
        # Calculate which modules this byte contains
        first_bit = byte_idx * 8
        last_bit = first_bit + 7
        first_row = first_bit // 29
        first_col = first_bit % 29
        last_row = last_bit // 29
        last_col = last_bit % 29

        print(f"  Byte {byte_idx:3d}: ASM={asm_val:02X} Python={py_val:02X} "
              f"(modules {first_bit}-{last_bit}: rows {first_row}-{last_row}, cols {first_col}-{last_col})")

        # Show bit-level diff
        asm_bits = f"{asm_val:08b}"
        py_bits = f"{py_val:08b}"
        diff_str = ''.join('↑' if a != p else ' ' for a, p in zip(asm_bits, py_bits))
        print(f"           ASM bits: {asm_bits}")
        print(f"           Py  bits: {py_bits}")
        print(f"           Diff:     {diff_str}")

    return False


def test_matrix_generation_diagnostic():
    """Detailed diagnostic comparison of ASM vs Python matrix generation"""
    if not PYBOY_AVAILABLE:
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}. Run 'make test-rom-v3'")

    # Generate Python reference matrix
    version_meta = get_version(DEFAULT_VERSION_ID)
    gen = QRMatrixGenerator(version_meta=version_meta)

    # Use simple test codewords (all zeros for simplicity)
    codewords = [0] * version_meta.total_codewords
    python_matrix = gen.generate(codewords)
    python_bytes = matrix_to_bytes(python_matrix)

    print(f"\n=== Python Reference Matrix ===")
    print(f"Total codewords: {len(codewords)}")
    print(f"Matrix size: {len(python_matrix)}x{len(python_matrix[0])}")
    print(f"Packed bytes: {len(python_bytes)}")

    # TODO: Load ASM-generated matrix from ROM
    # For now, let's just verify Python reference works
    print("\n✓ Python reference generation successful")
    print("\nTo complete this test, we need to:")
    print("1. Load wQRMatrix from ROM after GenerateQRMatrix call")
    print("2. Compare with Python reference byte-by-byte")
    print("3. Identify first divergence point")

    # Verify packing/unpacking round-trips correctly
    reconstructed = bytes_to_matrix(python_bytes)
    assert reconstructed == python_matrix, "Packing/unpacking round-trip failed"
    print("✓ Matrix packing/unpacking verified")


if __name__ == "__main__":
    test_matrix_generation_diagnostic()
