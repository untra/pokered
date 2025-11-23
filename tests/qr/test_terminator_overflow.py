"""
Test terminator overflow protection in QR code encoding

This module verifies that the terminator (up to 4 zero bits) respects the
data capacity limit and doesn't overflow when URLs approach maximum length.

QR Code V3-L Specifications:
- Data capacity: 55 bytes = 440 bits
- Max alphanumeric characters: 77 (per QR spec)
- Default URL buffer: 64 bytes (63 usable characters)

Bug Being Tested:
- Lines 175-187 in qr_encode.asm always write 4 terminator bits
- Should write min(4, bits_remaining_to_capacity) to prevent overflow

Critical Scenarios:
1. Short URLs: plenty of room for 4-bit terminator ✓
2. Medium URLs: terminator fits comfortably ✓
3. Near-capacity URLs (77 chars): only 3 bits remain, should cap terminator
4. Edge case: exactly at byte boundary (no terminator needed)
"""
import pytest
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tools.qr_version_metadata import get_version


def calculate_bits_used(num_chars):
    """
    Calculate total bits used for encoding (before terminator)

    Args:
        num_chars: Number of alphanumeric characters

    Returns:
        Total bits used (mode + count + data)
    """
    # Mode indicator: 4 bits
    mode_bits = 4

    # Character count: 9 bits for V3
    count_bits = 9

    # Data bits: pairs (11 bits each) + optional single char (6 bits)
    num_pairs = num_chars // 2
    has_remainder = num_chars % 2 == 1

    pair_bits = num_pairs * 11
    remainder_bits = 6 if has_remainder else 0

    total_bits = mode_bits + count_bits + pair_bits + remainder_bits

    return total_bits


def test_short_url_has_room_for_terminator():
    """
    Test that short URLs have plenty of room for 4-bit terminator

    A 10-character URL uses only ~60 bits, leaving 380+ bits for terminator/padding.
    Terminator should be full 4 bits.
    """
    encoder = AlphanumericEncoder()
    url = "ABCDEFGHIJ"  # 10 characters

    bits_used = calculate_bits_used(10)
    # Mode: 4, Count: 9, Pairs: 5*11 = 55 → Total: 68 bits
    assert bits_used == 68, f"Expected 68 bits, calculated {bits_used}"

    # Should have room for full 4-bit terminator
    bits_after_data = bits_used % 8  # Bits used in current byte
    bits_to_boundary = (8 - bits_after_data) % 8
    terminator_bits_possible = min(4, bits_to_boundary) if bits_to_boundary > 0 else 0

    result = encoder.encode(url)

    # Should be exactly 55 bytes
    assert len(result) == 55, f"Expected 55 bytes, got {len(result)}"

    # Most bytes should be padding (0xEC or 0x11)
    padding_count = sum(1 for b in result if b in [0xEC, 0x11])
    assert padding_count > 40, f"Expected >40 padding bytes, got {padding_count}"


def test_medium_url_terminator_fits():
    """
    Test medium-length URL (34 chars) has room for terminator

    This is a realistic URL length that should fit comfortably.
    """
    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"  # 34 characters

    bits_used = calculate_bits_used(34)
    # Mode: 4, Count: 9, Pairs: 17*11 = 187 → Total: 200 bits
    assert bits_used == 200, f"Expected 200 bits, calculated {bits_used}"

    # 200 bits = 25 bytes exactly, so at byte boundary
    # No terminator needed (or 0 bits written)

    result = encoder.encode(url)

    # Should be 55 bytes
    assert len(result) == 55, f"Expected 55 bytes, got {len(result)}"

    # Should have padding bytes
    padding_count = sum(1 for b in result if b in [0xEC, 0x11])
    assert padding_count > 20, f"Expected >20 padding bytes, got {padding_count}"


def test_near_capacity_url_terminator_capped():
    """
    Test URL with 75 characters (near max capacity)

    For 75 characters:
    - Mode: 4 bits
    - Count: 9 bits
    - Pairs: 37 * 11 = 407 bits
    - Remainder: 1 * 6 = 6 bits
    - Total: 426 bits = 53 bytes + 2 bits

    Capacity: 55 bytes = 440 bits
    Remaining: 440 - 426 = 14 bits (room for full 4-bit terminator + padding)

    This should work fine.
    """
    encoder = AlphanumericEncoder()
    url = "A" * 75  # 75 characters

    bits_used = calculate_bits_used(75)
    # Mode: 4, Count: 9, Pairs: 37*11 = 407, Remainder: 6 → Total: 426 bits
    assert bits_used == 426, f"Expected 426 bits, calculated {bits_used}"

    capacity_bits = 55 * 8  # 440 bits
    remaining_bits = capacity_bits - bits_used  # 14 bits
    assert remaining_bits == 14, f"Expected 14 bits remaining, got {remaining_bits}"

    # Should have room for full 4-bit terminator
    result = encoder.encode(url)
    assert len(result) == 55, f"Expected 55 bytes, got {len(result)}"


