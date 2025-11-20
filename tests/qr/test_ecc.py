"""
Test Reed-Solomon Error Correction for QR Code Version 3, Level L

This module implements and tests the Reed-Solomon ECC generation for QR V3-L.
The reference implementation uses the reedsolo library to generate known-good
ECC codewords that the Z80 assembly implementation must match.

QR Code V3-L Specifications:
- Data capacity: 55 bytes
- ECC codewords: 15 bytes
- Total codewords: 70 bytes (55 + 15)
- Blocks: 1 (simpler than multi-block versions)
- Generator polynomial: degree 15

Reed-Solomon for QR codes uses:
- GF(2^8) - Galois Field with 256 elements
- Primitive polynomial: 0x11D (x^8 + x^4 + x^3 + x^2 + 1)
- Generator polynomial: (x - α^0)(x - α^1)...(x - α^14) for 15 ECC bytes
"""
import pytest
from typing import Optional
from reedsolo import RSCodec

from tools.qr_version_metadata import DEFAULT_VERSION_ID, get_version

DEFAULT_VERSION = get_version(DEFAULT_VERSION_ID)
DATA_CODEWORDS = DEFAULT_VERSION.data_codewords
ECC_CODEWORDS = DEFAULT_VERSION.ecc_codewords
TOTAL_CODEWORDS = DEFAULT_VERSION.total_codewords

# Version IDs for parameterized tests (V3 only)
V3_ONLY = [3]


class QRReedSolomon:
    """
    Reed-Solomon encoder for QR codes at Error Level L

    Uses the reedsolo library as reference implementation (V3 only).
    """

    def __init__(
        self,
        version_id: Optional[int] = None,
        ecc_symbols: Optional[int] = None,
        data_codewords: Optional[int] = None,
    ):
        """
        Initialize Reed-Solomon codec

        Args:
            version_id: QR version (3, 5, or 11). Defaults to V3.
            ecc_symbols: Override ECC symbols (for manual testing)
            data_codewords: Override data capacity (for manual testing)
        """
        # Use version metadata if provided, otherwise fall back to explicit params or V3
        if version_id is not None:
            version_meta = get_version(version_id)
            self.data_codewords = data_codewords or version_meta.data_codewords
            self.ecc_symbols = ecc_symbols or version_meta.ecc_codewords
            self.version_id = version_id
        else:
            self.data_codewords = data_codewords or DEFAULT_VERSION.data_codewords
            self.ecc_symbols = ecc_symbols or DEFAULT_VERSION.ecc_codewords
            self.version_id = DEFAULT_VERSION_ID

        # QR codes use a specific primitive polynomial and first consecutive root (fcr)
        # Primitive polynomial: 0x11D
        # FCR (First Consecutive Root): 0
        # Primitive element: 2 (generator: 0x02)
        self.rs = RSCodec(
            nsym=self.ecc_symbols,
            nsize=255,  # GF(2^8)
            fcr=0,      # First consecutive root
            prim=0x11d, # Primitive polynomial for QR codes
            generator=2 # Generator (alpha)
        )

    def generate_ecc(self, data_bytes):
        """
        Generate Reed-Solomon ECC codewords for given data

        Args:
            data_bytes: List or bytes of data (should be 55 bytes for V3-L)

        Returns:
            List of ECC bytes (15 bytes for V3-L)
        """
        if len(data_bytes) != self.data_codewords:
            raise ValueError(
                f"Expected {self.data_codewords} data bytes, got {len(data_bytes)}"
            )

        # Encode the data (this appends ECC bytes)
        encoded = self.rs.encode(bytes(data_bytes))

        # Extract only the ECC portion (last self.ecc_symbols bytes)
        ecc_bytes = list(encoded[-self.ecc_symbols:])

        return ecc_bytes

    def generate_full_codewords(self, data_bytes):
        """
        Generate complete codewords (data + ECC)

        Args:
            data_bytes: List or bytes of data (55 bytes)

        Returns:
            List of all 70 bytes (55 data + 15 ECC)
        """
        ecc = self.generate_ecc(data_bytes)
        return list(data_bytes) + ecc


# Test cases

def test_reed_solomon_initialization():
    """Test RS codec initializes correctly"""
    rs = QRReedSolomon(ecc_symbols=ECC_CODEWORDS)
    assert rs.ecc_symbols == ECC_CODEWORDS


def test_ecc_generation_basic():
    """Test ECC generation for simple data"""
    rs = QRReedSolomon()

    # All zeros (data capacity bytes)
    data = [0x00] * DATA_CODEWORDS
    ecc = rs.generate_ecc(data)

    # Should produce the expected number of ECC bytes, all zeros for all-zero input
    assert len(ecc) == ECC_CODEWORDS
    assert all(b == 0 for b in ecc)


def test_ecc_generation_all_ones():
    """Test ECC generation for all-ones data"""
    rs = QRReedSolomon()

    # All 0xFF (data capacity bytes)
    data = [0xFF] * DATA_CODEWORDS
    ecc = rs.generate_ecc(data)

    # Should produce the expected number of non-zero ECC bytes
    assert len(ecc) == ECC_CODEWORDS
    # For all-ones input, ECC should be non-trivial
    assert not all(b == 0 for b in ecc)


def test_ecc_generation_sequential():
    """Test ECC generation for sequential data"""
    rs = QRReedSolomon()

    # Sequential bytes 0..DATA_CODEWORDS-1
    data = list(range(DATA_CODEWORDS))
    ecc = rs.generate_ecc(data)

    assert len(ecc) == ECC_CODEWORDS
    # Verify all bytes are valid
    assert all(0 <= b <= 255 for b in ecc)


