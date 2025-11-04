"""
Visual QR Code Display Integration Test

Validates that the QR code is correctly rendered to VRAM and displayed on screen.
Tests the complete pipeline from matrix data to visual tiles.

This implements the validation for Phase 4.5 (Startup QR Test Display):
- QRBuildTileFromMatrix converts matrix to 2bpp tiles
- QRWriteStagingTileToVRAM writes tiles to VRAM
- DisplayQRCode sets up tilemap correctly
- Visual output matches expected QR code structure

Prerequisites:
- PyBoy must be installed (pip install pyboy)
- ROM must be built (make test-rom-v3)
- PIL (Pillow) for image processing
- pyzbar (optional) for QR code decoding

Usage:
    pytest tests/qr/test_visual_qr_display.py -v
    pytest tests/qr/test_visual_qr_display.py -v -s  # Show output
"""

import pytest
from pathlib import Path
import sys

# Import reference implementations
from tools.qr_version_metadata import get_version

# Test ROM path
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
OUTPUT_DIR = Path(__file__).parent.parent.parent / "test_output"

# Try to import optional dependencies
try:
    from pyboy import PyBoy
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    from pyzbar.pyzbar import decode as decode_qr
    PYZBAR_AVAILABLE = True
except ImportError:
    PYZBAR_AVAILABLE = False

try:
    import qrcode
    QRCODE_AVAILABLE = True
except ImportError:
    QRCODE_AVAILABLE = False


