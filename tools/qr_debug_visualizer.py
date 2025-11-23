#!/usr/bin/env python3
"""
Visualize QR data placement and RAM state from the test ROM.

Workflow:
  python3 tools/qr_debug_visualizer.py \
      --rom qr_test_v3.gbc \
      --frames 1200 \
      --log test_output/asm_zigzag_log.txt \
      --output-prefix test_output/qr_debug_viz

Outputs:
  - PNG comparing ASM matrix vs Python reference with mismatches highlighted.
  - Text/JSON dump of key QR buffers (codewords, matrix, zigzag temps, etc.).
  - Console summary of the first data-placement mismatch (zigzag order).

The script can ingest either:
  - A saved asm_zigzag_log.txt (index row col bit), or
  - Direct RAM state from the running ROM (wQRMatrix + zigzag order).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

try:
    from PIL import Image, ImageDraw
except ImportError as exc:
    raise SystemExit("Pillow is required. Install with: pip install pillow") from exc

# Project imports
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "tests" / "qr"))

from tests.qr.gb_harness import GameBoyTestHarness  # noqa: E402
from tests.qr.test_alphanumeric import AlphanumericEncoder  # noqa: E402
from tests.qr.test_ecc import QRReedSolomon  # noqa: E402
from tests.qr.test_matrix import QRMatrixGenerator  # noqa: E402
from tools.qr_version_metadata import DEFAULT_VERSION_ID, get_version  # noqa: E402

DEFAULT_URL = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
MATRIX_SIZE = 29
MATRIX_BYTES = 106
DATA_CODEWORDS = 70  # V3-L total codewords (data + ECC)


def load_symbols(sym_path: Path) -> Dict[str, int]:
    """Load symbol addresses from an RGBDS .sym file."""
    symbols: Dict[str, int] = {}
    with sym_path.open() as handle:
        for raw in handle:
            parts = raw.strip().split()
            if len(parts) < 2 or ":" not in parts[0]:
                continue
            try:
                _, addr_hex = parts[0].split(":", 1)
                symbols[parts[1]] = int(addr_hex, 16)
            except ValueError:
                continue
    return symbols


def bytes_to_matrix(data: Sequence[int], size: int = MATRIX_SIZE) -> List[List[bool]]:
    """Convert packed bytes (MSB first) to a boolean matrix."""
    matrix: List[List[bool]] = []
    bit_index = 0
    for _ in range(size):
        row_bits: List[bool] = []
        for _ in range(size):
            byte_index = bit_index // 8
            bit_offset = 7 - (bit_index % 8)
            if byte_index < len(data):
                bit_value = (data[byte_index] >> bit_offset) & 1
                row_bits.append(bool(bit_value))
            else:
                row_bits.append(False)
            bit_index += 1
        matrix.append(row_bits)
    return matrix


def zigzag_sequence(size: int = MATRIX_SIZE) -> List[Tuple[int, int]]:
    """Return full zigzag traversal (includes reserved modules)."""
    seq: List[Tuple[int, int]] = []
    col = size - 1
    direction = -1  # -1 = up, +1 = down

    while col > 0:
        if col == 6:
            col -= 1  # skip timing column

        for offset in range(size):
            row = size - 1 - offset if direction == -1 else offset
            seq.append((row, col))
            seq.append((row, col - 1))

        col -= 2
        direction *= -1

    return seq


def is_reserved(row: int, col: int, size: int = MATRIX_SIZE) -> bool:
    """Mirror the Python reference reserved-module rules for V3."""
    # Finder + separators (8x8)
    if row < 9 and col < 9:
        return True
    if row < 9 and col >= size - 8:
        return True
    if row >= size - 8 and col < 9:
        return True

    # Timing patterns
    if row == 6 or col == 6:
        return True

    # Alignment pattern
    if abs(row - 22) <= 2 and abs(col - 22) <= 2:
        return True

    # Format info areas
    if row == 8 and col < 9:
        return True
    if col == 8 and row < 9:
        return True
    if row == 8 and col >= size - 8:
        return True
    if col == 8 and row >= size - 7:
        return True

    return False


def data_order(size: int = MATRIX_SIZE) -> List[Tuple[int, int]]:
    """Zigzag order filtered to non-reserved data modules."""
    reserved = {(r, c) for r in range(size) for c in range(size) if is_reserved(r, c, size)}
    return [pos for pos in zigzag_sequence(size) if pos not in reserved]


def parse_debug_log(log_path: Path) -> List[Dict[str, int]]:
    """Parse asm_zigzag_log style output: 'idx  row  col  bit' per line."""
    entries: List[Dict[str, int]] = []
    pattern = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)")
    for line in log_path.read_text().splitlines():
        match = pattern.match(line)
        if not match:
            continue
        idx, row, col, bit = (int(group) for group in match.groups())
        entries.append({"index": idx, "row": row, "col": col, "bit": bit})
    return entries


def capture_ram_section(
    harness: GameBoyTestHarness,
    symbols: Dict[str, int],
    name: str,
    length: int,
) -> Optional[Dict[str, object]]:
    """Read a named RAM section if present."""
    if name not in symbols:
        return None
    addr = symbols[name]
    raw = harness.read_memory(addr, length)
    return {
        "addr": f"0x{addr:04X}",
        "length": length,
        "bytes": [f"{b:02X}" for b in raw],
        "bytes_raw": raw,
    }


def find_first_mismatch(
    expected: List[List[bool]],
    actual: List[List[bool]],
    order: Sequence[Tuple[int, int]],
) -> Optional[Tuple[int, Tuple[int, int], int, int]]:
    """Locate the first data-placement mismatch (zigzag order)."""
    for idx, (row, col) in enumerate(order):
        exp_bit = int(expected[row][col])
        asm_bit = int(actual[row][col])
        if exp_bit != asm_bit:
            return idx, (row, col), exp_bit, asm_bit
    return None


def build_expected_from_codewords(codewords: Sequence[int]) -> List[List[int]]:
    """Generate Python reference matrix using the ROM's codewords."""
    version_meta = get_version(DEFAULT_VERSION_ID)
    if len(codewords) != version_meta.total_codewords:
        raise ValueError(
            f"Expected {version_meta.total_codewords} codewords, got {len(codewords)}"
        )
    gen = QRMatrixGenerator(version_meta=version_meta)
    return gen.generate(list(codewords))


