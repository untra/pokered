"""
QR Code Zone-by-Zone Validator

Tests each QR component independently to isolate failures:
- Finder patterns (3 corners)
- Timing patterns (row 6 + col 6)
- Alignment pattern (center at 20,20)
- Format information (around finders)
- Data area (all non-reserved modules)

This helps pinpoint exactly which component is broken.
"""

import pytest
from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.test_matrix import QRMatrixGenerator
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon
from tools.qr_version_metadata import get_version, DEFAULT_VERSION_ID


# QR V3 parameters
MATRIX_SIZE = 29
MATRIX_BYTES = 106  # ceil(29*29 / 8) = 106 bytes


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


def extract_zone(matrix: list, row_start: int, row_end: int,
                 col_start: int, col_end: int) -> list:
    """Extract a rectangular zone from matrix"""
    zone = []
    for row in range(row_start, row_end):
        zone_row = []
        for col in range(col_start, col_end):
            if 0 <= row < MATRIX_SIZE and 0 <= col < MATRIX_SIZE:
                zone_row.append(matrix[row][col])
            else:
                zone_row.append(False)
        zone.append(zone_row)
    return zone


def zones_match(zone1: list, zone2: list) -> tuple:
    """
    Compare two zones, return (matches, total, mismatches_list)

    Returns:
        matches: number of matching modules
        total: total modules compared
        mismatches: list of (row, col) tuples where zones differ
    """
    matches = 0
    total = 0
    mismatches = []

    for row_idx, (row1, row2) in enumerate(zip(zone1, zone2)):
        for col_idx, (val1, val2) in enumerate(zip(row1, row2)):
            total += 1
            if val1 == val2:
                matches += 1
            else:
                mismatches.append((row_idx, col_idx))

    return matches, total, mismatches


def print_zone_comparison(zone1: list, zone2: list, name: str):
    """Print side-by-side zone comparison"""
    print(f"\n{name} Comparison:")
    print("ASM Output          | Python Reference")
    print("-" * 45)

    for row1, row2 in zip(zone1, zone2):
        # ASM side
        asm_str = ''.join(['█' if bit else ' ' for bit in row1])
        # Python side
        py_str = ''.join(['█' if bit else ' ' for bit in row2])

        # Diff indicator
        match_indicator = '✓' if row1 == row2 else '✗'

        print(f"{asm_str} | {py_str}  {match_indicator}")


def check_finder_patterns(asm_matrix: list, python_matrix: list) -> bool:
    """
    Check all three finder patterns (7x7 corners)

    Finder locations:
    - Top-left: (0, 0)
    - Top-right: (0, 22)
    - Bottom-left: (22, 0)
    """
    finder_locations = [
        ("Top-left", 0, 0),
        ("Top-right", 0, 22),
        ("Bottom-left", 22, 0)
    ]

    all_pass = True

    print("\n" + "="*60)
    print("ZONE 1: FINDER PATTERNS (3 corners, 7×7 each)")
    print("="*60)

    for name, row, col in finder_locations:
        asm_zone = extract_zone(asm_matrix, row, row + 7, col, col + 7)
        py_zone = extract_zone(python_matrix, row, row + 7, col, col + 7)

        matches, total, mismatches = zones_match(asm_zone, py_zone)
        pass_status = matches == total

        status_icon = "✅" if pass_status else "❌"
        print(f"\n{status_icon} {name} finder at ({row}, {col}): {matches}/{total} modules correct")

        if not pass_status:
            all_pass = False
            print(f"   Mismatches at: {mismatches[:10]}")  # Show first 10
            print_zone_comparison(asm_zone, py_zone, f"{name} Finder")

    return all_pass


def check_timing_patterns(asm_matrix: list, python_matrix: list) -> bool:
    """
    Check timing patterns (row 6 and col 6, excluding finders)

    Row 6: columns 8-20 (13 modules)
    Col 6: rows 8-20 (13 modules)
    Total: 26 modules
    """
    print("\n" + "="*60)
    print("ZONE 2: TIMING PATTERNS (row 6 + col 6)")
    print("="*60)

    all_pass = True

    # Check horizontal timing (row 6)
    asm_row = [asm_matrix[6][col] for col in range(8, 21)]
    py_row = [python_matrix[6][col] for col in range(8, 21)]

    row_matches = sum(1 for a, p in zip(asm_row, py_row) if a == p)
    row_pass = row_matches == len(asm_row)

    status_icon = "✅" if row_pass else "❌"
    print(f"\n{status_icon} Horizontal timing (row 6, cols 8-20): {row_matches}/{len(asm_row)} correct")

    if not row_pass:
        all_pass = False
        print("   ASM:    " + ''.join(['█' if b else ' ' for b in asm_row]))
        print("   Python: " + ''.join(['█' if b else ' ' for b in py_row]))
        print("   Expect: " + ''.join(['█' if i % 2 == 0 else ' ' for i in range(len(asm_row))]))

    # Check vertical timing (col 6)
    asm_col = [asm_matrix[row][6] for row in range(8, 21)]
    py_col = [python_matrix[row][6] for row in range(8, 21)]

    col_matches = sum(1 for a, p in zip(asm_col, py_col) if a == p)
    col_pass = col_matches == len(asm_col)

    status_icon = "✅" if col_pass else "❌"
    print(f"\n{status_icon} Vertical timing (col 6, rows 8-20): {col_matches}/{len(asm_col)} correct")

    if not col_pass:
        all_pass = False
        print("   Expected pattern: alternating dark/light starting with dark")
        for i, (asm_bit, py_bit) in enumerate(zip(asm_col, py_col)):
            row = i + 8
            match = "✓" if asm_bit == py_bit else "✗"
            asm_char = '█' if asm_bit else ' '
            py_char = '█' if py_bit else ' '
            print(f"   Row {row:2d}: ASM={asm_char} Python={py_char} {match}")

    return all_pass


