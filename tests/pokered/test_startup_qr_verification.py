"""
Test startup QR code displays correctly after intro movie.

Uses fresh ROM boot (no savestate) - the QR appears automatically after intro.
"""
import pytest
from pathlib import Path
from PIL import Image
import numpy as np

try:
    from pyzbar.pyzbar import decode as decode_qr
    from pyzbar.pyzbar import ZBarSymbol
    PYZBAR_AVAILABLE = True
except ImportError:
    PYZBAR_AVAILABLE = False

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

from tests.qr.gb_harness import GameBoyTestHarness

# Skip if ROM doesn't exist
pytestmark = pytest.mark.skipif(
    not Path("pokered.gbc").exists(),
    reason="pokered.gbc not found"
)

# QR tile constants
QR_TILE_START = 0x6F
QR_TILE_COUNT = 16  # 4x4 grid


def preprocess_gameboy_screenshot(img: Image.Image) -> Image.Image:
    """
    Preprocess Game Boy screenshot for better QR decoding.

    - Converts to grayscale
    - Applies threshold to get pure black/white
    - Scales up for better detection
    """
    gray = img.convert('L')
    arr = np.array(gray)

    # Threshold: GB colors map to ~0, 85, 170, 255
    threshold = 128
    binary = (arr > threshold).astype(np.uint8) * 255

    result = Image.fromarray(binary)
    result = result.resize((result.width * 4, result.height * 4), Image.NEAREST)

    return result


class TestStartupQRVerification:
    """Verify startup QR code content"""

    ROM_PATH = Path("pokered.gbc")
    EXPECTED_URL = "HTTP://GBQR.US/GAME0"

    @pytest.fixture
    def harness(self):
        """Create harness for startup QR test"""
        h = GameBoyTestHarness(str(self.ROM_PATH), headless=True)
        yield h
        h.close()

    def wait_for_qr_tiles(self, harness):
        """Wait for QR tiles to appear in VRAM"""
        def qr_tiles_visible():
            data = harness.read_vram_tiles(QR_TILE_START, QR_TILE_COUNT)
            return any(b != 0 for b in data)

        found = harness.tick_until_timeout(qr_tiles_visible, max_frames=3600, check_interval=10)
        return found

    def decode_qr_from_image(self, img: Image.Image) -> str:
        """
        Decode QR code from PIL Image, trying multiple methods.
        Returns decoded string or None.
        """
        # Try pyzbar first (more reliable for simple codes)
        if PYZBAR_AVAILABLE:
            processed = preprocess_gameboy_screenshot(img)
            decoded = decode_qr(processed, symbols=[ZBarSymbol.QRCODE])
            if decoded:
                return decoded[0].data.decode('utf-8')

            # Try inverted colors
            arr = np.array(processed)
            arr = 255 - arr
            inverted = Image.fromarray(arr)
            decoded = decode_qr(inverted, symbols=[ZBarSymbol.QRCODE])
            if decoded:
                return decoded[0].data.decode('utf-8')

        # Fall back to OpenCV
        if CV2_AVAILABLE:
            w, h = img.size
            scaled = img.resize((w * 4, h * 4), resample=Image.NEAREST)
            img_arr = np.array(scaled)
            if len(img_arr.shape) == 3:
                img_arr = cv2.cvtColor(img_arr, cv2.COLOR_RGB2BGR)

            detector = cv2.QRCodeDetector()
            data, points, _ = detector.detectAndDecode(img_arr)
            if data:
                return data

        return None

    def test_startup_qr_decodes_to_base_url(self, harness):
        """
        GIVEN: Fresh ROM boot
        WHEN: Intro movie completes and QR displays
        THEN: QR code decodes to HTTP://GBQR.US/GAME0
        """
        # Wait for QR tiles to appear
        found = self.wait_for_qr_tiles(harness)
        assert found, "QR tiles never appeared in VRAM"

        # Give time for full render
        harness.tick(30)

        # Capture screenshot
        screenshot_path = Path("test_output/startup_qr.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        harness.screenshot(str(screenshot_path))

        # Decode QR from screenshot
        img = harness.screenshot()
        qr_data = self.decode_qr_from_image(img)

        assert qr_data is not None, f"Should find at least one QR code (screenshot saved to {screenshot_path})"
        assert qr_data == self.EXPECTED_URL, f"Expected {self.EXPECTED_URL}, got {qr_data}"

    def test_startup_qr_dimensions(self, harness):
        """
        GIVEN: Startup QR displayed
        THEN: QR occupies 4x4 tile grid (16 tiles with non-zero data)
        """
        # Wait for QR tiles to appear
        found = self.wait_for_qr_tiles(harness)
        assert found, "QR tiles never appeared in VRAM"

        # Give time for full render
        harness.tick(30)

        # Read all 16 tiles and verify they have data
        tile_data = harness.read_vram_tiles(QR_TILE_START, QR_TILE_COUNT)

        # Each tile is 16 bytes (8x8 pixels, 2bpp)
        bytes_per_tile = 16
        tiles_with_data = 0

        for i in range(QR_TILE_COUNT):
            tile_start = i * bytes_per_tile
            tile_end = tile_start + bytes_per_tile
            tile_bytes = tile_data[tile_start:tile_end]

            if any(b != 0 for b in tile_bytes):
                tiles_with_data += 1

        # All 16 tiles should have non-zero data for a valid QR code
        assert tiles_with_data == QR_TILE_COUNT, \
            f"Expected {QR_TILE_COUNT} tiles with data, found {tiles_with_data}"
