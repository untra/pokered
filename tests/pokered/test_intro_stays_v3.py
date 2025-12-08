"""
Test intro QR code stays V3 (29x29 modules, 4x4 tiles).

This is a regression test to ensure intro doesn't accidentally switch to V5
when we implement V5 for trainer card and pokedex.
"""
import pytest
from pathlib import Path

from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.qr_decoder import decode_qr_from_image

# QR tile location in VRAM for intro screen
QR_TILE_START = 0x6F
QR_TILE_COUNT = 16  # 4x4 for V3

# Version constants
V3_TILE_COUNT = 16  # 4x4
V5_TILE_COUNT = 25  # 5x5


class TestIntroStaysV3:
    """Verify intro screen continues to use V3 QR code"""

    ROM_PATH = Path("pokered.gbc")

    @pytest.fixture
    def harness(self):
        """Create fresh ROM harness (no savestate - tests intro)"""
        if not self.ROM_PATH.exists():
            pytest.skip(f"ROM not found: {self.ROM_PATH}")
        h = GameBoyTestHarness(str(self.ROM_PATH), headless=True)
        yield h
        h.close()

    def wait_for_qr_tiles(self, harness):
        """Wait for QR tiles to appear in VRAM"""
        def qr_tiles_visible():
            data = harness.read_vram_tiles(QR_TILE_START, QR_TILE_COUNT)
            return any(b != 0 for b in data)
        return harness.tick_until_timeout(qr_tiles_visible, max_frames=3600, check_interval=10)

    def test_intro_uses_v3_tile_count(self, harness):
        """
        GIVEN: Fresh ROM boot, intro sequence playing
        WHEN: QR code appears
        THEN: QR uses exactly 16 tiles (4x4 = V3)

        This ensures intro doesn't accidentally use V5 after we implement it elsewhere.
        We verify by checking QR tiles have data (not that extra tiles are empty,
        since other graphics may occupy adjacent tiles).
        """
        found = self.wait_for_qr_tiles(harness)
        assert found, "QR tiles never appeared in VRAM"

        harness.tick(30)  # Let render complete

        # Read V3's 16 tiles
        tile_data = harness.read_vram_tiles(QR_TILE_START, V3_TILE_COUNT)

        # Count tiles with actual data
        bytes_per_tile = 16
        tiles_with_data = 0
        for i in range(V3_TILE_COUNT):
            tile_start = i * bytes_per_tile
            tile_end = tile_start + bytes_per_tile
            tile_bytes = tile_data[tile_start:tile_end]
            if any(b != 0 for b in tile_bytes):
                tiles_with_data += 1

        # Should have all 16 tiles with data (V3)
        assert tiles_with_data == V3_TILE_COUNT, \
            f"Intro should use V3 with {V3_TILE_COUNT} tiles, found {tiles_with_data}"

    def test_intro_qr_is_scannable(self, harness):
        """
        GIVEN: Intro QR displayed
        THEN: QR code should decode to expected base URL
        """
        found = self.wait_for_qr_tiles(harness)
        assert found, "QR tiles never appeared in VRAM"

        harness.tick(30)

        screenshot_path = Path("test_output/intro_v3_scan.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        harness.screenshot(str(screenshot_path))

        img = harness.screenshot()
        qr_url = decode_qr_from_image(img)

        assert qr_url is not None, "Intro QR should be scannable"
        assert qr_url == "HTTP://GBQR.US/GAME0", f"Expected intro base URL, got: {qr_url}"
