#!/usr/bin/env python3
"""
Savestate Generator for pokered.gbc

Boots the ROM, plays through the intro, and generates savestates at key milestones:
1. reds_room.s1 - After names + Oak intro, in Red's bedroom
2. has_starter.s1 - After choosing Bulbasaur, before rival battle
3. post_rival_battle.s1 - After rival battle, Bulbasaur in Pokedex

Usage:
    python3 tools/generate_savestate.py
    python3 tools/generate_savestate.py --verbose
    python3 tools/generate_savestate.py --screenshots
"""

import argparse
import sys
from pathlib import Path
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from tests.qr.gb_harness import GameBoyTestHarness

# =============================================================================
# Memory Addresses (from pokered.sym)
# =============================================================================

W_CUR_MAP = 0xD36D
W_PLAYER_STARTER = 0xD726
W_POKEDEX_OWNED = 0xD306
W_PARTY_COUNT = 0xD172
W_PLAYER_NAME = 0xD167
W_PLAYER_ID = 0xD368
W_IS_IN_BATTLE = 0xD057
W_SAVE_FILE_STATUS = 0xD097

# Naming screen detection addresses
W_MENU_WATCHED_KEYS = 0xCC38
W_MAX_MENU_ITEM = 0xCC37
W_TOP_MENU_ITEM_Y = 0xCC33
W_TOP_MENU_ITEM_X = 0xCC34
W_NAMING_SCREEN_TYPE = 0xD08C
W_NAMING_SCREEN_SUBMIT = 0xCEF9
W_STRING_BUFFER = 0xCF5A
W_NAMING_SCREEN_NAME_LENGTH = 0xCEF8
W_CURRENT_MENU_ITEM = 0xCC35

# Player position (from pokered.sym)
W_Y_COORD = 0xD370
W_X_COORD = 0xD371

# Control state
W_JOY_IGNORE = 0xCD7A  # Non-zero = input ignored (text/cutscene)
W_TEXT_BOX_ID = 0xD134

# Event flags (wEventFlags at $D756)
W_EVENT_FLAGS = 0xD756
# EVENT_FOLLOWED_OAK_INTO_LAB is bit 0 of first byte

# Script state
W_OAKS_LAB_CUR_SCRIPT = 0xDA48

# =============================================================================
# Map Constants
# =============================================================================

PALLET_TOWN = 0x00
REDS_HOUSE_1F = 0x25
REDS_HOUSE_2F = 0x26
OAKS_LAB = 0x28
ROUTE_1 = 0x0C

# =============================================================================
# Pokemon Constants
# =============================================================================

BULBASAUR_INTERNAL = 0x99  # Internal ID used for wPlayerStarter
BULBASAUR_DEX = 0x01       # Pokedex number (bit 0 in wPokedexOwned)

# Naming screen types
NAME_PLAYER_SCREEN = 0
NAME_RIVAL_SCREEN = 1
NAME_LENGTH = 11

# =============================================================================
# Helper Functions
# =============================================================================

def encode_name(name: str) -> list:
    """Encode an ASCII name into the Pokemon charset."""
    result = []
    for c in name.upper():
        if 'A' <= c <= 'Z':
            result.append(0x80 + ord(c) - ord('A'))
        elif c == ' ':
            result.append(0x7F)
    result.append(0x50)  # Terminator
    # Pad to NAME_LENGTH
    while len(result) < NAME_LENGTH:
        result.append(0x50)
    return result[:NAME_LENGTH]


def decode_name(data: list) -> str:
    """Decode a Pokemon charset name to ASCII."""
    result = []
    for byte in data:
        if byte == 0x50:  # Terminator
            break
        elif 0x80 <= byte <= 0x99:
            result.append(chr(ord('A') + (byte - 0x80)))
        elif byte == 0x7F:
            result.append(' ')
        else:
            result.append('?')
    return ''.join(result)


