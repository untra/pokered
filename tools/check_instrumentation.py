#!/usr/bin/env python3
"""
Check instrumentation markers to trace execution flow.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.test_matrix_integrity import wait_for_matrix_ready

ROM_PATH = Path(__file__).parent.parent / "qr_test_v3.gbc"


def check_markers(harness):
    """Check all instrumentation markers"""

    markers = {
        "Entry marker": 0xC600,
        "GenerateECC returned": 0xC610,
        "ECC passed": 0xC611,
        "Before GenerateQRMatrix": 0xC612,
        "After GenerateQRMatrix": 0xC613,
        "Matrix generation success": 0xC614,
        "Completion marker": 0xC415,

        # Function breadcrumbs
        "PlaceFinderPatterns breadcrumb": 0xC620,
        "PlaceTimingPatterns breadcrumb": 0xC621,
        "PlaceAlignmentPattern breadcrumb": 0xC622,

        # Matrix buffer info
        "wQRMatrix high": 0xC400,
        "wQRMatrix low": 0xC401,

        # First bytes after generation
        "Matrix byte 0": 0xC408,  # wQRTestActualByte
        "Matrix byte 1": 0xC409,  # wQRTestExpectedByte

        # ConvertToTiles instrumentation
        "ConvertToTiles entry": 0xC409,
        "ConvertToTiles completion": 0xC40A,
        "Tile counter": 0xC458,

        # QRLookupModule instrumentation
        "Lookup byte index high": 0xC440,
        "Lookup byte index low": 0xC441,
        "Lookup bit mask": 0xC442,
        "Lookup matrix byte": 0xC443,
        "Lookup captured flag": 0xC444,
        "Lookup actual read": 0xC445,
        "Lookup actual mask": 0xC446,

        # LCD state
        "LCD state before": 0xC434,
        "LCD off verified": 0xC41E,
        "LCD after conversion": 0xC41F,
    }

    print("\n" + "=" * 80)
    print("INSTRUMENTATION MARKERS")
    print("=" * 80)

    for name, addr in sorted(markers.items(), key=lambda x: x[1]):
        value = harness.read_memory(addr, 1)  # Returns single int when length=1
        if value != 0:
            print(f"  0x{addr:04X}: {name:40s} = 0x{value:02X}")

    # Check wQRMatrix address
    matrix_h = harness.read_memory(0xC400, 1)
    matrix_l = harness.read_memory(0xC401, 1)
    if matrix_h != 0 or matrix_l != 0:
        matrix_addr = (matrix_h << 8) | matrix_l
        print(f"\nwQRMatrix address: 0x{matrix_addr:04X}")

        # Read first 16 bytes
        first_bytes = harness.read_memory(matrix_addr, 16)
        print(f"First 16 bytes at matrix address:")
        print(f"  {' '.join(f'{b:02X}' for b in first_bytes)}")

    # Check descriptor pointers
    desc_ptr_l = harness.read_memory(0xC438, 1)
    desc_ptr_h = harness.read_memory(0xC439, 1)
    desc_bank = harness.read_memory(0xC43A, 1)
    module_count = harness.read_memory(0xC43B, 1)
    total_codewords_l = harness.read_memory(0xC43C, 1)
    total_codewords_h = harness.read_memory(0xC43D, 1)

    if any([desc_ptr_l, desc_ptr_h, desc_bank, module_count, total_codewords_l]):
        print(f"\nDescriptor Info:")
        print(f"  Pointer: 0x{(desc_ptr_h << 8) | desc_ptr_l:04X}")
        print(f"  Bank: {desc_bank}")
        print(f"  Module count: {module_count}")
        print(f"  Total codewords: {(total_codewords_h << 8) | total_codewords_l}")

    # Check QRLookupModule details
    lookup_captured = harness.read_memory(0xC444, 1)
    if lookup_captured:
        byte_idx_h = harness.read_memory(0xC440, 1)
        byte_idx_l = harness.read_memory(0xC441, 1)
        bit_mask = harness.read_memory(0xC442, 1)
        matrix_byte = harness.read_memory(0xC443, 1)
        actual_read = harness.read_memory(0xC445, 1)
        actual_mask = harness.read_memory(0xC446, 1)

        print(f"\nFirst QRLookupModule call:")
        print(f"  Byte index: {(byte_idx_h << 8) | byte_idx_l}")
        print(f"  Bit mask: 0x{bit_mask:02X}")
        print(f"  Matrix byte (calculated): 0x{matrix_byte:02X}")
        print(f"  Matrix byte (actual read): 0x{actual_read:02X}")
        print(f"  Actual mask: 0x{actual_mask:02X}")

    # Check function breadcrumbs
    bc1 = harness.read_memory(0xC530, 1)
    bc2 = harness.read_memory(0xC531, 1)
    bc3 = harness.read_memory(0xC532, 1)

    if any([bc1, bc2, bc3]):
        print(f"\nFunction Entry Breadcrumbs:")
        if bc1: print(f"  PlaceFinderPatterns: 0x{bc1:02X} (expected 0xB0)")
        if bc2: print(f"  PlaceTimingPatterns: 0x{bc2:02X} (expected 0xC0)")
        if bc3: print(f"  PlaceAlignmentPattern: 0x{bc3:02X} (expected 0xC5)")


def main():
    if not ROM_PATH.exists():
        print(f"❌ ROM not found: {ROM_PATH}")
        return 1

    print("Loading ROM and checking instrumentation...")

    with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
        result = wait_for_matrix_ready(harness, max_frames=900, check_interval=10)

        if not result.success:
            print(f"❌ Timed out after {result.frames_elapsed} frames")
            return 1

        print(f"✅ Completed in {result.frames_elapsed} frames")

        check_markers(harness)

    return 0


if __name__ == "__main__":
    sys.exit(main())