@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
@pytest.mark.skipif(not ROM_PATH.exists(), reason=f"Test ROM not found: {ROM_PATH}")
class TestVisualQRDisplay:
    """Test suite for visual QR code display validation."""

    @pytest.fixture
    def emulator(self):
        """Set up PyBoy emulator with test ROM."""
        pyboy = PyBoy(str(ROM_PATH), window='null')

        # Run for enough frames to complete QR display
        for _ in range(200):
            pyboy.tick()

        yield pyboy
        pyboy.stop()

    def test_tilemap_setup(self, emulator):
        """Verify tilemap has tiles 1-16 in the correct 4x4 grid."""
        print("\n=== Tilemap Setup Test ===")

        # QR code should be centered at row 6, col 8
        # UPDATED: Tiles are now 1-16 (tile 0 is white background)
        expected_tiles = list(range(1, 17))
        actual_tiles = []

        for row in range(6, 10):
            for col in range(8, 12):
                addr = 0x9800 + (row * 32) + col
                tile_id = emulator.memory[addr]
                actual_tiles.append(tile_id)
                print(f"Tilemap[{row},{col}] = Tile {tile_id}")

        assert actual_tiles == expected_tiles, \
            f"Tilemap not set up correctly. Expected {expected_tiles}, got {actual_tiles}"

    def test_vram_tile_data_not_empty(self, emulator):
        """Verify VRAM tiles contain non-zero data (not blank)."""
        print("\n=== VRAM Tile Data Test ===")

        non_zero_count = 0
        all_aa55_count = 0

        for tile_idx in range(16):
            addr = 0x8000 + (tile_idx * 16)
            tile_bytes = [emulator.memory[addr + i] for i in range(16)]

            # Check if tile has any non-zero data
            if any(b != 0 for b in tile_bytes):
                non_zero_count += 1

            # Check if it's the old test pattern (AA 55)
            if all(tile_bytes[i] == (0xAA if i % 2 == 0 else 0x55) for i in range(16)):
                all_aa55_count += 1

            print(f"Tile {tile_idx:2d}: {' '.join(f'{b:02X}' for b in tile_bytes[:8])}...")

        print(f"\nNon-zero tiles: {non_zero_count}/16")
        print(f"Old test pattern (AA 55) tiles: {all_aa55_count}/16")

        assert non_zero_count > 0, "All VRAM tiles are empty (all zeros)"
        assert all_aa55_count == 0, "VRAM still contains test pattern (AA 55), QRBuildTileFromMatrix not executed"
        assert non_zero_count >= 12, f"Only {non_zero_count}/16 tiles have data (expected most tiles to be non-zero)"

    def test_finder_pattern_detection(self, emulator):
        """Verify finder pattern is present in tile 1 (top-left corner)."""
        print("\n=== Finder Pattern Detection ===")

        # Read tile 1 data (UPDATED: tile 0 is now white background)
        tile_data = []
        for i in range(16):
            tile_data.append(emulator.memory[0x8010 + i])

        # Decode 2bpp to get pixel pattern
        # Finder pattern should have black border (all 1s in top rows)
        # Pattern: 7x7 black border, then 5x5 white, then 3x3 black center

        # Row 0 should be all black (after quiet zone)
        # In 2bpp: both planes set = color 3 (black with palette %11100100)
        # With quiet zone, first pixel might be white

        print("Tile 1 pixel pattern (█=dark, ·=light):")
        finder_detected = False

        for row_idx in range(8):
            low_byte = tile_data[row_idx * 2]
            high_byte = tile_data[row_idx * 2 + 1]

            pixels = []
            for bit in range(7, -1, -1):
                lo_bit = (low_byte >> bit) & 1
                hi_bit = (high_byte >> bit) & 1
                pixel_value = (hi_bit << 1) | lo_bit

                # With palette %11100100: 0=white, 3=black
                is_dark = (pixel_value == 3)
                pixels.append('█' if is_dark else '·')

            row_str = ''.join(pixels)
            print(f"  Row {row_idx}: {row_str}")

            # Row 1-6 should have finder pattern structure
            if row_idx >= 1 and row_idx <= 6:
                # Should see █·····█ or similar pattern
                if '█' in row_str and '·' in row_str:
                    finder_detected = True

        assert finder_detected, "No finder pattern detected in tile 0"

    def test_finder_pattern_structure_strict(self, emulator):
        """Validate exact 7x7 finder pattern structure in all three corners."""
        print("\n=== Strict Finder Pattern Validation ===")

        # Expected finder pattern structure (7x7):
        # ███████  (row 0: all dark)
        # █·····█  (row 1: dark border, light interior)
        # █·███·█  (row 2-4: dark border, light ring, dark center)
        # █·███·█
        # █·███·█
        # █·····█  (row 5: dark border, light interior)
        # ███████  (row 6: all dark)

        # With 1-pixel quiet zone offset, the finder starts at canvas (1,1)
        # which is tile (0,0) pixel (1,1)

        expected_finder = [
            [1, 1, 1, 1, 1, 1, 1],  # Row 0: all dark
            [1, 0, 0, 0, 0, 0, 1],  # Row 1: border
            [1, 0, 1, 1, 1, 0, 1],  # Row 2: border + center
            [1, 0, 1, 1, 1, 0, 1],  # Row 3: border + center
            [1, 0, 1, 1, 1, 0, 1],  # Row 4: border + center
            [1, 0, 0, 0, 0, 0, 1],  # Row 5: border
            [1, 1, 1, 1, 1, 1, 1],  # Row 6: all dark
        ]

        # Decode all tiles into pixel matrix
        pixel_matrix = self._decode_all_tiles_to_pixels(emulator)

        # Check top-left finder (starts at canvas 1,1)
        # Module (0,0) + quiet_zone(1,1) = canvas (1,1)
        print("Checking top-left finder pattern...")
        top_left_ok = self._check_finder_at_position(pixel_matrix, 1, 1, expected_finder, "top-left")

        # Check top-right finder (starts at canvas 1,23 for V3)
        # Module (0,22) + quiet_zone(1,1) = canvas (1,23)
        print("Checking top-right finder pattern...")
        top_right_ok = self._check_finder_at_position(pixel_matrix, 1, 23, expected_finder, "top-right")

        # Check bottom-left finder (starts at canvas 23,1 for V3)
        # Module (22,0) + quiet_zone(1,1) = canvas (23,1)
        print("Checking bottom-left finder pattern...")
        bottom_left_ok = self._check_finder_at_position(pixel_matrix, 23, 1, expected_finder, "bottom-left")

        # All three must pass
        if not top_left_ok:
            pytest.fail("Top-left finder pattern structure is incorrect!")
        if not top_right_ok:
            pytest.fail("Top-right finder pattern structure is incorrect!")
        if not bottom_left_ok:
            pytest.fail("Bottom-left finder pattern structure is incorrect!")

        print("✓ All three finder patterns have correct 7x7 structure")

    def _decode_all_tiles_to_pixels(self, emulator):
        """
        Decode all 16 tiles from VRAM into a 32x32 pixel matrix.

        Returns a 32x32 array where each element is 0 (light) or 1 (dark).
        """
        pixel_matrix = [[0 for _ in range(32)] for _ in range(32)]

        for tile_idx in range(16):
            tile_row = tile_idx // 4
            tile_col = tile_idx % 4

            # Read tile data from VRAM
            # UPDATED: Tiles are now 1-16 (tile 0 is white background)
            tile_addr = 0x8010 + (tile_idx * 16)  # Start at tile 1
            tile_data = [emulator.memory[tile_addr + i] for i in range(16)]

            # Decode 2bpp to pixels
            for pixel_row in range(8):
                low_byte = tile_data[pixel_row * 2]
                high_byte = tile_data[pixel_row * 2 + 1]

                for bit in range(7, -1, -1):
                    pixel_col = 7 - bit
                    lo_bit = (low_byte >> bit) & 1
                    hi_bit = (high_byte >> bit) & 1
                    pixel_value = (hi_bit << 1) | lo_bit

                    # With palette %11100100: 0=white, 3=black
                    # Map to binary: 0=light, 1=dark
                    is_dark = 1 if pixel_value == 3 else 0

                    # Calculate position in 32x32 matrix
                    canvas_row = tile_row * 8 + pixel_row
                    canvas_col = tile_col * 8 + pixel_col
                    pixel_matrix[canvas_row][canvas_col] = is_dark

        return pixel_matrix

    def _check_finder_at_position(self, pixel_matrix, start_row, start_col, expected_pattern, name):
        """
        Check if the 7x7 finder pattern matches at the given position.

        Returns True if pattern matches, False otherwise.
        """
        mismatches = []

        for row in range(7):
            for col in range(7):
                canvas_row = start_row + row
                canvas_col = start_col + col

                if canvas_row >= 32 or canvas_col >= 32:
                    continue

                expected = expected_pattern[row][col]
                actual = pixel_matrix[canvas_row][canvas_col]

                if expected != actual:
                    mismatches.append((row, col, expected, actual))

        if mismatches:
            print(f"  ✗ {name} finder: {len(mismatches)} mismatches")
            for row, col, expected, actual in mismatches[:5]:
                exp_str = "dark" if expected else "light"
                act_str = "dark" if actual else "light"
                print(f"    Row {row}, Col {col}: expected {exp_str}, got {act_str}")
            if len(mismatches) > 5:
                print(f"    ... and {len(mismatches) - 5} more")
            return False
        else:
            print(f"  ✓ {name} finder: 7x7 structure correct")
            return True

    def test_palette_is_binary(self, emulator):
        """Verify QR output uses only 2 colors (binary), not 4 grayscale levels."""
        print("\n=== Palette Binary Validation ===")

        # Check palette register ($FF47 - rBGP)
        palette_register = emulator.memory[0xFF47]
        print(f"Background Palette (rBGP): 0b{palette_register:08b} (${palette_register:02X})")

        # Expected palette for binary QR: %11100100
        # This maps: 0→white, 1→light gray, 2→dark gray, 3→black
        # But QR code should only use values 0 and 3 (white and black)
        expected_palette = 0b11100100  # 0xE4
        if palette_register != expected_palette:
            print(f"  ⚠️  Warning: palette is ${palette_register:02X}, expected ${expected_palette:02X}")
            print(f"     This may cause incorrect colors")

        # Read all tiles and extract unique pixel values
        unique_values = set()

        for tile_idx in range(16):
            tile_addr = 0x8000 + (tile_idx * 16)

            for pixel_row in range(8):
                low_byte = emulator.memory[tile_addr + pixel_row * 2]
                high_byte = emulator.memory[tile_addr + pixel_row * 2 + 1]

                for bit in range(8):
                    lo_bit = (low_byte >> (7 - bit)) & 1
                    hi_bit = (high_byte >> (7 - bit)) & 1
                    pixel_value = (hi_bit << 1) | lo_bit
                    unique_values.add(pixel_value)

        unique_values = sorted(unique_values)
        print(f"Unique pixel values in tiles: {unique_values}")
        print(f"Distinct colors: {len(unique_values)}")

        # Decode what colors these map to with current palette
        color_names = {0: "white", 1: "light gray", 2: "dark gray", 3: "black"}
        print(f"Colors present:")
        for val in unique_values:
            print(f"  {val} → {color_names.get(val, 'unknown')}")

        # QR code should ONLY use 2 values: 0 (white) and 3 (black)
        # OR if palette is wrong, might use other combinations
        # The key issue: if we see 4 distinct values, that's grayscale corruption

        if len(unique_values) > 2:
            pytest.fail(
                f"QR code has {len(unique_values)} grayscale levels, expected binary (2 levels)!\n"
                f"  Pixel values found: {unique_values}\n"
                f"  This indicates the tile converter is producing grayscale instead of binary.\n"
                f"  Expected: only values 0 (light) and 3 (dark) with palette %11100100"
            )

        if len(unique_values) == 2:
            # Check that we're using the correct pair
            if unique_values != [0, 3]:
                print(f"  ⚠️  Warning: using values {unique_values}, expected [0, 3]")
                print(f"     QR may not display correctly")

        print(f"✓ Binary output confirmed: {len(unique_values)} distinct values")

    def test_vram_tiles_match_expected(self, emulator):
        """Validate VRAM tiles match expected output from reference matrix."""
        print("\n=== Pixel-Level Tile Validation ===")

        # Load expected matrix
        fixture_path = Path(__file__).parent.parent.parent / "data" / "qr" / "test_qr_matrix.asm"
        if not fixture_path.exists():
            pytest.skip(f"Matrix fixture not found: {fixture_path}")

        expected_matrix = self._load_matrix_fixture(fixture_path)

        # Convert expected matrix to 2bpp tiles (reference implementation)
        expected_tiles = self._matrix_to_tiles_reference(expected_matrix)

        # Read actual tiles from VRAM
        # UPDATED: Tiles are now 1-16 (tile 0 is white background)
        actual_tiles = []
        for tile_idx in range(16):
            tile_addr = 0x8010 + (tile_idx * 16)  # Start at tile 1
            tile_bytes = [emulator.memory[tile_addr + i] for i in range(16)]
            actual_tiles.append(tile_bytes)

        # Compare tile by tile
        mismatched_tiles = []
        for tile_idx in range(16):
            expected = expected_tiles[tile_idx]
            actual = actual_tiles[tile_idx]

            if expected != actual:
                # Count byte differences
                byte_diffs = sum(1 for e, a in zip(expected, actual) if e != a)
                mismatched_tiles.append((tile_idx, byte_diffs))

        if mismatched_tiles:
            print(f"  ✗ {len(mismatched_tiles)}/16 tiles have mismatches")

            # Show details for first few mismatched tiles
            for tile_idx, byte_diffs in mismatched_tiles[:3]:
                print(f"\n  Tile {tile_idx}: {byte_diffs}/16 bytes differ")
                expected = expected_tiles[tile_idx]
                actual = actual_tiles[tile_idx]

                print(f"    Expected: {' '.join(f'{b:02X}' for b in expected[:8])}...")
                print(f"    Actual:   {' '.join(f'{b:02X}' for b in actual[:8])}...")

            if len(mismatched_tiles) > 3:
                print(f"  ... and {len(mismatched_tiles) - 3} more tiles")

            pytest.fail(
                f"{len(mismatched_tiles)}/16 tiles don't match expected pixel data!\n"
                f"This indicates the tile converter is not producing correct output."
            )

        print(f"✓ All 16 tiles match expected 2bpp data")

    def _matrix_to_tiles_reference(self, matrix_bytes):
        """
        Reference implementation: convert matrix to 16 2bpp tiles.

        This mimics QRBuildTileFromMatrix logic:
        - For each tile (4x4 grid)
        - For each pixel (8x8 per tile)
        - Map tile+pixel → canvas → module → lookup bit in matrix
        - Build 2bpp bytes
        """
        QUIET_ZONE = 1
        MATRIX_SIZE = 29

        tiles = []

        for tile_idx in range(16):
            tile_row = tile_idx // 4
            tile_col = tile_idx % 4

            tile_bytes = []

            for pixel_row in range(8):
                # Build one row of 8 pixels = 2 bytes (low plane + high plane)
                low_byte = 0
                high_byte = 0

                for pixel_col in range(8):
                    # Map tile+pixel to canvas coordinates
                    canvas_row = tile_row * 8 + pixel_row
                    canvas_col = tile_col * 8 + pixel_col

                    # Map canvas to module coordinates (subtract quiet zone)
                    module_row = canvas_row - QUIET_ZONE
                    module_col = canvas_col - QUIET_ZONE

                    # Check if in bounds
                    is_dark = 0
                    if 0 <= module_row < MATRIX_SIZE and 0 <= module_col < MATRIX_SIZE:
                        # Look up module value from packed matrix
                        bit_index = module_row * MATRIX_SIZE + module_col
                        byte_index = bit_index // 8
                        bit_offset = 7 - (bit_index % 8)

                        if byte_index < len(matrix_bytes):
                            byte_val = matrix_bytes[byte_index]
                            is_dark = (byte_val >> bit_offset) & 1

                    # In 2bpp with palette %11100100:
                    # - Dark (1) → pixel value 3 (both planes set)
                    # - Light (0) → pixel value 0 (both planes clear)
                    bit_position = 7 - pixel_col
                    if is_dark:
                        low_byte |= (1 << bit_position)
                        high_byte |= (1 << bit_position)

                tile_bytes.append(low_byte)
                tile_bytes.append(high_byte)

            tiles.append(tile_bytes)

        return tiles

    @pytest.mark.skipif(not PIL_AVAILABLE or not QRCODE_AVAILABLE,
                       reason="PIL or qrcode not installed")
    def test_visual_output_matches_reference(self, emulator):
        """Compare actual screen output against reference QR generated by qrcode library."""
        print("\n=== Reference Image Comparison ===")

        # Generate reference QR code for "HTTP://GBQR.US/"
        test_url = "HTTP://GBQR.US/"
        qr = qrcode.QRCode(
            version=3,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=1,
            border=0,
        )
        qr.add_data(test_url)
        qr.make(fit=False)

        # Get reference matrix (29x29)
        ref_matrix = qr.get_matrix()
        ref_size = len(ref_matrix)
        print(f"Reference QR matrix: {ref_size}x{ref_size}")

        # Convert reference to 32x32 canvas with 1-pixel quiet zone
        ref_canvas = [[0 for _ in range(32)] for _ in range(32)]
        for row in range(ref_size):
            for col in range(ref_size):
                if ref_matrix[row][col]:
                    # Add 1-pixel quiet zone offset
                    ref_canvas[row + 1][col + 1] = 1

        # Extract actual canvas from emulator tiles
        actual_canvas = self._decode_all_tiles_to_pixels(emulator)

        # Compare pixel by pixel
        total_pixels = 32 * 32
        matching_pixels = 0
        mismatches = []

        for row in range(32):
            for col in range(32):
                ref_val = ref_canvas[row][col]
                actual_val = actual_canvas[row][col]

                if ref_val == actual_val:
                    matching_pixels += 1
                else:
                    if len(mismatches) < 20:  # Collect first 20 mismatches
                        mismatches.append((row, col, ref_val, actual_val))

        similarity_pct = (matching_pixels / total_pixels) * 100
        print(f"Pixel similarity: {matching_pixels}/{total_pixels} ({similarity_pct:.1f}%)")

        if similarity_pct < 95.0:
            error_msg = f"\nVisual output doesn't match reference QR code!\n"
            error_msg += f"  Similarity: {similarity_pct:.1f}% (expected ≥95%)\n"
            error_msg += f"  Mismatches: {total_pixels - matching_pixels}/{total_pixels} pixels\n"

            if mismatches:
                error_msg += f"\nFirst {len(mismatches)} mismatches:\n"
                for row, col, ref_val, actual_val in mismatches[:10]:
                    ref_str = "dark" if ref_val else "light"
                    actual_str = "dark" if actual_val else "light"
                    error_msg += f"  ({row:2d},{col:2d}): expected {ref_str}, got {actual_str}\n"

            pytest.fail(error_msg)

        print(f"✓ Visual output matches reference (≥95% similarity)")

    @pytest.mark.skipif(not PIL_AVAILABLE, reason="PIL not installed")
    def test_capture_screenshot(self, emulator):
        """Capture and save QR code screenshot for manual inspection."""
        print("\n=== Screenshot Capture ===")

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        # Capture full screen
        screen = emulator.screen.image
        screen_path = OUTPUT_DIR / "qr_display_fullscreen.png"
        screen.save(screen_path)
        print(f"Full screen saved: {screen_path}")

        # Extract QR code region (row 6, col 8, 4x4 tiles = 32x32 pixels)
        qr_x = 8 * 8  # 8 tiles from left
        qr_y = 6 * 8  # 6 tiles from top
        qr_size = 4 * 8  # 4 tiles = 32 pixels

        qr_region = screen.crop((qr_x, qr_y, qr_x + qr_size, qr_y + qr_size))

        # Save native size
        qr_native_path = OUTPUT_DIR / "qr_display_32x32.png"
        qr_region.save(qr_native_path)
        print(f"QR code (32x32) saved: {qr_native_path}")

        # Save scaled up version for visibility
        qr_zoomed = qr_region.resize((256, 256), Image.NEAREST)
        qr_zoomed_path = OUTPUT_DIR / "qr_display_zoomed.png"
        qr_zoomed.save(qr_zoomed_path)
        print(f"QR code (zoomed 8x) saved: {qr_zoomed_path}")

        assert qr_native_path.exists()
        assert qr_zoomed_path.exists()

    @pytest.mark.skipif(not PIL_AVAILABLE or not PYZBAR_AVAILABLE,
                       reason="PIL or pyzbar not installed")
    def test_qr_code_decoding(self, emulator):
        """Decode the QR code and verify it contains expected URL."""
        print("\n=== QR Code Decoding Test ===")

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        # Capture screen
        screen = emulator.screen.image

        # Extract QR region
        qr_x = 8 * 8
        qr_y = 6 * 8
        qr_size = 4 * 8
        qr_region = screen.crop((qr_x, qr_y, qr_x + qr_size, qr_y + qr_size))

        # Try multiple scaling factors and preprocessing techniques
        scale_factors = [10, 16, 20, 32]  # Try progressively larger scales
        decoded_data = None

        for scale in scale_factors:
            scaled_size = qr_size * scale
            qr_scaled = qr_region.resize((scaled_size, scaled_size), Image.NEAREST)

            # Try decoding original
            results = decode_qr(qr_scaled)
            if results:
                decoded_data = results[0].data.decode("utf-8")
                print(f"✅ Decoded at {scale}x scale: {decoded_data}")
                break

            # Try with contrast enhancement
            try:
                from PIL import ImageEnhance
                enhancer = ImageEnhance.Contrast(qr_scaled)
                qr_enhanced = enhancer.enhance(2.0)  # Double contrast
                results = decode_qr(qr_enhanced)
                if results:
                    decoded_data = results[0].data.decode("utf-8")
                    print(f"✅ Decoded at {scale}x scale with contrast: {decoded_data}")
                    break
            except:
                pass  # PIL ImageEnhance might not be available

        if decoded_data:
            # Verify it's the expected test URL
            expected_url_part = "GBQR.US"
            if expected_url_part not in decoded_data.upper():
                pytest.fail(
                    f"QR code decoded but contains wrong data!\n"
                    f"  Expected to contain: {expected_url_part}\n"
                    f"  Actual decoded data: {decoded_data}"
                )
            print(f"✓ QR code successfully decoded and verified")
        else:
            # Save failed attempts for debugging
            print("❌ QR code could not be decoded after trying multiple methods")

            for scale in [10, 20, 32]:
                scaled_size = qr_size * scale
                qr_scaled = qr_region.resize((scaled_size, scaled_size), Image.NEAREST)
                qr_scaled.save(OUTPUT_DIR / f"qr_decode_fail_{scale}x.png")

            # This is now a HARD FAILURE
            # If other tests (finder patterns, pixel validation) passed,
            # but decoder fails, something is wrong with the QR structure
            pytest.fail(
                "QR code could not be decoded by pyzbar!\n"
                "This indicates the QR structure is invalid or corrupted.\n"
                "Check saved images in test_output/ for visual inspection.\n"
                "If the QR looks correct visually, this might be a decoder limitation,\n"
                "but the other structural tests should catch actual errors."
            )

    def test_matrix_data_integrity(self, emulator):
        """Verify wQRMatrix contains expected test data (all 106 bytes)."""
        print("\n=== Matrix Data Integrity (Full 106 bytes) ===")

        # Load expected matrix from fixture
        fixture_path = Path(__file__).parent.parent.parent / "data" / "qr" / "test_qr_matrix.asm"
        if not fixture_path.exists():
            pytest.skip(f"Matrix fixture not found: {fixture_path}")

        expected_matrix = self._load_matrix_fixture(fixture_path)
        assert len(expected_matrix) == 106, f"Expected 106 bytes, got {len(expected_matrix)}"

        # wQRMatrix location (from qr_test_rom_v3.asm):
        # wQRURLBuffer (47) + wQRCodewords (70) = offset 117 from WRAM base
        wram_base = 0xC000
        matrix_offset = 47 + 70

        # Read all 106 bytes from memory
        actual_matrix = []
        for i in range(106):
            byte_val = emulator.memory[wram_base + matrix_offset + i]
            actual_matrix.append(byte_val)

        # Check for corruption patterns first
        zero_count = sum(1 for b in actual_matrix if b == 0)
        zero_pct = (zero_count / 106) * 100

        print(f"Matrix bytes: 106 total")
        print(f"Zero bytes: {zero_count}/106 ({zero_pct:.1f}%)")
        print(f"First 8 bytes actual:   {' '.join(f'{b:02X}' for b in actual_matrix[:8])}")
        print(f"First 8 bytes expected: {' '.join(f'{b:02X}' for b in expected_matrix[:8])}")

        # Detect all-zeros corruption
        if zero_count == 106:
            pytest.fail("Matrix is completely corrupted (all 106 bytes are 0x00)!")

        # Detect mostly-zeros corruption (likely not copied)
        if zero_count > 90:
            pytest.fail(f"Matrix appears corrupted: {zero_count}/106 bytes are zero ({zero_pct:.1f}%)")

        # Detect every-other-byte corruption pattern
        even_mismatches = sum(1 for i in range(0, 106, 2) if actual_matrix[i] != expected_matrix[i])
        odd_mismatches = sum(1 for i in range(1, 106, 2) if actual_matrix[i] != expected_matrix[i])

        if even_mismatches > odd_mismatches * 3:
            pytest.fail(
                f"Every-other-byte corruption detected!\n"
                f"  Even bytes corrupted: {even_mismatches}/53\n"
                f"  Odd bytes corrupted: {odd_mismatches}/53\n"
                f"  This suggests 16-bit access or stride issue."
            )

        # Full byte-by-byte comparison
        mismatches = []
        for i in range(106):
            if actual_matrix[i] != expected_matrix[i]:
                mismatches.append((i, expected_matrix[i], actual_matrix[i]))

        if mismatches:
            error_msg = f"\nMatrix data mismatch: {len(mismatches)}/106 bytes incorrect\n"
            error_msg += "First 10 mismatches:\n"
            for i, expected, actual in mismatches[:10]:
                error_msg += f"  Byte {i:3d}: expected 0x{expected:02X}, got 0x{actual:02X}\n"
            if len(mismatches) > 10:
                error_msg += f"  ... and {len(mismatches) - 10} more mismatches\n"

            # Show corruption pattern summary
            error_msg += f"\nCorruption pattern:\n"
            error_msg += f"  Total mismatches: {len(mismatches)}/106 ({len(mismatches)*100/106:.1f}%)\n"
            error_msg += f"  Zero bytes in actual: {zero_count}/106 ({zero_pct:.1f}%)\n"

            pytest.fail(error_msg)

        print(f"✓ All 106 bytes match expected values")

    def _load_matrix_fixture(self, fixture_path):
        """Parse test_qr_matrix.asm and extract byte data."""
        matrix_bytes = []

        with open(fixture_path) as f:
            for line in f:
                line = line.strip()

                if line.startswith("db "):
                    # Extract hex values
                    hex_str = line[3:].strip()
                    # Remove comments
                    if ';' in hex_str:
                        hex_str = hex_str.split(';')[0].strip()

                    # Split by comma and parse each byte
                    for byte_str in hex_str.split(','):
                        byte_str = byte_str.strip()
                        if byte_str.startswith('$'):
                            matrix_bytes.append(int(byte_str[1:], 16))

        return matrix_bytes

    def test_tiles_represent_valid_qr_structure(self, emulator):
        """Validate that tiles contain a structurally valid QR code."""
        print("\n=== QR Structure Validation ===")

        # Extract pixel matrix from tiles
        pixel_matrix = self._decode_all_tiles_to_pixels(emulator)

        # 1. Check finder patterns exist (already done in strict test, but verify presence)
        print("Checking finder pattern presence...")
        top_left_has_pattern = self._has_finder_pattern_at(pixel_matrix, 1, 1)
        top_right_has_pattern = self._has_finder_pattern_at(pixel_matrix, 1, 22)
        bottom_left_has_pattern = self._has_finder_pattern_at(pixel_matrix, 22, 1)

        if not all([top_left_has_pattern, top_right_has_pattern, bottom_left_has_pattern]):
            pytest.fail(
                f"Missing finder patterns!\n"
                f"  Top-left: {'✓' if top_left_has_pattern else '✗'}\n"
                f"  Top-right: {'✓' if top_right_has_pattern else '✗'}\n"
                f"  Bottom-left: {'✓' if bottom_left_has_pattern else '✗'}"
            )

        # 2. Check timing patterns (row 6 and col 6, should alternate)
        print("Checking timing patterns...")
        timing_row_ok = self._check_timing_pattern_horizontal(pixel_matrix)
        timing_col_ok = self._check_timing_pattern_vertical(pixel_matrix)

        if not timing_row_ok or not timing_col_ok:
            pytest.fail(
                f"Timing patterns invalid!\n"
                f"  Horizontal (row 6): {'✓' if timing_row_ok else '✗'}\n"
                f"  Vertical (col 6): {'✓' if timing_col_ok else '✗'}"
            )

        # 3. Check quiet zone is mostly light
        print("Checking quiet zone...")
        quiet_zone_ok = self._check_quiet_zone(pixel_matrix)
        if not quiet_zone_ok:
            pytest.fail("Quiet zone contains dark pixels (should be all light)!")

        # 4. Check data region entropy (not all same value)
        print("Checking data region entropy...")
        data_entropy_ok = self._check_data_entropy(pixel_matrix)
        if not data_entropy_ok:
            pytest.fail("Data region has no entropy (all same value)!")

        print("✓ QR structure validation passed")

    def _has_finder_pattern_at(self, pixel_matrix, start_row, start_col):
        """Check if there's a finder-like pattern at position (simple check)."""
        # Just check if there are both dark and light pixels in 7x7 region
        dark_count = 0
        light_count = 0

        for row in range(7):
            for col in range(7):
                canvas_row = start_row + row
                canvas_col = start_col + col
                if canvas_row < 32 and canvas_col < 32:
                    if pixel_matrix[canvas_row][canvas_col]:
                        dark_count += 1
                    else:
                        light_count += 1

        # Finder should have both dark and light (roughly balanced)
        return dark_count >= 15 and light_count >= 15

    def _check_timing_pattern_horizontal(self, pixel_matrix):
        """Check horizontal timing pattern (module row 6, cols 8-20)."""
        # Timing pattern is at module row 6 (canvas row 7)
        # It runs from module col 8 to 20 (canvas col 9 to 21, inclusive)
        # QR timing patterns start with DARK module
        timing_row = 7
        expected_alternating = True

        for col in range(9, 22):  # 9 to 21 inclusive
            # Timing starts with DARK: 1, 0, 1, 0, 1, 0, ...
            expected = 1 - ((col - 9) % 2)
            actual = pixel_matrix[timing_row][col]
            if actual != expected:
                expected_alternating = False
                break

        return expected_alternating

    def _check_timing_pattern_vertical(self, pixel_matrix):
        """Check vertical timing pattern (module col 6, rows 8-20)."""
        # Timing pattern is at module col 6 (canvas col 7)
        # It runs from module row 8 to 20 (canvas row 9 to 21, inclusive)
        # QR timing patterns start with DARK module
        timing_col = 7
        expected_alternating = True

        for row in range(9, 22):  # 9 to 21 inclusive
            # Timing starts with DARK: 1, 0, 1, 0, 1, 0, ...
            expected = 1 - ((row - 9) % 2)
            actual = pixel_matrix[row][timing_col]
            if actual != expected:
                expected_alternating = False
                break

        return expected_alternating

    def _check_quiet_zone(self, pixel_matrix):
        """Check that quiet zone (borders) is mostly light."""
        dark_in_quiet = 0

        # Check top row
        for col in range(32):
            if pixel_matrix[0][col]:
                dark_in_quiet += 1

        # Check bottom row
        for col in range(32):
            if pixel_matrix[31][col]:
                dark_in_quiet += 1

        # Check left column
        for row in range(32):
            if pixel_matrix[row][0]:
                dark_in_quiet += 1

        # Check right column
        for row in range(32):
            if pixel_matrix[row][31]:
                dark_in_quiet += 1

        # Quiet zone should be mostly light (allow a few dark pixels at corners)
        return dark_in_quiet < 10

    def _check_data_entropy(self, pixel_matrix):
        """Check that data region has reasonable variation (not all same)."""
        # Sample the data region (excluding finder patterns and timing)
        # Just check a 10x10 region in the middle-ish area
        dark_count = 0
        light_count = 0

        for row in range(10, 20):
            for col in range(10, 20):
                if pixel_matrix[row][col]:
                    dark_count += 1
                else:
                    light_count += 1

        # Should have both dark and light pixels
        # If one is 0, entropy is too low
        return dark_count > 0 and light_count > 0

    def test_conversion_instrumentation(self, emulator):
        """Verify conversion functions executed via instrumentation markers."""
        print("\n=== Conversion Instrumentation ===")

        # Check instrumentation markers
        convert_entry = emulator.memory[0xc409]
        convert_exit = emulator.memory[0xc40A]

        print(f"ConvertToTiles entry marker: ${convert_entry:02X} (expect $BB)")
        print(f"ConvertToTiles exit marker:  ${convert_exit:02X} (expect $CC)")

        assert convert_entry == 0xBB, "ConvertToTiles was not entered"
        assert convert_exit == 0xCC, "ConvertToTiles did not complete"

        # Check VRAM write addresses
        first_write_h = emulator.memory[0xc41A]
        first_write_l = emulator.memory[0xc41B]
        last_write_h = emulator.memory[0xc41C]
        last_write_l = emulator.memory[0xc41D]

        print(f"First VRAM write: ${first_write_h:02X}{first_write_l:02X} (expect $8010)")
        print(f"Last VRAM write:  ${last_write_h:02X}{last_write_l:02X} (expect $8110)")

        # UPDATED: First write is now to tile 1 at 0x8010 (tile 0 is white background)
        assert first_write_h == 0x80 and first_write_l == 0x10, \
            "First VRAM write address incorrect (expected $8010 for tile 1)"
        # After writing tile 16 (at 0x8100), HL advances to 0x8110
        assert last_write_h == 0x81 and last_write_l == 0x10, \
            "Last VRAM write address incorrect (should be $8110 after writing tiles 1-16)"


if __name__ == "__main__":
    # Allow running directly for quick testing
    pytest.main([__file__, "-v", "-s"])
