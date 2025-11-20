"""
Test alphanumeric encoding for QR codes

This module implements and tests the alphanumeric encoding mode for QR codes.
The reference implementation serves as ground truth for validating the Z80 assembly code.

Algorithm (from Thonky QR Tutorial):
1. Split URL into character pairs
2. For each pair (C1, C2):
   - value = (C1_index × 45) + C2_index
   - Encode as 11-bit binary
3. If odd character remains:
   - Encode as 6-bit binary
4. Add mode indicator (0010 = alphanumeric)
5. Add character count (V3 uses 9 bits)
6. Pad to byte boundary with 0000
7. Fill remaining with $EC/$11 alternating bytes

Phase 3: Parameterized for V3
"""
import pytest
from typing import Optional

from tools.qr_version_metadata import DEFAULT_VERSION_ID, get_version

DEFAULT_VERSION = get_version(DEFAULT_VERSION_ID)

# Version IDs for parameterized tests (V3 only)
V3_ONLY = [3]


class AlphanumericEncoder:
    """
    Reference implementation of QR Code alphanumeric encoding

    This encoder produces the data codewords for the default QR version
    (Version 3, Level L) unless overridden.
    """

    # Alphanumeric table (45 characters)
    ALPHANUMERIC_TABLE = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"

    # Mode indicator for alphanumeric (4 bits)
    MODE_ALPHANUMERIC = 0b0010

    # Padding bytes
    PAD_BYTE_1 = 0xEC
    PAD_BYTE_2 = 0x11

    def __init__(
        self,
        version_id: Optional[int] = None,
        data_capacity: Optional[int] = None,
        charcount_bits: Optional[int] = None,
        max_chars: Optional[int] = None,
    ):
        """
        Initialize encoder

        Args:
            version_id: QR version (V3 only). Defaults to V3.
            data_capacity: Override data capacity (for manual testing)
            charcount_bits: Override character count indicator width
            max_chars: Override maximum alphanumeric payload length
        """
        # Use version metadata if provided, otherwise fall back to explicit params or V3
        if version_id is not None:
            version_meta = get_version(version_id)
            self.data_capacity = data_capacity or version_meta.data_codewords
            self.charcount_bits = charcount_bits or version_meta.charcount_bits
            self.max_chars = max_chars or version_meta.max_chars
            self.version_id = version_id
        else:
            self.data_capacity = data_capacity or DEFAULT_VERSION.data_codewords
            self.charcount_bits = charcount_bits or DEFAULT_VERSION.charcount_bits
            self.max_chars = max_chars or DEFAULT_VERSION.max_chars
            self.version_id = DEFAULT_VERSION_ID
        self._char_to_value = {
            char: idx for idx, char in enumerate(self.ALPHANUMERIC_TABLE)
        }

    def encode_char_value(self, char):
        """
        Get alphanumeric value for a character

        Args:
            char: Single character from alphanumeric table

        Returns:
            Integer value (0-44)

        Raises:
            ValueError: If character is not in alphanumeric table
        """
        if char not in self._char_to_value:
            raise ValueError(f"Character '{char}' not in alphanumeric table")
        return self._char_to_value[char]

    def encode(self, message):
        """
        Encode a message using alphanumeric mode

        Args:
            message: String to encode (must only contain alphanumeric characters)

        Returns:
            List of bytes (data codewords)
        """
        if not message:
            raise ValueError("Message cannot be empty")

        # Validate all characters
        for char in message:
            if char not in self._char_to_value:
                raise ValueError(
                    f"Invalid character '{char}' at position {message.index(char)}"
                )

        msg_length = len(message)
        if msg_length > self.max_chars:
            raise ValueError(
                f"Message too long: {msg_length} chars (max {self.max_chars})"
            )

        # Build bit stream
        bits = []

        # 1. Mode indicator (4 bits: 0010)
        bits.extend(self._int_to_bits(self.MODE_ALPHANUMERIC, 4))

        # 2. Character count (descriptor-driven width)
        bits.extend(self._int_to_bits(msg_length, self.charcount_bits))

        # 3. Encode character pairs (11 bits each)
        i = 0
        while i < msg_length - 1:
            c1_val = self.encode_char_value(message[i])
            c2_val = self.encode_char_value(message[i + 1])
            pair_value = c1_val * 45 + c2_val
            bits.extend(self._int_to_bits(pair_value, 11))
            i += 2

        # 4. Encode remaining character (6 bits)
        if msg_length % 2 == 1:
            last_val = self.encode_char_value(message[-1])
            bits.extend(self._int_to_bits(last_val, 6))

        # 5. Terminator (up to 4 bits of 0000)
        # Add zeros to reach next byte boundary
        terminator_bits = min(4, (8 - len(bits) % 8) % 8)
        bits.extend([0] * terminator_bits)

        # 6. Pad to byte boundary with additional zeros if needed
        if len(bits) % 8 != 0:
            bits.extend([0] * (8 - len(bits) % 8))

        # 7. Convert bits to bytes
        data_bytes = self._bits_to_bytes(bits)

        # 8. Fill remaining capacity with alternating pad bytes
        while len(data_bytes) < self.data_capacity:
            data_bytes.append(self.PAD_BYTE_1)
            if len(data_bytes) < self.data_capacity:
                data_bytes.append(self.PAD_BYTE_2)

        return data_bytes

    @staticmethod
    def _int_to_bits(value, num_bits):
        """Convert integer to list of bits (MSB first)"""
        return [(value >> (num_bits - 1 - i)) & 1 for i in range(num_bits)]

    @staticmethod
    def _bits_to_bytes(bits):
        """Convert list of bits to list of bytes"""
        bytes_list = []
        for i in range(0, len(bits), 8):
            byte_bits = bits[i:i+8]
            byte_value = 0
            for bit in byte_bits:
                byte_value = (byte_value << 1) | bit
            bytes_list.append(byte_value)
        return bytes_list


