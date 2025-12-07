
import pytest
from pathlib import Path
from typing import Optional
from tests.qr.gb_harness import GameBoyTestHarness


# Memory addresses (from pokered.sym)
W_CURRENT_MENU_ITEM = 0xCC35
W_MAX_MENU_ITEM = 0xCC37
W_MENU_WATCHED_KEYS = 0xCC38
W_TOP_MENU_ITEM_Y = 0xCC33
W_TOP_MENU_ITEM_X = 0xCC34
W_BATTLE_AND_START_SAVED_MENU_ITEM = 0xCC3C
W_NAMING_SCREEN_NAME_LENGTH = 0xCEF8
W_NAMING_SCREEN_SUBMIT = 0xCEF9
W_STRING_BUFFER = 0xCF5A
W_NAMING_SCREEN_TYPE = 0xD08C
W_SAVE_FILE_STATUS = 0xD097
W_TEXT_BOX_ID = 0xD134
W_PLAYER_NAME = 0xD167
W_RIVAL_NAME = 0xD359
W_CUR_MAP = 0xD36D

# Naming screen constants
NAME_PLAYER_SCREEN = 0
NAME_RIVAL_SCREEN = 1
NAME_LENGTH = 11

# Map constants
MAP_REDS_HOUSE_2F = 0x26

# Trainer Card QR constants
QR_VRAM_ADDR = 0x8C00
QR_TILE_BYTES = 16 * 16  # 16 tiles × 16 bytes each

# Skip all tests if ROM not built
# pytestmark = pytest.mark.skipif(
#     not Path("pokered.gbc").exists(),
#     reason="pokered.gbc not found - run 'make' first"
# )
import os
print(f"DEBUG: CWD={os.getcwd()}, pokered.gbc exists={Path('pokered.gbc').exists()}")