def draw_matrix_panel(
    draw: ImageDraw.ImageDraw,
    top_left: Tuple[int, int],
    matrix: List[List[bool]],
    reserved: Iterable[Tuple[int, int]],
    mismatches: Dict[Tuple[int, int], Tuple[int, int]],
    first_bad: Optional[Tuple[int, int]],
    cell: int,
    title: str,
) -> None:
    """Render a single 29x29 matrix panel."""
    x0, y0 = top_left
    reserved_set = set(reserved)
    for row in range(MATRIX_SIZE):
        for col in range(MATRIX_SIZE):
            pos = (row, col)
            actual_bit = int(matrix[row][col])
            fill = "#FFFFFF" if actual_bit == 0 else "#000000"

            if pos in reserved_set:
                fill = "#CCCCCC"
            if pos in mismatches:
                exp_bit, asm_bit = mismatches[pos]
                fill = "#FF8A80" if asm_bit else "#FFCDD2"
                if exp_bit and not asm_bit:
                    fill = "#FF7043"  # expected dark, got light

            x1 = x0 + col * cell
            y1 = y0 + row * cell
            draw.rectangle([x1, y1, x1 + cell - 1, y1 + cell - 1], fill=fill)

    if first_bad:
        fb_row, fb_col = first_bad
        fx = x0 + fb_col * cell
        fy = y0 + fb_row * cell
        draw.rectangle([fx, fy, fx + cell - 1, fy + cell - 1], outline="#FFD600", width=2)

    draw.text((x0, y0 - 14), title, fill="#000000")


def draw_visualization(
    expected: List[List[bool]],
    actual: List[List[bool]],
    mismatches: Dict[Tuple[int, int], Tuple[int, int]],
    first_bad: Optional[Tuple[int, int]],
    output_path: Path,
) -> None:
    """Save side-by-side PNG of ASM vs Python matrices."""
    cell = 12
    padding = 18
    width = MATRIX_SIZE * cell * 2 + padding * 3
    height = MATRIX_SIZE * cell + padding * 2
    img = Image.new("RGB", (width, height), "#F5F5F5")
    draw = ImageDraw.Draw(img)

    reserved = {(r, c) for r in range(MATRIX_SIZE) for c in range(MATRIX_SIZE) if is_reserved(r, c)}
    draw_matrix_panel(
        draw,
        (padding, padding),
        actual,
        reserved,
        mismatches,
        first_bad,
        cell,
        "ASM (test ROM)",
    )
    draw_matrix_panel(
        draw,
        (padding * 2 + MATRIX_SIZE * cell, padding),
        expected,
        reserved,
        {},
        None,
        cell,
        "Python reference",
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path)


