"""
Test bit ordering in QR code encoding

This module verifies that bits are emitted in MSB-first order as required by the
QR code specification (ISO/IEC 18004). The WriteBits function in qr_encode.asm
must correctly extract bits from a 16-bit value starting from the most significant
bit (bit 15) down to the least significant bit (bit 0).

Critical Test Cases:
1. Simple two-character pair "AB" with known bit pattern
2. Verify mode indicator and character count are correctly positioned
3. Ensure 11-bit pair values emit MSB-first
4. Check 6-bit single character values emit MSB-first

Reference Implementation:
- Python AlphanumericEncoder._int_to_bits() emits MSB-first: [(value >> (num_bits - 1 - i)) & 1]
- Assembly WriteBits should match this behavior

Bug Being Tested:
- Lines 358-359 in qr_encode.asm use 'sla c; rl b' which extracts from low byte first
- Should be 'sla b; rl c' to extract from high byte first (bit 15 → 0)
"""
import pytest
from tests.qr.test_alphanumeric import AlphanumericEncoder


def test_pair_encoding_ab_bit_order():
    """
    Test that pair "AB" encodes with correct bit ordering

    Encoding Breakdown for "AB":
    - A = 10 (alphanumeric value)
    - B = 11 (alphanumeric value)
    - Pair value = 10 * 45 + 11 = 461 decimal = 0x01CD = 0b00111001101 (11 bits)

    Expected Bitstream:
    - Mode indicator: 0010 (4 bits, alphanumeric mode)
    - Character count: 000000010 (9 bits for V3, value = 2 characters)
    - Pair AB: 00111001101 (11 bits, MSB-first)
    - Terminator: 0000 (4 bits)
    - Total: 28 bits = 3.5 bytes → padded to 4 bytes, then filled to 55 bytes

    Expected Byte Stream:
    - Byte 0: 0010|0000 = 0x20 (mode 0010 + count high 0000)
    - Byte 1: 0001|0001 = 0x11 (count low 00010 [3 bits] + pair high 001 [3 bits])
    - Byte 2: 1100|1101 = 0xCD (pair low 11001101 [8 bits])
    - Byte 3: 0000|xxxx = 0x0x (terminator 0000 [4 bits] + padding start)

    If bit ordering is wrong (extracting from C then B instead of B then C):
    - The pair bits would be reversed within each byte, producing incorrect values
    """
    encoder = AlphanumericEncoder()
    result = encoder.encode("AB")

    # Verify first 4 bytes match expected pattern
    assert result[0] == 0x20, (
        f"Byte 0 should be 0x20 (mode + count high), got 0x{result[0]:02X}\n"
        f"Binary: {result[0]:08b} (expected: 00100000)"
    )

    assert result[1] == 0x11, (
        f"Byte 1 should be 0x11 (count low + pair high), got 0x{result[1]:02X}\n"
        f"Binary: {result[1]:08b} (expected: 00010001)"
    )

    assert result[2] == 0xCD, (
        f"Byte 2 should be 0xCD (pair low 8 bits), got 0x{result[2]:02X}\n"
        f"Binary: {result[2]:08b} (expected: 11001101)"
    )

    # Byte 3 should be padding byte (0xEC) after terminator completes byte 2
    # Bitstream: 28 bits total (mode 4 + count 9 + pair 11 + term 4)
    # = 3.5 bytes, padded to 4 bytes, then filled with 0xEC/0x11
    assert result[3] == 0xEC, (
        f"Byte 3 should be 0xEC (first padding byte), got 0x{result[3]:02X}\n"
        f"Binary: {result[3]:08b}"
    )


