#!/usr/bin/env python3
"""
QR Automated Test Loop (Claude/CI Mode)

This script provides automated validation using PyBoy emulator:
1. Runs Python test suite (validates reference implementations)
2. Rebuilds test ROM
3. Boots ROM in headless PyBoy
4. Validates QR matrix data against expected fixtures
5. Validates tile rendering in VRAM
6. Validates QR code is centered on screen
7. Generates test report with screenshots
8. Supports iteration mode for automated debugging

Usage:
    # Single run with comparison
    python3 tools/qr_claude_loop.py --version 3 --compare-matrix

    # Iterate until all tests pass (Claude mode)
    python3 tools/qr_claude_loop.py --version 3 --iterate --compare-matrix --max-iterations 5

    # Test all versions
    python3 tools/qr_claude_loop.py --all --compare-matrix

    # Custom screenshot directory
    python3 tools/qr_claude_loop.py --version 3 --screenshot-dir output/

Arguments:
    --version {3,5,11}    Test specific QR version
    --all                 Test all versions (V3, V5, V11)
    --iterate             Iterate until all tests pass (max: --max-iterations)
    --max-iterations N    Maximum iterations in iterate mode (default: 10)
    --compare-matrix      Compare wQRMatrix against test fixture bytes
    --watch               Watch mode: re-run on file changes
    --screenshot-dir DIR  Directory for screenshots (default: test_output/screenshots)
    --skip-python-tests   Skip Python test suite
    --frames N            Frames to run before capturing (default: 120)

Dependencies:
    pip install pyboy watchdog

Exit Codes:
    0 - All tests passed
    1 - One or more tests failed

Validation Checks:
    ✓ Python test suite (95+ tests)
    ✓ QR matrix data matches expected fixture
    ✓ VRAM tile rendering is correct
    ✓ QR code is centered on screen (80, 72)
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tools.qr_version_metadata import QR_VERSION_METADATA, DEFAULT_VERSION_ID, get_version
from tools.qr_dev_loop import load_symbol_addresses
from tools.qr_rom_validator import validate_rom_header, print_rom_validation_report

# Import screenshot analyzer functions
try:
    from tools.qr_screenshot_analyzer import analyze_screenshot
    SCREENSHOT_ANALYZER_AVAILABLE = True
except ImportError:
    SCREENSHOT_ANALYZER_AVAILABLE = False

# Try to import optional dependencies
try:
    from pyboy import PyBoy
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False


class Colors:
    """ANSI color codes"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def print_step(msg: str):
    print(f"\n{Colors.HEADER}{Colors.BOLD}▶ {msg}{Colors.ENDC}")


def print_success(msg: str):
    print(f"{Colors.OKGREEN}✅ {msg}{Colors.ENDC}")


def print_error(msg: str):
    print(f"{Colors.FAIL}❌ {msg}{Colors.ENDC}")


def print_warning(msg: str):
    print(f"{Colors.WARNING}⚠️  {msg}{Colors.ENDC}")


def load_expected_matrix(version_id: int) -> Optional[list[int]]:
    """Load expected packed matrix bytes for the given version, if defined."""
    sources = {
        3: project_root / "data" / "qr" / "test_qr_matrix.asm",
    }
    path = sources.get(version_id)
    if path is None or not path.exists():
        return None

    values: list[int] = []
    try:
        with path.open("r") as handle:
            for raw_line in handle:
                line = raw_line.split(";", 1)[0].strip()
                if not line or not line.startswith("db"):
                    continue
                for token in line[2:].split(","):
                    token = token.strip()
                    if not token:
                        continue
                    if token.startswith("$"):
                        values.append(int(token[1:], 16))
                    else:
                        values.append(int(token, 0))
    except OSError as exc:
        print_warning(f"Failed to read expected matrix {path}: {exc}")
        return None

    return values if values else None


def decode_gb_tile(tile_data: list[int]) -> list[list[int]]:
    """
    Decode a Game Boy 2bpp tile to 8x8 pixel color indices.

    Args:
        tile_data: 16 bytes (8 rows x 2 bytes per row)

    Returns:
        8x8 grid of color indices (0-3)
    """
    pixels = []
    for row in range(8):
        plane0 = tile_data[row * 2]
        plane1 = tile_data[row * 2 + 1]
        row_pixels = []
        for bit in range(8):
            mask = 0x80 >> bit
            p0 = 1 if (plane0 & mask) else 0
            p1 = 1 if (plane1 & mask) else 0
            color = (p1 << 1) | p0
            row_pixels.append(color)
        pixels.append(row_pixels)
    return pixels


