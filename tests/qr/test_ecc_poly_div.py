"""
Reed-Solomon ECC via Polynomial Long Division - Reference Implementation

This module implements the EXACT algorithm that will be used in the Z80 assembly
implementation. It serves as a reference for debugging and validation.

The algorithm uses polynomial long division rather than a shift-register approach,
which is simpler to implement correctly and matches how most RS libraries work.
"""

import pytest
from typing import List

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root / "tools"))

from qr_gen_gf256_tables import GF256
from qr_version_metadata import get_version

# Initialize GF(256) arithmetic
gf = GF256()

# QR V3-L parameters
VERSION = get_version(3)
DATA_CODEWORDS = VERSION.data_codewords  # 55
ECC_CODEWORDS = VERSION.ecc_codewords    # 15
TOTAL_CODEWORDS = VERSION.total_codewords  # 70

# Generator polynomial - generated at runtime from metadata
# Degree N polynomial has N+1 coefficients (e.g., degree 15 = 16 coefficients)
GENERATOR_POLY = bytes(gf.generate_generator_polynomial(ECC_CODEWORDS))


def generate_ecc_poly_div(data_bytes: bytes) -> List[int]:
    """
    Generate Reed-Solomon ECC using polynomial long division.

    This is the algorithm that will be implemented in Z80 assembly.

    Algorithm:
    1. Create message polynomial: data_bytes + [0] * nsym
    2. For each data byte position i:
       - coef = msg_out[i]
       - If coef != 0:
         - For each generator coefficient j:
           - msg_out[i+j] ^= gf_mult(generator[j], coef)
    3. ECC = last nsym bytes of msg_out

    Args:
        data_bytes: Data codewords (55 bytes for V3-L)

    Returns:
        ECC codewords (15 bytes for V3-L)
    """
    if len(data_bytes) != DATA_CODEWORDS:
        raise ValueError(f"Expected {DATA_CODEWORDS} data bytes, got {len(data_bytes)}")

    # Step 1: Create message polynomial (data + ECC_CODEWORDS zeros)
    msg_out = list(data_bytes) + [0] * ECC_CODEWORDS

    assert len(msg_out) == TOTAL_CODEWORDS, f"Message length should be {TOTAL_CODEWORDS}"

    # Step 2: Polynomial long division
    for i in range(DATA_CODEWORDS):
        coef = msg_out[i]

        # Optimization: skip if coefficient is zero
        if coef == 0:
            continue

        # XOR the generator polynomial (scaled by coef) at position i
        for j in range(len(GENERATOR_POLY)):
            msg_out[i + j] ^= gf.gf_mult(GENERATOR_POLY[j], coef)

    # Step 3: Extract ECC (last ECC_CODEWORDS bytes)
    ecc = msg_out[DATA_CODEWORDS:]

    assert len(ecc) == ECC_CODEWORDS, f"ECC length should be {ECC_CODEWORDS}"

    return ecc


def trace_first_iteration(data_bytes: bytes) -> None:
    """
    Trace the first iteration of the algorithm for debugging.

    This helps verify the Z80 implementation step-by-step.
    """
    print("\n=== Polynomial Long Division Trace ===")
    print(f"Data: {len(data_bytes)} bytes")
    print(f"Generator: {len(GENERATOR_POLY)} coefficients")
    print(f"ECC output: {ECC_CODEWORDS} bytes")
    print()

    msg_out = list(data_bytes) + [0] * ECC_CODEWORDS

    print(f"Initial msg_out (first 10 bytes):")
    print("  " + " ".join(f"{b:02X}" for b in msg_out[:10]))
    print(f"Initial msg_out (last 10 bytes):")
    print("  " + " ".join(f"{b:02X}" for b in msg_out[-10:]))
    print()

    # Process first data byte
    i = 0
    coef = msg_out[i]
    print(f"Processing data byte {i}: 0x{coef:02X}")

    if coef != 0:
        print(f"  Coefficient is non-zero, applying generator polynomial:")

        for j in range(min(5, len(GENERATOR_POLY))):
            old_val = msg_out[i + j]
            product = gf.gf_mult(GENERATOR_POLY[j], coef)
            new_val = old_val ^ product
            msg_out[i + j] = new_val
            print(f"    msg_out[{i+j}]: 0x{old_val:02X} ^ gf_mult(0x{GENERATOR_POLY[j]:02X}, 0x{coef:02X}) = 0x{old_val:02X} ^ 0x{product:02X} = 0x{new_val:02X}")

        print(f"  ... (continuing for all {len(GENERATOR_POLY)} coefficients)")

        # Complete the XOR for remaining coefficients
        for j in range(5, len(GENERATOR_POLY)):
            product = gf.gf_mult(GENERATOR_POLY[j], coef)
            msg_out[i + j] ^= product

    print()
    print(f"After processing data byte 0:")
    print(f"  msg_out[0:10] = " + " ".join(f"{b:02X}" for b in msg_out[:10]))
    print(f"  msg_out[-10:] = " + " ".join(f"{b:02X}" for b in msg_out[-10:]))


