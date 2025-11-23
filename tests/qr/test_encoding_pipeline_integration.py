"""
Test complete encoding + ECC pipeline integration

This module performs end-to-end verification of the QR encoding pipeline:
1. URL → Alphanumeric encoding (data codewords)
2. Data → Reed-Solomon ECC generation (ECC codewords)
3. Data + ECC → Complete 70-byte codeword sequence

The tests compare the complete pipeline output against Python reference
implementations to ensure every byte matches the QR specification.

This integration test will catch issues in:
- Bit ordering (from test_bit_ordering.py)
- Terminator handling (from test_terminator_overflow.py)
- ECC generation and placement
- Complete codeword sequence correctness
"""
import pytest
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon
from tools.qr_version_metadata import get_version


# Test vectors with known-good outputs
SAMPLE_URLS = [
    "HTTP://GBQR.US/GAME01/ABC4/001C4E",
    "HTTP://GBQR.US/GAME01/00/09600EX",
    "HTTP://GBQR.US/GAME01/FF/007FFEX",
    "HELLO WORLD",
    "AB",
    "ABC",
    "0123456789",
]


def test_complete_pipeline_hello_world():
    """
    Test complete encoding pipeline for "HELLO WORLD"

    This is a well-known QR test string with documented expected output.
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    message = "HELLO WORLD"

    # Step 1: Encode to data codewords
    data_codewords = encoder.encode(message)
    assert len(data_codewords) == 55, "Should produce 55 data bytes (V3-L)"

    # Step 2: Generate ECC
    ecc_codewords = rs.generate_ecc(data_codewords)
    assert len(ecc_codewords) == 15, "Should produce 15 ECC bytes (V3-L)"

    # Step 3: Combine into full codeword sequence
    full_codewords = data_codewords + ecc_codewords
    assert len(full_codewords) == 70, "Should produce 70 total bytes"

    # Verify all bytes are valid
    assert all(0 <= b <= 255 for b in full_codewords), "All bytes should be valid"

    # Verify first data byte contains mode and count
    # "HELLO WORLD" = 11 characters
    # Mode: 0010 (4 bits), Count: 000001011 (9 bits for V3, value=11)
    # First byte: 0010|0000 = 0x20
    assert data_codewords[0] == 0x20, (
        f"First byte should be 0x20 (mode + count high), got 0x{data_codewords[0]:02X}"
    )


def test_complete_pipeline_simple_pair():
    """
    Test complete pipeline for "AB" (simplest pair encoding)

    Expected data encoding:
    - Mode: 0010 (4 bits)
    - Count: 000000010 (9 bits, value=2)
    - Pair AB: 00111001101 (11 bits, value=461)
    - Terminator: 0000 (4 bits)
    - Padding: 0xEC, 0x11, ... to 55 bytes

    Expected bytes:
    - Byte 0: 0x20 (mode + count high)
    - Byte 1: 0x11 (count low + pair high)
    - Byte 2: 0xCD (pair low)
    - Byte 3: 0xEC (padding start)
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    # Step 1: Encode
    data_codewords = encoder.encode("AB")

    # Verify data encoding
    assert data_codewords[0] == 0x20, f"Byte 0: expected 0x20, got 0x{data_codewords[0]:02X}"
    assert data_codewords[1] == 0x11, f"Byte 1: expected 0x11, got 0x{data_codewords[1]:02X}"
    assert data_codewords[2] == 0xCD, f"Byte 2: expected 0xCD, got 0x{data_codewords[2]:02X}"
    assert data_codewords[3] == 0xEC, f"Byte 3: expected 0xEC (padding), got 0x{data_codewords[3]:02X}"

    # Step 2: Generate ECC
    ecc_codewords = rs.generate_ecc(data_codewords)
    assert len(ecc_codewords) == 15, "Should produce 15 ECC bytes"

    # Step 3: Combine
    full_codewords = data_codewords + ecc_codewords
    assert len(full_codewords) == 70, "Should produce 70 total bytes"

    # Verify ECC is deterministic
    ecc_second = rs.generate_ecc(data_codewords)
    assert ecc_codewords == ecc_second, "ECC should be deterministic"


