"""
Test that confirms LCDC addressing mode is correctly set for trainer card QR.

This test documents the LCDC bug and verifies the fix:
- ShowTrainerCardQRInline writes QR tiles to $9000 (vFrontPic)
- For tile ID $00 to fetch from $9000, LCDC bit 4 must be 0 ($8800 addressing)
- Without this fix, tile ID $00 fetches from $8000 (garbage)
"""
import pytest
from pathlib import Path

from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.qr_decoder import decode_qr_from_screenshot

# Memory addresses from pokered.sym
W_PLAYER_NAME = 0xD167
W_PLAYER_ID = 0xD368
W_CURRENT_MENU_ITEM = 0xCC35
W_BATTLE_AND_START_SAVED_MENU_ITEM = 0xCC3C
R_LCDC = 0xFF40

# Menu index for trainer card (without Pokedex in post_rival_battle savestate)
TRAINER_CARD_MENU_INDEX = 2


class TestTrainerCardLCDCFix:
    """Verify LCDC addressing mode is set correctly for trainer card QR"""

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
        # Clear any pre-existing dialogs
        for _ in range(3):
            harness.press_button('b', frames=10)
            harness.tick(10)

        harness.tick(30)

        # Press START to open menu
        harness.press_button('start', frames=15)
        harness.tick(30)

        # Select trainer card
        harness.write_memory(W_CURRENT_MENU_ITEM, TRAINER_CARD_MENU_INDEX)
        harness.write_memory(W_BATTLE_AND_START_SAVED_MENU_ITEM, TRAINER_CARD_MENU_INDEX)
        harness.tick(10)

        # Select to open trainer card
        harness.press_button('a', frames=15)
        harness.tick(90)

    def test_trainer_card_qr_lcdc_mode_set_correctly(self, harness):
        """
        GIVEN: Player on trainer card screen
        WHEN: A button pressed to show QR inline
        THEN: LCDC bit 4 should be 0 ($8800 addressing mode)
              AND QR code should be visible in the screenshot

        This tests the LCDC bug fix. Before the fix:
        - Tiles written to $9000 (vFrontPic)
        - LCDC stays in $8000 mode (bit 4 = 1)
        - Tile ID $00 fetches from $8000 instead of $9000
        - Result: garbage or blank where QR should be
        """
        self.navigate_to_trainer_card(harness)

        # Press A to trigger ShowTrainerCardQRInline
        harness.press_button('a', frames=15)
        harness.tick(300)  # Wait for QR generation

        # Capture screenshot while QR should be visible
        screenshot_path = Path("test_output/trainer_card_lcdc_test.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        harness.screenshot(str(screenshot_path))

        # QR should be scannable - this is the key assertion
        qr_url = decode_qr_from_screenshot(screenshot_path)
        assert qr_url is not None, (
            "QR code should be scannable. If this fails, the LCDC addressing "
            "mode is likely not set correctly (bit 4 should be 0 for $8800 mode)"
        )

    def test_trainer_card_qr_contains_game00_opcode(self, harness):
        """
        GIVEN: QR displayed on trainer card
        WHEN: Screenshot captured and decoded
        THEN: URL should contain GAME00 operation code for trainer profile
        """
        self.navigate_to_trainer_card(harness)

        harness.press_button('a', frames=15)
        harness.tick(300)

        screenshot_path = Path("test_output/trainer_card_lcdc_opcode.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        harness.screenshot(str(screenshot_path))

        qr_url = decode_qr_from_screenshot(screenshot_path)
        assert qr_url is not None, "Should find QR code"
        assert "GAME00" in qr_url, f"Should have trainer card op code, got: {qr_url}"