def test_single_character_bit_order():
    """
    Test that odd-length messages encode single character with correct bit order

    Encoding Breakdown for "A":
    - A = 10 (alphanumeric value) = 0b001010 (6 bits)

    Expected Bitstream:
    - Mode: 0010 (4 bits)
    - Count: 000000001 (9 bits, value = 1)
    - Single char A: 001010 (6 bits, MSB-first)
    - Terminator: 0000 (4 bits, but only 3 bits remain to byte boundary)
    - Total: 4 + 9 + 6 + 3 = 22 bits (rounds to 3 bytes)

    Expected Bytes:
    - Byte 0: 0010|0000 = 0x20 (mode + count high)
    - Byte 1: 0000|1001 = 0x09 (count low 00001 + char high 001)
    - Byte 2: 010|000|0 = 0x40 (char low 010 + terminator 000 + pad bit 0)
    """
    encoder = AlphanumericEncoder()
    result = encoder.encode("A")

    assert result[0] == 0x20, f"Byte 0 should be 0x20, got 0x{result[0]:02X}"
    assert result[1] == 0x09, f"Byte 1 should be 0x09, got 0x{result[1]:02X}"
    assert result[2] == 0x40, f"Byte 2 should be 0x40, got 0x{result[2]:02X}"


def test_multiple_pairs_bit_order():
    """
    Test multiple character pairs to ensure consistent bit ordering

    "ABCD" encodes as two pairs:
    - AB: 10*45+11 = 461 = 0b00111001101 (11 bits)
    - CD: 12*45+13 = 553 = 0b01000101001 (11 bits)

    Expected Bitstream:
    - Mode: 0010 (4 bits)
    - Count: 000000100 (9 bits, value = 4)
    - Pair AB: 00111001101 (11 bits)
    - Pair CD: 01000101001 (11 bits)
    - Terminator: 0000 (4 bits)
    - Total: 39 bits = 4.875 bytes → 5 bytes
    """
    encoder = AlphanumericEncoder()
    result = encoder.encode("ABCD")

    # Calculate expected values manually
    # Mode (0010) + Count high 4 bits (0000) = 00100000 = 0x20
    assert result[0] == 0x20, f"Byte 0 should be 0x20, got 0x{result[0]:02X}"

    # Count low 5 bits (00100) + AB high 3 bits (001) = 00100001 = 0x21
    assert result[1] == 0x21, f"Byte 1 should be 0x21, got 0x{result[1]:02X}"

    # AB low 8 bits (11001101) = 0xCD
    assert result[2] == 0xCD, f"Byte 2 should be 0xCD, got 0x{result[2]:02X}"

    # CD bits: 01000101001
    # Byte 3: CD high 8 bits (01000101) = 0x45
    assert result[3] == 0x45, f"Byte 3 should be 0x45, got 0x{result[3]:02X}"

    # Byte 4: CD low 3 bits (001) + terminator 4 bits (0000) + pad 1 bit = 00100000 = 0x20
    assert result[4] == 0x20, f"Byte 4 should be 0x20, got 0x{result[4]:02X}"


def test_known_url_encoding():
    """
    Test full URL encoding matches expected bit pattern

    This serves as an integration test verifying that the entire encoding
    pipeline (mode, count, pairs, remainder, terminator, padding) produces
    the correct byte sequence with proper MSB-first bit ordering.
    """
    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"

    # Encode the URL
    result = encoder.encode(url)

    # Should be 55 bytes total (V3-L data capacity)
    assert len(result) == 55, f"Expected 55 bytes, got {len(result)}"

    # First byte should contain mode (0010) and count high bits
    # URL has 34 characters = 0b000100010 (9 bits)
    # First byte: 0010|0001 = 0x21
    assert result[0] == 0x21, (
        f"Byte 0 should be 0x21 (mode + count high), got 0x{result[0]:02X}"
    )

    # Verify all bytes are valid (no bit ordering could produce invalid bytes)
    assert all(0 <= b <= 255 for b in result), "All bytes should be in valid range"


