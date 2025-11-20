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


# Memory addresses (defined in ram/wram.asm)
# These correspond to the wQR* buffers in the UNION overlay
# TODO: Get actual addresses from symbol file once ROM is built
ADDR_QR_URL_BUFFER = 0xC0A3  # 64 bytes - Input URL (wQRURLBuffer)
QR_URL_BUFFER_LEN = 64
ADDR_QR_CODEWORDS = 0xC0D2   # 70 bytes - Data (55) + ECC (15) (wQRCodewords)
ADDR_QR_TILE_BUFFER = 0xC118 # 256 bytes - Tiles for VRAM (wQRTileBuffer)
ADDR_QR_ROW_BUFFER = 0xC218  # 32 bytes - Temp row buffer (wQRRowBuffer)

# Game RAM addresses
ADDR_POKEDEX_NUM = None  # wPokedexNum - will be determined from symbols
ADDR_PLAYER_ID = None    # wPlayerID - will be determined from symbols

# Function addresses in ROM (will be determined during implementation)
# TODO: Update these when assembly functions are implemented
FUNC_BUILD_QR_URL = None         # BuildQRURL in qr_url.asm
FUNC_BYTE_TO_HEX = None          # ByteToHex in qr_url.asm
FUNC_BYTE_TO_DEC3 = None         # ByteToDec3 in qr_url.asm
FUNC_ENCODE_ALPHANUMERIC = None  # To be determined
FUNC_GENERATE_ECC = None         # To be determined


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


@pytest.fixture
def sample_urls():
    """Fixture providing sample QR code URLs for testing"""
    return [
        "HTTP://GBQR.US/GAME01/ABC4/001C4E",  # Bulbasaur, TID 0xABC4
        "HTTP://GBQR.US/GAME01/42/15142EX",  # Mew, TID 0x4242
        "HTTP://GBQR.US/GAME01/00/00496EX",  # Charmander, TID 0x0096
        "HTTP://GBQR.US/GAME01/12/02534EX",  # Pikachu, TID 0x1234
    ]


# Mark all tests as xfail until assembly is implemented
pytestmark = pytest.mark.xfail(
    reason="Assembly implementation not yet complete",
    strict=False  # Don't fail if test unexpectedly passes
)


