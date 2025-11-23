"""
Test detailed bit-level tracing of WriteBits function

This module provides fine-grained verification of bit extraction and writing
logic in the QR encoding process. It traces the exact order in which bits are
extracted from multi-byte values and written to the output buffer.

Purpose:
- Verify bits are extracted in MSB-first order (bit 15 → 0 for 16-bit values)
- Confirm pre-alignment logic correctly positions bits
- Validate bit-by-bit output matches QR specification
- Provide debugging output for assembly implementation comparison

Critical Implementation Details:
- Input: 16-bit value BC, num_bits A
- Pre-alignment: BC <<= (16 - num_bits) to left-align
- Extraction: Shift left to get MSB → carry, write carry to output
- Expected: sla b; rl c (extract from B high byte first)
- Bug: sla c; rl b (extracts from C low byte first, wrong order!)
"""
import pytest


class BitWriter:
    """
    Reference implementation of WriteBits for tracing

    This class mimics the assembly WriteBits function and provides
    detailed tracing of each bit extracted and written.
    """

    def __init__(self):
        self.output_bytes = bytearray()
        self.bit_position = 0
        self.trace = []

    def write_bits(self, value, num_bits):
        """
        Write num_bits from value to output buffer (MSB-first)

        Args:
            value: Integer value (0-65535)
            num_bits: Number of bits to write (1-16)

        Returns:
            List of bits written (for verification)
        """
        bits_written = []

        # Pre-align: shift left by (16 - num_bits)
        shift_amount = 16 - num_bits
        aligned_value = (value << shift_amount) & 0xFFFF

        self.trace.append(f"Input: value=0x{value:04X}, num_bits={num_bits}")
        self.trace.append(f"Shift left by {shift_amount}: 0x{aligned_value:04X}")

        # Extract bits MSB-first (bit 15 → 0)
        for i in range(num_bits):
            # Extract bit from MSB position (bit 15)
            bit = (aligned_value >> 15) & 1
            bits_written.append(bit)

            # Write bit to output
            self._write_single_bit(bit)

            # Shift left for next bit
            aligned_value = (aligned_value << 1) & 0xFFFF

            self.trace.append(f"  Bit {i}: {bit} (value now 0x{aligned_value:04X})")

        return bits_written

    def _write_single_bit(self, bit):
        """Write a single bit to output buffer"""
        # Ensure output buffer has current byte
        byte_index = len(self.output_bytes) - 1
        if self.bit_position == 0 or byte_index < 0:
            self.output_bytes.append(0)
            byte_index = len(self.output_bytes) - 1

        # Set bit at current position (bit 7 = MSB of byte)
        if bit:
            bit_mask = 0x80 >> self.bit_position
            self.output_bytes[byte_index] |= bit_mask

        # Advance position
        self.bit_position += 1
        if self.bit_position == 8:
            self.bit_position = 0

    def get_output_bytes(self):
        """Get output bytes written so far"""
        return list(self.output_bytes)

    def get_trace(self):
        """Get trace of all operations"""
        return "\n".join(self.trace)


def test_writebit_11bit_value_461():
    """
    Test WriteBits with 11-bit value 461 (pair "AB")

    Value: 461 = 0x01CD = 0b00111001101 (11 bits)

    Pre-alignment: shift left by (16 - 11) = 5 positions
    - Original: 0b0000000111001101 (0x01CD)
    - Aligned:  0b0011100110100000 (0x39A0)

    Bit extraction (MSB-first from aligned value):
    - Bit 0: 0 (bit 15 of 0x39A0)
    - Bit 1: 0 (bit 14)
    - Bit 2: 1 (bit 13)
    - Bit 3: 1 (bit 12)
    - Bit 4: 1 (bit 11)
    - Bit 5: 0 (bit 10)
    - Bit 6: 0 (bit 9)
    - Bit 7: 1 (bit 8)
    - Bit 8: 1 (bit 7)
    - Bit 9: 0 (bit 6)
    - Bit 10: 1 (bit 5)

    Expected bits: [0,0,1,1,1,0,0,1,1,0,1]
    """
    writer = BitWriter()
    bits = writer.write_bits(461, 11)

    expected_bits = [0, 0, 1, 1, 1, 0, 0, 1, 1, 0, 1]
    assert bits == expected_bits, (
        f"Bit extraction mismatch!\n"
        f"Expected: {expected_bits}\n"
        f"Got:      {bits}\n"
        f"Trace:\n{writer.get_trace()}"
    )