# ============================================================
# TESTS
# ============================================================

def test_generator_polynomial_loaded():
    """Verify generator polynomial is correct"""
    # Degree N polynomial has N+1 coefficients
    assert len(GENERATOR_POLY) == ECC_CODEWORDS + 1
    # Leading coefficient is always 1
    assert GENERATOR_POLY[0] == 0x01


def test_poly_div_with_zeros():
    """Test with all-zero data (should produce all-zero ECC)"""
    data = bytes([0] * DATA_CODEWORDS)
    ecc = generate_ecc_poly_div(data)

    assert len(ecc) == ECC_CODEWORDS
    assert all(b == 0 for b in ecc), "All-zero data should produce all-zero ECC"


def test_poly_div_with_test_url():
    """Test with the standard test URL: HTTP://GBQR.US/"""
    from tests.qr.test_alphanumeric import AlphanumericEncoder
    from tests.qr.test_ecc import QRReedSolomon

    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.US/"
    data = bytes(encoder.encode(url))

    assert len(data) == DATA_CODEWORDS

    ecc = generate_ecc_poly_div(data)

    assert len(ecc) == ECC_CODEWORDS

    # Generate expected ECC using reedsolo (since old hard-coded value was for 26 ECC bytes)
    rs = QRReedSolomon()
    expected = rs.generate_ecc(data)

    print("\nGenerated ECC:")
    print("  " + " ".join(f"{b:02X}" for b in ecc))
    print("Expected ECC:")
    print("  " + " ".join(f"{b:02X}" for b in expected))

    assert ecc == expected, "ECC does not match expected output!"


def test_poly_div_matches_reedsolo():
    """Verify polynomial division matches reedsolo library"""
    from tests.qr.test_ecc import QRReedSolomon
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    data = bytes(encoder.encode(url))

    # Generate ECC with both methods
    ecc_poly_div = generate_ecc_poly_div(data)
    ecc_reedsolo = rs.generate_ecc(data)

    assert ecc_poly_div == ecc_reedsolo, "Polynomial division must match reedsolo"


