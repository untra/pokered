"""
Game Boy Emulator Test Harness using PyBoy

This module provides a test harness for validating Z80 assembly implementations
by running them in the PyBoy emulator and inspecting memory/screen state.

PyBoy is a pure Python Game Boy emulator designed for automation, making it
perfect for TDD-style assembly development.

Example Usage:
    >>> harness = GameBoyTestHarness("pokered.gbc")
    >>> harness.write_memory(0xC000, [0x12, 0x34, 0x56])
    >>> harness.tick(frames=10)
    >>> result = harness.read_memory(0xC000, length=3)
    >>> screenshot = harness.screenshot("test_output.png")
    >>> harness.close()
"""

from pathlib import Path
from typing import Union, List, Optional
import time


class GameBoyTestHarness:
    """
    Emulator test harness for validating Z80 assembly code

    This harness wraps PyBoy to provide convenient methods for:
    - Memory read/write
    - Execution control (tick, run until)
    - Screenshot capture
    - State inspection

    The harness runs in headless mode by default (no GUI window).
    """

    def __init__(self, rom_path: Union[str, Path], headless: bool = True):
        """
        Initialize the Game Boy emulator with a ROM

        Args:
            rom_path: Path to the Game Boy ROM file (.gb or .gbc)
            headless: If True, run without GUI window (default: True)

        Raises:
            ImportError: If PyBoy is not installed
            FileNotFoundError: If ROM file doesn't exist
        """
        try:
            from pyboy import PyBoy
        except ImportError:
            raise ImportError(
                "PyBoy is not installed. Install it with: pip install pyboy"
            )

        rom_path = Path(rom_path)
        if not rom_path.exists():
            raise FileNotFoundError(f"ROM file not found: {rom_path}")

        # PyBoy refuses to load if an empty battery file is present.
        # Delete zero-byte saves produced by interrupted emulator runs.
        ram_path = rom_path.parent / f"{rom_path.name}.ram"
        if ram_path.exists():
            try:
                if ram_path.stat().st_size == 0:
                    ram_path.unlink()
            except OSError:
                # If we can't unlink it, fall back to bumping the load error later.
                pass

        # Initialize PyBoy
        window_type = "null" if headless else "SDL2"
        self.pyboy = PyBoy(
            str(rom_path),
            window=window_type,
            # Disable sound for testing (faster)
            sound=False,
        )

        self.rom_path = rom_path
        self._ticks = 0

    def read_memory(self, address: int, length: int = 1) -> List[int]:
        """
        Read byte(s) from Game Boy memory

        Args:
            address: Memory address to read from (0x0000-0xFFFF)
            length: Number of bytes to read (default: 1)

        Returns:
            List of bytes (always a list, even for length=1)

        Example:
            >>> value = harness.read_memory(0xC000)  # Read 1 byte -> [0xXX]
            >>> data = harness.read_memory(0xC000, 44)  # Read 44 bytes
        """
        return [self.pyboy.memory[addr] for addr in range(address, address + length)]

    def write_memory(self, address: int, data: Union[int, List[int], bytes]) -> None:
        """
        Write byte(s) to Game Boy memory

        Args:
            address: Memory address to write to (0x0000-0xFFFF)
            data: Single byte or list/bytes of bytes to write

        Example:
            >>> harness.write_memory(0xC000, 0x42)  # Write single byte
            >>> harness.write_memory(0xC000, [1, 2, 3])  # Write multiple bytes
            >>> harness.write_memory(0xC000, b'HELLO')  # Write bytes
        """
        if isinstance(data, int):
            self.pyboy.memory[address] = data
        else:
            for offset, byte in enumerate(data):
                self.pyboy.memory[address + offset] = byte

    def tick(self, frames: int = 1, timeout_seconds: Optional[float] = None,
             progress_callback: Optional[callable] = None, progress_interval: int = 120) -> None:
        """
        Advance emulation by N frames (1 frame ≈ 16.7ms at 60 FPS)

        Args:
            frames: Number of frames to execute (default: 1)
            timeout_seconds: Maximum real-world seconds to allow (default: None = no timeout)
            progress_callback: Optional callback(current_frame, total_frames) called periodically
            progress_interval: How often to call progress_callback in frames (default: 120 = 2 seconds)

        Raises:
            TimeoutError: If timeout_seconds exceeded before completing all frames

        Example:
            >>> harness.tick()  # Advance 1 frame
            >>> harness.tick(60)  # Advance 1 second (60 frames)
            >>> harness.tick(6000, timeout_seconds=120)  # With timeout protection
            >>> harness.tick(6000, progress_callback=lambda c, t: print(f"{c}/{t}"))
        """
        start_time = time.time() if timeout_seconds else None

        for i in range(frames):
            # Check timeout before each tick (or batch of ticks)
            if timeout_seconds and time.time() - start_time > timeout_seconds:
                elapsed = time.time() - start_time
                raise TimeoutError(
                    f"Emulation timeout: {elapsed:.1f}s exceeded limit of {timeout_seconds}s "
                    f"after {i}/{frames} frames"
                )

            # Execute frame
            self.pyboy.tick()
            self._ticks += 1

            # Progress callback
            if progress_callback and (i + 1) % progress_interval == 0:
                progress_callback(i + 1, frames)

    def tick_until_timeout(
        self,
        check_condition,
        max_frames: int = 10000,
        check_interval: int = 1
    ) -> bool:
        """
        Run emulation until condition is met or timeout

        Args:
            check_condition: Callable that returns True when done
            max_frames: Maximum frames to run before timeout
            check_interval: Check condition every N frames

        Returns:
            True if condition met, False if timeout

        Example:
            >>> # Wait until byte at 0xC000 becomes 0xFF
            >>> success = harness.tick_until_timeout(
            ...     lambda: harness.read_memory(0xC000) == 0xFF,
            ...     max_frames=1000
            ... )
        """
        frames_elapsed = 0

        while frames_elapsed < max_frames:
            self.tick(check_interval)
            frames_elapsed += check_interval

            if check_condition():
                return True

        return False  # Timeout

    def screenshot(self, output_path: Optional[Union[str, Path]] = None):
        """
        Capture screenshot of current screen state

        Args:
            output_path: If provided, save screenshot to this path

        Returns:
            PIL.Image object of the screen

        Example:
            >>> img = harness.screenshot("test_qr.png")
            >>> # Or just get the image without saving
            >>> img = harness.screenshot()
        """
        image = self.pyboy.screen.image

        if output_path:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            image.save(str(output_path))

        return image

    def get_tile_data(self, tile_id: int):
        """
        Get tile image data from VRAM

        Args:
            tile_id: Tile identifier (0-383 for GB, 0-767 for GBC)

        Returns:
            PIL.Image object of the 8x8 tile

        Example:
            >>> tile_img = harness.get_tile_data(42)
            >>> tile_img.save("tile_42.png")
        """
        tile = self.pyboy.tilemap_background.tile(0, 0)  # Get tile object
        # Note: This is simplified - actual implementation would need
        # to properly access tile by ID
        return tile.image()

    def read_vram_tiles(self, start_tile: int, count: int) -> bytes:
        """
        Read raw tile data from VRAM

        Args:
            start_tile: Starting tile index
            count: Number of tiles to read

        Returns:
            Raw bytes from VRAM (16 bytes per tile)

        Example:
            >>> # Read QR code tiles (16 tiles for 4x4 grid)
            >>> tile_data = harness.read_vram_tiles(0, 16)
            >>> # tile_data is 256 bytes (16 tiles × 16 bytes)
        """
        # VRAM tile data is at 0x8000-0x97FF
        # Each tile is 16 bytes (8x8 pixels, 2bpp)
        vram_base = 0x8000
        tile_offset = start_tile * 16
        return bytes(self.read_memory(vram_base + tile_offset, count * 16))

    def press_button(self, button: str, frames: int = 1) -> None:
        """
        Press a button for N frames

        Args:
            button: Button name ('a', 'b', 'start', 'select', 'up', 'down', 'left', 'right')
            frames: Number of frames to hold button

        Example:
            >>> harness.press_button('a')  # Tap A button
            >>> harness.press_button('down', frames=10)  # Hold down for 10 frames
        """
        self.pyboy.button_press(button)
        self.tick(frames)
        self.pyboy.button_release(button)

    def reset(self) -> None:
        """Reset the emulator to initial state"""
        # PyBoy doesn't have a direct reset, so we'd need to reload
        # For now, just note this limitation
        raise NotImplementedError(
            "PyBoy doesn't support reset. Create a new harness instance instead."
        )

    def save_state(self, path: Union[str, Path]) -> None:
        """
        Save emulator state to file

        Args:
            path: Path to save state file

        Example:
            >>> harness.save_state("test_state.state")
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            self.pyboy.save_state(f)

    def load_state(self, path: Union[str, Path]) -> None:
        """
        Load emulator state from file

        Args:
            path: Path to state file

        Example:
            >>> harness.load_state("test_state.state")
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"State file not found: {path}")

        with open(path, "rb") as f:
            self.pyboy.load_state(f)

    def get_register_pc(self) -> int:
        """
        Get current Program Counter (PC) register value

        Note: PyBoy doesn't expose CPU registers directly, so this
        would require accessing internal state. For now, this is a stub.

        Returns:
            Current PC value (if accessible)
        """
        # This would require accessing PyBoy's CPU internals
        # which may not be publicly exposed
        raise NotImplementedError(
            "PyBoy doesn't expose CPU registers in public API"
        )

    def close(self) -> None:
        """Clean up and close the emulator"""
        self.pyboy.stop(save=False)

    def __enter__(self):
        """Context manager support"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager cleanup"""
        self.close()

    def __repr__(self):
        return f"GameBoyTestHarness(rom={self.rom_path.name}, ticks={self._ticks})"