def save_ram_dump(dump: Dict[str, Dict[str, object]], output_prefix: Path) -> None:
    """Write RAM dump to .txt and .json."""
    output_prefix.parent.mkdir(parents=True, exist_ok=True)
    json_path = output_prefix.with_suffix(".json")
    txt_path = output_prefix.with_suffix(".txt")

    with json_path.open("w") as handle:
        json.dump(dump, handle, indent=2)

    with txt_path.open("w") as handle:
        for name, section in dump.items():
            addr = section["addr"]
            length = section["length"]
            bytes_hex = section["bytes"]
            handle.write(f"{name} ({addr}, len={length}): {' '.join(bytes_hex)}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Visualize QR ASM data placement and RAM state.")
    parser.add_argument("--rom", default="qr_test_v3.gbc", help="Path to test ROM (default: qr_test_v3.gbc)")
    parser.add_argument("--frames", type=int, default=1200, help="Frames to run before capture (default: 1200)")
    parser.add_argument("--log", type=Path, help="Optional asm_zigzag_log.txt to pinpoint placement order")
    parser.add_argument("--output-prefix", type=Path, default=Path("test_output/qr_debug_viz"),
                        help="Base path for outputs (PNG + dumps)")
    args = parser.parse_args()

    rom_path = Path(args.rom)
    if not rom_path.is_absolute():
        rom_path = PROJECT_ROOT / rom_path

    sym_path = rom_path.with_suffix(".sym")
    if not sym_path.exists():
        raise SystemExit(f"Symbol file not found: {sym_path}. Build the ROM first.")

    symbols = load_symbols(sym_path)

    # Run ROM and capture RAM
    with GameBoyTestHarness(rom_path, headless=True) as harness:
        harness.tick(frames=args.frames, timeout_seconds=max(30, args.frames // 20))

        sections = {}
        capture_targets = {
            "wQRCodewords": DATA_CODEWORDS,
            "wQRMatrix": MATRIX_BYTES,
            "wQRDataTempRow": 1,
            "wQRDataTempCol": 1,
            "wQRZigzagDirection": 1,
            "wQRECCDataBytes": 1,
            "wQRECCTotalBytes": 1,
            "wQRTempRow": 1,
            "wQRTempCol": 1,
            "wQRTempBank": 1,
            "wQRCurrentByte": 1,
            "wQRByteIndex": 1,
            "wQRBitPosition": 1,
            "wQRBitstreamPosition": 1,
        }

        for name, length in capture_targets.items():
            section = capture_ram_section(harness, symbols, name, length)
            if section:
                sections[name] = section

        if "wQRCodewords" not in sections or "wQRMatrix" not in sections:
            raise SystemExit("Failed to capture wQRCodewords or wQRMatrix from RAM.")

        codewords_raw = sections["wQRCodewords"]["bytes_raw"]
        matrix_raw = sections["wQRMatrix"]["bytes_raw"]

        # Build reference and actual matrices
        expected_matrix = build_expected_from_codewords(codewords_raw)
        actual_matrix = bytes_to_matrix(matrix_raw)

    # Parse optional ASM placement log
    asm_log = parse_debug_log(args.log) if args.log and args.log.exists() else []

    data_positions = data_order()
    mismatches: Dict[Tuple[int, int], Tuple[int, int]] = {}
    for row in range(MATRIX_SIZE):
        for col in range(MATRIX_SIZE):
            exp_bit = int(expected_matrix[row][col])
            asm_bit = int(actual_matrix[row][col])
            if exp_bit != asm_bit:
                mismatches[(row, col)] = (exp_bit, asm_bit)

    first_bad = find_first_mismatch(expected_matrix, actual_matrix, data_positions)

    # Cross-check with log if present
    log_first_bad: Optional[Tuple[int, Dict[str, int]]] = None
    if asm_log:
        for entry in asm_log:
            row, col, bit = entry["row"], entry["col"], entry["bit"]
            exp_bit = int(expected_matrix[row][col])
            if exp_bit != bit:
                log_first_bad = (entry["index"], entry)
                break

    png_path = args.output_prefix.with_suffix(".png")
    draw_visualization(
        expected=[[bool(v) for v in row] for row in expected_matrix],
        actual=actual_matrix,
        mismatches=mismatches,
        first_bad=first_bad[1] if first_bad else None,
        output_path=png_path,
    )

    save_ram_dump(sections, args.output_prefix.with_name(f"{args.output_prefix.name}_ram"))

    print("\n=== QR Debug Visualizer ===")
    print(f"ROM: {rom_path}")
    print(f"Frames: {args.frames}")
    print(f"PNG: {png_path}")
    print(f"RAM dump: {args.output_prefix.with_name(f'{args.output_prefix.name}_ram.txt')}")

    if first_bad:
        idx, (row, col), exp_bit, asm_bit = first_bad
        print(f"\nFirst data mismatch (zigzag order): #{idx} at ({row},{col}) exp={exp_bit} got={asm_bit}")
    else:
        print("\nNo data mismatches detected between ASM and Python matrices.")

    if log_first_bad:
        idx, entry = log_first_bad
        print(f"First mismatch in asm log: #{idx} at ({entry['row']},{entry['col']}) bit={entry['bit']}")

    if not asm_log:
        print("No asm_zigzag_log provided; using matrix comparison only.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