def test_poly_div_deterministic():
    """Test that the algorithm is deterministic"""
    # Generate test data of correct length using padding pattern
    padding_needed = DATA_CODEWORDS - 3
    if padding_needed % 2 == 0:
        data = bytes([0x12, 0x34, 0x56] + [0xEC, 0x11] * (padding_needed // 2))
    else:
        data = bytes([0x12, 0x34, 0x56] + [0xEC, 0x11] * (padding_needed // 2) + [0xEC])

    assert len(data) == DATA_CODEWORDS

    ecc1 = generate_ecc_poly_div(data)
    ecc2 = generate_ecc_poly_div(data)

    assert ecc1 == ecc2


def test_poly_div_all_sample_urls(sample_urls):
    """Test polynomial division with all sample URLs"""
    from tests.qr.test_alphanumeric import AlphanumericEncoder
    from tests.qr.test_ecc import QRReedSolomon

    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    for url in sample_urls:
        data = bytes(encoder.encode(url))

        ecc_poly_div = generate_ecc_poly_div(data)
        ecc_reedsolo = rs.generate_ecc(data)

        assert ecc_poly_div == ecc_reedsolo, f"Mismatch for URL: {url}"


def test_trace_algorithm():
    """Print detailed trace of algorithm for first iteration"""
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.US/"
    data = bytes(encoder.encode(url))

    trace_first_iteration(data)


def test_step_by_step_validation():
    """
    Validate algorithm step-by-step for use in Z80 debugging

    This test can be used to verify intermediate values in the assembly implementation.
    """
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.US/"
    data = bytes(encoder.encode(url))

    # Create message polynomial
    msg_out = list(data) + [0] * ECC_CODEWORDS

    print("\n=== Step-by-step Validation ===")
    print(f"\nInitial state:")
    print(f"  msg_out[0:5]  = {' '.join(f'0x{b:02X}' for b in msg_out[:5])}")
    print(f"  msg_out[{DATA_CODEWORDS}:{DATA_CODEWORDS+5}] = {' '.join(f'0x{b:02X}' for b in msg_out[DATA_CODEWORDS:DATA_CODEWORDS+5])}")

    # Process first 3 data bytes with detailed output
    for i in range(3):
        coef = msg_out[i]
        print(f"\n--- Iteration {i} ---")
        print(f"  coef = msg_out[{i}] = 0x{coef:02X}")

        if coef != 0:
            # Show first 3 XOR operations
            for j in range(3):
                old_val = msg_out[i + j]
                product = gf.gf_mult(GENERATOR_POLY[j], coef)
                new_val = old_val ^ product
                msg_out[i + j] = new_val
                print(f"  msg_out[{i+j}] = 0x{old_val:02X} ^ gf_mult(0x{GENERATOR_POLY[j]:02X}, 0x{coef:02X})")
                print(f"             = 0x{old_val:02X} ^ 0x{product:02X} = 0x{new_val:02X}")

            # Complete the operation
            for j in range(3, len(GENERATOR_POLY)):
                product = gf.gf_mult(GENERATOR_POLY[j], coef)
                msg_out[i + j] ^= product

        print(f"  After iteration {i}:")
        print(f"    msg_out[{i}:{i+5}] = {' '.join(f'0x{b:02X}' for b in msg_out[i:i+5])}")

    # Complete the algorithm for remaining bytes
    for i in range(3, DATA_CODEWORDS):
        coef = msg_out[i]
        if coef != 0:
            for j in range(len(GENERATOR_POLY)):
                msg_out[i + j] ^= gf.gf_mult(GENERATOR_POLY[j], coef)

    # Extract final ECC
    ecc = msg_out[DATA_CODEWORDS:]

    print(f"\nFinal ECC:")
    print("  " + " ".join(f"{b:02X}" for b in ecc))

    # Generate expected ECC using reedsolo (since old hard-coded value was for 26 ECC bytes)
    from tests.qr.test_ecc import QRReedSolomon
    rs = QRReedSolomon()
    expected = rs.generate_ecc(data)
    assert ecc == expected


if __name__ == "__main__":
    # Quick test
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.US/"
    data = bytes(encoder.encode(url))

    print(f"Testing with URL: {url}")
    print(f"Data: {data.hex().upper()}")

    ecc = generate_ecc_poly_div(data)

    print(f"\nGenerated ECC:")
    print("  " + " ".join(f"{b:02X}" for b in ecc))

    # Generate expected ECC using reedsolo (since old hard-coded value was for 26 ECC bytes)
    from tests.qr.test_ecc import QRReedSolomon
    rs = QRReedSolomon()
    expected = rs.generate_ecc(data)

    print(f"\nExpected ECC:")
    print("  " + " ".join(f"{b:02X}" for b in expected))

    if ecc == expected:
        print("\n✅ ECC matches expected!")
    else:
        print("\n❌ ECC does NOT match!")

    # Trace first iteration
    trace_first_iteration(data)
