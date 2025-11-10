#!/usr/bin/env python3
"""
Test Assembly Implementation of Reed-Solomon ECC

This test validates that the Z80 assembly implementation of GenerateECC
produces the same output as the Python reference implementation.

The test strategy:
1. Build a test ROM that includes the ECC generation code
2. Use an emulator (SameBoy/PyBoy) to run the code
3. Compare the output byte-for-byte with Python reference

For now, this is a manual test framework. Integration with PyBoy/emulator
can be added later.
"""

import pytest
from pathlib import Path
from tests.qr.test_ecc import QRReedSolomon


def load_test_fixture(fixture_name):
    """
    Load a test fixture binary file

    Args:
        fixture_name: Name of fixture (e.g., 'bulbasaur_data')

    Returns:
        List of bytes
    """
    fixture_path = Path(__file__).parent / "fixtures" / f"{fixture_name}.bin"
    if not fixture_path.exists():
        raise FileNotFoundError(f"Fixture not found: {fixture_path}")

    return list(fixture_path.read_bytes())


def test_validate_fixtures_exist():
    """Verify all test fixtures are present"""
    fixture_dir = Path(__file__).parent / "fixtures"
    expected_fixtures = [
        "bulbasaur_v3_data.bin", "bulbasaur_v3_ecc.bin", "bulbasaur_v3_full.bin",
        "charmander_v3_data.bin", "charmander_v3_ecc.bin", "charmander_v3_full.bin",
        "squirtle_v3_data.bin", "squirtle_v3_ecc.bin", "squirtle_v3_full.bin",
        "pikachu_v3_data.bin", "pikachu_v3_ecc.bin", "pikachu_v3_full.bin",
        "mew_v3_data.bin", "mew_v3_ecc.bin", "mew_v3_full.bin",
    ]

    for fixture in expected_fixtures:
        fixture_path = fixture_dir / fixture
        assert fixture_path.exists(), f"Missing fixture: {fixture}"


def test_python_ecc_matches_fixtures():
    """
    Verify Python reference implementation produces expected ECC

    This is a sanity check to ensure the fixtures are correct.
    """
    rs = QRReedSolomon()

    test_cases = [
        ("bulbasaur_v3", "Bulbasaur"),
        ("charmander_v3", "Charmander"),
        ("squirtle_v3", "Squirtle"),
        ("pikachu_v3", "Pikachu"),
        ("mew_v3", "Mew"),
    ]

    for fixture_prefix, name in test_cases:
        # Load data and expected ECC
        data = load_test_fixture(f"{fixture_prefix}_data")
        expected_ecc = load_test_fixture(f"{fixture_prefix}_ecc")

        # Generate ECC using Python
        actual_ecc = rs.generate_ecc(data)

        # Compare
        assert actual_ecc == expected_ecc, (
            f"{name}: Python ECC doesn't match fixture\n"
            f"Expected: {' '.join(f'{b:02X}' for b in expected_ecc[:10])}...\n"
            f"Actual:   {' '.join(f'{b:02X}' for b in actual_ecc[:10])}..."
        )


def test_full_codewords_match_fixtures():
    """Verify full codewords (data + ECC) match fixtures"""
    rs = QRReedSolomon()

    test_cases = [
        ("bulbasaur_v3", "Bulbasaur"),
        ("charmander_v3", "Charmander"),
        ("squirtle_v3", "Squirtle"),
        ("pikachu_v3", "Pikachu"),
        ("mew_v3", "Mew"),
    ]

    for fixture_prefix, name in test_cases:
        # Load data and expected full codewords
        data = load_test_fixture(f"{fixture_prefix}_data")
        expected_full = load_test_fixture(f"{fixture_prefix}_full")

        # Generate full codewords using Python
        actual_full = rs.generate_full_codewords(data)

        # Compare
        assert actual_full == expected_full, (
            f"{name}: Full codewords don't match fixture\n"
            f"Expected length: {len(expected_full)}, Actual: {len(actual_full)}\n"
            f"First 10 bytes: {' '.join(f'{b:02X}' for b in actual_full[:10])}"
        )


def print_test_case_details(fixture_prefix, name):
    """
    Print detailed test case information for manual verification

    This can be used to manually verify assembly output.
    """
    data = load_test_fixture(f"{fixture_prefix}_data")
    ecc = load_test_fixture(f"{fixture_prefix}_ecc")

    print(f"\n{'='*70}")
    print(f"Test Case: {name}")
    print(f"{'='*70}")

    print(f"\nData (55 bytes for V3-L):")
    for i in range(0, 55, 16):
        chunk = data[i:i+16]
        hex_str = " ".join(f"{b:02X}" for b in chunk)
        print(f"  {i:02d}: {hex_str}")

    print(f"\nExpected ECC (15 bytes for V3-L):")
    for i in range(0, 15, 16):
        chunk = ecc[i:i+16]
        hex_str = " ".join(f"{b:02X}" for b in chunk)
        print(f"  {i:02d}: {hex_str}")

    print(f"\nAssembly test setup:")
    print(f"  1. Copy data to wQRCodewords[0-54]")
    print(f"  2. Call GenerateECC")
    print(f"  3. Read wQRCodewords[55-69]")
    print(f"  4. Compare with expected ECC above")


def test_print_all_test_cases():
    """
    Print all test cases for manual assembly testing

    Run this test to get detailed output for debugging assembly code.
    """
    test_cases = [
        ("bulbasaur_v3", "Bulbasaur"),
        ("charmander_v3", "Charmander"),
        ("squirtle_v3", "Squirtle"),
        ("pikachu_v3", "Pikachu"),
        ("mew_v3", "Mew"),
    ]

    for fixture_prefix, name in test_cases:
        print_test_case_details(fixture_prefix, name)


# Manual testing function
if __name__ == "__main__":
    print("Reed-Solomon ECC Test - Manual Verification")
    print("=" * 70)

    # Print all test cases
    test_cases = [
        ("bulbasaur_v3", "Bulbasaur"),
        ("charmander_v3", "Charmander"),
        ("squirtle_v3", "Squirtle"),
        ("pikachu_v3", "Pikachu"),
        ("mew_v3", "Mew"),
    ]

    for fixture_prefix, name in test_cases:
        print_test_case_details(fixture_prefix, name)

    print("\n" + "=" * 70)
    print("Testing complete. Use these values to verify assembly output.")
    print("=" * 70)