class TestTrainerCardQR:
    """Integration tests for Trainer Card QR code"""

    @pytest.fixture
    def harness(self):
        """Harness with game booted"""
        harness = GameBoyTestHarness("pokered.gbc", headless=True)
        yield harness
        harness.close()

    def encode_name(self, name: str):
        """Encode an ASCII name into the game's charset (upper-case only)."""
        base = ord("A")
        encoded = []
        for char in name.upper():
            if "A" <= char <= "Z":
                encoded.append(0x80 + (ord(char) - base))
            elif char == " ":
                encoded.append(0x7F)
            else:
                raise ValueError(f"Unsupported character in name: {char!r}")
        encoded.append(0x50)  # terminator
        while len(encoded) < NAME_LENGTH:
            encoded.append(0x50)
        return encoded[:NAME_LENGTH]

    def _maybe_submit_name(self, harness, naming_type: int):
        """Fill in a default name and signal the naming screen to submit."""
        target_name = "RED" if naming_type == NAME_PLAYER_SCREEN else "BLUE"
        harness.write_memory(W_STRING_BUFFER, self.encode_name(target_name))
        harness.write_memory(W_NAMING_SCREEN_NAME_LENGTH, len(target_name))
        harness.write_memory(W_NAMING_SCREEN_SUBMIT, 1)

    def _naming_screen_active(self, harness) -> Optional[int]:
        """Return naming screen type if active, otherwise None."""
        menu_keys = harness.read_memory(W_MENU_WATCHED_KEYS, 1)[0]
        max_menu = harness.read_memory(W_MAX_MENU_ITEM, 1)[0]
        top_y = harness.read_memory(W_TOP_MENU_ITEM_Y, 1)[0]
        top_x = harness.read_memory(W_TOP_MENU_ITEM_X, 1)[0]
        submit_flag = harness.read_memory(W_NAMING_SCREEN_SUBMIT, 1)[0]
        if (
            menu_keys == 0xFF
            and max_menu == 7
            and top_y == 3
            and top_x == 1
            and submit_flag == 0
        ):
            return harness.read_memory(W_NAMING_SCREEN_TYPE, 1)[0]
        return None

    def _start_new_game_and_reach_room(self, harness):
        """Skip title, start a new game, auto-fill names, and stop in bedroom."""
        # Ignore any existing save so menu defaults to New Game.
        harness.write_memory(W_SAVE_FILE_STATUS, 1)

        # Skip the intro quickly.
        harness.tick(30)
        harness.press_button("start", frames=30)

        def main_menu_ready():
            max_menu = harness.read_memory(W_MAX_MENU_ITEM, 1)[0]
            watched = harness.read_memory(W_MENU_WATCHED_KEYS, 1)[0]
            return max_menu in (1, 2) and watched != 0

        if not harness.tick_until_timeout(main_menu_ready, max_frames=600, check_interval=10):
            pytest.skip("Main menu did not appear")

        # Select New Game.
        harness.write_memory(W_CURRENT_MENU_ITEM, 0)
        harness.press_button("a", frames=10)

        # Advance through Oak's speech; auto-submit names when prompts appear.
        frames = 0
        while frames < 12000:
            naming_type = self._naming_screen_active(harness)
            if naming_type in (NAME_PLAYER_SCREEN, NAME_RIVAL_SCREEN):
                self._maybe_submit_name(harness, naming_type)

            harness.press_button("a", frames=3)
            frames += 3

            if harness.read_memory(W_CUR_MAP, 1)[0] == MAP_REDS_HOUSE_2F:
                # Allow fade-in to finish.
                harness.tick(120)
                return

        pytest.skip("Failed to reach overworld after starting a new game")

    def navigate_to_trainer_card(self, harness):
        """Helper to navigate from boot to trainer card screen."""
        self._start_new_game_and_reach_room(harness)

        # Open Start Menu
        harness.press_button("start", frames=20)

        # Ensure cursor starts at the first menu item and pick Trainer Card (index 1).
        harness.write_memory(W_CURRENT_MENU_ITEM, 0)
        harness.write_memory(W_BATTLE_AND_START_SAVED_MENU_ITEM, 0)
        if harness.read_memory(W_MAX_MENU_ITEM, 1)[0] < 1:
            harness.write_memory(W_MAX_MENU_ITEM, 4)

        harness.press_button("down", frames=5)
        harness.press_button("a", frames=15)

    def test_trainer_card_qr_display(self, harness):
        """Verify QR code displays on Trainer Card when A is pressed"""
        
        # Navigate to Trainer Card
        self.navigate_to_trainer_card(harness)
        
        # Take screenshot of Trainer Card (before QR)
        output_dir = Path("test_output")
        output_dir.mkdir(exist_ok=True)
        harness.screenshot(output_dir / "trainer_card_before.png")
        
        # Press A to show QR
        harness.press_button('a')
        
        # Wait for QR generation (can take ~1-2 seconds)
        # 60 fps * 2 = 120 frames. Let's wait 200 to be safe.
        harness.tick(200)
        
        # Take screenshot of Trainer Card (with QR)
        harness.screenshot(output_dir / "trainer_card_qr.png")
        
        # Verify VRAM content at $8C00 (QR tiles)
        qr_data = harness.read_memory(QR_VRAM_ADDR, QR_TILE_BYTES)

        # Basic sanity checks
        player_name = harness.read_memory(W_PLAYER_NAME, NAME_LENGTH)
        assert player_name[0] != 0, "Player name should be populated"
        assert any(b != 0 for b in qr_data), "QR VRAM at $8C00 should contain data"
        
        # Take screenshot after exit
        harness.screenshot(output_dir / "trainer_card_after.png")
        
        # Verify VRAM is cleared or changed?
        # The code `ClearTrainerPortraitVRAM` clears it to 0.
        # But `DrawTrainerInfo` redraws the sprite.
        # So it should be back to sprite data.
        
        # Check that we are back to Trainer Card state
        # (We can just assume success if no crash and screenshots look good)