def test_writebit_6bit_value_10():
    """
    Test WriteBits with 6-bit value 10 (single char "A")

    Value: 10 = 0x0A = 0b001010 (6 bits)

    Pre-alignment: shift left by (16 - 6) = 10 positions
    - Original: 0b0000000000001010 (0x000A)
    - Aligned:  0b0010100000000000 (0x2800)

    Bit extraction (MSB-first):
    - Bits: [0,0,1,0,1,0]
    """
    writer = BitWriter()
    bits = writer.write_bits(10, 6)

    expected_bits = [0, 0, 1, 0, 1, 0]
    assert bits == expected_bits, (
        f"Bit extraction mismatch!\n"
        f"Expected: {expected_bits}\n"
        f"Got:      {bits}\n"
        f"Trace:\n{writer.get_trace()}"
    )


def test_writebit_4bit_mode_indicator():
    """
    Test WriteBits with 4-bit mode indicator (0010)

    Value: 2 = 0x02 = 0b0010 (4 bits)

    Pre-alignment: shift left by (16 - 4) = 12 positions
    - Original: 0b0000000000000010 (0x0002)
    - Aligned:  0b0010000000000000 (0x2000)

    Bit extraction (MSB-first):
    - Bits: [0,0,1,0]
    """
    writer = BitWriter()
    bits = writer.write_bits(2, 4)

    expected_bits = [0, 0, 1, 0]
    assert bits == expected_bits, (
        f"Bit extraction mismatch!\n"
        f"Expected: {expected_bits}\n"
        f"Got:      {bits}\n"
        f"Trace:\n{writer.get_trace()}"
    )


def test_writebit_9bit_character_count():
    """
    Test WriteBits with 9-bit character count

    Value: 2 = 0b000000010 (9 bits for count=2)

    Pre-alignment: shift left by (16 - 9) = 7 positions
    - Original: 0b0000000000000010 (0x0002)
    - Aligned:  0b0000000100000000 (0x0100)

    Bit extraction (MSB-first):
    - Bits: [0,0,0,0,0,0,0,1,0]
    """
    writer = BitWriter()
    bits = writer.write_bits(2, 9)

    expected_bits = [0, 0, 0, 0, 0, 0, 0, 1, 0]
    assert bits == expected_bits, (
        f"Bit extraction mismatch!\n"
        f"Expected: {expected_bits}\n"
        f"Got:      {bits}\n"
        f"Trace:\n{writer.get_trace()}"
    )


def test_writebit_complete_ab_encoding():
    """
    Test complete bit sequence for "AB" encoding

    This traces the full encoding pipeline:
    1. Mode: 0010 (4 bits)
    2. Count: 000000010 (9 bits)
    3. Pair AB: 00111001101 (11 bits)
    4. Terminator: 0000 (4 bits)

    Total: 28 bits = 3.5 bytes → 4 bytes with padding
    """
    writer = BitWriter()

    # Write mode indicator (0010)
    bits_mode = writer.write_bits(2, 4)
    assert bits_mode == [0, 0, 1, 0], "Mode bits incorrect"

    # Write character count (000000010)
    bits_count = writer.write_bits(2, 9)
    assert bits_count == [0, 0, 0, 0, 0, 0, 0, 1, 0], "Count bits incorrect"

    # Write pair AB (00111001101)
    bits_pair = writer.write_bits(461, 11)
    assert bits_pair == [0, 0, 1, 1, 1, 0, 0, 1, 1, 0, 1], "Pair bits incorrect"

    # Write terminator (0000)
    bits_term = writer.write_bits(0, 4)
    assert bits_term == [0, 0, 0, 0], "Terminator bits incorrect"

    # Get output bytes
    output = writer.get_output_bytes()

    # Expected bytes:
    # Byte 0: 0010|0000 = 0x20
    # Byte 1: 0001|0001 = 0x11
    # Byte 2: 1100|1101 = 0xCD
    # Byte 3: 0000|xxxx = 0x0x (terminator + padding)

    assert output[0] == 0x20, f"Byte 0: expected 0x20, got 0x{output[0]:02X}"
    assert output[1] == 0x11, f"Byte 1: expected 0x11, got 0x{output[1]:02X}"
    assert output[2] == 0xCD, f"Byte 2: expected 0xCD, got 0x{output[2]:02X}"
    assert (output[3] & 0xF0) == 0x00, f"Byte 3 high nibble: expected 0x0, got 0x{output[3]:02X}"