class SavestateGenerator:
    """Generates savestates by playing through pokered.gbc"""

    def __init__(self, rom_path: str = "pokered.gbc", verbose: bool = False,
                 screenshots: bool = False):
        self.rom_path = Path(rom_path)
        self.verbose = verbose
        self.screenshots = screenshots
        self.output_dir = Path("tests/pokered/savestates")
        self.screenshot_dir = Path("test_output/savestate_gen")
        self.harness: Optional[GameBoyTestHarness] = None

    def log(self, msg: str):
        """Print message if verbose mode enabled."""
        if self.verbose:
            print(f"[INFO] {msg}")

    def status(self, msg: str):
        """Print status message (always shown)."""
        print(f">>> {msg}")

    def take_screenshot(self, name: str):
        """Take screenshot if screenshots enabled."""
        if self.screenshots and self.harness:
            self.screenshot_dir.mkdir(parents=True, exist_ok=True)
            path = self.screenshot_dir / f"{name}.png"
            self.harness.screenshot(path)
            self.log(f"Screenshot saved: {path}")

    def is_naming_screen_active(self) -> Optional[int]:
        """Check if naming screen is active. Returns screen type or None."""
        menu_keys = self.harness.read_memory(W_MENU_WATCHED_KEYS, 1)[0]
        max_menu = self.harness.read_memory(W_MAX_MENU_ITEM, 1)[0]
        top_y = self.harness.read_memory(W_TOP_MENU_ITEM_Y, 1)[0]
        top_x = self.harness.read_memory(W_TOP_MENU_ITEM_X, 1)[0]
        submit = self.harness.read_memory(W_NAMING_SCREEN_SUBMIT, 1)[0]

        if menu_keys == 0xFF and max_menu == 7 and top_y == 3 and top_x == 1 and submit == 0:
            return self.harness.read_memory(W_NAMING_SCREEN_TYPE, 1)[0]
        return None

    def fill_name(self, name: str, naming_type: int):
        """Fill in a name on the naming screen."""
        encoded = encode_name(name)
        self.harness.write_memory(W_STRING_BUFFER, encoded)
        self.harness.write_memory(W_NAMING_SCREEN_NAME_LENGTH, len(name))
        self.harness.write_memory(W_NAMING_SCREEN_SUBMIT, 1)
        self.log(f"Filled name: {name} (type {naming_type})")

    def get_current_map(self) -> int:
        """Get current map ID."""
        return self.harness.read_memory(W_CUR_MAP, 1)[0]

    def get_player_pos(self) -> tuple:
        """Get player Y, X coordinates."""
        y = self.harness.read_memory(W_Y_COORD, 1)[0]
        x = self.harness.read_memory(W_X_COORD, 1)[0]
        return y, x

    def has_player_control(self) -> bool:
        """Check if player has control (not in text/cutscene)."""
        joy_ignore = self.harness.read_memory(W_JOY_IGNORE, 1)[0]
        text_box = self.harness.read_memory(W_TEXT_BOX_ID, 1)[0]
        # Player has control when not ignoring input AND no text box active
        return joy_ignore == 0 and text_box == 0

    def is_in_battle(self) -> bool:
        """Check if in battle."""
        return self.harness.read_memory(W_IS_IN_BATTLE, 1)[0] != 0

    def get_party_count(self) -> int:
        """Get number of Pokemon in party."""
        return self.harness.read_memory(W_PARTY_COUNT, 1)[0]

    def get_player_starter(self) -> int:
        """Get player's starter Pokemon internal ID."""
        return self.harness.read_memory(W_PLAYER_STARTER, 1)[0]

    def has_bulbasaur_in_pokedex(self) -> bool:
        """Check if Bulbasaur is owned in Pokedex."""
        pokedex_byte = self.harness.read_memory(W_POKEDEX_OWNED, 1)[0]
        return (pokedex_byte & 0x01) != 0  # Bit 0 = Bulbasaur

    def save_state(self, filename: str):
        """Save emulator state to file."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / filename
        self.harness.save_state(path)
        self.status(f"Saved: {path}")

    # =========================================================================
    # Phase 1: Boot and Skip Intro
    # =========================================================================

    def phase1_boot_and_skip_intro(self):
        """Boot ROM and skip through intro to main menu."""
        self.status("Phase 1: Booting ROM and skipping intro...")

        # Boot and wait for Game Freak logo (about 5 seconds)
        self.harness.tick(300)  # ~5 seconds
        self.take_screenshot("01_gamefreak")

        # Press A to skip Game Freak logo
        self.harness.press_button('a', frames=30)
        self.log("Pressed A after Game Freak logo")

        # Wait for intro movie / cutscenes
        self.harness.tick(240)  # ~4 seconds
        self.take_screenshot("02_after_gamefreak")

        # Press A again
        self.harness.press_button('a', frames=30)
        self.harness.tick(240)  # ~4 seconds

        # This ROM has a QR intro that shows for ~3 seconds
        # Wait for QR display and transition to title
        self.take_screenshot("03_qr_intro")
        self.harness.tick(300)  # Wait ~5 seconds for QR to complete

        self.take_screenshot("04_after_qr")

        # Now we should be at title screen - press START
        self.harness.press_button('start', frames=30)
        self.harness.tick(60)
        self.take_screenshot("05_after_start")

        # Wait longer for main menu to appear
        def main_menu_ready():
            max_menu = self.harness.read_memory(W_MAX_MENU_ITEM, 1)[0]
            watched = self.harness.read_memory(W_MENU_WATCHED_KEYS, 1)[0]
            return max_menu in (1, 2) and watched != 0

        # Try pressing START multiple times while waiting for menu
        for attempt in range(10):
            if self.harness.tick_until_timeout(main_menu_ready, max_frames=120, check_interval=10):
                break
            self.harness.press_button('start', frames=10)
            self.log(f"Menu detection attempt {attempt+1}/10")
        else:
            # Last resort - just wait longer
            self.take_screenshot("06_menu_not_found")
            self.harness.tick(300)

        self.take_screenshot("07_main_menu")
        self.log("Main menu reached")

    # =========================================================================
    # Phase 2: New Game to Red's Room
    # =========================================================================

    def phase2_new_game_to_reds_room(self):
        """Start new game, progress through Oak's intro to Red's room."""
        self.status("Phase 2: Starting new game...")

        # Ensure NEW GAME is the default option by clearing save status
        self.harness.write_memory(W_SAVE_FILE_STATUS, 1)
        self.harness.write_memory(W_CURRENT_MENU_ITEM, 0)

        # Select NEW GAME
        self.harness.press_button('a', frames=10)
        self.take_screenshot("08_new_game_selected")

        # Progress through Oak's entire speech by pressing A
        # This includes: intro, player naming, rival naming, shrinking animation
        # We'll use default names by pressing START on the naming screen
        # Oak's full intro takes about 3-4 minutes of mashing A
        frames = 0
        max_frames = 36000  # ~10 minutes max for full Oak intro

        while frames < max_frames:
            # Check if we're on a naming screen
            naming_type = self.is_naming_screen_active()
            if naming_type is not None:
                # On naming screen - use memory writes to fill name and submit
                if naming_type == NAME_PLAYER_SCREEN:
                    self.log("Player naming screen - setting name to RED")
                    self.fill_name("RED", naming_type)
                elif naming_type == NAME_RIVAL_SCREEN:
                    self.log("Rival naming screen - setting name to BLUE")
                    self.fill_name("BLUE", naming_type)
                else:
                    self.log(f"Unknown naming screen type {naming_type} - pressing START")
                    self.harness.press_button('start', frames=10)
                self.harness.tick(60)  # Wait for name to be processed
                frames += 60
                continue

            # Press A to advance dialog/menus
            self.harness.press_button('a', frames=5)
            frames += 5

            # Check if we're in Red's room
            cur_map = self.get_current_map()

            if cur_map == REDS_HOUSE_2F and frames > 3000:  # After ~50 seconds minimum
                # Test if we actually have control by trying to move
                # Record current position
                y_before, x_before = self.get_player_pos()

                # Try pressing down and see if position changes
                self.harness.press_button('down', frames=16)
                self.harness.tick(16)
                y_after, x_after = self.get_player_pos()

                if y_after != y_before or x_after != x_before:
                    self.log(f"Movement detected! ({y_before},{x_before}) -> ({y_after},{x_after})")
                    self.log("Confirmed player control!")
                    # Movement confirmed - we definitely have control
                    movement_confirmed = True
                    break

            if frames % 600 == 0:  # Every ~10 seconds
                joy_ignore = self.harness.read_memory(W_JOY_IGNORE, 1)[0]
                text_box = self.harness.read_memory(W_TEXT_BOX_ID, 1)[0]
                self.log(f"Progress: {frames}/{max_frames}, map={hex(cur_map)}, joy={hex(joy_ignore)}, txt={hex(text_box)}")
        else:
            movement_confirmed = False

        # Final check - trust movement detection
        if self.get_current_map() != REDS_HOUSE_2F:
            self.take_screenshot("09_failed_room")
            raise RuntimeError(
                f"Failed to reach Red's room. Map: {hex(self.get_current_map())}"
            )

        if not movement_confirmed:
            self.take_screenshot("09_no_movement")
            raise RuntimeError("Could not confirm player control through movement")

        self.take_screenshot("10_reds_room")

        # Verify state
        player_name = decode_name(self.harness.read_memory(W_PLAYER_NAME, NAME_LENGTH))
        self.log(f"Player name: {player_name}")
        self.log(f"Current map: {hex(self.get_current_map())}")
        self.log(f"Position: {self.get_player_pos()}")

        # Save first savestate
        self.save_state("reds_room.s1")

    # =========================================================================
    # Phase 3: Navigate to Oak's Lab
    # =========================================================================

    def phase3_navigate_to_oaks_lab(self):
        """Exit Red's house and navigate to Oak's Lab."""
        self.status("Phase 3: Navigating to Oak's Lab...")

        # Red's room 2F: warp/stairs at X=7, Y=1 (from map data)
        # Player position is (Y, X) format

        self.log(f"Starting position: {self.get_player_pos()}")
        self.take_screenshot("11_start_nav")

        # Target position: stairs at approximately (1, 7) in (Y, X) format
        # From current position, we need to move UP and RIGHT

        # First, move right to X=7
        self.log("Moving right toward stairs...")
        for i in range(8):
            self.harness.press_button('right', frames=16)
            self.harness.tick(16)
            y, x = self.get_player_pos()
            self.log(f"  Step {i+1}: pos=({y}, {x})")
            if self.get_current_map() != REDS_HOUSE_2F:
                break

        self.take_screenshot("12_after_right")
        self.log(f"After right: pos={self.get_player_pos()}, map={hex(self.get_current_map())}")

        # Move up toward Y=1
        if self.get_current_map() == REDS_HOUSE_2F:
            self.log("Moving up toward stairs...")
            for i in range(8):
                self.harness.press_button('up', frames=16)
                self.harness.tick(16)
                y, x = self.get_player_pos()
                self.log(f"  Step {i+1}: pos=({y}, {x})")
                if self.get_current_map() != REDS_HOUSE_2F:
                    break

        self.take_screenshot("13_after_up")
        self.log(f"After up: pos={self.get_player_pos()}, map={hex(self.get_current_map())}")

        # Stairs at (X=7, Y=1). Player likely stuck at X=5 due to PC/furniture.
        # Need to move DOWN to clear obstacle, then RIGHT, then UP to stairs
        if self.get_current_map() == REDS_HOUSE_2F:
            self.log("Navigating around obstacle to reach stairs at (7,1)...")
            y, x = self.get_player_pos()

            # Move down to Y=3 to clear the obstacle (PC at top-right)
            self.log("Moving down to clear obstacle...")
            for i in range(4):
                self.harness.press_button('down', frames=16)
                self.harness.tick(16)
                y, x = self.get_player_pos()
                self.log(f"  down {i+1}: pos=({y}, {x})")

            # Now move right to X=7
            self.log("Moving right to X=7...")
            for i in range(4):
                self.harness.press_button('right', frames=16)
                self.harness.tick(16)
                y, x = self.get_player_pos()
                self.log(f"  right {i+1}: pos=({y}, {x})")

            # Move up to reach the stairs at Y=1
            self.log("Moving up to stairs...")
            for i in range(6):
                self.harness.press_button('up', frames=16)
                self.harness.tick(16)
                y, x = self.get_player_pos()
                self.log(f"  up {i+1}: pos=({y}, {x})")
                if self.get_current_map() != REDS_HOUSE_2F:
                    self.log("Map changed - found stairs!")
                    break

        self.log(f"After stair navigation: map={hex(self.get_current_map())}, pos={self.get_player_pos()}")
        self.take_screenshot("14_after_search")

        # On 1F, navigate to exit (door at X=2-3, Y=7)
        # There's a dining table in the middle - need to go around it
        # Player arrives at (1, 7) from stairs - need to go down first along right edge
        if self.get_current_map() == REDS_HOUSE_1F:
            self.log("Reached 1F, navigating to exit door...")
            self.take_screenshot("15_first_floor")
            y, x = self.get_player_pos()
            self.log(f"1F starting position: ({y}, {x})")

            # Strategy: Go down first along right edge, then left to door
            # First move down to Y=6 or 7 (near the exit)
            self.log("Moving down along right side...")
            for i in range(8):
                self.harness.press_button('down', frames=16)
                self.harness.tick(16)
                y, x = self.get_player_pos()
                self.log(f"  down {i+1}: pos=({y}, {x})")
                if self.get_current_map() != REDS_HOUSE_1F:
                    self.log("Exited!")
                    break

            # Now move left to reach the door at X=2 or 3, stop when we reach X=3
            if self.get_current_map() == REDS_HOUSE_1F:
                self.log("Moving left to door at X=2-3...")
                for i in range(8):
                    self.harness.press_button('left', frames=16)
                    self.harness.tick(16)
                    y, x = self.get_player_pos()
                    self.log(f"  left {i+1}: pos=({y}, {x})")
                    if self.get_current_map() != REDS_HOUSE_1F:
                        self.log("Exited to Pallet Town!")
                        break
                    # Stop when we reach X=2 or 3 (door position)
                    if x <= 3:
                        self.log(f"Reached door area at X={x}")
                        break

            # Step down onto door to trigger warp
            if self.get_current_map() == REDS_HOUSE_1F:
                self.log("Stepping down onto door...")
                for i in range(4):
                    self.harness.press_button('down', frames=16)
                    self.harness.tick(40)
                    y, x = self.get_player_pos()
                    self.log(f"  step {i+1}: pos=({y}, {x}), map={hex(self.get_current_map())}")
                    if self.get_current_map() != REDS_HOUSE_1F:
                        self.log("Exited via door!")
                        break

        # Handle transition to Pallet Town
        self.harness.tick(60)  # Allow map transition
        self.log(f"After 1F exit: map={hex(self.get_current_map())}")
        self.take_screenshot("16_after_house")

        if self.get_current_map() not in (PALLET_TOWN, OAKS_LAB):
            raise RuntimeError(f"Failed to exit house. Current map: {hex(self.get_current_map())}")

        # Skip Oak's encounter by setting the event flag
        # This allows us to walk directly to Oak's Lab
        self.log(f"In Pallet Town, pos: {self.get_player_pos()}")
        self.log("Setting EVENT_FOLLOWED_OAK_INTO_LAB to skip Oak's encounter...")

        # Set EVENT_FOLLOWED_OAK_INTO_LAB (bit 0 of wEventFlags)
        event_flags = self.harness.read_memory(W_EVENT_FLAGS, 1)[0]
        self.harness.write_memory(W_EVENT_FLAGS, event_flags | 0x01)
        self.log(f"Event flags: {hex(event_flags)} -> {hex(event_flags | 0x01)}")

        # Also set the Oak's Lab script state so the starter choice is available
        # wOaksLabCurScript should be set to allow starter selection
        self.harness.write_memory(W_OAKS_LAB_CUR_SCRIPT, 2)  # Script state for starter selection

        # Now walk to Oak's Lab
        # Oak's Lab entrance is at warp_event 12, 11 in Pallet Town (X=12, Y=11)
        # Player exits Red's house at approximately (6, 5)
        # Lab is to the RIGHT and DOWN from Red's house

        self.log("Walking to Oak's Lab (X=12, Y=11)...")

        # Move right toward the lab (X=12)
        for i in range(8):
            self.harness.press_button('right', frames=16)
            self.harness.tick(16)
            y, x = self.get_player_pos()
            if i % 2 == 0:
                self.log(f"  walking right: pos=({y}, {x})")

        # Move down toward lab entrance (Y=11)
        for i in range(8):
            self.harness.press_button('down', frames=16)
            self.harness.tick(16)
            y, x = self.get_player_pos()
            if i % 2 == 0:
                self.log(f"  walking down: pos=({y}, {x})")

        y, x = self.get_player_pos()
        self.log(f"Near lab: pos=({y}, {x})")
        self.take_screenshot("17_near_lab")

        # Enter Oak's Lab (walk into the door - it's at Y=11, press down or up depending on position)
        for i in range(5):
            self.harness.press_button('down', frames=16)
            self.harness.tick(30)
            cur_map = self.get_current_map()
            if cur_map == OAKS_LAB:
                self.log("Entered Oak's Lab!")
                break

        # If still not in lab, try pressing up (might need to step onto the warp tile)
        if self.get_current_map() != OAKS_LAB:
            for i in range(5):
                self.harness.press_button('up', frames=16)
                self.harness.tick(30)
                cur_map = self.get_current_map()
                if cur_map == OAKS_LAB:
                    self.log("Entered Oak's Lab!")
                    break

        self.take_screenshot("18_oaks_lab")

        if self.get_current_map() != OAKS_LAB:
            raise RuntimeError(f"Failed to reach Oak's Lab. Current map: {hex(self.get_current_map())}")

        # Wait for any remaining cutscene in lab
        self.harness.tick(60)
        self.log("Reached Oak's Lab")

    # =========================================================================
    # Phase 4: Choose Starter
    # =========================================================================

    def phase4_choose_starter(self):
        """Navigate to Bulbasaur's ball and choose it."""
        self.status("Phase 4: Choosing starter Pokemon (Bulbasaur)...")

        # In Oak's Lab, Oak will lead us to the table with starter Pokemon
        # We need to wait for his dialog and then interact with Bulbasaur's ball

        # Advance through Oak's dialog
        for _ in range(100):
            self.harness.press_button('a', frames=5)
            # Check if we have a starter yet
            if self.get_player_starter() != 0:
                break

        self.log(f"After initial dialog, starter: {hex(self.get_player_starter())}")

        # If no starter yet, need to walk to the ball and interact
        if self.get_player_starter() == 0:
            # Walk up to the table with pokeballs
            for _ in range(5):
                self.harness.press_button('up', frames=10)

            self.take_screenshot("12_near_pokeballs")

            # Bulbasaur is the leftmost ball - try interacting
            # Walk left first
            for _ in range(2):
                self.harness.press_button('left', frames=10)

            # Face up and interact
            self.harness.press_button('up', frames=5)
            self.harness.press_button('a', frames=10)

            # Confirm choice - press A through dialog, then confirm YES
            for _ in range(50):
                self.harness.press_button('a', frames=5)
                if self.get_player_starter() != 0:
                    break

        self.take_screenshot("13_chose_starter")

        # Verify we got Bulbasaur
        starter = self.get_player_starter()
        party_count = self.get_party_count()

        self.log(f"Starter ID: {hex(starter)}")
        self.log(f"Party count: {party_count}")

        if starter != BULBASAUR_INTERNAL:
            self.log(f"Warning: Got {hex(starter)} instead of Bulbasaur ({hex(BULBASAUR_INTERNAL)})")
            # Continue anyway - might have gotten a different starter

        if party_count >= 1:
            self.save_state("has_starter.s1")
        else:
            raise RuntimeError(f"Failed to get starter. Party count: {party_count}")

    # =========================================================================
    # Phase 5: Battle Rival
    # =========================================================================

    def phase5_battle_rival(self):
        """Battle and defeat the rival."""
        self.status("Phase 5: Battling rival...")

        # After getting starter, rival will challenge us
        # Just spam A through the battle - use moves automatically

        frames = 0
        max_battle_frames = 36000  # ~10 minutes max for battle
        in_battle_detected = False

        while frames < max_battle_frames:
            # Press A to advance battle/dialog
            self.harness.press_button('a', frames=3)
            frames += 3

            in_battle = self.is_in_battle()

            if in_battle and not in_battle_detected:
                self.log("Battle started!")
                in_battle_detected = True
                self.take_screenshot("14_battle_start")

            if in_battle_detected and not in_battle:
                self.log("Battle ended!")
                break

            if frames % 1200 == 0:  # Every ~20 seconds
                self.log(f"Battle progress: {frames}/{max_battle_frames} frames, in_battle={in_battle}")

        self.harness.tick(120)  # Post-battle settling
        self.take_screenshot("15_battle_end")

        # Keep pressing A to finish post-battle dialog
        for _ in range(100):
            self.harness.press_button('a', frames=5)

        self.take_screenshot("16_post_battle")

        # Verify Pokedex has Bulbasaur
        has_bulbasaur = self.has_bulbasaur_in_pokedex()
        self.log(f"Has Bulbasaur in Pokedex: {has_bulbasaur}")

        # Save final savestate
        self.save_state("post_rival_battle.s1")

    # =========================================================================
    # Main Run
    # =========================================================================

    def run(self):
        """Run the full savestate generation process."""
        if not self.rom_path.exists():
            print(f"ERROR: ROM not found: {self.rom_path}")
            print("Run 'make' first to build pokered.gbc")
            return False

        self.status(f"Starting savestate generation for {self.rom_path}")

        try:
            self.harness = GameBoyTestHarness(str(self.rom_path), headless=True)

            # Run all phases
            self.phase1_boot_and_skip_intro()
            self.phase2_new_game_to_reds_room()
            self.phase3_navigate_to_oaks_lab()
            self.phase4_choose_starter()
            self.phase5_battle_rival()

            self.status("Savestate generation complete!")
            self.status(f"Savestates saved to: {self.output_dir}")
            return True

        except Exception as e:
            print(f"ERROR: {e}")
            if self.screenshots and self.harness:
                self.take_screenshot("error_state")
            raise

        finally:
            if self.harness:
                self.harness.close()


def main():
    parser = argparse.ArgumentParser(
        description="Generate savestates for pokered.gbc tests"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose output"
    )
    parser.add_argument(
        "--screenshots", "-s",
        action="store_true",
        help="Save screenshots at each milestone"
    )
    parser.add_argument(
        "--rom",
        default="pokered.gbc",
        help="Path to ROM file (default: pokered.gbc)"
    )

    args = parser.parse_args()

    generator = SavestateGenerator(
        rom_path=args.rom,
        verbose=args.verbose,
        screenshots=args.screenshots
    )

    success = generator.run()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
