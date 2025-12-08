"""
Test trainer card QR code uses V5 (37x37 modules, 5x5 tiles).

These tests will FAIL until V5 is implemented for trainer card.
This is the TDD "red" phase - write failing tests first.
"""
import pytest
from pathlib import Path

from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.qr_decoder import decode_qr_from_screenshot

# Memory addresses
W_CURRENT_MENU_ITEM = 0xCC35
W_BATTLE_AND_START_SAVED_MENU_ITEM = 0xCC3C
W_TILE_MAP = 0xC3A0

# Menu index (without Pokedex): POKeMON(0), ITEM(1), [NAME](2), SAVE(3), OPTION(4), EXIT(5)
TRAINER_CARD_MENU_INDEX = 2

# QR Version constants
V3_TILE_COUNT = 16  # 4x4
V5_TILE_COUNT = 25  # 5x5
V3_MODULE_COUNT = 29
V5_MODULE_COUNT = 37


class TestTrainerCardQRV5:
    """Verify trainer card uses V5 QR code (37x37 modules)"""

    ROM_PATH = Path("pokered.gbc")
    SAVESTATE_PATH = Path("tests/pokered/savestates/post_rival_battle.s1")

    @pytest.fixture
    def harness(self):
        """Load ROM with post-rival-battle savestate"""
        if not self.ROM_PATH.exists():
            pytest.skip(f"ROM not found: {self.ROM_PATH}")
        if not self.SAVESTATE_PATH.exists():
            pytest.skip(f"Savestate not found: {self.SAVESTATE_PATH}")

        h = GameBoyTestHarness(str(self.ROM_PATH), headless=True)
        h.load_state(str(self.SAVESTATE_PATH))
        yield h
        h.close()

    def navigate_to_trainer_card(self, harness):
        """Navigate: START -> select player name -> shows trainer card"""
        for _ in range(3):
            harness.press_button('b', frames=10)
            harness.tick(10)
        harness.tick(30)
        harness.press_button('start', frames=15)
        harness.tick(30)
        harness.write_memory(W_CURRENT_MENU_ITEM, TRAINER_CARD_MENU_INDEX)
        harness.write_memory(W_BATTLE_AND_START_SAVED_MENU_ITEM, TRAINER_CARD_MENU_INDEX)
        harness.tick(10)
        harness.press_button('a', frames=15)
        harness.tick(90)

    def show_qr_and_capture(self, harness, screenshot_name: str) -> Path:
        """Press A to show QR, wait for render, capture screenshot"""
        harness.press_button('a', frames=15)
        harness.tick(300)
        screenshot_path = Path("test_output") / screenshot_name
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        harness.screenshot(str(screenshot_path))
        return screenshot_path

    def count_qr_tiles_in_tilemap(self, harness, start_row: int, start_col: int, max_size: int = 6) -> int:
        """
        Count sequential QR tile IDs in tilemap starting from position.
        QR tiles start at ID 0x00 in $8800 addressing mode.
        Returns the grid size (e.g., 4 for 4x4, 5 for 5x5).
        """
        # Check how many rows have sequential tile IDs
        expected_tile = 0
        rows_found = 0

        for row in range(max_size):
            row_addr = W_TILE_MAP + ((start_row + row) * 20) + start_col
            row_data = harness.read_memory(row_addr, max_size)

            # Check if this row has sequential QR tile IDs
            row_valid = True
            for col in range(max_size):
                if col >= len(row_data):
                    row_valid = False
                    break
                # For V3, tiles 0-15 (4 per row); for V5, tiles 0-24 (5 per row)
                expected = row * max_size + col
                if expected >= max_size * max_size:
                    break
                if row_data[col] != expected:
                    row_valid = False
                    break

            if row_valid and row < max_size:
                rows_found += 1
            else:
                break

        return rows_found

    def test_trainer_card_qr_uses_v5_tile_grid(self, harness):
        """
        GIVEN: Trainer card with QR displayed
        THEN: QR uses 5x5 tile grid (V5), not 4x4 (V3)

        This test will FAIL until V5 is implemented for trainer card.
        """
        self.navigate_to_trainer_card(harness)
        self.show_qr_and_capture(harness, "trainer_card_v5_test.png")

        # Check tilemap at QR position (col 14, row 2 for V3; may change for V5)
        # Read tiles and count how many sequential QR tiles we find

        # For V5, we should have 25 tiles (5x5) instead of 16 tiles (4x4)
        # Check VRAM at $9000 for tile data
        vram_data = harness.read_memory(0x9000, 400)  # 25 tiles * 16 bytes each

        # Count tiles with non-zero data
        bytes_per_tile = 16
        tiles_with_data = 0
        for i in range(25):  # Check up to 25 tiles for V5
            tile_start = i * bytes_per_tile
            tile_end = tile_start + bytes_per_tile
            if tile_end <= len(vram_data):
                tile_bytes = vram_data[tile_start:tile_end]
                if any(b != 0 for b in tile_bytes):
                    tiles_with_data += 1

        assert tiles_with_data >= V5_TILE_COUNT, \
            f"Expected V5 QR with {V5_TILE_COUNT} tiles, but found {tiles_with_data} tiles. " \
            f"Currently using V3 ({V3_TILE_COUNT} tiles)?"

    def test_trainer_card_qr_v5_is_scannable(self, harness):
        """
        GIVEN: Trainer card with V5 QR displayed
        THEN: QR code should be decodable

        This verifies that after switching to V5, QR still scans correctly.
        """
        self.navigate_to_trainer_card(harness)
        screenshot_path = self.show_qr_and_capture(harness, "trainer_card_v5_scan.png")

        qr_url = decode_qr_from_screenshot(screenshot_path)

        assert qr_url is not None, "QR code should be scannable"
        assert "HTTP://GBQR.US/GAME00" in qr_url, f"Should be trainer card QR, got: {qr_url}"

    def test_trainer_card_tilemap_is_5x5(self, harness):
        """
        GIVEN: Trainer card with QR displayed
        THEN: wTileMap should have 5x5 QR tile IDs (not 4x4)

        This test will FAIL until V5 tilemap update is implemented.
        """
        self.navigate_to_trainer_card(harness)
        self.show_qr_and_capture(harness, "trainer_card_v5_tilemap.png")

        # For V5, we expect tile IDs 0-24 in a 5x5 grid
        # Starting position: col 14, row 2 (may need adjustment for V5 centering)
        # Note: col might be 13 for V5 to center 5x5 vs 4x4

        # Check wTileMap for 5x5 grid starting at row 2
        # First, let's check if there are 5 columns of tiles
        start_row = 2
        found_5x5 = False

        # Try different starting columns (13 or 14)
        for start_col in [13, 14]:
            tile_count = 0
            for row in range(5):
                row_addr = W_TILE_MAP + ((start_row + row) * 20) + start_col
                row_data = harness.read_memory(row_addr, 5)

                # Count tiles in the expected range (0-24 for 5x5)
                for col, tile_id in enumerate(row_data):
                    expected = row * 5 + col
                    if tile_id == expected and expected < 25:
                        tile_count += 1

            if tile_count == 25:
                found_5x5 = True
                break

        assert found_5x5, \
            f"Expected 5x5 tile grid (25 tiles) in wTileMap, but didn't find sequential tiles 0-24. " \
            f"Trainer card is likely still using V3 (4x4)."