# Test cases

def test_alphanumeric_table(alphanumeric_table):
    """Verify alphanumeric table mapping"""
    encoder = AlphanumericEncoder()

    # Test digits 0-9 -> 0-9
    assert encoder.encode_char_value('0') == 0
    assert encoder.encode_char_value('9') == 9

    # Test letters A-Z -> 10-35
    assert encoder.encode_char_value('A') == 10
    assert encoder.encode_char_value('Z') == 35

    # Test special characters
    assert encoder.encode_char_value(' ') == 36
    assert encoder.encode_char_value('$') == 37
    assert encoder.encode_char_value('%') == 38
    assert encoder.encode_char_value('*') == 39
    assert encoder.encode_char_value('+') == 40
    assert encoder.encode_char_value('-') == 41
    assert encoder.encode_char_value('.') == 42
    assert encoder.encode_char_value('/') == 43
    assert encoder.encode_char_value(':') == 44


def test_invalid_character():
    """Test that invalid characters raise ValueError"""
    encoder = AlphanumericEncoder()

    with pytest.raises(ValueError, match="not in alphanumeric table"):
        encoder.encode_char_value('a')  # lowercase not allowed

    with pytest.raises(ValueError, match="not in alphanumeric table"):
        encoder.encode_char_value('!')  # not in table


@pytest.mark.parametrize("version_id", V3_ONLY)
def test_simple_encoding(version_id):
    """Test encoding of simple strings (version-specific)"""
    version = get_version(version_id)
    encoder = AlphanumericEncoder(
        data_capacity=version.data_codewords,
        charcount_bits=version.charcount_bits,
        max_chars=version.max_chars,
    )

    # Test "HELLO WORLD" (11 characters)
    result = encoder.encode("HELLO WORLD")

    # Should match descriptor data capacity
    assert len(result) == version.data_codewords

    # First byte should contain mode indicator (0010) and start of char count
    # For V3: Mode: 0010, Count high bits: 0000 (since count = 11 = 0b000001011)
    # First byte: 0010_0000 = 0x20
    if version_id == 3:
        assert result[0] == 0x20
        # Second byte: remaining count bits (01011) + first encoded pair bits
        # Count low: 01011 (5 bits) -> shifted left 3 positions
        assert (result[1] >> 3) == 0b01011


def test_encode_sample_url(sample_urls):
    """Test encoding of actual QR URLs"""
    encoder = AlphanumericEncoder()

    # Test first sample URL
    url = sample_urls[0]  # "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    result = encoder.encode(url)

    # Should be exactly data capacity bytes
    assert len(result) == DEFAULT_VERSION.data_codewords

    # First byte: mode (0010) + count high nibble
    # URL length = 34, binary = 0b000100010
    # First byte: 0010_0001 = 0x21
    assert result[0] == 0x21

    # Verify all bytes are valid (no None, all 0-255)
    assert all(0 <= b <= 255 for b in result)