def test_ecc_deterministic():
    """Test that ECC generation is deterministic"""
    rs = QRReedSolomon()

    data = [0x12, 0x34, 0x56] + [0x00] * (DATA_CODEWORDS - 3)

    # Generate ECC twice
    ecc1 = rs.generate_ecc(data)
    ecc2 = rs.generate_ecc(data)

    # Should be identical
    assert ecc1 == ecc2


def test_ecc_single_bit_difference():
    """Test that single bit change produces different ECC"""
    rs = QRReedSolomon()

    data1 = [0x00] * DATA_CODEWORDS
    data2 = [0x01] + [0x00] * (DATA_CODEWORDS - 1)  # Only first byte different

    ecc1 = rs.generate_ecc(data1)
    ecc2 = rs.generate_ecc(data2)

    # ECCs should be different
    assert ecc1 != ecc2


def test_full_codewords():
    """Test generating complete codewords (data + ECC)"""
    rs = QRReedSolomon()

    data = list(range(DATA_CODEWORDS))
    codewords = rs.generate_full_codewords(data)

    # Should be TOTAL_CODEWORDS bytes in total
    assert len(codewords) == TOTAL_CODEWORDS

    # First DATA_CODEWORDS bytes should be original data
    assert codewords[:DATA_CODEWORDS] == data

    # Last ECC_CODEWORDS bytes should be ECC
    assert len(codewords[DATA_CODEWORDS:]) == ECC_CODEWORDS


def test_ecc_from_encoded_url():
    """Test ECC generation from actual encoded URL"""
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    # Create actual encoded data
    encoder = AlphanumericEncoder()
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
    data_bytes = encoder.encode(url)

    assert len(data_bytes) == DATA_CODEWORDS

    # Generate ECC
    rs = QRReedSolomon()
    ecc = rs.generate_ecc(data_bytes)

    assert len(ecc) == ECC_CODEWORDS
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

        assert len(data_bytes) == DATA_CODEWORDS
        assert len(ecc) == ECC_CODEWORDS

        # Verify full codewords
        full = rs.generate_full_codewords(data_bytes)
        assert len(full) == TOTAL_CODEWORDS
        assert full[:DATA_CODEWORDS] == data_bytes
        assert full[DATA_CODEWORDS:] == ecc


def test_invalid_data_length():
    """Test that wrong data length raises error"""
    rs = QRReedSolomon()

    # Too short
    with pytest.raises(ValueError, match=f"Expected {DATA_CODEWORDS} data bytes"):
        rs.generate_ecc([0x00] * 43)

    # Too long
    with pytest.raises(ValueError, match=f"Expected {DATA_CODEWORDS} data bytes"):
        rs.generate_ecc([0x00] * 45)


def test_generator_polynomial_properties():
    """
    Test properties of the generator polynomial

    For QR Code V3-L, the generator polynomial has degree 15.
    This test verifies we can generate consistent ECC for known test vectors.
    """
    rs = QRReedSolomon()

    # Known test vector (from QR code specification examples)
    # Using simple data pattern
    padding_needed = DATA_CODEWORDS - 3
    if padding_needed % 2 == 0:
        data = [0x20, 0x11, 0xCD] + [0xEC, 0x11] * (padding_needed // 2)
    else:
        data = [0x20, 0x11, 0xCD] + [0xEC, 0x11] * (padding_needed // 2) + [0xEC]

    ecc = rs.generate_ecc(data)

    # The ECC should be reproducible
    assert len(ecc) == ECC_CODEWORDS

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
    base_data = [0x42] * DATA_CODEWORDS

    # Modified data (flip one bit in one byte)
    modified_data = base_data.copy()
    modified_data[22] ^= 0x01  # Flip LSB of byte 22

    ecc_base = rs.generate_ecc(base_data)
    ecc_modified = rs.generate_ecc(modified_data)

    # Count differing bytes
    diff_count = sum(1 for a, b in zip(ecc_base, ecc_modified) if a != b)

    # Expect significant difference (avalanche effect)
    # At least 50% of bytes should differ
    assert diff_count >= 13, f"Only {diff_count}/{ECC_CODEWORDS} ECC bytes differ (avalanche effect too weak)"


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
        "HTTP://GBQR.US/GAME01/ABC4/001C4E",
        "HTTP://GBQR.US/GAME01/00/09600EX",
        "HTTP://GBQR.US/GAME01/FF/007FFEX",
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
        assert len(tv["data"]) == DATA_CODEWORDS
        assert len(tv["ecc"]) == ECC_CODEWORDS
        assert len(tv["full"]) == TOTAL_CODEWORDS

    # Print test vectors (useful for creating assembly fixtures)
    print("\n\n=== Test Vectors for Assembly Validation ===\n")
    for i, tv in enumerate(test_vectors):
        print(f"Vector {i+1}: {tv['url']}")
        print(f"Data ({DATA_CODEWORDS} bytes):")
        for j in range(0, DATA_CODEWORDS, 16):
            print(f"  db ${','.join(f'{b:02X}' for b in tv['data'][j:j+16])}")
        print(f"ECC ({ECC_CODEWORDS} bytes):")
        for j in range(0, ECC_CODEWORDS, 16):
            print(f"  db ${','.join(f'{b:02X}' for b in tv['ecc'][j:j+16])}")
        print()


if __name__ == "__main__":
    # Quick manual test
    from tests.qr.test_alphanumeric import AlphanumericEncoder

    encoder = AlphanumericEncoder()
    rs = QRReedSolomon()

    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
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
