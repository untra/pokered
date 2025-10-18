"""
Test Reed-Solomon Error Correction for QR Code Version 3, Level L

This module implements and tests the Reed-Solomon ECC generation for QR V3-L.
The reference implementation uses the reedsolo library to generate known-good
ECC codewords that the Z80 assembly implementation must match.

QR Code V3-L Specifications:
- Data capacity: 44 bytes
- ECC codewords: 26 bytes
- Total codewords: 70 bytes (44 + 26)
- Blocks: 1 (simpler than multi-block versions)
- Generator polynomial: degree 26

Reed-Solomon for QR codes uses:
- GF(2^8) - Galois Field with 256 elements
- Primitive polynomial: 0x11D (x^8 + x^4 + x^3 + x^2 + 1)
- Generator polynomial: (x - α^0)(x - α^1)...(x - α^25) for 26 ECC bytes
"""
import pytest
from reedsolo import RSCodec


class QRReedSolomon:
    """
    Reed-Solomon encoder for QR Code Version 3, Error Level L

    Uses the reedsolo library as reference implementation.
    """

    def __init__(self, ecc_symbols=26):
        """
        Initialize Reed-Solomon codec

        Args:
            ecc_symbols: Number of error correction symbols (26 for V3-L)
        """
        self.ecc_symbols = ecc_symbols

        # QR codes use a specific primitive polynomial and first consecutive root (fcr)
        # Primitive polynomial: 0x11D
        # FCR (First Consecutive Root): 0
        # Primitive element: 2 (generator: 0x02)
        self.rs = RSCodec(
            nsym=ecc_symbols,
            nsize=255,  # GF(2^8)
            fcr=0,      # First consecutive root
            prim=0x11d, # Primitive polynomial for QR codes
            generator=2 # Generator (alpha)
        )

    def generate_ecc(self, data_bytes):
        """
        Generate Reed-Solomon ECC codewords for given data

        Args:
            data_bytes: List or bytes of data (should be 44 bytes for V3-L)

        Returns:
            List of ECC bytes (26 bytes for V3-L)
        """
        if len(data_bytes) != 44:
            raise ValueError(f"Expected 44 data bytes, got {len(data_bytes)}")

        # Encode the data (this appends ECC bytes)
        encoded = self.rs.encode(bytes(data_bytes))

        # Extract only the ECC portion (last 26 bytes)
        ecc_bytes = list(encoded[-self.ecc_symbols:])

        return ecc_bytes

    def generate_full_codewords(self, data_bytes):
        """
        Generate complete codewords (data + ECC)

        Args:
            data_bytes: List or bytes of data (44 bytes)

        Returns:
            List of all 70 bytes (44 data + 26 ECC)
        """
        ecc = self.generate_ecc(data_bytes)
        return list(data_bytes) + ecc


# Test cases

def test_reed_solomon_initialization():
    """Test RS codec initializes correctly"""
    rs = QRReedSolomon(ecc_symbols=26)
    assert rs.ecc_symbols == 26


def test_ecc_generation_basic():
    """Test ECC generation for simple data"""
    rs = QRReedSolomon()

    # All zeros (44 bytes)
    data = [0x00] * 44
    ecc = rs.generate_ecc(data)

    # Should produce 26 ECC bytes, all zeros for all-zero input
    assert len(ecc) == 26
    assert all(b == 0 for b in ecc)


def test_ecc_generation_all_ones():
    """Test ECC generation for all-ones data"""
    rs = QRReedSolomon()

    # All 0xFF (44 bytes)
    data = [0xFF] * 44
    ecc = rs.generate_ecc(data)

    # Should produce 26 non-zero ECC bytes
    assert len(ecc) == 26
    # For all-ones input, ECC should be non-trivial
    assert not all(b == 0 for b in ecc)


def test_ecc_generation_sequential():
    """Test ECC generation for sequential data"""
    rs = QRReedSolomon()

    # Sequential bytes 0-43
    data = list(range(44))
    ecc = rs.generate_ecc(data)

    assert len(ecc) == 26
    # Verify all bytes are valid
    assert all(0 <= b <= 255 for b in ecc)


def test_ecc_deterministic():
    """Test that ECC generation is deterministic"""
    rs = QRReedSolomon()

    data = [0x12, 0x34, 0x56] + [0x00] * 41

    # Generate ECC twice
    ecc1 = rs.generate_ecc(data)
    ecc2 = rs.generate_ecc(data)

    # Should be identical
    assert ecc1 == ecc2


def test_ecc_single_bit_difference():
    """Test that single bit change produces different ECC"""
    rs = QRReedSolomon()

    data1 = [0x00] * 44
    data2 = [0x01] + [0x00] * 43  # Only first byte different

    ecc1 = rs.generate_ecc(data1)
    ecc2 = rs.generate_ecc(data2)

    # ECCs should be different
    assert ecc1 != ecc2


def test_full_codewords():
    """Test generating complete codewords (data + ECC)"""
    rs = QRReedSolomon()

    data = list(range(44))
    codewords = rs.generate_full_codewords(data)

    # Should be 70 bytes total
    assert len(codewords) == 70

    # First 44 bytes should be original data
    assert codewords[:44] == data

    # Last 26 bytes should be ECC
    assert len(codewords[44:]) == 26


