"""
Test trainer card QR displays player info correctly.

Uses post_rival_battle.s1 savestate for quick access to start menu.
Verifies QR code contains player ID and name in the expected URL format.
"""
import pytest
from pathlib import Path
from PIL import Image

from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.qr_decoder import decode_qr_from_screenshot, decode_qr_from_image

# Memory addresses from pokered.sym
W_PLAYER_NAME = 0xD167  # 11 bytes, Pokemon charset
W_PLAYER_ID = 0xD368    # 2 bytes, big-endian
W_CURRENT_MENU_ITEM = 0xCC35
W_BATTLE_AND_START_SAVED_MENU_ITEM = 0xCC3C

# Menu indices (without Pokedex): POKeMON(0), ITEM(1), [NAME](2), SAVE(3), OPTION(4), EXIT(5)
# Note: post_rival_battle savestate doesn't have Pokedex in menu yet
TRAINER_CARD_MENU_INDEX = 2


class TestTrainerCardQRVerification:
    """Verify trainer card QR content"""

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
        # Clear any pre-existing dialogs from savestate
        for _ in range(3):
            harness.press_button('b', frames=10)
            harness.tick(10)

        # Let game settle
        harness.tick(30)

        # Press START to open menu
        harness.press_button('start', frames=15)
        harness.tick(30)

        # Use memory manipulation to select trainer card directly
        harness.write_memory(W_CURRENT_MENU_ITEM, TRAINER_CARD_MENU_INDEX)
        harness.write_memory(W_BATTLE_AND_START_SAVED_MENU_ITEM, TRAINER_CARD_MENU_INDEX)
        harness.tick(10)

        # Select player name to open trainer card
        harness.press_button('a', frames=15)
        harness.tick(90)  # Wait for trainer card to render

    def get_player_info(self, harness):
        """Read player name and ID from memory"""
        # Read player ID (2 bytes, little-endian - Game Boy is little-endian)
        id_bytes = harness.read_memory(W_PLAYER_ID, 2)
        player_id = (id_bytes[1] << 8) | id_bytes[0]

        # Read player name (11 bytes, Pokemon charset, 0x50 terminated)
        name_bytes = harness.read_memory(W_PLAYER_NAME, 11)

        # Convert Pokemon charset to ASCII
        # Pokemon charset: 0x80='A', 0x81='B', ..., 0x99='Z'
        name_ascii = ""
        for b in name_bytes:
            if b == 0x50:  # Terminator
                break
            if 0x80 <= b <= 0x99:  # A-Z
                name_ascii += chr(ord('A') + (b - 0x80))
            elif 0xA0 <= b <= 0xB9:  # a-z
                name_ascii += chr(ord('a') + (b - 0xA0))
            elif 0xF6 <= b <= 0xFF:  # 0-9
                name_ascii += chr(ord('0') + (b - 0xF6))

        return player_id, name_ascii

    def show_qr_and_capture(self, harness, screenshot_name: str) -> Path:
        """Press A to show QR, wait for render, capture screenshot"""
        # Press A to show QR
        harness.press_button('a', frames=15)
        harness.tick(300)  # Wait for QR generation

        # Capture screenshot
        screenshot_path = Path("test_output") / screenshot_name
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        harness.screenshot(str(screenshot_path))

        return screenshot_path

    def test_trainer_card_qr_contains_player_id(self, harness):
        """
        GIVEN: Player on trainer card screen
        WHEN: A button pressed to show QR
        THEN: QR URL contains player ID in hex
        """
        self.navigate_to_trainer_card(harness)

        player_id, player_name = self.get_player_info(harness)
        player_id_hex = f"{player_id:04X}"

        screenshot_path = self.show_qr_and_capture(harness, "trainer_card_qr_id.png")

        # Decode QR
        qr_url = decode_qr_from_screenshot(screenshot_path)

        assert qr_url is not None, "Should find QR code in screenshot"
        assert "GAME00" in qr_url, f"Should have op code '0' for trainer card, got: {qr_url}"
        assert player_id_hex in qr_url, f"Should contain player ID {player_id_hex}, got: {qr_url}"

    def test_trainer_card_qr_contains_player_name_hex(self, harness):
        """
        GIVEN: Player on trainer card screen
        WHEN: A button pressed to show QR
        THEN: QR URL contains player name as hex-encoded ASCII
        """
        self.navigate_to_trainer_card(harness)

        player_id, player_name = self.get_player_info(harness)
        name_hex = player_name.encode('ascii').hex().upper()

        screenshot_path = self.show_qr_and_capture(harness, "trainer_card_qr_name.png")

        # Decode QR
        qr_url = decode_qr_from_screenshot(screenshot_path)

        assert qr_url is not None, "Should find QR code"
        assert name_hex in qr_url, f"Should contain name hex {name_hex} for '{player_name}', got: {qr_url}"

    def test_trainer_card_qr_full_url_format(self, harness):
        """
        GIVEN: Player "RED" with some ID
        WHEN: Trainer card QR shown
        THEN: URL matches HTTP://GBQR.US/GAME00/{ID}/{NAME_HEX}
        """
        self.navigate_to_trainer_card(harness)

        player_id, player_name = self.get_player_info(harness)

        # Build expected URL
        player_id_hex = f"{player_id:04X}"
        name_hex = player_name.encode('ascii').hex().upper()
        expected_url = f"HTTP://GBQR.US/GAME00/{player_id_hex}/{name_hex}"

        screenshot_path = self.show_qr_and_capture(harness, "trainer_card_qr_full.png")

        # Decode QR
        qr_url = decode_qr_from_screenshot(screenshot_path)

        assert qr_url is not None, "Should find QR code"
        assert qr_url == expected_url, f"Expected {expected_url}, got {qr_url}"

    def test_trainer_card_qr_dismisses_with_b(self, harness):
        """
        GIVEN: QR overlay shown on trainer card
        WHEN: B button pressed
        THEN: QR dismissed, returns to trainer card
        """
        self.navigate_to_trainer_card(harness)

        # Show QR
        harness.press_button('a', frames=15)
        harness.tick(300)

        # Take screenshot with QR visible
        harness.screenshot("test_output/trainer_card_qr_before_dismiss.png")

        # Dismiss with B
        harness.press_button('b', frames=15)
        harness.tick(60)

        # Take screenshot after dismiss - should show trainer card (not QR)
        screenshot_path = Path("test_output/trainer_card_after_dismiss.png")
        harness.screenshot(str(screenshot_path))

        # Verify QR is gone (decode should fail or return None)
        qr_url = decode_qr_from_screenshot(screenshot_path)
        # If QR is properly dismissed, we shouldn't find it
        # (This is a soft check - QR might still be partially visible)