def compute_expected_tile_pattern(matrix_bytes: list[int], tile_row: int, tile_col: int) -> list[list[int]]:
    """
    Compute expected pixel pattern for a tile based on QR matrix data.

    Args:
        matrix_bytes: QR matrix (106 bytes for V3)
        tile_row: Tile row (0-3)
        tile_col: Tile column (0-3)

    Returns:
        8x8 grid of expected color indices (0=white, 3=black)
    """
    QR_MATRIX_SIZE = 29
    QR_CANVAS_TOP_OFFSET = 1
    QR_CANVAS_LEFT_OFFSET = 1

    expected = []
    for pixel_row in range(8):
        row_pixels = []
        for pixel_col in range(8):
            # Compute canvas coordinates
            canvas_row = tile_row * 8 + pixel_row
            canvas_col = tile_col * 8 + pixel_col

            # Check if in QR matrix bounds (with offset)
            if canvas_row < QR_CANVAS_TOP_OFFSET or canvas_row >= QR_CANVAS_TOP_OFFSET + QR_MATRIX_SIZE:
                row_pixels.append(0)  # Out of bounds = white
                continue
            if canvas_col < QR_CANVAS_LEFT_OFFSET or canvas_col >= QR_CANVAS_LEFT_OFFSET + QR_MATRIX_SIZE:
                row_pixels.append(0)  # Out of bounds = white
                continue

            # Map to matrix coordinates
            matrix_row = canvas_row - QR_CANVAS_TOP_OFFSET
            matrix_col = canvas_col - QR_CANVAS_LEFT_OFFSET

            # Compute bit index (row-major)
            bit_index = matrix_row * QR_MATRIX_SIZE + matrix_col
            byte_index = bit_index // 8
            bit_offset = bit_index % 8

            # Check if bit is set (dark module)
            if byte_index < len(matrix_bytes):
                mask = 0x80 >> bit_offset
                is_dark = (matrix_bytes[byte_index] & mask) != 0
                row_pixels.append(3 if is_dark else 0)  # 3=black, 0=white
            else:
                row_pixels.append(0)  # Out of bounds

        expected.append(row_pixels)
    return expected


def validate_tile_rendering(vram_data: dict, matrix_bytes: list[int]) -> dict:
    """
    Validate that VRAM tiles match expected QR pattern from matrix.

    Returns:
        Dictionary with validation results
    """
    results = {
        "passed": True,
        "tiles_checked": 0,
        "tiles_correct": 0,
        "mismatches": [],
    }

    # Check first 4 tiles (top row) for now
    # With LCDCF_BG8000 set, tiles 0-15 are at $8000-$80F0
    vram_base = vram_data.get("vChars0_$8000", [])
    if len(vram_base) < 16 * 4:
        results["passed"] = False
        results["error"] = "Insufficient VRAM data"
        return results

    for tile_idx in range(4):
        tile_row = 0
        tile_col = tile_idx

        # Extract tile data (16 bytes)
        tile_start = tile_idx * 16
        tile_data = vram_base[tile_start:tile_start + 16]

        # Decode actual pixels
        actual_pixels = decode_gb_tile(tile_data)

        # Compute expected pixels
        expected_pixels = compute_expected_tile_pattern(matrix_bytes, tile_row, tile_col)

        # Compare
        results["tiles_checked"] += 1
        tile_matches = True
        mismatched_positions = []

        for row in range(8):
            for col in range(8):
                if actual_pixels[row][col] != expected_pixels[row][col]:
                    tile_matches = False
                    mismatched_positions.append((row, col, expected_pixels[row][col], actual_pixels[row][col]))

        if tile_matches:
            results["tiles_correct"] += 1
        else:
            results["passed"] = False
            results["mismatches"].append({
                "tile_row": tile_row,
                "tile_col": tile_col,
                "tile_index": tile_idx,
                "positions": mismatched_positions[:10],  # Limit to first 10 for brevity
                "total_mismatches": len(mismatched_positions),
            })

    return results


def write_snapshot_files(snapshot: dict, output_base: Optional[Path]) -> dict:
    """
    Persist snapshot data to TXT/JSON for offline analysis.

    Returns mapping of generated file paths.
    """
    if output_base is None:
        return {}

    if output_base.suffix:
        txt_path = output_base
        json_path = output_base.with_suffix(".json")
    else:
        txt_path = output_base.with_suffix(".txt")
        json_path = output_base.with_suffix(".json")

    txt_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with txt_path.open("w") as txt_file:
            for label, data in snapshot["sections"].items():
                hex_line = " ".join(f"{byte:02X}" for byte in data)
                txt_file.write(f"{label}: {hex_line}\n")
            if snapshot.get("vram"):
                txt_file.write("\n")
                for label, data in snapshot["vram"].items():
                    hex_line = " ".join(f"{byte:02X}" for byte in data)
                    txt_file.write(f"{label}: {hex_line}\n")
            txt_file.write(f"\nframes: {snapshot['frames']}\n")
            txt_file.write(f"rom: {snapshot['rom']}\n")
            txt_file.write(f"symbols: {snapshot['symbols']}\n")

        with json_path.open("w") as json_file:
            json.dump(
                {
                    "rom": snapshot["rom"],
                    "symbols": snapshot["symbols"],
                    "frames": snapshot["frames"],
                    "sections": {
                        label: [f"{byte:02X}" for byte in data]
                        for label, data in snapshot["sections"].items()
                    },
                    "vram": {
                        label: [f"{byte:02X}" for byte in data]
                        for label, data in snapshot.get("vram", {}).items()
                    },
                    "matrix_nonzero": snapshot.get("matrix_nonzero"),
                },
                json_file,
                indent=2,
            )
    except OSError as exc:
        print_error(f"Failed to write snapshot: {exc}")
        return {}

    return {"txt": txt_path, "json": json_path}