@pytest.mark.parametrize("version_id", V3_ONLY)
def test_encoding_length_edge_cases(version_id):
    """Test encoding messages of various lengths (version-specific)"""
    version = get_version(version_id)
    encoder = AlphanumericEncoder(
        data_capacity=version.data_codewords,
        charcount_bits=version.charcount_bits,
        max_chars=version.max_chars,
    )

    # Single character (odd length)
    result = encoder.encode("A")
    assert len(result) == version.data_codewords

    # Two characters (even length)
    result = encoder.encode("AB")
    assert len(result) == version.data_codewords

    # Maximum capacity (descriptor-defined)
    max_msg = "A" * version.max_chars
    result = encoder.encode(max_msg)
    assert len(result) == version.data_codewords

    # Too long (exceed max chars)
    with pytest.raises(ValueError, match="too long"):
        encoder.encode("A" * (version.max_chars + 1))


def test_padding_bytes():
    """Test that padding bytes are correct"""
    encoder = AlphanumericEncoder()

    # Short message should have padding at the end
    result = encoder.encode("AB")

    # After encoded data, should find alternating 0xEC and 0x11
    # Find first padding byte (after terminator and alignment)
    # For very short message, most of the 44 bytes will be padding
    padding_count = sum(1 for b in result if b in [0xEC, 0x11])
    assert padding_count > 30  # Most should be padding


def test_all_sample_urls(sample_urls):
    """Test encoding all sample URLs"""
    encoder = AlphanumericEncoder()

    for url in sample_urls:
        result = encoder.encode(url)
        assert len(result) == DEFAULT_VERSION.data_codewords
        assert all(0 <= b <= 255 for b in result)


def test_character_pair_encoding():
    """Test the pair encoding algorithm specifically"""
    encoder = AlphanumericEncoder()

    # Manually calculate expected value for "AB"
    # A = 10, B = 11
    # Pair value = 10 * 45 + 11 = 450 + 11 = 461
    # Binary: 0b111001101 (11 bits)

    # Mode: 0010 (4 bits)
    # Count: 000000010 (9 bits, value=2)
    # Pair: 00111001101 (11 bits)
    # Terminator: 0000 (4 bits)
    # Total: 28 bits = 3.5 bytes -> padded to 4 bytes
    # Then filled to 44 bytes with 0xEC/0x11

    result = encoder.encode("AB")

    # Manually verify first few bytes match expected encoding
    # Bits: 0010 0000 0001 0011 1001 101[0 0000] <- terminator starts
    # Byte 0: 00100000 = 0x20 (mode + count high)
    # Byte 1: 00010001 = 0x11 (count low + pair high)
    # Byte 2: 11001101 = 0xCD (pair mid/low + terminator)
    # Byte 3: 0xEC (first padding byte)
    assert result[0] == 0x20  # Mode + count high
    assert result[1] == 0x11  # Count low + pair high
    assert result[2] == 0xCD  # Pair low + terminator start
    assert result[3] == 0xEC  # First padding byte


def test_odd_length_message():
    """Test encoding message with odd number of characters"""
    encoder = AlphanumericEncoder()

    # "ABC" = 3 characters
    # A=10, B=11, C=12
    # Pair AB: 10*45 + 11 = 461 = 0b00111001101 (11 bits)
    # Single C: 12 = 0b001100 (6 bits)

    result = encoder.encode("ABC")
    # Should be padded to data_codewords length (55 for V3-L)
    from tools.qr_version_metadata import get_version
    version = get_version(3)
    assert len(result) == version.data_codewords

    # First byte should be mode + count
    # Mode: 0010, Count: 000000011 (3 in 9 bits)
    # First byte: 0010_0000 = 0x20
    assert result[0] == 0x20


if __name__ == "__main__":
    # Quick manual test
    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    encoded = encoder.encode(url)
    print(f"URL: {url}")
    print(f"Length: {len(url)} characters")
    print(f"Encoded ({len(encoded)} bytes):")

    # Print in hex format similar to assembly
    for i in range(0, len(encoded), 16):
        hex_bytes = " ".join(f"{b:02X}" for b in encoded[i:i+16])
        print(f"  {i:02d}: {hex_bytes}")
