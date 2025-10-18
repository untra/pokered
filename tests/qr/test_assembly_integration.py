"""
Assembly Integration Tests using Game Boy Emulator

These tests validate Z80 assembly implementations by running them in the
PyBoy emulator and comparing outputs with Python reference implementations.

This implements Layer 2 of the TDD testing pyramid:
- Layer 1: Python reference implementations ✅
- Layer 2: Binary comparison (Python ↔ Assembly) ← THIS FILE
- Layer 3: Visual validation (QR code scanning)

Prerequisites:
- PyBoy must be installed (pip install pyboy)
- ROM must be built (make red)
- Assembly implementation must be included in ROM

Note: These tests will be marked as xfail/skip until assembly implementations
are complete. They serve as a specification for the expected behavior.
"""

import pytest
from pathlib import Path

# Import reference implementations
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon

# Import test harness
try:
    from tests.qr.gb_harness import GameBoyTestHarness, compare_memory
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False


# Memory addresses (these will be defined in ram/wram.asm)
# TODO: Update these addresses when RAM buffers are defined
ADDR_QR_URL_BUFFER = 0xC000  # 47 bytes - Input URL
ADDR_QR_CODEWORDS = 0xC030  # 70 bytes - Data (44) + ECC (26)
ADDR_QR_TILE_BUFFER = 0xC080  # 256 bytes - Tiles for VRAM
ADDR_QR_TEST_FLAG = 0xC180  # 1 byte - Completion flag

# Function addresses in ROM (will be determined during implementation)
# TODO: Update these when assembly functions are implemented
FUNC_ENCODE_ALPHANUMERIC = None  # To be determined
FUNC_GENERATE_ECC = None  # To be determined


def get_rom_path():
    """Get path to pokered ROM"""
    rom_path = Path(__file__).parent.parent.parent / "pokered.gbc"
    return rom_path


@pytest.fixture
def rom_path():
    """Fixture providing ROM path"""
    path = get_rom_path()
    if not path.exists():
        pytest.skip(f"ROM not found at {path}. Run 'make red' to build.")
    return path


@pytest.fixture
def harness(rom_path):
    """
    Fixture providing configured GameBoyTestHarness

    The harness is created in headless mode and cleaned up after the test.
    """
    if not PYBOY_AVAILABLE:
        pytest.skip("PyBoy not installed. Install with: pip install pyboy")

    harness = GameBoyTestHarness(rom_path, headless=True)
    yield harness
    harness.close()


# Mark all tests as xfail until assembly is implemented
pytestmark = pytest.mark.xfail(
    reason="Assembly implementation not yet complete",
    strict=False  # Don't fail if test unexpectedly passes
)