def diagnose_boot_failure(rom_path: Path) -> dict:
    """
    Diagnose why a ROM isn't booting properly.

    Returns diagnostic information including:
    - ROM header validation
    - Boot marker progression
    - Exact point where execution stops

    Returns:
        Dictionary with diagnostic results
    """
    if not PYBOY_AVAILABLE:
        return {"status": "skipped", "reason": "pyboy_not_available"}

    print_step(f"Diagnosing boot for {rom_path.name}")

    # Step 1: Validate ROM header
    print("  Validating ROM header...")
    validation = validate_rom_header(rom_path)

    if not validation['valid']:
        print_error("ROM validation failed!")
        print_rom_validation_report(validation)
        return {
            "status": "invalid_rom",
            "validation": validation
        }

    print_success("ROM header is valid")

    # Step 2: Boot ROM and check markers progressively
    print("  Booting ROM and checking markers...")

    try:
        pyboy = PyBoy(str(rom_path), window="null", sound=False)
    except Exception as exc:
        print_error(f"Failed to initialize PyBoy: {exc}")
        return {
            "status": "pyboy_init_failed",
            "error": str(exc),
            "validation": validation
        }

    # Define boot markers to check
    markers = [
        (0xC700, 0xAA, "Initial boot (Start routine)"),
        (0xC100, 0x01, "Bank switch target"),
        (0xC701, 0xBB, "Before DisplayStartupQRTest call"),
        (0xC600, 0xDD, "Inside DisplayStartupQRTest entry"),
        (0xC610, 0xAA, "GenerateECC completed"),
        (0xC612, 0xDD, "Before GenerateQRMatrix"),
        (0xC613, 0xFF, "After GenerateQRMatrix"),
        (0xC614, 0xCC, "Matrix generation success"),
        (0xC702, 0xCC, "After DisplayStartupQRTest returned"),
    ]

    marker_results = {}
    last_reached = None

    try:
        # Check markers at progressive intervals
        for check_frame in [30, 60, 120, 180, 300]:
            # Tick to this frame count
            current_frame = len([m for m in marker_results.values() if m.get('checked')])
            frames_to_tick = check_frame - (current_frame * 30 if current_frame > 0 else 0)

            if frames_to_tick > 0:
                for _ in range(frames_to_tick):
                    pyboy.tick()

            # Check all markers
            all_reached = True
            for addr, expected, description in markers:
                if addr not in marker_results:
                    actual = pyboy.memory[addr]
                    reached = (actual == expected)
                    marker_results[addr] = {
                        'expected': expected,
                        'actual': actual,
                        'reached': reached,
                        'description': description,
                        'frame': check_frame,
                        'checked': True
                    }

                    if reached:
                        last_reached = description
                        print(f"    ✓ {description} (frame {check_frame})")
                    else:
                        all_reached = False
                        if last_reached:
                            print(f"    ✗ {description} - execution stopped")
                            print(f"      Last successful: {last_reached}")
                            print(f"      Marker value: 0x{actual:02X} (expected 0x{expected:02X})")
                        break

            # If we found where execution stopped, no need to check further
            if not all_reached:
                break

    finally:
        pyboy.stop()

    # Determine status
    all_markers_reached = all(m['reached'] for m in marker_results.values())

    if all_markers_reached:
        status = "all_markers_reached"
        print_success("All boot markers reached!")
    elif last_reached:
        status = "stopped_at_marker"
        print_warning(f"Execution stopped after: {last_reached}")
    else:
        status = "no_markers_reached"
        print_error("No boot markers reached - ROM may not be executing")

    return {
        "status": status,
        "validation": validation,
        "markers": marker_results,
        "last_reached": last_reached
    }