def check_alignment_pattern(asm_matrix: list, python_matrix: list) -> bool:
    """
    Check alignment pattern (5x5 centered at 22, 22)

    Pattern:
    █████
    █   █
    █ █ █
    █   █
    █████
    """
    print("\n" + "="*60)
    print("ZONE 3: ALIGNMENT PATTERN (5×5 at center 22,22)")
    print("="*60)

    # Extract 5x5 zone centered at (22, 22)
    asm_zone = extract_zone(asm_matrix, 20, 25, 20, 25)
    py_zone = extract_zone(python_matrix, 20, 25, 20, 25)

    matches, total, mismatches = zones_match(asm_zone, py_zone)
    pass_status = matches == total

    status_icon = "✅" if pass_status else "❌"
    print(f"\n{status_icon} Alignment pattern: {matches}/{total} modules correct")

    if not pass_status:
        print(f"   Mismatches at (relative to 20,20): {mismatches}")
        print_zone_comparison(asm_zone, py_zone, "Alignment Pattern")

    return pass_status


def check_format_info(asm_matrix: list, python_matrix: list) -> bool:
    """
    Check format information bits (15 bits × 2 copies = 30 modules)

    Copy 1: Around top-left finder
    Copy 2: Split between top-right and bottom-left finders
    """
    print("\n" + "="*60)
    print("ZONE 4: FORMAT INFORMATION (30 bits in 2 copies)")
    print("="*60)

    # Format info copy 1 positions (around top-left finder)
    copy1_positions = [
        (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
        (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)
    ]

    # Format info copy 2 positions
    copy2_positions = [
        (28, 8), (27, 8), (26, 8), (25, 8), (24, 8), (23, 8), (22, 8),
        (8, 21), (8, 22), (8, 23), (8, 24), (8, 25), (8, 26), (8, 27), (8, 28)
    ]

    all_pass = True

    # Check copy 1
    copy1_matches = 0
    copy1_mismatches = []
    for row, col in copy1_positions:
        if asm_matrix[row][col] == python_matrix[row][col]:
            copy1_matches += 1
        else:
            copy1_mismatches.append((row, col))

    copy1_pass = copy1_matches == len(copy1_positions)
    status_icon = "✅" if copy1_pass else "❌"
    print(f"\n{status_icon} Format info copy 1: {copy1_matches}/{len(copy1_positions)} bits correct")
    if not copy1_pass:
        all_pass = False
        print(f"   Mismatches at: {copy1_mismatches}")

    # Check copy 2
    copy2_matches = 0
    copy2_mismatches = []
    for row, col in copy2_positions:
        if asm_matrix[row][col] == python_matrix[row][col]:
            copy2_matches += 1
        else:
            copy2_mismatches.append((row, col))

    copy2_pass = copy2_matches == len(copy2_positions)
    status_icon = "✅" if copy2_pass else "❌"
    print(f"\n{status_icon} Format info copy 2: {copy2_matches}/{len(copy2_positions)} bits correct")
    if not copy2_pass:
        all_pass = False
        print(f"   Mismatches at: {copy2_mismatches}")

    return all_pass


def check_data_area(asm_matrix: list, python_matrix: list,
                    generator: QRMatrixGenerator) -> bool:
    """
    Check all data area modules (non-reserved)

    Uses QRMatrixGenerator._is_reserved() to identify data modules
    """
    print("\n" + "="*60)
    print("ZONE 5: DATA AREA (all non-reserved modules)")
    print("="*60)

    data_matches = 0
    data_total = 0
    data_mismatches = []

    for row in range(MATRIX_SIZE):
        for col in range(MATRIX_SIZE):
            if not generator._is_reserved(row, col):
                data_total += 1
                if asm_matrix[row][col] == python_matrix[row][col]:
                    data_matches += 1
                else:
                    data_mismatches.append((row, col))

    pass_status = data_matches == data_total
    status_icon = "✅" if pass_status else "❌"

    percent_correct = (data_matches / data_total * 100) if data_total > 0 else 0
    print(f"\n{status_icon} Data area: {data_matches}/{data_total} modules correct ({percent_correct:.1f}%)")

    if not pass_status:
        print(f"   Total mismatches: {len(data_mismatches)}")
        print(f"   First 20 mismatches: {data_mismatches[:20]}")

        # Show first divergence
        if data_mismatches:
            first_row, first_col = data_mismatches[0]
            asm_val = '█' if asm_matrix[first_row][first_col] else ' '
            py_val = '█' if python_matrix[first_row][first_col] else ' '
            print(f"\n   First divergence at ({first_row}, {first_col}):")
            print(f"     ASM={asm_val}, Python={py_val}")

    return pass_status


def load_symbols(rom_path):
    """Load symbol table from .sym file"""
    from pathlib import Path
    sym_path = Path(rom_path).with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}")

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


