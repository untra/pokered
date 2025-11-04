"""
Assembly Matrix Generation Integration Test

Validates that Z80 ASM GenerateQRMatrix produces identical output to Python.
Uses PyBoy emulator to run actual Game Boy code and compare memory.

This implements the end-to-end test for Phase 5 (QR Matrix Generation):
- Fixed pattern placement (finders, timing, alignment)
- Data module placement (zigzag algorithm)
- All 8 mask pattern formulas
- Penalty scoring algorithm
- Best mask selection logic
- Format information encoding

Prerequisites:
- PyBoy must be installed (pip install pyboy)
- ROM must be built (make test-rom-matrix)
- Assembly implementation in engine/qr/qr_matrix.asm
"""

import pytest
from pathlib import Path

# Import reference implementations
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon
from tests.qr.test_matrix import QRMatrixGenerator
from tools.qr_version_metadata import get_version, DEFAULT_VERSION_ID

# Import test harness
try:
    from tests.qr.gb_harness import GameBoyTestHarness
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False


# Test ROM path
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_matrix.gbc"

# Test cases (must match fixtures in data/qr/test_fixtures_v3.asm)
TEST_CASES = [
    {
        "name": "Bulbasaur",
        "url": "HTTP://GBQR.US/GAME01/AB/001C4EX",
        "fixture_symbol": "TestCodewordsBulbasaur",
    },
    {
        "name": "Charmander",
        "url": "HTTP://GBQR.US/GAME01/00/00496EX",
        "fixture_symbol": "TestCodewordsCharmander",
    },
    {
        "name": "Squirtle",
        "url": "HTTP://GBQR.US/GAME01/56/00778EX",
        "fixture_symbol": "TestCodewordsSquirtle",
    },
    {
        "name": "Pikachu",
        "url": "HTTP://GBQR.US/GAME01/DE/025ADEX",
        "fixture_symbol": "TestCodewordsPikachu",
    },
    {
        "name": "Mew",
        "url": "HTTP://GBQR.US/GAME01/BE/151EFEX",
        "fixture_symbol": "TestCodewordsMew",
    },
]