# Convenience functions for common test scenarios

def compare_memory(harness: GameBoyTestHarness, address: int, expected: List[int]) -> bool:
    """
    Compare memory contents with expected values

    Args:
        harness: GameBoyTestHarness instance
        address: Starting address to compare
        expected: List of expected byte values

    Returns:
        True if memory matches expected values

    Example:
        >>> expected = [0x21, 0x03, 0x1A, 0xA6]
        >>> assert compare_memory(harness, 0xC000, expected)
    """
    actual = harness.read_memory(address, len(expected))
    return actual == expected


def wait_for_memory_value(
    harness: GameBoyTestHarness,
    address: int,
    expected_value: int,
    max_frames: int = 1000
) -> bool:
    """
    Wait for memory address to reach expected value

    Args:
        harness: GameBoyTestHarness instance
        address: Memory address to watch
        expected_value: Expected byte value
        max_frames: Maximum frames to wait

    Returns:
        True if value reached, False if timeout

    Example:
        >>> # Wait for completion flag
        >>> success = wait_for_memory_value(harness, 0xC000, 0xFF)
    """
    return harness.tick_until_timeout(
        lambda: harness.read_memory(address) == expected_value,
        max_frames=max_frames
    )


if __name__ == "__main__":
    # Example usage / quick test
    print("GameBoy Test Harness")
    print("=" * 50)
    print()
    print("This module requires a Game Boy ROM to test.")
    print()
    print("Example usage:")
    print("  from gb_harness import GameBoyTestHarness")
    print()
    print("  with GameBoyTestHarness('pokered.gbc') as harness:")
    print("      harness.write_memory(0xC000, [1, 2, 3])")
    print("      harness.tick(10)")
    print("      result = harness.read_memory(0xC000, 3)")
    print("      print(f'Result: {result}')")
    print()
    print("For full documentation, see tests/qr/README.md")
