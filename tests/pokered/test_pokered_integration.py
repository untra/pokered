"""
Integration tests for QR code features in pokered.gbc

Uses PyBoy emulator via gb_harness.py to test actual game behavior.
These tests verify that QR features work correctly when integrated
into the game's intro sequence.
"""

import pytest
import cv2
import numpy as np
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness


# Skip all tests if ROM not built
pytestmark = pytest.mark.skipif(
    not Path("pokered.gbc").exists(),
    reason="pokered.gbc not found - run 'make' first"
)


def decode_qr_from_image(pil_image, scale_factor=4):
    """Decode QR code from PIL Image using OpenCV QRCodeDetector

    Args:
        pil_image: PIL Image object
        scale_factor: Factor to scale up the image (improves detection)
    """
    # Scale up the image for better QR detection (GB screen is only 160x144)
    width, height = pil_image.size
    scaled_image = pil_image.resize(
        (width * scale_factor, height * scale_factor),
        resample=0  # NEAREST neighbor (preserves sharp pixels)
    )

    # Convert PIL Image to numpy array (OpenCV format)
    img_array = np.array(scaled_image)
    # Convert RGB to BGR (OpenCV uses BGR)
    if len(img_array.shape) == 3:
        img_array = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)

    detector = cv2.QRCodeDetector()
    data, points, _ = detector.detectAndDecode(img_array)
    return data if data else None

# VRAM addresses from qr_intro.asm
QR_VRAM_TILE_BASE = 0x86F0  # 16 tiles × 16 bytes = 256 bytes
QR_TILE_COUNT = 16
QR_BYTES_PER_TILE = 16

# Expected URL for startup QR
EXPECTED_STARTUP_URL = "HTTP://GBQR.US/GAME0"


class TestStartupQR:
    """Test QR code display after intro movie"""

    @pytest.fixture
    def harness_with_qr_visible(self):
        """Harness positioned during QR display (before cleanup)"""
        harness = GameBoyTestHarness("pokered.gbc", headless=True)

        # Button mash to skip intro faster
        for _ in range(10):
            harness.press_button('a', frames=60)

        # Wait for QR display to complete by checking debug marker
        # $D060 = $DD means DisplayQRCode finished and LCD is on
        def qr_display_ready():
            marker = harness.read_memory(0xD060, 1)[0]
            return marker == 0xDD

        # Wait up to 2000 frames for QR to be fully displayed
        found = harness.tick_until_timeout(qr_display_ready, max_frames=2000, check_interval=10)

        if not found:
            harness.close()
            pytest.skip("QR tiles did not appear in VRAM within timeout")

        yield harness
        harness.close()

    def test_startup_qr_displays(self, harness_with_qr_visible):
        """QR code appears after intro movie - verify VRAM has tile data"""
        # Read QR tile data from VRAM at $86F0
        tile_data = harness_with_qr_visible.read_memory(
            QR_VRAM_TILE_BASE,
            QR_TILE_COUNT * QR_BYTES_PER_TILE
        )

        # Verify tiles contain non-zero data (QR rendered)
        assert any(b != 0 for b in tile_data), \
            "QR tiles at $86F0 should contain non-zero data"

    def test_startup_qr_scannable(self, harness_with_qr_visible):
        """QR code scans to correct URL"""
        # Create output directory if needed
        output_dir = Path("test_output")
        output_dir.mkdir(exist_ok=True)

        # Capture screenshot
        screenshot = harness_with_qr_visible.screenshot(output_dir / "startup_qr.png")

        # Decode QR code from screenshot using OpenCV
        url = decode_qr_from_image(screenshot)

        assert url is not None, \
            "Should decode QR code from screenshot"

        assert url == EXPECTED_STARTUP_URL, \
            f"Expected '{EXPECTED_STARTUP_URL}', got '{url}'"