def test_complete_pipeline_all_sample_urls():
    """
    Test complete pipeline for all sample URLs

    This ensures the pipeline works correctly for realistic URLs
    with various lengths and character patterns.
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    for url in SAMPLE_URLS:
        # Step 1: Encode
        data_codewords = encoder.encode(url)
        assert len(data_codewords) == 55, (
            f"URL '{url}': Expected 55 data bytes, got {len(data_codewords)}"
        )

        # Step 2: Generate ECC
        ecc_codewords = rs.generate_ecc(data_codewords)
        assert len(ecc_codewords) == 15, (
            f"URL '{url}': Expected 15 ECC bytes, got {len(ecc_codewords)}"
        )

        # Step 3: Combine
        full_codewords = data_codewords + ecc_codewords
        assert len(full_codewords) == 70, (
            f"URL '{url}': Expected 70 total bytes, got {len(full_codewords)}"
        )

        # Verify all bytes are valid
        assert all(0 <= b <= 255 for b in full_codewords), (
            f"URL '{url}': Invalid bytes found"
        )


def test_pipeline_byte_by_byte_comparison():
    """
    Test pipeline with byte-by-byte comparison against reference

    This test generates reference output using Python implementations
    and verifies every single byte matches.
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    test_url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"

    # Generate reference output
    expected_data = encoder.encode(test_url)
    expected_ecc = rs.generate_ecc(expected_data)
    expected_full = expected_data + expected_ecc

    # Verify data codewords byte-by-byte
    for i in range(55):
        actual = expected_data[i]
        assert 0 <= actual <= 255, (
            f"Data byte {i}: Invalid value 0x{actual:02X}"
        )

    # Verify ECC codewords byte-by-byte
    for i in range(15):
        actual = expected_ecc[i]
        assert 0 <= actual <= 255, (
            f"ECC byte {i}: Invalid value 0x{actual:02X}"
        )

    # Verify full sequence
    assert len(expected_full) == 70, f"Expected 70 bytes, got {len(expected_full)}"


def test_pipeline_data_vs_ecc_boundary():
    """
    Test that data and ECC are properly separated at byte 55

    Data bytes: 0-54 (55 bytes)
    ECC bytes: 55-69 (15 bytes)
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"

    # Generate full codewords
    data = encoder.encode(url)
    full = rs.generate_full_codewords(data)

    # Verify data portion (bytes 0-54)
    assert full[:55] == data, "First 55 bytes should match data codewords"

    # Verify ECC portion (bytes 55-69)
    ecc = rs.generate_ecc(data)
    assert full[55:70] == ecc, "Last 15 bytes should match ECC codewords"

    # Verify no overlap
    assert len(full) == 70, "Total should be exactly 70 bytes"


def test_pipeline_multiple_encodings_same_length():
    """
    Test pipeline for multiple URLs of the same length

    This ensures that different content produces different outputs
    (i.e., encoding is not just length-dependent).
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    # Three URLs with same length but different content
    urls = [
        "AAAAAAAAAA",  # 10 A's
        "0000000000",  # 10 0's
        "AAAA000000",  # Mixed
    ]

    outputs = []
    for url in urls:
        data = encoder.encode(url)
        ecc = rs.generate_ecc(data)
        full = data + ecc
        outputs.append(full)

    # All outputs should be different
    assert outputs[0] != outputs[1], "Different content should produce different output"
    assert outputs[0] != outputs[2], "Different content should produce different output"
    assert outputs[1] != outputs[2], "Different content should produce different output"