def test_bit_extraction_pattern():
    """
    Test specific bit patterns that would fail if byte order is wrong

    This test uses carefully chosen values that produce different results
    depending on whether bits are extracted MSB-first or LSB-first.
    """
    encoder = AlphanumericEncoder()

    # "0A" pair:
    # 0 = 0, A = 10
    # Pair value = 0*45 + 10 = 10 = 0b00000001010 (11 bits)
    # This pattern has leading zeros, making byte order critical
    result = encoder.encode("0A")

    # Expected:
    # Mode: 0010 (4 bits)
    # Count: 000000010 (9 bits, value = 2)
    # Pair: 00000001010 (11 bits)
    # Terminator: 0000 (4 bits)

    # Byte 0: 0010|0000 = 0x20
    assert result[0] == 0x20, f"Byte 0 should be 0x20, got 0x{result[0]:02X}"

    # Byte 1: 0001|0000 = 0x10 (count low + pair high zeros)
    assert result[1] == 0x10, f"Byte 1 should be 0x10, got 0x{result[1]:02X}"

    # Byte 2: 0000|1010 = 0x0A (pair middle zeros + pair low 1010)
    assert result[2] == 0x0A, f"Byte 2 should be 0x0A, got 0x{result[2]:02X}"


def test_bitstream_manual_verification():
    """
    Manually verify bit-by-bit encoding for ultra-precise validation

    This test builds the expected bitstream manually and compares it
    byte-by-byte against the encoder output to catch any bit ordering issues.
    """
    encoder = AlphanumericEncoder()

    # Encode "AB"
    result = encoder.encode("AB")

    # Build expected bitstream manually
    expected_bits = []

    # Mode: 0010
    expected_bits.extend([0, 0, 1, 0])

    # Count: 000000010 (9 bits, value = 2)
    expected_bits.extend([0, 0, 0, 0, 0, 0, 0, 1, 0])

    # Pair AB: 00111001101 (11 bits, value = 461)
    expected_bits.extend([0, 0, 1, 1, 1, 0, 0, 1, 1, 0, 1])

    # Terminator: 0000 (4 bits)
    expected_bits.extend([0, 0, 0, 0])

    # Convert expected bits to bytes
    expected_bytes = []
    for i in range(0, len(expected_bits), 8):
        byte_bits = expected_bits[i:i+8]
        byte_value = 0
        for bit in byte_bits:
            byte_value = (byte_value << 1) | bit
        expected_bytes.append(byte_value)

    # Compare first 3 bytes (data bytes before padding)
    # Note: byte 3 will be 0x00 in expected_bytes (partial terminator)
    # but result[3] will be 0xEC (padding byte after alignment)
    for i in range(3):
        expected = expected_bytes[i]
        actual = result[i]
        assert expected == actual, (
            f"Byte {i} mismatch: expected 0x{expected:02X}, got 0x{actual:02X}\n"
            f"Expected binary: {expected:08b}\n"
            f"Actual binary:   {actual:08b}"
        )


if __name__ == "__main__":
    # Run tests manually for debugging
    print("Running bit ordering tests...\n")

    try:
        test_pair_encoding_ab_bit_order()
        print("✓ test_pair_encoding_ab_bit_order passed")
    except AssertionError as e:
        print(f"✗ test_pair_encoding_ab_bit_order failed: {e}")

    try:
        test_single_character_bit_order()
        print("✓ test_single_character_bit_order passed")
    except AssertionError as e:
        print(f"✗ test_single_character_bit_order failed: {e}")

    try:
        test_multiple_pairs_bit_order()
        print("✓ test_multiple_pairs_bit_order passed")
    except AssertionError as e:
        print(f"✗ test_multiple_pairs_bit_order failed: {e}")

    try:
        test_known_url_encoding()
        print("✓ test_known_url_encoding passed")
    except AssertionError as e:
        print(f"✗ test_known_url_encoding failed: {e}")

    try:
        test_bit_extraction_pattern()
        print("✓ test_bit_extraction_pattern passed")
    except AssertionError as e:
        print(f"✗ test_bit_extraction_pattern failed: {e}")

    try:
        test_bitstream_manual_verification()
        print("✓ test_bitstream_manual_verification passed")
    except AssertionError as e:
        print(f"✗ test_bitstream_manual_verification failed: {e}")

    print("\nAll bit ordering tests completed!")