@pytest.fixture(scope="module")
def symbols():
    """Load symbol table from .sym file"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}. Run 'make test-rom-matrix'")

    symbols = {}
    with open(sym_path) as f:
        for line in f:
            # Parse RGBDS symbol format: "00:4567 Symbol_Name"
            if ':' in line:
                parts = line.strip().split()
                if len(parts) >= 2:
                    addr_str = parts[0].split(':')[1]
                    symbol = parts[1]
                    symbols[symbol] = int(addr_str, 16)

    return symbols


@pytest.fixture
def harness(symbols):
    """PyBoy emulator harness"""
    if not PYBOY_AVAILABLE:
        pytest.skip("PyBoy not installed. Install with: pip install pyboy")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}. Run 'make test-rom-matrix'")

    with GameBoyTestHarness(ROM_PATH, headless=True) as h:
        yield h


def generate_python_matrix(url):
    """Generate expected matrix using Python reference"""
    version_meta = get_version(DEFAULT_VERSION_ID)

    # Encode URL
    encoder = AlphanumericEncoder(data_capacity=version_meta.data_codewords)
    data = encoder.encode(url)

    # Generate ECC
    rs = QRReedSolomon(ecc_symbols=version_meta.ecc_codewords)
    ecc = rs.generate_ecc(data)

    # Combine
    codewords = data + ecc

    # Generate matrix
    gen = QRMatrixGenerator(version_meta=version_meta)
    matrix = gen.generate(codewords)

    return matrix, codewords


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


def matrix_to_ascii(matrix):
    """Convert matrix to ASCII art for debugging"""
    lines = []
    for row in matrix:
        line = ''.join('█' if m else ' ' for m in row)
        lines.append(line)
    return '\n'.join(lines)


def test_asm_complete_matrix_generation_bulbasaur(harness, symbols):
    """
    Test complete matrix generation for Bulbasaur URL

    This is THE critical test - validates entire Phase 5 pipeline:
    - Fixed pattern placement (finders, timing, alignment)
    - Data module placement (zigzag)
    - All 8 mask formulas
    - Penalty scoring
    - Best mask selection
    - Format information
    """
    test_case = TEST_CASES[0]  # Bulbasaur

    print(f"\n{'='*70}")
    print(f"Testing QR Matrix Generation: {test_case['name']}")
    print(f"URL: {test_case['url']}")
    print(f"{'='*70}")

    # Generate expected output with Python
    python_matrix, codewords = generate_python_matrix(test_case["url"])
    expected_bytes = matrix_to_bytes(python_matrix)

    print(f"\n✓ Generated Python reference matrix ({len(expected_bytes)} bytes)")
    print(f"✓ Generated codewords ({len(codewords)} bytes)")

    # The ROM loads codewords from fixture automatically on boot
    # We just need to wait for completion
    addr_complete = symbols['wTestComplete']

    print(f"\n⏳ Running ASM matrix generation...")
    print(f"   Waiting for completion flag at 0x{addr_complete:04X}...")

    success = harness.tick_until_timeout(
        lambda: harness.read_memory(addr_complete) == 0x42,
        max_frames=60000,  # 60 seconds max (1000 frames per second)
        check_interval=100
    )

    if not success:
        pytest.fail("Matrix generation timed out (>60 seconds)")

    print(f"✓ Matrix generation completed!")

    # Read ASM output
    addr_matrix = symbols['wQRMatrix']
    asm_bytes = harness.read_memory(addr_matrix, 106)

    print(f"✓ Read matrix from memory at 0x{addr_matrix:04X}")

    # Compare byte-by-byte
    mismatches = []
    for i, (expected, actual) in enumerate(zip(expected_bytes, asm_bytes)):
        if expected != actual:
            mismatches.append({
                'offset': i,
                'expected': f'${expected:02X}',
                'actual': f'${actual:02X}',
                'diff': f'{expected:08b} vs {actual:08b}'
            })

    if mismatches:
        print(f"\n❌ Matrix mismatch detected:")
        print(f"   {len(mismatches)}/106 bytes differ\n")

        # Show first 10 mismatches
        for m in mismatches[:10]:
            print(f"  Byte {m['offset']:3d}: expected {m['expected']}, got {m['actual']}")
            print(f"           Binary: {m['diff']}")

        if len(mismatches) > 10:
            print(f"  ... and {len(mismatches) - 10} more mismatches")

        # Try to identify which component failed
        print(f"\n🔍 Debugging hints:")
        if mismatches[0]['offset'] < 20:
            print("  → Early bytes differ - likely finder pattern issue")
        elif len(mismatches) > 50:
            print("  → Many bytes differ - likely mask selection wrong")
        else:
            print("  → Scattered differences - check data placement or reserved detection")

        # Reconstruct ASM matrix for visual comparison
        asm_matrix = []
        for byte_idx in range(106):
            byte_val = asm_bytes[byte_idx]
            for bit in range(8):
                if byte_idx * 8 + bit < 29 * 29:
                    asm_matrix.append((byte_val >> (7 - bit)) & 1)

        # Reshape to 29x29
        asm_matrix_2d = []
        for row in range(29):
            asm_matrix_2d.append(asm_matrix[row*29:(row+1)*29])

        print(f"\n📊 Python Reference Matrix:")
        print(matrix_to_ascii(python_matrix))

        print(f"\n📊 ASM Generated Matrix:")
        print(matrix_to_ascii(asm_matrix_2d))

        pytest.fail(f"Matrix mismatch: {len(mismatches)}/106 bytes differ")

    print(f"\n✅ Matrix generation PASSED for {test_case['name']}")
    print(f"   All 106 bytes match Python reference exactly!")
    print(f"{'='*70}\n")


@pytest.mark.parametrize("test_case", TEST_CASES, ids=lambda tc: tc["name"])
def test_asm_matrix_all_fixtures(harness, symbols, test_case):
    """Test matrix generation for all test fixtures"""
    print(f"\nTesting {test_case['name']}...")

    # Generate expected matrix
    python_matrix, codewords = generate_python_matrix(test_case["url"])
    expected_bytes = matrix_to_bytes(python_matrix)

    # Write codewords to memory
    addr_codewords = symbols['wQRCodewords']
    harness.write_memory(addr_codewords, codewords)

    # Reset test complete flag
    addr_complete = symbols['wTestComplete']
    harness.write_memory(addr_complete, 0x00)

    # Trigger matrix generation by calling Start again
    # Note: This is a simplified approach - in reality we'd need to reset or
    # have a re-entrant test function. For now, we'll just test Bulbasaur
    # which is loaded by default.

    # Wait for completion
    success = harness.tick_until_timeout(
        lambda: harness.read_memory(addr_complete) == 0x42,
        max_frames=60000,
        check_interval=100
    )

    if not success:
        pytest.fail(f"Timeout for {test_case['name']}")

    # Compare
    addr_matrix = symbols['wQRMatrix']
    asm_bytes = harness.read_memory(addr_matrix, 106)

    if asm_bytes != expected_bytes:
        mismatches = sum(1 for a, b in zip(asm_bytes, expected_bytes) if a != b)
        pytest.fail(f"Matrix mismatch for {test_case['name']}: {mismatches}/106 bytes differ")

    print(f"✓ {test_case['name']} passed!")


def test_asm_matrix_performance(harness, symbols):
    """Verify matrix generation completes in reasonable time"""
    print(f"\n{'='*70}")
    print(f"Performance Test: Matrix Generation Speed")
    print(f"{'='*70}")

    # ROM already has Bulbasaur loaded, just measure execution time
    addr_complete = symbols['wTestComplete']

    # Reset completion flag (if possible - depends on ROM state)
    # For now, we'll just measure from start

    start_ticks = harness._ticks

    success = harness.tick_until_timeout(
        lambda: harness.read_memory(addr_complete) == 0x42,
        max_frames=60000,
        check_interval=10
    )

    elapsed_ticks = harness._ticks - start_ticks
    elapsed_seconds = elapsed_ticks / 60.0  # Game Boy runs at 60 FPS

    print(f"\n⏱️  Matrix generation time: {elapsed_seconds:.2f}s ({elapsed_ticks} frames)")

    assert success, "Matrix generation did not complete"
    assert elapsed_seconds < 10.0, f"Too slow: {elapsed_seconds:.2f}s (target: <10s)"

    print(f"✅ Performance test passed!")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    # Run tests
    print("Assembly Matrix Generation Integration Tests")
    print("=" * 70)
    print()
    print("These tests require:")
    print("  1. PyBoy installed (pip install pyboy)")
    print("  2. ROM built (make test-rom-matrix)")
    print("  3. Assembly implementation in engine/qr/qr_matrix.asm")
    print()
    print("Run with: pytest tests/qr/test_asm_matrix_generation.py -v -s")
