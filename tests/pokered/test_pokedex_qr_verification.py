"""
Test Pokédex QR overlay displays Pokémon info correctly.

These tests verify that QR codes shown in the Pokédex data screen decode
to the expected URL format: HTTP://GBQR.US/GAME08/{PLAYER_ID}/{MON_ID}

IMPORTANT: Requires a savestate where the player has obtained the Pokédex
(after delivering Oak's Parcel). The post_rival_battle.s1 savestate does NOT
have the Pokédex yet - it needs a savestate from later in the game.
"""
import pytest
from pathlib import Path

from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.qr_decoder import decode_qr_from_image

# Memory addresses from pokered.sym
W_PLAYER_ID = 0xD368    # 2 bytes, big-endian
W_EVENT_FLAGS = 0xD756  # Event flags array
# EVENT_GOT_POKEDEX = 20, so byte offset = 20/8 = 2, bit = 20%8 = 4
EVENT_GOT_POKEDEX_BYTE = W_EVENT_FLAGS + 2  # 0xD758
EVENT_GOT_POKEDEX_BIT = 4


class TestPokedexQRVerification:
    """Verify Pokédex QR content"""

    ROM_PATH = Path("pokered.gbc")
    # Try multiple possible savestates
    SAVESTATE_CANDIDATES = [
        Path("tests/pokered/savestates/has_pokedex.s1"),      # Preferred
        Path("tests/pokered/savestates/post_parcel.s1"),      # Alternative
        Path("tests/pokered/savestates/post_rival_battle.s1"), # May not have Pokédex
    ]

    def find_savestate_with_pokedex(self):
        """Find a savestate where player has the Pokédex"""
        for path in self.SAVESTATE_CANDIDATES:
            if path.exists():
                return path
        return None

    @pytest.fixture
    def harness(self):
        """Load ROM with a savestate that has the Pokédex"""
        if not self.ROM_PATH.exists():
            pytest.skip(f"ROM not found: {self.ROM_PATH} - run 'make' first")

        savestate_path = self.find_savestate_with_pokedex()
        if savestate_path is None:
            pytest.skip("No savestate found. Create tests/pokered/savestates/has_pokedex.s1")

        h = GameBoyTestHarness(str(self.ROM_PATH), headless=True)
        h.load_state(str(savestate_path))

        # Check if player actually has the Pokédex
        event_byte = h.read_memory(EVENT_GOT_POKEDEX_BYTE, 1)[0]
        has_pokedex = bool(event_byte & (1 << EVENT_GOT_POKEDEX_BIT))

        if not has_pokedex:
            h.close()
            pytest.skip(
                f"Savestate {savestate_path.name} doesn't have Pokédex. "
                "Need savestate after delivering Oak's Parcel."
            )

        yield h
        h.close()

    def navigate_to_pokedex_data(self, harness, pokemon_index=0):
        """Navigate: START -> Pokédex -> select mon -> DATA"""
        # Initial stabilization
        harness.tick(30)

        # Press START to open menu
        harness.press_button('start', frames=15)
        harness.tick(30)

        # Pokédex is first option (player has it after getting starter)
        harness.press_button('a', frames=15)
        harness.tick(60)  # Wait for Pokédex to load

        # Navigate to pokemon (index 0 = first owned = Bulbasaur)
        for _ in range(pokemon_index):
            harness.press_button('down', frames=10)
            harness.tick(5)

        # Select pokemon (opens submenu: DATA, CRY, AREA, QUIT)
        harness.press_button('a', frames=15)
        harness.tick(30)

        # Select DATA (first menu option, already selected)
        harness.press_button('a', frames=15)
        harness.tick(60)  # Wait for data screen to render

    def get_player_id(self, harness):
        """Read player ID from memory (2 bytes, big-endian)"""
        id_bytes = harness.read_memory(W_PLAYER_ID, 2)
        return (id_bytes[0] << 8) | id_bytes[1]

    def show_qr_overlay(self, harness):
        """Press A to show QR overlay on data screen"""
        harness.press_button('a', frames=15)
        harness.tick(300)  # Wait for QR generation (~300 frames)

    def test_pokedex_qr_contains_pokemon_id(self, harness):
        """
        GIVEN: Viewing Bulbasaur's data screen
        WHEN: A button pressed to show QR overlay
        THEN: QR URL contains Pokemon ID (01 for Bulbasaur)
        """
        self.navigate_to_pokedex_data(harness, pokemon_index=0)
        self.show_qr_overlay(harness)

        # Capture and decode
        screenshot_path = Path("test_output/pokedex_qr_verification.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        img = harness.screenshot(str(screenshot_path))

        qr_url = decode_qr_from_image(img)

        assert qr_url is not None, "Should find QR code in screenshot"

        # Verify contains operation 8 and Bulbasaur ID
        assert "GAME08" in qr_url, f"Should have op code '8' for Pokédex, got: {qr_url}"
        assert "/01" in qr_url or qr_url.endswith("01"), \
            f"Should contain Bulbasaur ID (01), got: {qr_url}"

    def test_pokedex_qr_contains_player_id(self, harness):
        """
        GIVEN: Viewing any Pokémon's data screen
        WHEN: A button pressed
        THEN: QR URL contains player ID
        """
        self.navigate_to_pokedex_data(harness)

        # Get player ID
        player_id = self.get_player_id(harness)
        player_id_hex = f"{player_id:04X}"

        self.show_qr_overlay(harness)

        # Capture and decode
        screenshot_path = Path("test_output/pokedex_qr_player_id.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        img = harness.screenshot(str(screenshot_path))

        qr_url = decode_qr_from_image(img)

        assert qr_url is not None, "Should find QR code"
        assert player_id_hex in qr_url, \
            f"Should contain player ID {player_id_hex}, got: {qr_url}"

    def test_pokedex_qr_full_url_format(self, harness):
        """
        GIVEN: Viewing Bulbasaur (ID 01)
        WHEN: QR overlay shown
        THEN: URL matches HTTP://GBQR.US/GAME08/{PLAYER_ID}/01
        """
        self.navigate_to_pokedex_data(harness)

        # Get player ID
        player_id = self.get_player_id(harness)
        player_id_hex = f"{player_id:04X}"

        expected_url = f"HTTP://GBQR.US/GAME08/{player_id_hex}/01"

        self.show_qr_overlay(harness)

        # Capture and decode
        screenshot_path = Path("test_output/pokedex_qr_full_url.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        img = harness.screenshot(str(screenshot_path))

        qr_url = decode_qr_from_image(img)

        assert qr_url is not None, "Should find QR code"
        assert qr_url == expected_url, f"Expected {expected_url}, got {qr_url}"

    def test_pokedex_qr_dismisses_with_b(self, harness):
        """
        GIVEN: QR overlay shown on data screen
        WHEN: B button pressed
        THEN: QR dismissed, returns to data screen
        """
        self.navigate_to_pokedex_data(harness)
        self.show_qr_overlay(harness)

        # Verify QR is showing
        img_with_qr = harness.screenshot()
        qr_before = decode_qr_from_image(img_with_qr)
        assert qr_before is not None, "QR should be visible before dismissing"

        # Dismiss with B
        harness.press_button('b', frames=15)
        harness.tick(60)

        # Take screenshot - should show data screen again (not QR)
        screenshot_path = Path("test_output/pokedex_after_qr_dismiss.png")
        img = harness.screenshot(str(screenshot_path))

        # Verify QR is gone (decode should fail or return different data)
        qr_after = decode_qr_from_image(img)

        # If QR still decodes to same URL, it wasn't dismissed
        assert qr_after is None or qr_after != qr_before, \
            "QR should be dismissed after pressing B"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