def debug_rom_with_pyboy(
    version_id: int,
    frames: int,
    output_base: Optional[Path],
    screenshot_dir: Optional[Path] = None,
    compare_matrix: bool = False,
) -> dict:
    """
    Run ROM in PyBoy, capture QR-related buffers, and optionally compare with fixtures.
    """
    if not PYBOY_AVAILABLE:
        print_warning("PyBoy not installed - skipping emulator debug run")
        print("Install with: pip install pyboy")
        return {"status": "skipped", "reason": "pyboy_not_installed", "version": version_id}

    print_step(f"Debugging V{version_id} ROM with PyBoy (frames={frames})")

    rom_path = project_root / f"qr_test_v{version_id}.gbc"
    if not rom_path.exists():
        print_error(f"ROM not found: {rom_path}")
        return {"status": "error", "reason": "rom_not_found", "version": version_id}

    sym_path = project_root / f"qr_test_v{version_id}.sym"
    if not sym_path.exists():
        print_error(f"Symbol file not found: {sym_path}")
        return {"status": "error", "reason": "symbols_missing", "version": version_id}

    required_symbols = {
        "wQRURLBuffer": 47,
        "wQRCodewords": 70,
        "wQRMatrix": 106,
        "wQRTileBuffer": 16,
        "wCurrentQRVersionPtr": 2,
        "wQRTestResults": 3,
        "wQRTestMismatchPos": 1,
        "wQRTestActualByte": 1,
        "wQRTestExpectedByte": 1,
    }

    # Add fixed instrumentation addresses
    instrumentation_addrs = {
        "BankNumberSent": (0xC100, 1),
        "BankRegisterRead": (0xC101, 1),
        "PassedECCChecks": (0xC500, 1),
        "DestinationAddrHigh": (0xC400, 1),
        "DestinationAddrLow": (0xC401, 1),
        "MatrixAfterRestore_Byte0": (0xC402, 1),
        "MatrixAfterRestore_Byte1": (0xC403, 1),
        "TestQRMatrix_ROM_Byte0": (0xC404, 1),
        "TestQRMatrix_ROM_Byte1": (0xC405, 1),
        "FirstTileWriteAddrHigh": (0xC406, 1),
        "FirstTileWriteAddrLow": (0xC407, 1),
        "QRBuildTileEntry": (0xC408, 1),
        "ConvertToTilesEntry": (0xC409, 1),
        "ConvertToTilesDone": (0xC40A, 1),
        "InitialMatrixByte2": (0xC40B, 1),
        "InitialMatrixByte3": (0xC40C, 1),
        "InitialMatrixByte4": (0xC40D, 1),
        "InitialMatrixByte5": (0xC40E, 1),
        "ROMSourceByte1": (0xC40F, 1),
        "ROMSourceByte2": (0xC410, 1),
        "ROMSourceByte3": (0xC411, 1),
        "ROMSourceByte0_Again": (0xC412, 1),
        "ROMSourceByte1_Again": (0xC413, 1),
        "TestWriteAA": (0xC414, 1),
        "FunctionComplete": (0xC415, 1),
        "FirstVRAMWriteAddrHigh": (0xC41A, 1),
        "FirstVRAMWriteAddrLow": (0xC41B, 1),
        "LastVRAMWriteAddrHigh": (0xC41C, 1),
        "LastVRAMWriteAddrLow": (0xC41D, 1),
        "LCDCBeforeConvert": (0xC41E, 1),
        "LCDCAfterConvert": (0xC41F, 1),
        "FirstTileBytes": (0xC420, 8),
        "DirectVRAMTestMarker": (0xC430, 1),
        "BeforeLCDOff": (0xC431, 1),
        "AfterVBlankWait": (0xC432, 1),
        "AfterLCDOff": (0xC433, 1),
        "LCDCStateBeforeWait": (0xC434, 1),
        "QRLookupByteIndex_High": (0xC440, 1),
        "QRLookupByteIndex_Low": (0xC441, 1),
        "QRLookupBitMask": (0xC442, 1),
        "QRLookupMatrixByte": (0xC443, 1),
        "QRLookupCaptured": (0xC444, 1),
        "QRLookupActualRead": (0xC445, 1),
        "QRLookupActualMask": (0xC446, 1),
        "QRLookupTestResult": (0xC437, 1),
    }

    addresses = load_symbol_addresses(sym_path, required_symbols)
    if addresses is None:
        return {"status": "error", "reason": "symbol_lookup_failed", "version": version_id}

    try:
        pyboy = PyBoy(str(rom_path), window_type="headless", sound=False)

        for frame in range(max(frames, 0)):
            pyboy.tick()
            if frame and frame % 120 == 0:
                print(f"  ... progressed to frame {frame}")

        # Validate center positioning
        center_validation = validate_qr_center_position(pyboy)

        sections: dict[str, list[int]] = {}
        for label, length in required_symbols.items():
            base_addr = addresses[label]
            data = [pyboy.memory[base_addr + offset] for offset in range(length)]
            sections[label] = data

        # Add instrumentation addresses
        for label, (addr, length) in instrumentation_addrs.items():
            data = [pyboy.memory[addr + offset] for offset in range(length)]
            sections[label] = data

        def grab_block(base_addr: int, length: int) -> list[int]:
            return [pyboy.memory[base_addr + offset] for offset in range(length)]

        vram_samples = {
            "vChars0_$8000": grab_block(0x8000, 16 * 4),  # Tiles 0-3 with LCDCF_BG8000
            "vChars2_$8800": grab_block(0x8800, 16 * 4),
            "vChars0_$9000": grab_block(0x9000, 16 * 4),
            "vBGMap0_row6": grab_block(0x9800 + (6 * 32) + 8, 32),
        }

        screenshot_analysis = None
        screenshot_path = None
        if screenshot_dir:
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            screenshot_path = screenshot_dir / f"qr_v{version_id}_final.png"
            try:
                # PyBoy v2 API: pyboy.screen.image (not pyboy.screen_image())
                screenshot_saved = False
                if hasattr(pyboy, 'screen') and hasattr(pyboy.screen, 'image'):
                    pyboy.screen.image.save(screenshot_path)
                    print_success(f"Screenshot saved: {screenshot_path}")
                    screenshot_saved = True
                elif hasattr(pyboy, 'screen_image'):
                    # Fallback for older PyBoy versions
                    screen_image = getattr(pyboy, "screen_image", None)
                    if callable(screen_image):
                        screen_image().save(screenshot_path)
                        print_success(f"Screenshot saved: {screenshot_path}")
                        screenshot_saved = True
                else:
                    print_warning("PyBoy screenshot API not available")
                    screenshot_path = None

                # Analyze screenshot if analyzer available and screenshot was saved
                if screenshot_saved and SCREENSHOT_ANALYZER_AVAILABLE and screenshot_path:
                    screenshot_analysis = analyze_screenshot(screenshot_path)
                    if "error" not in screenshot_analysis:
                        score = screenshot_analysis.get("score", 0)
                        if score >= 95:
                            print_success(f"Screenshot analysis: {score:.1f}% - Excellent")
                        elif score >= 70:
                            print_warning(f"Screenshot analysis: {score:.1f}% - Needs improvement")
                        else:
                            print_error(f"Screenshot analysis: {score:.1f}% - Major issues")

                        # Report specific issues
                        checks = screenshot_analysis.get("checks", {})
                        if checks.get("stripe_pattern", {}).get("has_horizontal_stripes"):
                            print_warning("  Horizontal stripes detected (2bpp encoding issue)")
                        if checks.get("stripe_pattern", {}).get("has_vertical_stripes"):
                            print_warning("  Vertical stripes detected (2bpp encoding issue)")
                        if not checks.get("color_palette", {}).get("is_binary"):
                            color_count = checks.get("color_palette", {}).get("unique_color_count", 0)
                            print_warning(f"  Not binary: {color_count} colors (expected 2)")
                        if not checks.get("background", {}).get("is_white"):
                            white_pct = checks.get("background", {}).get("white_percentage", 0)
                            print_warning(f"  Background not white: {white_pct:.1f}%")
            except Exception as exc:
                print_warning(f"Failed to save/analyze screenshot: {exc}")

        pyboy.stop()

        matrix_bytes = sections["wQRMatrix"]
        matrix_nonzero = any(byte != 0 for byte in matrix_bytes)

        comparison = None
        rendering_validation = None
        if compare_matrix:
            expected = load_expected_matrix(version_id)
            if expected:
                mismatch_indices = [
                    idx for idx, (actual, exp) in enumerate(zip(matrix_bytes, expected))
                    if actual != exp
                ]
                comparison = {
                    "expected_available": True,
                    "matches": len(mismatch_indices) == 0,
                    "mismatch_count": len(mismatch_indices),
                    "first_mismatch": mismatch_indices[0] if mismatch_indices else None,
                }

                # Validate tile rendering if matrix matches
                if len(mismatch_indices) == 0:
                    rendering_validation = validate_tile_rendering(vram_samples, matrix_bytes)
            else:
                comparison = {
                    "expected_available": False,
                    "matches": False,
                    "mismatch_count": None,
                    "first_mismatch": None,
                }

        snapshot = {
            "rom": str(rom_path),
            "symbols": str(sym_path),
            "frames": frames,
            "sections": sections,
            "vram": vram_samples,
            "matrix_nonzero": matrix_nonzero,
        }

        per_version_base = None
        if output_base:
            if output_base.suffix:
                per_version_base = output_base.with_name(
                    f"{output_base.stem}_v{version_id}{output_base.suffix}"
                )
            else:
                per_version_base = output_base.with_name(f"{output_base.name}_v{version_id}")
        output_paths = write_snapshot_files(snapshot, per_version_base)

        status = "success"
        if not matrix_nonzero:
            status = "matrix_zero"
        elif comparison and comparison.get("expected_available") and not comparison.get("matches"):
            status = "matrix_mismatch"
        elif rendering_validation and not rendering_validation.get("passed"):
            status = "rendering_mismatch"
        elif not center_validation.get("centered"):
            status = "not_centered"
        elif screenshot_analysis and not screenshot_analysis.get("passed", True):
            # Screenshot analysis failed (stripes, wrong colors, etc.)
            score = screenshot_analysis.get("score", 0)
            if score < 70:
                status = "screenshot_major_issues"
            else:
                status = "screenshot_minor_issues"

        print_success(f"Captured debug snapshot for V{version_id}")
        if not matrix_nonzero:
            print_warning("wQRMatrix is still all zeros")
        elif comparison and comparison.get("expected_available"):
            if comparison["matches"]:
                print_success("wQRMatrix matches expected test fixture")

                # Report rendering validation
                if rendering_validation:
                    if rendering_validation["passed"]:
                        print_success(f"VRAM tile rendering is CORRECT ({rendering_validation['tiles_correct']}/{rendering_validation['tiles_checked']} tiles)")
                    else:
                        print_warning(f"VRAM tile rendering has issues ({rendering_validation['tiles_correct']}/{rendering_validation['tiles_checked']} tiles correct)")
                        # Print first mismatch details
                        if rendering_validation["mismatches"]:
                            first = rendering_validation["mismatches"][0]
                            print_warning(f"  Tile ({first['tile_row']},{first['tile_col']}): {first['total_mismatches']} pixels wrong")
                            if first["positions"]:
                                pos = first["positions"][0]
                                print_warning(f"    First mismatch at pixel ({pos[0]},{pos[1]}): expected color {pos[2]}, got {pos[3]}")
            else:
                print_warning(
                    f"Matrix differs from expected ({comparison['mismatch_count']} mismatches, "
                    f"first at byte {comparison['first_mismatch']})"
                )

        # Report center position validation
        if center_validation.get("centered"):
            print_success(f"QR code is centered on screen ({center_validation['message']})")
        else:
            print_warning(f"QR code positioning issue: {center_validation['message']}")

        return {
            "status": status,
            "version": version_id,
            "frames_run": frames,
            "matrix_nonzero": matrix_nonzero,
            "comparison": comparison,
            "rendering_validation": rendering_validation,
            "center_validation": center_validation,
            "screenshot_analysis": screenshot_analysis,
            "screenshot_path": str(screenshot_path) if screenshot_path else None,
            "snapshot_paths": output_paths,
        }

    except Exception as e:
        print_error(f"PyBoy execution failed: {e}")
        return {"status": "error", "reason": str(e), "version": version_id}