def test_writebit_byte_order_sensitivity():
    """
    Test values that expose byte order bugs

    This test uses values where extracting from low byte first (bug)
    vs high byte first (correct) produces visibly different results.
    """
    writer = BitWriter()

    # Value with distinct high and low bytes
    # 0xABCD (16 bits) = 0b1010101111001101
    # High byte (0xAB) should be extracted first

    bits = writer.write_bits(0xABCD, 16)

    # Expected: MSB-first from 0xABCD
    # High byte first: 10101011 (0xAB)
    # Low byte second: 11001101 (0xCD)
    expected_bits = [
        1, 0, 1, 0, 1, 0, 1, 1,  # 0xAB (high byte)
        1, 1, 0, 0, 1, 1, 0, 1   # 0xCD (low byte)
    ]

    assert bits == expected_bits, (
        f"Byte order test failed!\n"
        f"Expected (MSB-first): {expected_bits}\n"
        f"Got:                   {bits}\n"
        f"If bits are reversed or byte-swapped, assembly has byte order bug!"
    )

    # Verify output bytes
    output = writer.get_output_bytes()
    assert output[0] == 0xAB, f"Byte 0 should be 0xAB (high byte), got 0x{output[0]:02X}"
    assert output[1] == 0xCD, f"Byte 1 should be 0xCD (low byte), got 0x{output[1]:02X}"


def test_writebit_leading_zeros():
    """
    Test values with leading zeros (exposes alignment bugs)

    Values with leading zeros are critical test cases because
    incorrect alignment or byte order will place zeros in wrong positions.
    """
    writer = BitWriter()

    # Value: 0x0001 (16 bits) = 0b0000000000000001
    # Should extract: [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1]
    bits = writer.write_bits(0x0001, 16)

    expected_bits = [0] * 15 + [1]
    assert bits == expected_bits, (
        f"Leading zeros test failed!\n"
        f"Expected: {expected_bits}\n"
        f"Got:      {bits}"
    )


def test_writebit_all_ones():
    """
    Test values with all ones (exposes bit masking bugs)
    """
    writer = BitWriter()

    # Value: 0xFFFF (16 bits) = 0b1111111111111111
    bits = writer.write_bits(0xFFFF, 16)

    expected_bits = [1] * 16
    assert bits == expected_bits, (
        f"All ones test failed!\n"
        f"Expected: {expected_bits}\n"
        f"Got:      {bits}"
    )


def test_writebit_alternating_bits():
    """
    Test alternating bit patterns (exposes shift bugs)
    """
    writer = BitWriter()

    # Value: 0xAAAA (16 bits) = 0b1010101010101010
    bits = writer.write_bits(0xAAAA, 16)

    expected_bits = [1, 0] * 8
    assert bits == expected_bits, (
        f"Alternating bits test failed!\n"
        f"Expected: {expected_bits}\n"
        f"Got:      {bits}"
    )


def test_writebit_various_bit_lengths():
    """
    Test WriteBits with various bit lengths (1-16 bits)

    This ensures pre-alignment works correctly for all valid bit counts.
    """
    test_cases = [
        # (value, num_bits, expected_bits)
        (0x1, 1, [1]),
        (0x2, 2, [1, 0]),
        (0x5, 3, [1, 0, 1]),
        (0xA, 4, [1, 0, 1, 0]),
        (0x15, 5, [1, 0, 1, 0, 1]),
        (0x2A, 6, [1, 0, 1, 0, 1, 0]),
        (0x55, 7, [1, 0, 1, 0, 1, 0, 1]),
        (0xAA, 8, [1, 0, 1, 0, 1, 0, 1, 0]),
        (0x155, 9, [1, 0, 1, 0, 1, 0, 1, 0, 1]),
        (0x2AA, 10, [1, 0, 1, 0, 1, 0, 1, 0, 1, 0]),
        (0x555, 11, [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1]),
    ]

    for value, num_bits, expected in test_cases:
        writer = BitWriter()
        bits = writer.write_bits(value, num_bits)
        assert bits == expected, (
            f"Test case failed: value=0x{value:X}, num_bits={num_bits}\n"
            f"Expected: {expected}\n"
            f"Got:      {bits}"
        )


if __name__ == "__main__":
    # Run tests manually for debugging
    print("Running detailed bit-level tracing tests...\n")

    tests = [
        ("11-bit value 461 (AB pair)", test_writebit_11bit_value_461),
        ("6-bit value 10 (A char)", test_writebit_6bit_value_10),
        ("4-bit mode indicator", test_writebit_4bit_mode_indicator),
        ("9-bit character count", test_writebit_9bit_character_count),
        ("complete AB encoding", test_writebit_complete_ab_encoding),
        ("byte order sensitivity", test_writebit_byte_order_sensitivity),
        ("leading zeros", test_writebit_leading_zeros),
        ("all ones", test_writebit_all_ones),
        ("alternating bits", test_writebit_alternating_bits),
        ("various bit lengths", test_writebit_various_bit_lengths),
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        try:
            test_func()
            print(f"✓ {name} passed")
            passed += 1
        except AssertionError as e:
            print(f"✗ {name} failed:\n  {e}\n")
            failed += 1
        except Exception as e:
            print(f"✗ {name} error: {e}\n")
            failed += 1

    print(f"\n{passed} passed, {failed} failed")