def test_qr_zones():
    """
    Main test function: validates each QR zone independently
    """
    print("\n" + "="*70)
    print(" QR CODE ZONE-BY-ZONE VALIDATOR")
    print("="*70)

    # Test URL (matches qr_test_v3.gbc ROM)
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    rom_path = "qr_test_v3.gbc"

    # Load symbols
    symbols = load_symbols(rom_path)

    # Generate Python reference matrix
    print(f"\nGenerating Python reference matrix for: {url}")

    # Get version metadata
    version_meta = get_version(DEFAULT_VERSION_ID)

    # Encode URL
    encoder = AlphanumericEncoder(data_capacity=version_meta.data_codewords)
    data = encoder.encode(url)

    # Generate ECC
    rs = QRReedSolomon(ecc_symbols=version_meta.ecc_codewords)
    ecc = rs.generate_ecc(data)

    # Combine codewords
    codewords = data + ecc
    print(f"✓ Generated {len(data)} data codewords + {len(ecc)} ECC codewords")

    # Generate matrix
    generator = QRMatrixGenerator(version_meta=version_meta)
    python_matrix = generator.generate(codewords)
    print("✓ Python reference generated")

    # Run ASM matrix generation in emulator
    print("\nRunning ASM matrix generation in emulator...")
    with GameBoyTestHarness(rom_path, headless=True) as harness:
        # Wait for matrix generation to complete (no completion flag in qr_test_v3)
        # Just run for sufficient frames
        wait_frames = 6000  # ~100 seconds at 60 FPS
        timeout_seconds = 120  # 2-minute timeout
        print(f"   Running for {wait_frames} frames (~{wait_frames//60}s) with {timeout_seconds}s timeout...")
        try:
            harness.tick(wait_frames, timeout_seconds=timeout_seconds)
        except TimeoutError as e:
            pytest.fail(f"ROM execution timed out: {e}")

        print("✓ ASM generation complete")

        # Read ASM matrix from memory
        wQRMatrix_addr = symbols["wQRMatrix"]
        asm_bytes = bytes(harness.read_memory(wQRMatrix_addr, MATRIX_BYTES))
        asm_matrix = bytes_to_matrix(asm_bytes)
        print("✓ Matrix read from emulator")

    # Run zone validators
    results = {
        "finders": check_finder_patterns(asm_matrix, python_matrix),
        "timing": check_timing_patterns(asm_matrix, python_matrix),
        "alignment": check_alignment_pattern(asm_matrix, python_matrix),
        "format": check_format_info(asm_matrix, python_matrix),
        "data": check_data_area(asm_matrix, python_matrix, generator)
    }

    # Summary
    print("\n" + "="*70)
    print(" SUMMARY")
    print("="*70)

    for zone_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} - {zone_name.upper()}")

    # Diagnostic guidance
    print("\n" + "="*70)
    print(" DIAGNOSTIC GUIDANCE")
    print("="*70)

    if not results["finders"]:
        print("\n⚠️  FINDER PATTERNS FAILED")
        print("→ Debug PlaceFinderPattern in engine/qr/qr_matrix.asm")
        print("→ Likely issue: basic pattern writing bug or register corruption")

    if not results["timing"]:
        print("\n⚠️  TIMING PATTERNS FAILED")
        print("→ Debug PlaceTimingPatterns in engine/qr/qr_matrix.asm")
        print("→ Likely issue: loop counter bug or alternation logic error")

    if not results["alignment"]:
        print("\n⚠️  ALIGNMENT PATTERN FAILED")
        print("→ Debug PlaceSingleAlignment in engine/qr/qr_matrix.asm")
        print("→ Likely issue: center calculation bug")

    if not results["format"]:
        print("\n⚠️  FORMAT INFORMATION FAILED")
        print("→ Debug WriteFormatInfo in engine/qr/qr_matrix_format.asm")
        print("→ Likely issue: BCH encoding or bit placement bug")

    if not results["data"]:
        print("\n⚠️  DATA AREA FAILED")
        print("→ Debug PlaceDataModules in engine/qr/qr_matrix_data.asm")
        print("→ Possible issues:")
        print("  - Zigzag coordinate calculation bug")
        print("  - Reserved module detection bug")
        print("  - Mask application bug")
        print("  - Bit ordering bug (MSB vs LSB)")

    if all(results.values()):
        print("\n🎉 ALL ZONES PASS! QR code should scan correctly.")

    print("\n" + "="*70)

    # Fail test if any zone fails
    assert all(results.values()), "One or more QR zones failed validation"


if __name__ == "__main__":
    test_qr_zones()