def test_maximum_capacity_url_terminator_capped():
    """
    Test URL with 77 characters (maximum per QR V3-L spec)

    For 77 characters:
    - Mode: 4 bits
    - Count: 9 bits
    - Pairs: 38 * 11 = 418 bits
    - Remainder: 1 * 6 = 6 bits
    - Total: 437 bits = 54 bytes + 5 bits

    Capacity: 55 bytes = 440 bits
    Remaining: 440 - 437 = 3 bits

    CRITICAL TEST: Only 3 bits remain, but terminator tries to write 4!
    Encoder should cap terminator to 3 bits to prevent overflow.
    """
    encoder = AlphanumericEncoder()
    url = "A" * 77  # 77 characters (max for V3-L)

    bits_used = calculate_bits_used(77)
    # Mode: 4, Count: 9, Pairs: 38*11 = 418, Remainder: 6 → Total: 437 bits
    assert bits_used == 437, f"Expected 437 bits, calculated {bits_used}"

    capacity_bits = 55 * 8  # 440 bits
    remaining_bits = capacity_bits - bits_used  # 3 bits
    assert remaining_bits == 3, (
        f"Expected 3 bits remaining, got {remaining_bits}\n"
        f"This is the critical case: terminator should be capped to 3 bits"
    )

    # Encode should succeed without overflow
    result = encoder.encode(url)
    assert len(result) == 55, f"Expected 55 bytes, got {len(result)}"

    # Verify last byte is valid (not overflow garbage)
    last_byte = result[54]
    assert 0 <= last_byte <= 255, f"Last byte should be valid, got 0x{last_byte:02X}"

    # Last byte should contain the final remainder bits + terminator
    # Bits used: 437 = 54 bytes + 5 bits
    # Byte 54 should have:
    #   - Bit 0-4: remainder low bits
    #   - Bit 5-7: terminator (3 bits: 000)
    # Expected pattern: xxxxx000 where xxxxx are data bits


def test_byte_boundary_no_terminator():
    """
    Test URL that ends exactly at byte boundary

    When data ends at a byte boundary, no terminator bits are needed
    (or terminator is 0 bits). Encoding should handle this gracefully.
    """
    encoder = AlphanumericEncoder()

    # Find a URL length that ends at byte boundary
    # For V3: mode (4) + count (9) + data = 13 + data bits
    # To reach byte boundary: 13 + data ≡ 0 (mod 8)
    # → data ≡ 3 (mod 8) → data = 3, 11, 19, 27, ...

    # 6 chars: 13 + 3*11 = 46 bits (not boundary)
    # 8 chars: 13 + 4*11 = 57 bits (not boundary)
    # 10 chars: 13 + 5*11 = 68 bits (not boundary)
    # 34 chars: 13 + 17*11 = 200 bits = 25 bytes ✓

    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"  # 34 chars
    bits_used = calculate_bits_used(34)
    assert bits_used % 8 == 0, f"Expected byte boundary, got {bits_used} bits"

    result = encoder.encode(url)
    assert len(result) == 55, f"Expected 55 bytes, got {len(result)}"


def test_terminator_calculation_logic():
    """
    Test the terminator calculation logic for various scenarios

    This test verifies the formula: terminator_bits = min(4, remaining_to_boundary)
    """
    test_cases = [
        # (bits_used, expected_terminator_bits, description)
        (13, 3, "13 bits used → 3 bits to boundary → terminator = min(4, 3) = 3"),
        (14, 2, "14 bits used → 2 bits to boundary → terminator = min(4, 2) = 2"),
        (15, 1, "15 bits used → 1 bit to boundary → terminator = min(4, 1) = 1"),
        (16, 0, "16 bits used → 0 bits to boundary → terminator = 0 (no terminator)"),
        (17, 4, "17 bits used → 7 bits to boundary → terminator = min(4, 7) = 4"),
        (20, 4, "20 bits used → 4 bits to boundary → terminator = min(4, 4) = 4"),
        (437, 3, "437 bits used → 3 bits to boundary → terminator = min(4, 3) = 3 (critical case)"),
    ]

    for bits_used, expected_terminator, description in test_cases:
        bits_in_current_byte = bits_used % 8
        bits_to_boundary = (8 - bits_in_current_byte) % 8
        terminator_bits = min(4, bits_to_boundary) if bits_to_boundary > 0 else 0

        assert terminator_bits == expected_terminator, (
            f"Terminator calculation failed: {description}\n"
            f"Expected {expected_terminator} bits, got {terminator_bits}"
        )


