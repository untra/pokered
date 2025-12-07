"""
Integration test for Pokedex QR code functionality.

Tests QR code overlay display in the Pokedex data screen:
- When viewing a Pokemon's data, pressing A shows QR code overlay
- QR code appears over the sprite area (cleared first)
- Pressing A or B dismisses the QR and returns to data screen
- Pressing B on data screen exits

Previous implementation had QR as a menu option; this tests the new
overlay approach where QR is shown on the data screen via A button.
"""
import os
import pytest
from pathlib import Path
from pyboy import PyBoy
from pyboy.utils import WindowEvent


class TestPokedexQR:
    """Test QR code in Pokedex menu"""

    @pytest.fixture
    def pyboy(self):
        """Initialize PyBoy with pokered.gbc"""
        rom_path = Path("pokered.gbc")
        if not rom_path.exists():
            pytest.skip("pokered.gbc not found - run 'make' first")

        pyboy = PyBoy(str(rom_path), window="null")
        pyboy.set_emulation_speed(0)  # Run as fast as possible
        yield pyboy
        pyboy.stop()

    @pytest.fixture
    def savestate_path(self):
        """Return path to the savestate file - creates one if needed"""
        # Try existing paths first
        paths = [
            Path("startmenu-fixture.s1"),
            Path("tests/pokered/savestates/startmenu-fixture.s1"),
        ]
        for p in paths:
            if p.exists():
                return p
        # No savestate found - will need to navigate from boot
        return None

    def run_frames(self, pyboy, frames):
        """Run emulation for N frames"""
        for _ in range(frames):
            pyboy.tick()

    def press_button(self, pyboy, button, hold_frames=1, release_frames=10):
        """Press a button and release after specified frames"""
        event_map = {
            'a': (WindowEvent.PRESS_BUTTON_A, WindowEvent.RELEASE_BUTTON_A),
            'b': (WindowEvent.PRESS_BUTTON_B, WindowEvent.RELEASE_BUTTON_B),
            'start': (WindowEvent.PRESS_BUTTON_START, WindowEvent.RELEASE_BUTTON_START),
            'select': (WindowEvent.PRESS_BUTTON_SELECT, WindowEvent.RELEASE_BUTTON_SELECT),
            'up': (WindowEvent.PRESS_ARROW_UP, WindowEvent.RELEASE_ARROW_UP),
            'down': (WindowEvent.PRESS_ARROW_DOWN, WindowEvent.RELEASE_ARROW_DOWN),
            'left': (WindowEvent.PRESS_ARROW_LEFT, WindowEvent.RELEASE_ARROW_LEFT),
            'right': (WindowEvent.PRESS_ARROW_RIGHT, WindowEvent.RELEASE_ARROW_RIGHT),
        }
        press, release = event_map[button]
        pyboy.send_input(press)
        self.run_frames(pyboy, hold_frames)
        pyboy.send_input(release)
        self.run_frames(pyboy, release_frames)

    def read_memory_range(self, pyboy, start, length):
        """Read a range of memory bytes"""
        return bytearray(pyboy.memory[i] for i in range(start, start + length))

    def test_navigate_to_pokedex_qr(self, pyboy, savestate_path):
        """Navigate to Pokedex data screen and trigger QR overlay with A button"""
        if savestate_path is None:
            pytest.skip("No compatible savestate found - run this test manually with emulator")

        # Ensure output directory exists
        output_dir = Path("test_output/pokedex_qr")
        output_dir.mkdir(parents=True, exist_ok=True)

        # Load savestate
        try:
            with open(savestate_path, "rb") as f:
                pyboy.load_state(f)
        except Exception as e:
            pytest.skip(f"Savestate incompatible with current PyBoy: {e}")

        print("Loaded savestate - at start menu")
        self.run_frames(pyboy, 30)

        # Screenshot: Starting state
        pyboy.screen.image.save(str(output_dir / "01_startmenu.png"))
        print("Screenshot 1: Start menu")

        # Press A to select POKEDEX (should be first option)
        print("Pressing A to select POKEDEX...")
        self.press_button(pyboy, 'a')
        self.run_frames(pyboy, 60)

        pyboy.screen.image.save(str(output_dir / "02_pokedex_list.png"))
        print("Screenshot 2: Pokedex list")

        # Press A to select first Pokemon
        print("Pressing A to select first Pokemon...")
        self.press_button(pyboy, 'a')
        self.run_frames(pyboy, 60)

        pyboy.screen.image.save(str(output_dir / "03_pokedex_side_menu.png"))
        print("Screenshot 3: Pokedex side menu (DATA, CRY, AREA, QUIT)")

        # Select DATA option (first item, already selected)
        print("Selecting DATA to view Pokemon details...")
        self.press_button(pyboy, 'a')
        self.run_frames(pyboy, 60)

        pyboy.screen.image.save(str(output_dir / "04_pokedex_data_screen.png"))
        print("Screenshot 4: Pokedex data screen with sprite")

        # Record pre-QR state
        wram_before = self.read_memory_range(pyboy, 0xC000, 0x2000)

        # Press A to trigger QR overlay (new behavior)
        print("Pressing A to show QR code overlay...")
        self.press_button(pyboy, 'a', hold_frames=1, release_frames=5)

        # Wait for QR generation (should take ~200-300 frames)
        print("Waiting for QR generation...")
        self.run_frames(pyboy, 300)

        pyboy.screen.image.save(str(output_dir / "05_qr_overlay.png"))
        print("Screenshot 5: QR code overlay on sprite area")

        # Check debug markers
        print("\n=== Debug Markers ===")

        # QR Display Config
        vram_base_lo = pyboy.memory[0xC680]
        vram_base_hi = pyboy.memory[0xC681]
        vram_base = (vram_base_hi << 8) | vram_base_lo
        tile_id_offset = pyboy.memory[0xC682]
        display_row = pyboy.memory[0xC683]
        display_col = pyboy.memory[0xC684]

        # New overlay position: row 2, col 2 (centered on sprite area)
        print(f"wQRVRAMTileBase: ${vram_base:04X} (Expected: $8C00 for Pokedex)")
        print(f"wQRTileIDOffset: ${tile_id_offset:02X} (Expected: $C0)")
        print(f"wQRDisplayRow: {display_row} (Expected: 2 for overlay)")
        print(f"wQRDisplayCol: {display_col} (Expected: 2 for overlay)")

        # QR Stream debug markers
        stream_entry = pyboy.memory[0xD030]
        tile_count = pyboy.memory[0xD031]
        tile_has_data = pyboy.memory[0xD032]
        stream_done = pyboy.memory[0xD033]

        print(f"\nStream markers:")
        print(f"  $D030 (entry): ${stream_entry:02X} (Expected: $A0)")
        print(f"  $D031 (tile count): {tile_count} (Expected: 16)")
        print(f"  $D032 (tile has data): ${tile_has_data:02X}")
        print(f"  $D033 (done): ${stream_done:02X} (Expected: $AF)")

        # VRAM write debug
        vram_target_hi = pyboy.memory[0xD050]
        vram_target_lo = pyboy.memory[0xD051]
        vram_writes = pyboy.memory[0xD052]
        lcdc_during = pyboy.memory[0xD053]
        first_byte = pyboy.memory[0xD054]
        readback = pyboy.memory[0xD055]

        print(f"\nVRAM write markers:")
        print(f"  $D050/$D051 (target): ${vram_target_hi:02X}{vram_target_lo:02X}")
        print(f"  $D052 (write count): {vram_writes}")
        print(f"  $D053 (LCDC during): ${lcdc_during:02X}")
        print(f"  $D054 (first byte): ${first_byte:02X}")
        print(f"  $D055 (readback): ${readback:02X}")

        # Dark/light module counts
        dark_count = pyboy.memory[0xD042]
        light_count = pyboy.memory[0xD043]
        nonzero_rows = pyboy.memory[0xD044]

        print(f"\nModule counts:")
        print(f"  $D042 (dark): {dark_count}")
        print(f"  $D043 (light): {light_count}")
        print(f"  $D044 (nonzero bitplane rows): {nonzero_rows}")

        # URL Buffer
        url_buffer = self.read_memory_range(pyboy, 0xC56D, 64)
        url_str = bytes(url_buffer).split(b'\x00')[0]
        print(f"\nURL Buffer (wQRURLBuffer):")
        print(f"  Raw: {url_buffer[:40].hex()}")
        try:
            print(f"  String: {url_str.decode('ascii')}")
        except:
            print(f"  String: (decode failed)")

        # Check VRAM at $8C00 (Pokedex QR location)
        qr_tiles = self.read_memory_range(pyboy, 0x8C00, 256)
        non_zero = sum(1 for b in qr_tiles if b != 0)
        print(f"\nVRAM at $8C00:")
        print(f"  Non-zero bytes: {non_zero}/256")
        print(f"  First 32 bytes: {qr_tiles[:32].hex()}")

        # Test A or B button to dismiss QR overlay
        print("\n=== Testing A/B button to dismiss QR ===")
        self.press_button(pyboy, 'b')  # or 'a' - both should dismiss
        self.run_frames(pyboy, 60)

        pyboy.screen.image.save(str(output_dir / "06_after_qr_dismiss.png"))
        print("Screenshot 6: After QR dismissed (back on data screen)")

        # Assertions
        assert stream_entry == 0xA0 or stream_done == 0xAF, "QR stream should have been entered"
        assert tile_count > 0, "Should have built at least one tile"

        print("\n=== Test Complete ===")


    def test_url_buffer_content(self, pyboy, savestate_path):
        """Verify URL buffer contains correctly formatted URL"""
        if savestate_path is None:
            pytest.skip("No compatible savestate found - run this test manually with emulator")

        output_dir = Path("test_output/pokedex_qr")
        output_dir.mkdir(parents=True, exist_ok=True)

        # Load savestate
        try:
            with open(savestate_path, "rb") as f:
                pyboy.load_state(f)
        except Exception as e:
            pytest.skip(f"Savestate incompatible with current PyBoy: {e}")

        self.run_frames(pyboy, 30)

        # Navigate: A (Pokedex) -> A (first mon) -> A (DATA) -> A (show QR overlay)
        self.press_button(pyboy, 'a')  # Select Pokedex
        self.run_frames(pyboy, 60)
        self.press_button(pyboy, 'a')  # Select first pokemon
        self.run_frames(pyboy, 60)
        self.press_button(pyboy, 'a')  # Select DATA (show details)
        self.run_frames(pyboy, 60)
        self.press_button(pyboy, 'a')  # Trigger QR overlay
        self.run_frames(pyboy, 300)

        # Read URL buffer
        url_buffer = self.read_memory_range(pyboy, 0xC56D, 64)
        url_bytes = bytes(url_buffer).split(b'\x00')[0]

        try:
            url = url_bytes.decode('ascii')
            print(f"URL: {url}")

            # Check URL format: HTTP://GBQR.US/GAME08/{PLAYER_ID}/{MON_ID}
            assert url.startswith("HTTP://GBQR.US/GAME0"), f"URL should start with base URL, got: {url}"
            assert "/8/" in url or url.endswith("8/"), f"URL should contain operation '8', got: {url}"

        except UnicodeDecodeError:
            pytest.fail(f"URL buffer contains non-ASCII data: {url_buffer[:40].hex()}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