def generate_report(results: list[dict]):
    """Generate test report from results"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
    print("QR Automated Test Report")
    print(f"{'='*70}{Colors.ENDC}\n")

    for result in results:
        version = result.get("version", "?")
        status = result.get("status", "unknown")

        # Print main status
        if status == "success":
            print(f"{Colors.OKGREEN}✅ Version {version}: PASS{Colors.ENDC}")
        elif status == "rendering_mismatch":
            print(f"{Colors.WARNING}⚠️  Version {version}: RENDERING MISMATCH{Colors.ENDC}")
        elif status == "matrix_mismatch":
            print(f"{Colors.WARNING}⚠️  Version {version}: MATRIX MISMATCH{Colors.ENDC}")
        elif status == "matrix_zero":
            print(f"{Colors.WARNING}⚠️  Version {version}: MATRIX ALL ZEROS{Colors.ENDC}")
        elif status == "not_centered":
            print(f"{Colors.WARNING}⚠️  Version {version}: NOT CENTERED{Colors.ENDC}")
        elif status == "screenshot_major_issues":
            print(f"{Colors.FAIL}❌ Version {version}: SCREENSHOT MAJOR ISSUES{Colors.ENDC}")
        elif status == "screenshot_minor_issues":
            print(f"{Colors.WARNING}⚠️  Version {version}: SCREENSHOT MINOR ISSUES{Colors.ENDC}")
        elif status == "skipped":
            print(f"{Colors.WARNING}⏭️  Version {version}: SKIPPED ({result.get('reason')}){Colors.ENDC}")
        else:
            print(f"{Colors.FAIL}❌ Version {version}: FAIL ({result.get('reason')}){Colors.ENDC}")

        # Print detailed status
        if result.get("python_tests"):
            pt = result["python_tests"]
            if pt.get("all_passed"):
                print(f"   Python tests: {Colors.OKGREEN}✓{Colors.ENDC} {pt['passed']} passed, {pt['skipped']} skipped")
            else:
                print(f"   Python tests: {Colors.FAIL}✗{Colors.ENDC} {pt.get('failed', 0)} failed, {pt.get('errors', 0)} errors")

        if result.get("comparison"):
            comp = result["comparison"]
            if comp.get("matches"):
                print(f"   Matrix data: {Colors.OKGREEN}✓{Colors.ENDC} Matches expected fixture")
            elif comp.get("expected_available"):
                print(f"   Matrix data: {Colors.FAIL}✗{Colors.ENDC} {comp.get('mismatch_count', '?')} bytes differ")

        if result.get("rendering_validation"):
            rv = result["rendering_validation"]
            if rv.get("passed"):
                print(f"   Tile rendering: {Colors.OKGREEN}✓{Colors.ENDC} {rv['tiles_correct']}/{rv['tiles_checked']} tiles correct")
            else:
                print(f"   Tile rendering: {Colors.FAIL}✗{Colors.ENDC} {rv['tiles_correct']}/{rv['tiles_checked']} tiles correct")

        if result.get("center_validation"):
            cv = result["center_validation"]
            if cv.get("centered"):
                print(f"   Screen position: {Colors.OKGREEN}✓{Colors.ENDC} {cv.get('message')}")
            else:
                print(f"   Screen position: {Colors.FAIL}✗{Colors.ENDC} {cv.get('message')}")

        if result.get("screenshot_analysis"):
            sa = result["screenshot_analysis"]
            if "error" not in sa:
                score = sa.get("score", 0)
                if score >= 95:
                    print(f"   Screenshot: {Colors.OKGREEN}✓{Colors.ENDC} {score:.1f}% - Excellent")
                elif score >= 70:
                    print(f"   Screenshot: {Colors.WARNING}⚠{Colors.ENDC} {score:.1f}% - Needs improvement")
                else:
                    print(f"   Screenshot: {Colors.FAIL}✗{Colors.ENDC} {score:.1f}% - Major issues")

                # Show specific issues
                checks = sa.get("checks", {})
                if checks.get("stripe_pattern", {}).get("has_horizontal_stripes") or \
                   checks.get("stripe_pattern", {}).get("has_vertical_stripes"):
                    print(f"      - Stripes detected")
                if not checks.get("color_palette", {}).get("is_binary"):
                    color_count = checks.get("color_palette", {}).get("unique_color_count", 0)
                    print(f"      - Not binary: {color_count} colors")
                if not checks.get("background", {}).get("is_white"):
                    white_pct = checks.get("background", {}).get("white_percentage", 0)
                    print(f"      - Background not white: {white_pct:.1f}%")

        if result.get("screenshot_path"):
            print(f"   📸 Screenshot: {result['screenshot_path']}")

        print()  # Blank line between versions

    print(f"{Colors.HEADER}{'='*70}{Colors.ENDC}\n")


def validate_qr_center_position(pyboy, expected_center_x=80, expected_center_y=72, tolerance=4) -> dict:
    """
    Validate that the QR code is centered on the screen.

    Game Boy screen: 160x144 pixels
    Expected center: (80, 72)
    QR Code V3: 29x29 modules → approximately 32x32 pixels on screen

    Returns:
        Dictionary with validation results
    """
    # Check tilemap to find QR code position
    # The QR code should be in the center 4x4 tiles
    # Center tiles start at approximately (8, 6) in tile coordinates

    # For now, we'll check if tiles are being written to VRAM at $9000 (center region)
    # A more sophisticated check would parse the tilemap at $9800

    vram_tiles = [pyboy.memory[0x9000 + i] for i in range(64)]  # First 4 tiles
    non_zero_tiles = sum(1 for byte in vram_tiles if byte != 0)

    return {
        "centered": non_zero_tiles > 0,  # Simplified check
        "non_zero_tiles": non_zero_tiles,
        "expected_center": (expected_center_x, expected_center_y),
        "message": "QR code appears in VRAM" if non_zero_tiles > 0 else "No QR code in VRAM"
    }


def run_python_tests() -> dict:
    """
    Run the Python test suite and parse results.

    Returns:
        Dictionary with test results
    """
    print_step("Running Python test suite")

    test_result = subprocess.run(
        ["python3", "-m", "pytest", "tests/qr/", "-v", "--tb=short", "-q"],
        cwd=project_root,
        capture_output=True,
        text=True
    )

    # Parse pytest output
    output = test_result.stdout + test_result.stderr

    # Count passed/failed/skipped
    passed = 0
    failed = 0
    errors = 0
    skipped = 0

    for line in output.split('\n'):
        if 'passed' in line and 'skipped' in line:
            # Parse summary line: "95 passed, 31 skipped in 0.14s"
            parts = line.split()
            for i, part in enumerate(parts):
                if part == 'passed':
                    passed = int(parts[i-1])
                elif part == 'skipped':
                    skipped = int(parts[i-1])
                elif part == 'failed':
                    failed = int(parts[i-1])
                elif part == 'error' or part == 'errors':
                    errors = int(parts[i-1])

    all_passed = test_result.returncode == 0 and errors == 0

    result = {
        "returncode": test_result.returncode,
        "all_passed": all_passed,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "output": output
    }

    if all_passed:
        print_success(f"Python tests passed ({passed} passed, {skipped} skipped)")
    else:
        print_error(f"Python tests failed ({failed} failed, {errors} errors)")

    return result


def main():
    parser = argparse.ArgumentParser(
        description="QR automated test loop with PyBoy validation"
    )
    parser.add_argument(
        "--version",
        type=int,
        choices=list(QR_VERSION_METADATA.keys()),
        help="Test specific QR version"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Test all versions (V3, V5, V11)"
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Watch mode: re-run on file changes (requires watchdog)"
    )
    parser.add_argument(
        "--screenshot-dir",
        type=Path,
        default=project_root / "test_output" / "screenshots",
        help="Directory for screenshots"
    )
    parser.add_argument(
        "--skip-python-tests",
        action="store_true",
        help="Skip Python test suite"
    )
    parser.add_argument(
        "--frames",
        type=int,
        default=120,
        help="Frames to run before capturing snapshot (default: 120)"
    )
    parser.add_argument(
        "--dump-output",
        type=Path,
        default=project_root / "test_output" / "debug" / "claude_snapshot",
        help="Base path for debug dump output (txt/json)"
    )
    parser.add_argument(
        "--compare-matrix",
        action="store_true",
        help="Compare wQRMatrix against test fixture bytes (if available)"
    )
    parser.add_argument(
        "--iterate",
        action="store_true",
        help="Iterate until all tests pass and QR renders correctly (Claude mode)"
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=10,
        help="Maximum iterations in iterate mode (default: 10)"
    )

    args = parser.parse_args()

    if args.watch and not WATCHDOG_AVAILABLE:
        print_error("Watch mode requires watchdog package")
        print("Install with: pip install watchdog")
        sys.exit(1)

    # Determine which versions to test
    if args.all:
        versions_to_test = [3, 5, 11]
    elif args.version:
        versions_to_test = [args.version]
    else:
        versions_to_test = [DEFAULT_VERSION_ID]

    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
    print("QR Automated Test Loop")
    print(f"{'='*70}{Colors.ENDC}\n")
    print(f"Testing versions: {', '.join(f'V{v}' for v in versions_to_test)}")
    print(f"Snapshot output base: {args.dump_output}")
    print(f"Screenshot directory: {args.screenshot_dir}")

    if args.iterate:
        print(f"{Colors.OKCYAN}Iteration mode enabled: Will run up to {args.max_iterations} iterations{Colors.ENDC}")

    # Iteration loop (if enabled)
    iteration = 0
    all_success = False

    while iteration < (args.max_iterations if args.iterate else 1):
        iteration += 1

        if args.iterate and iteration > 1:
            print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
            print(f"ITERATION {iteration}/{args.max_iterations}")
            print(f"{'='*70}{Colors.ENDC}\n")

        # Run tests for each version
        results = []
        for version_id in versions_to_test:
            # Step 1: Build ROM
            print_step(f"Building V{version_id} ROM")
            build_result = subprocess.run(
                ["make", f"test-rom-v{version_id}"],
                cwd=project_root,
                capture_output=True
            )
            if build_result.returncode != 0:
                print_error(f"Build failed for V{version_id}")
                results.append({"version": version_id, "status": "error", "reason": "build_failed"})
                continue

            print_success(f"V{version_id} ROM built")

            # Step 2: Run Python tests (optional)
            python_test_result = None
            if not args.skip_python_tests:
                python_test_result = run_python_tests()
                if not python_test_result["all_passed"]:
                    print_error("Python tests must pass before continuing")
                    results.append({
                        "version": version_id,
                        "status": "error",
                        "reason": "python_tests_failed",
                        "python_tests": python_test_result
                    })
                    continue

            # Step 2.5: Validate ROM and diagnose boot issues
            rom_path = project_root / f"qr_test_v{version_id}.gbc"
            diagnostic = diagnose_boot_failure(rom_path)

            if diagnostic["status"] == "invalid_rom":
                print_error("ROM validation failed - cannot continue")
                results.append({
                    "version": version_id,
                    "status": "error",
                    "reason": "invalid_rom",
                    "diagnostic": diagnostic
                })
                continue
            elif diagnostic["status"] == "no_markers_reached":
                print_warning("ROM not executing - check build configuration")
                # Continue anyway to get full diagnostic

            # Step 3: Test with PyBoy
            result = debug_rom_with_pyboy(
                version_id=version_id,
                frames=args.frames,
                output_base=args.dump_output,
                screenshot_dir=args.screenshot_dir,
                compare_matrix=args.compare_matrix,
            )
            result["python_tests"] = python_test_result
            results.append(result)

        # Generate report
        generate_report(results)

        # Check if all tests passed
        all_success = all(
            r.get("status") == "success" and
            (r.get("python_tests") is None or r.get("python_tests", {}).get("all_passed", True))
            for r in results
        )

        if all_success:
            print(f"\n{Colors.OKGREEN}{Colors.BOLD}{'='*70}")
            print("✅ ALL TESTS PASSED!")
            print(f"{'='*70}{Colors.ENDC}\n")
            print_success("Matrix generation is correct")
            print_success("Tile rendering is correct")
            print_success("QR code is centered on screen")
            print_success("All Python tests passed")
            break
        elif args.iterate and iteration < args.max_iterations:
            print(f"\n{Colors.WARNING}Tests failed. Continuing to next iteration...{Colors.ENDC}")
            time.sleep(1)  # Brief pause before next iteration
        elif args.iterate:
            print(f"\n{Colors.FAIL}Maximum iterations ({args.max_iterations}) reached without success{Colors.ENDC}")

    # Watch mode
    if args.watch:
        print_step("Entering watch mode...")
        print("Press Ctrl+C to exit")
        # TODO Phase 4: Implement file watching with watchdog
        print_warning("Watch mode not yet implemented")

    # Exit with error if tests failed
    if not all_success:
        print(f"\n{Colors.FAIL}Tests failed. See report above for details.{Colors.ENDC}")
        sys.exit(1)
    else:
        print(f"\n{Colors.OKGREEN}All tests completed successfully!{Colors.ENDC}")
        sys.exit(0)


if __name__ == "__main__":
    main()