class TestAlphanumericEncoding:
    """
    Test suite for alphanumeric encoding assembly implementation

    These tests validate that the Z80 assembly encoder produces identical
    output to the Python reference implementation.
    """

    def test_encode_simple_url(self, harness, sample_urls):
        """
        Test encoding a simple URL

        Flow:
        1. Write URL to wQRURLBuffer
        2. Call EncodeAlphanumeric function
        3. Read result from wQRCodewords
        4. Compare with Python reference
        """
        # Get test URL
        url = sample_urls[0]  # "HTTP://GBQR.CO/GAME01/AB/001C4EX"

        # Generate expected output using Python reference
        encoder = AlphanumericEncoder()
        expected = encoder.encode(url)

        # Write URL to Game Boy memory
        url_bytes = [ord(c) for c in url] + [0]  # Null-terminated
        harness.write_memory(ADDR_QR_URL_BUFFER, url_bytes)

        # TODO: Call assembly function
        # For now, skip this test since function isn't implemented
        if FUNC_ENCODE_ALPHANUMERIC is None:
            pytest.skip("EncodeAlphanumeric function not yet implemented")

        # Let emulator execute for a reasonable number of frames
        # (actual timing will depend on implementation)
        harness.tick(frames=100)

        # Read result from memory
        actual = harness.read_memory(ADDR_QR_CODEWORDS, length=44)

        # Compare with expected
        assert actual == expected, (
            f"Alphanumeric encoding mismatch!\n"
            f"Expected: {' '.join(f'{b:02X}' for b in expected[:16])}...\n"
            f"Actual:   {' '.join(f'{b:02X}' for b in actual[:16])}..."
        )

    def test_encode_all_sample_urls(self, harness, sample_urls):
        """Test encoding all sample URLs"""
        encoder = AlphanumericEncoder()

        for url in sample_urls:
            # Generate expected
            expected = encoder.encode(url)

            # Write URL
            url_bytes = [ord(c) for c in url] + [0]
            harness.write_memory(ADDR_QR_URL_BUFFER, url_bytes)

            if FUNC_ENCODE_ALPHANUMERIC is None:
                pytest.skip("EncodeAlphanumeric not implemented")

            # Execute
            harness.tick(frames=100)

            # Verify
            actual = harness.read_memory(ADDR_QR_CODEWORDS, length=44)
            assert actual == expected, f"Encoding mismatch for URL: {url}"

    def test_encode_uses_test_fixtures(self, harness):
        """
        Test encoding using pre-generated test fixtures

        This test uses the assembly test fixtures generated by
        tools/qr_gen_fixtures.py
        """
        # Load test fixture
        fixture_path = Path(__file__).parent / "fixtures" / "bulbasaur_url.txt"
        if not fixture_path.exists():
            pytest.skip("Test fixtures not generated. Run: make gen-qr-fixtures")

        url = fixture_path.read_text().strip()

        # Load expected data from binary fixture
        expected_path = Path(__file__).parent / "fixtures" / "bulbasaur_data.bin"
        expected = list(expected_path.read_bytes())

        # Write URL and encode
        url_bytes = [ord(c) for c in url] + [0]
        harness.write_memory(ADDR_QR_URL_BUFFER, url_bytes)

        if FUNC_ENCODE_ALPHANUMERIC is None:
            pytest.skip("EncodeAlphanumeric not implemented")

        harness.tick(frames=100)

        # Verify
        actual = harness.read_memory(ADDR_QR_CODEWORDS, length=44)
        assert actual == expected


class TestReedSolomonECC:
    """
    Test suite for Reed-Solomon ECC assembly implementation
    """

    def test_generate_ecc_basic(self, harness):
        """Test ECC generation with known data"""
        # Use sequential data pattern
        data = list(range(44))

        # Generate expected ECC using Python reference
        rs = QRReedSolomon()
        expected_ecc = rs.generate_ecc(data)

        # Write data to Game Boy memory
        harness.write_memory(ADDR_QR_CODEWORDS, data)

        if FUNC_GENERATE_ECC is None:
            pytest.skip("GenerateECC function not yet implemented")

        # Execute ECC generation
        harness.tick(frames=500)  # ECC might take longer

        # Read ECC result (should be in bytes 44-69 of wQRCodewords)
        actual_ecc = harness.read_memory(ADDR_QR_CODEWORDS + 44, length=26)

        assert actual_ecc == expected_ecc, (
            f"ECC mismatch!\n"
            f"Expected: {' '.join(f'{b:02X}' for b in expected_ecc[:16])}...\n"
            f"Actual:   {' '.join(f'{b:02X}' for b in actual_ecc[:16])}..."
        )

    def test_generate_ecc_from_encoded_url(self, harness, sample_urls):
        """Test complete pipeline: encode URL → generate ECC"""
        encoder = AlphanumericEncoder()
        rs = QRReedSolomon()

        url = sample_urls[0]

        # Generate expected data and ECC
        expected_data = encoder.encode(url)
        expected_ecc = rs.generate_ecc(expected_data)

        # Write URL
        url_bytes = [ord(c) for c in url] + [0]
        harness.write_memory(ADDR_QR_URL_BUFFER, url_bytes)

        if FUNC_ENCODE_ALPHANUMERIC is None or FUNC_GENERATE_ECC is None:
            pytest.skip("Functions not implemented")

        # Encode URL
        harness.tick(frames=100)

        # Verify data was encoded correctly
        actual_data = harness.read_memory(ADDR_QR_CODEWORDS, length=44)
        assert actual_data == expected_data, "Encoding step failed"

        # Generate ECC
        harness.tick(frames=500)

        # Verify ECC
        actual_ecc = harness.read_memory(ADDR_QR_CODEWORDS + 44, length=26)
        assert actual_ecc == expected_ecc, "ECC generation failed"

    def test_ecc_uses_test_fixtures(self, harness):
        """Test ECC using pre-generated test fixtures"""
        data_path = Path(__file__).parent / "fixtures" / "bulbasaur_data.bin"
        ecc_path = Path(__file__).parent / "fixtures" / "bulbasaur_ecc.bin"

        if not (data_path.exists() and ecc_path.exists()):
            pytest.skip("Test fixtures not generated")

        data = list(data_path.read_bytes())
        expected_ecc = list(ecc_path.read_bytes())

        # Write data
        harness.write_memory(ADDR_QR_CODEWORDS, data)

        if FUNC_GENERATE_ECC is None:
            pytest.skip("GenerateECC not implemented")

        # Generate ECC
        harness.tick(frames=500)

        # Verify
        actual_ecc = harness.read_memory(ADDR_QR_CODEWORDS + 44, length=26)
        assert actual_ecc == expected_ecc