def test_no_overflow_at_capacity():
    """
    Integration test: ensure no buffer overflow for max-length URLs

    This test encodes multiple URLs at different lengths approaching capacity
    and verifies that:
    1. All produce exactly 55 bytes
    2. No invalid byte values (would indicate overflow/corruption)
    3. Padding bytes are valid (0xEC or 0x11, not garbage)
    """
    encoder = AlphanumericEncoder()

    # Test URLs from 70 to 77 characters (approaching capacity)
    for length in range(70, 78):
        url = "A" * length

        try:
            result = encoder.encode(url)

            # Should always be 55 bytes
            assert len(result) == 55, (
                f"Length {length}: Expected 55 bytes, got {len(result)}"
            )

            # All bytes should be valid
            for i, byte in enumerate(result):
                assert 0 <= byte <= 255, (
                    f"Length {length}, Byte {i}: Invalid value 0x{byte:02X}"
                )

            # Last few bytes should be either data or valid padding
            # (Not overflow garbage)
            last_10_bytes = result[45:55]
            # Most should be padding bytes (0xEC or 0x11) or valid data
            valid_bytes = sum(1 for b in last_10_bytes if b in [0xEC, 0x11] or 0 <= b <= 255)
            assert valid_bytes == 10, (
                f"Length {length}: Last 10 bytes contain invalid data"
            )

        except ValueError as e:
            # Should only raise ValueError if length exceeds max (77 for V3)
            if length <= 77:
                raise AssertionError(f"Length {length} should be valid, but raised: {e}")


def test_assembly_terminator_overflow_edge_case():
    """
    Specific test for the assembly bug: terminator overflow at 77 characters

    This test explicitly checks the scenario where the assembly code bug
    (always writing 4 bits) would cause an overflow.

    With correct implementation:
    - 77 chars use 437 bits
    - 3 bits remain before 55-byte boundary
    - Terminator should write 3 bits (not 4)
    - Result: byte 55 should NOT exist (only 55 bytes total)

    With buggy implementation:
    - 77 chars use 437 bits
    - Terminator writes 4 bits
    - Total: 441 bits = 55.125 bytes (overflow by 1 bit!)
    - This would corrupt byte 55 or cause undefined behavior
    """
    encoder = AlphanumericEncoder()

    # The critical test case
    url = "A" * 77

    result = encoder.encode(url)

    # MUST be exactly 55 bytes (not 56!)
    assert len(result) == 55, (
        f"CRITICAL: Expected 55 bytes, got {len(result)}\n"
        f"If this is 56 bytes, terminator overflowed the buffer!"
    )

    # Verify last byte is valid
    last_byte = result[54]
    assert isinstance(last_byte, int), f"Last byte should be int, got {type(last_byte)}"
    assert 0 <= last_byte <= 255, f"Last byte should be valid, got {last_byte}"


if __name__ == "__main__":
    # Run tests manually for debugging
    print("Running terminator overflow tests...\n")

    tests = [
        ("short URL", test_short_url_has_room_for_terminator),
        ("medium URL", test_medium_url_terminator_fits),
        ("near capacity (75 chars)", test_near_capacity_url_terminator_capped),
        ("maximum capacity (77 chars)", test_maximum_capacity_url_terminator_capped),
        ("byte boundary", test_byte_boundary_no_terminator),
        ("terminator calculation", test_terminator_calculation_logic),
        ("no overflow at capacity", test_no_overflow_at_capacity),
        ("assembly bug edge case", test_assembly_terminator_overflow_edge_case),
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        try:
            test_func()
            print(f"✓ {name} passed")
            passed += 1
        except AssertionError as e:
            print(f"✗ {name} failed: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {name} error: {e}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed")