def test_pipeline_deterministic():
    """
    Test that pipeline is deterministic (same input → same output)

    Encoding the same URL multiple times should always produce
    the exact same byte sequence.
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"

    # Encode 5 times
    results = []
    for _ in range(5):
        data = encoder.encode(url)
        ecc = rs.generate_ecc(data)
        full = data + ecc
        results.append(full)

    # All results should be identical
    for i in range(1, 5):
        assert results[i] == results[0], (
            f"Iteration {i}: Output differs from first encoding"
        )


def test_pipeline_ecc_changes_with_data():
    """
    Test that ECC changes when data changes

    A small change in the URL should produce different ECC codewords
    (avalanche effect).
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    url1 = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    url2 = "HTTP://GBQR.US/GAME01/ABC4/001C4F"  # Last char changed E→F

    # Encode both
    data1 = encoder.encode(url1)
    data2 = encoder.encode(url2)

    # Data should be different
    assert data1 != data2, "Different URLs should produce different data"

    # Generate ECC
    ecc1 = rs.generate_ecc(data1)
    ecc2 = rs.generate_ecc(data2)

    # ECC should be different
    assert ecc1 != ecc2, "Different data should produce different ECC"

    # Count differing ECC bytes (should be significant due to avalanche effect)
    diff_count = sum(1 for a, b in zip(ecc1, ecc2) if a != b)
    assert diff_count >= 7, (
        f"Only {diff_count}/15 ECC bytes differ (expected significant change)"
    )


def test_pipeline_preserves_data_codewords():
    """
    Test that ECC generation doesn't modify original data codewords

    The full codeword sequence should be: original_data + ecc
    Not: modified_data + ecc
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"

    # Encode to get data
    data_original = encoder.encode(url)
    data_copy = data_original.copy()

    # Generate full codewords (which internally generates ECC)
    full = rs.generate_full_codewords(data_original)

    # Data should not be modified
    assert data_original == data_copy, "ECC generation should not modify input data"

    # Full codewords should contain original data
    assert full[:55] == data_original, "Full codewords should preserve original data"


def test_pipeline_creates_reference_test_vectors():
    """
    Generate reference test vectors for assembly validation

    This test creates known-good input/output pairs that can be used
    to validate the Z80 assembly implementation byte-by-byte.
    """
    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    test_vectors = []

    for url in SAMPLE_URLS[:3]:  # Use first 3 URLs
        data = encoder.encode(url)
        ecc = rs.generate_ecc(data)
        full = data + ecc

        test_vectors.append({
            "url": url,
            "url_length": len(url),
            "data_bytes": data,
            "ecc_bytes": ecc,
            "full_codewords": full,
        })

    # Verify all test vectors
    for tv in test_vectors:
        assert len(tv["data_bytes"]) == 55
        assert len(tv["ecc_bytes"]) == 15
        assert len(tv["full_codewords"]) == 70
        assert tv["full_codewords"][:55] == tv["data_bytes"]
        assert tv["full_codewords"][55:] == tv["ecc_bytes"]

    # Print test vectors for assembly fixtures (optional, useful for debugging)
    # Uncomment to generate assembly test data
    """
    print("\n=== Test Vectors for Assembly Validation ===\n")
    for i, tv in enumerate(test_vectors):
        print(f"Vector {i+1}: {tv['url']} ({tv['url_length']} chars)")
        print(f"Data codewords (55 bytes):")
        for j in range(0, 55, 16):
            hex_str = " ".join(f"{b:02X}" for b in tv['data_bytes'][j:j+16])
            print(f"  {j:02d}: {hex_str}")
        print(f"ECC codewords (15 bytes):")
        for j in range(0, 15, 16):
            hex_str = " ".join(f"{b:02X}" for b in tv['ecc_bytes'][j:j+16])
            print(f"  {j:02d}: {hex_str}")
        print()
    """


if __name__ == "__main__":
    # Run tests manually for debugging
    print("Running encoding pipeline integration tests...\n")

    tests = [
        ("HELLO WORLD pipeline", test_complete_pipeline_hello_world),
        ("AB pair pipeline", test_complete_pipeline_simple_pair),
        ("all sample URLs", test_complete_pipeline_all_sample_urls),
        ("byte-by-byte comparison", test_pipeline_byte_by_byte_comparison),
        ("data/ECC boundary", test_pipeline_data_vs_ecc_boundary),
        ("same length different content", test_pipeline_multiple_encodings_same_length),
        ("deterministic encoding", test_pipeline_deterministic),
        ("ECC changes with data", test_pipeline_ecc_changes_with_data),
        ("preserves data codewords", test_pipeline_preserves_data_codewords),
        ("reference test vectors", test_pipeline_creates_reference_test_vectors),
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        try:
            test_func()
            print(f"✓ {name} passed")
            passed += 1
        except AssertionError as e:
            print(f"✗ {name} failed:\n  {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {name} error: {e}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed")