def test_ecc_from_encoded_url():
    """Test ECC generation from actual encoded URL"""
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    # Create actual encoded data
    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.CO/GAME01/AB/001C4EX"
    data_bytes = encoder.encode(url)

    assert len(data_bytes) == 44

    # Generate ECC
    rs = QRReedSolomon()
    ecc = rs.generate_ecc(data_bytes)

    assert len(ecc) == 26
    assert all(0 <= b <= 255 for b in ecc)

    # Print for reference (useful for assembly validation)
    print(f"\nURL: {url}")
    print(f"Data bytes ({len(data_bytes)}):")
    for i in range(0, len(data_bytes), 16):
        hex_str = " ".join(f"{b:02X}" for b in data_bytes[i:i+16])
        print(f"  {i:02d}: {hex_str}")

    print(f"\nECC bytes ({len(ecc)}):")
    for i in range(0, len(ecc), 16):
        hex_str = " ".join(f"{b:02X}" for b in ecc[i:i+16])
        print(f"  {i:02d}: {hex_str}")


def test_multiple_sample_urls(sample_urls):
    """Test ECC generation for all sample URLs"""
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    for url in sample_urls:
        data_bytes = encoder.encode(url)
        ecc = rs.generate_ecc(data_bytes)

        assert len(data_bytes) == 44
        assert len(ecc) == 26

        # Verify full codewords
        full = rs.generate_full_codewords(data_bytes)
        assert len(full) == 70
        assert full[:44] == data_bytes
        assert full[44:] == ecc


def test_invalid_data_length():
    """Test that wrong data length raises error"""
    rs = QRReedSolomon()

    # Too short
    with pytest.raises(ValueError, match="Expected 44 data bytes"):
        rs.generate_ecc([0x00] * 43)

    # Too long
    with pytest.raises(ValueError, match="Expected 44 data bytes"):
        rs.generate_ecc([0x00] * 45)


def test_generator_polynomial_properties():
    """
    Test properties of the generator polynomial

    For QR Code V3-L, the generator polynomial has degree 26.
    This test verifies we can generate consistent ECC for known test vectors.
    """
    rs = QRReedSolomon()

    # Known test vector (from QR code specification examples)
    # Using simple data pattern
    data = [0x20, 0x11, 0xCD] + [0xEC, 0x11] * 20 + [0xEC]  # 44 bytes

    ecc = rs.generate_ecc(data)

    # The ECC should be reproducible
    assert len(ecc) == 26

    # Generate again to verify determinism
    ecc2 = rs.generate_ecc(data)
    assert ecc == ecc2


def test_ecc_avalanche_effect():
    """
    Test avalanche effect - small change in input causes large change in ECC

    This is a property of good error correction codes.
    """
    rs = QRReedSolomon()

    # Base data
    base_data = [0x42] * 44

    # Modified data (flip one bit in one byte)
    modified_data = base_data.copy()
    modified_data[22] ^= 0x01  # Flip LSB of byte 22

    ecc_base = rs.generate_ecc(base_data)
    ecc_modified = rs.generate_ecc(modified_data)

    # Count differing bytes
    diff_count = sum(1 for a, b in zip(ecc_base, ecc_modified) if a != b)

    # Expect significant difference (avalanche effect)
    # At least 50% of bytes should differ
    assert diff_count >= 13, f"Only {diff_count}/26 ECC bytes differ (avalanche effect too weak)"


def test_generate_test_vectors_for_assembly():
    """
    Generate comprehensive test vectors for assembly validation

    This test creates known-good input/output pairs that can be
    used to validate the Z80 assembly implementation.
    """
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    test_vectors = []

    # Generate test vectors for different URLs
    test_urls = [
        "HTTP://GBQR.CO/GAME01/AB/001C4EX",
        "HTTP://GBQR.CO/GAME01/00/09600EX",
        "HTTP://GBQR.CO/GAME01/FF/007FFEX",
    ]

    for url in test_urls:
        data = encoder.encode(url)
        ecc = rs.generate_ecc(data)

        test_vectors.append({
            "url": url,
            "data": data,
            "ecc": ecc,
            "full": data + ecc
        })

    # Verify all test vectors
    for tv in test_vectors:
        assert len(tv["data"]) == 44
        assert len(tv["ecc"]) == 26
        assert len(tv["full"]) == 70

    # Print test vectors (useful for creating assembly fixtures)
    print("\n\n=== Test Vectors for Assembly Validation ===\n")
    for i, tv in enumerate(test_vectors):
        print(f"Vector {i+1}: {tv['url']}")
        print(f"Data (44 bytes):")
        for j in range(0, 44, 16):
            print(f"  db ${','.join(f'{b:02X}' for b in tv['data'][j:j+16])}")
        print(f"ECC (26 bytes):")
        for j in range(0, 26, 16):
            print(f"  db ${','.join(f'{b:02X}' for b in tv['ecc'][j:j+16])}")
        print()


if __name__ == "__main__":
    # Quick manual test
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    url = "HTTP://GBQR.CO/GAME01/AB/001C4EX"
    data = encoder.encode(url)
    ecc = rs.generate_ecc(data)

    print(f"URL: {url}")
    print(f"\nData ({len(data)} bytes):")
    for i in range(0, len(data), 16):
        hex_str = " ".join(f"{b:02X}" for b in data[i:i+16])
        print(f"  {i:02d}: {hex_str}")

    print(f"\nECC ({len(ecc)} bytes):")
    for i in range(0, len(ecc), 16):
        hex_str = " ".join(f"{b:02X}" for b in ecc[i:i+16])
        print(f"  {i:02d}: {hex_str}")

    print(f"\nFull codewords ({len(data) + len(ecc)} bytes):")
    full = data + ecc
    for i in range(0, len(full), 16):
        hex_str = " ".join(f"{b:02X}" for b in full[i:i+16])
        print(f"  {i:02d}: {hex_str}")