class TestURLBuilder:
    """
    Test suite for URL builder assembly implementation (Phase 2)

    These tests validate ByteToHex, ByteToDec3, and BuildQRURL functions.
    Tests can be run once we have a mechanism to call assembly functions from
    the emulator (e.g., via a test entry point in the ROM).
    """

    def test_build_qr_url_bulbasaur(self, harness):
        """
        Test BuildQRURL with Bulbasaur example

        Input:  wPokedexNum = 1, wPlayerID = 0xABC4
        Output: "HTTP://GBQR.US/GAME01/ABC4/001C4E"
        Length: 32
        """
        if FUNC_BUILD_QR_URL is None or ADDR_POKEDEX_NUM is None:
            pytest.skip("BuildQRURL function or RAM addresses not yet determined")

        # Set up input data
        harness.write_memory(ADDR_POKEDEX_NUM, 1)      # Bulbasaur
        harness.write_memory(ADDR_PLAYER_ID, 0xC4)     # Low byte of TID
        harness.write_memory(ADDR_PLAYER_ID + 1, 0xAB) # High byte of TID

        # TODO: Call BuildQRURL function
        # This requires setting PC to FUNC_BUILD_QR_URL or using a test entry point

        # Let emulator execute
        harness.tick(frames=100)

        # Read result from wQRURLBuffer
        url_bytes = harness.read_memory(ADDR_QR_URL_BUFFER, length=QR_URL_BUFFER_LEN)

        # Find null terminator
        try:
            null_idx = url_bytes.index(0)
            url = bytes(url_bytes[:null_idx]).decode('ascii')
        except ValueError:
            url = bytes(url_bytes).decode('ascii')

        # Verify URL
        expected = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
        assert url == expected, f"Expected: {expected}, Got: {url}"

    def test_build_qr_url_mew(self, harness):
        """
        Test BuildQRURL with Mew example

        Input:  wPokedexNum = 151, wPlayerID = 0x4242
        Output: "HTTP://GBQR.US/GAME01/42/15142EX"
        """
        if FUNC_BUILD_QR_URL is None or ADDR_POKEDEX_NUM is None:
            pytest.skip("BuildQRURL not yet callable from emulator")

        # Set up input
        harness.write_memory(ADDR_POKEDEX_NUM, 151)    # Mew
        harness.write_memory(ADDR_PLAYER_ID, 0x42)     # Low byte
        harness.write_memory(ADDR_PLAYER_ID + 1, 0x42) # High byte

        # TODO: Call function
        harness.tick(frames=100)

        # Read and verify
        url_bytes = harness.read_memory(ADDR_QR_URL_BUFFER, length=QR_URL_BUFFER_LEN)
        null_idx = url_bytes.index(0)
        url = bytes(url_bytes[:null_idx]).decode('ascii')

        expected = "HTTP://GBQR.US/GAME01/42/15142EX"
        assert url == expected, f"Expected: {expected}, Got: {url}"

    def test_build_qr_url_all_species(self, harness):
        """
        Test BuildQRURL with all Pokémon species (1-151)

        This is a comprehensive test to ensure the URL builder works
        correctly for all valid species numbers.
        """
        if FUNC_BUILD_QR_URL is None or ADDR_POKEDEX_NUM is None:
            pytest.skip("BuildQRURL not yet callable")

        trainer_id = 0x1234  # Fixed trainer ID for testing

        for species in range(1, 152):  # 1 to 151 inclusive
            # Set up input
            harness.write_memory(ADDR_POKEDEX_NUM, species)
            harness.write_memory(ADDR_PLAYER_ID, trainer_id & 0xFF)
            harness.write_memory(ADDR_PLAYER_ID + 1, (trainer_id >> 8) & 0xFF)

            # TODO: Call function
            harness.tick(frames=100)

            # Read result
            url_bytes = harness.read_memory(ADDR_QR_URL_BUFFER, length=QR_URL_BUFFER_LEN)
            null_idx = url_bytes.index(0)
            url = bytes(url_bytes[:null_idx]).decode('ascii')

            # Verify format and length
            assert url.startswith("HTTP://GBQR.US/GAME01/"), \
                f"Invalid URL prefix for species {species}: {url}"
            assert url.endswith("EX"), \
                f"Invalid URL suffix for species {species}: {url}"
            assert len(url) == 32, \
                f"Invalid URL length for species {species}: {len(url)} (expected 32)"

    def test_byte_to_hex_conversion(self, harness):
        """
        Test ByteToHex helper function

        This test would require a test entry point that:
        1. Reads a byte from a test input address
        2. Calls ByteToHex with a destination buffer
        3. Sets a completion flag

        For now, this is tested indirectly through BuildQRURL tests.
        """
        pytest.skip("ByteToHex is tested indirectly through BuildQRURL")

    def test_byte_to_dec3_conversion(self, harness):
        """
        Test ByteToDec3 helper function

        Similar to ByteToHex, this is tested indirectly through BuildQRURL.
        """
        pytest.skip("ByteToDec3 is tested indirectly through BuildQRURL")

    def test_url_length_validation(self, harness):
        """
        Test that BuildQRURL respects the expanded URL buffer capacity.

        The buffer now provides breathing room for pre-encoded payloads,
        even though the QR V3 alphanumeric payload limit remains 47 chars.
        """
        if FUNC_BUILD_QR_URL is None or ADDR_POKEDEX_NUM is None:
            pytest.skip("BuildQRURL not yet callable")

        # Test with standard values
        harness.write_memory(ADDR_POKEDEX_NUM, 1)
        harness.write_memory(ADDR_PLAYER_ID, 0xC4)
        harness.write_memory(ADDR_PLAYER_ID + 1, 0xAB)

        # TODO: Call function and read return value (register A)
        harness.tick(frames=100)

        # Read result
        url_bytes = harness.read_memory(ADDR_QR_URL_BUFFER, length=QR_URL_BUFFER_LEN)
        null_idx = url_bytes.index(0)
        url_length = null_idx

        # Verify length
        assert url_length == 32, f"Expected length 32, got {url_length}"
        assert url_length < QR_URL_BUFFER_LEN, (
            f"URL overflowed expanded buffer ({QR_URL_BUFFER_LEN} bytes)"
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
        url = sample_urls[0]  # "HTTP://GBQR.US/GAME01/ABC4/001C4E"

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

        # Read result from memory (55 data bytes for V3-L)
        actual = harness.read_memory(ADDR_QR_CODEWORDS, length=55)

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

            # Verify (55 data bytes for V3-L)
            actual = harness.read_memory(ADDR_QR_CODEWORDS, length=55)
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

        # Verify (55 data bytes for V3-L)
        actual = harness.read_memory(ADDR_QR_CODEWORDS, length=55)
        assert actual == expected


class TestReedSolomonECC:
    """
    Test suite for Reed-Solomon ECC assembly implementation
    """

    def test_generate_ecc_basic(self, harness):
        """Test ECC generation with known data"""
        # Use sequential data pattern (55 bytes for V3-L)
        data = list(range(55))

        # Generate expected ECC using Python reference
        rs = QRReedSolomon()
        expected_ecc = rs.generate_ecc(data)

        # Write data to Game Boy memory
        harness.write_memory(ADDR_QR_CODEWORDS, data)

        if FUNC_GENERATE_ECC is None:
            pytest.skip("GenerateECC function not yet implemented")

        # Execute ECC generation
        harness.tick(frames=500)  # ECC might take longer

        # Read ECC result (should be in bytes 55-69 of wQRCodewords, 15 bytes for V3-L)
        actual_ecc = harness.read_memory(ADDR_QR_CODEWORDS + 55, length=15)

        assert actual_ecc == expected_ecc, (
            f"ECC mismatch!\n"
            f"Expected: {' '.join(f'{b:02X}' for b in expected_ecc[:15])}...\n"
            f"Actual:   {' '.join(f'{b:02X}' for b in actual_ecc[:15])}..."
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

        # Verify data was encoded correctly (55 data bytes for V3-L)
        actual_data = harness.read_memory(ADDR_QR_CODEWORDS, length=55)
        assert actual_data == expected_data, "Encoding step failed"

        # Generate ECC
        harness.tick(frames=500)

        # Verify ECC (15 ECC bytes for V3-L)
        actual_ecc = harness.read_memory(ADDR_QR_CODEWORDS + 55, length=15)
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

        # Verify (15 ECC bytes for V3-L)
        actual_ecc = harness.read_memory(ADDR_QR_CODEWORDS + 55, length=15)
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
        assert url.startswith("HTTP://GBQR.US/"), f"Invalid URL: {url}"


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