class TestScreenshotCapture:
    """
    Test screenshot capture functionality

    These tests demonstrate how to capture and analyze Game Boy screen output.
    """

    @pytest.mark.skip(reason="Example test - requires GUI implementation")
    def test_capture_screenshot(self, harness, tmp_path):
        """Test capturing a screenshot"""
        # Let game run for a bit
        harness.tick(frames=60)

        # Capture screenshot
        screenshot_path = tmp_path / "test_screenshot.png"
        image = harness.screenshot(screenshot_path)

        # Verify file was created
        assert screenshot_path.exists()

        # Image should be 160x144 (Game Boy screen size)
        assert image.size == (160, 144)

    @pytest.mark.skip(reason="Example test - requires QR code implementation")
    def test_visual_qr_code_validation(self, harness, tmp_path):
        """
        Test that generated QR code is scannable

        This is a Layer 3 test - visual validation.
        """
        from pyzbar.pyzbar import decode

        # TODO: Trigger QR code generation in game
        # For now, this is a placeholder

        # Capture screenshot with QR code
        screenshot_path = tmp_path / "qr_code.png"
        image = harness.screenshot(screenshot_path)

        # Try to decode QR code
        decoded = decode(image)

        # Should find exactly one QR code
        assert len(decoded) == 1, f"Expected 1 QR code, found {len(decoded)}"

        # Verify decoded URL
        url = decoded[0].data.decode('utf-8')
        assert url.startswith("HTTP://GBQR.CO/"), f"Invalid URL: {url}"


# Helper function for debugging
def dump_memory_region(harness: GameBoyTestHarness, start: int, length: int, label: str = "Memory"):
    """
    Dump memory region in hex format (for debugging)

    Args:
        harness: GameBoyTestHarness instance
        start: Starting address
        length: Number of bytes to dump
        label: Label for the dump
    """
    data = harness.read_memory(start, length)
    print(f"\n{label} at 0x{start:04X} ({length} bytes):")
    for i in range(0, length, 16):
        chunk = data[i:i+16]
        hex_str = " ".join(f"{b:02X}" for b in chunk)
        print(f"  {start+i:04X}: {hex_str}")


if __name__ == "__main__":
    # Run tests
    print("Assembly Integration Tests")
    print("=" * 70)
    print()
    print("These tests require:")
    print("  1. PyBoy installed (pip install pyboy)")
    print("  2. ROM built (make red)")
    print("  3. Assembly implementations in ROM")
    print()
    print("Run with: pytest tests/qr/test_assembly_integration.py -v")
