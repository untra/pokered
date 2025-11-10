"""
Debug trace test - reads actual coordinates written by ASM zigzag.

Compares first 20 placements from ASM against Python reference.
"""
import pytest
from pathlib import Path

try:
    from tests.qr.gb_harness import GameBoyTestHarness
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

from tests.qr.test_matrix import QRMatrixGenerator

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


def get_python_reference_placements():
    """Get first 20 placements from Python reference."""
    gen = QRMatrixGenerator()

    size = 29
    col = size - 1  # Start at 28
    direction = -1  # -1 = up

    placements = []
    for strip_idx in range(15):  # Process enough strips
        if col == 6:
            col -= 1

        for row_idx in range(size):
            if direction == -1:
                row = size - 1 - row_idx
            else:
                row = row_idx

            # Try right column
            if not gen._is_reserved(row, col):
                placements.append((row, col))
                if len(placements) >= 20:
                    break

            # Try left column
            if not gen._is_reserved(row, col - 1):
                placements.append((row, col - 1))
                if len(placements) >= 20:
                    break

        if len(placements) >= 20:
            break

        col -= 2
        direction *= -1

    return placements[:20]


@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
def test_zigzag_debug_trace():
    """Compare ASM zigzag coordinates with Python reference."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    # Get Python reference
    python_placements = get_python_reference_placements()

    print("\n=== Python Reference (first 20 placements) ===")
    for i, (row, col) in enumerate(python_placements):
        print(f"{i:2d}: ({row:2d},{col:2d})")

    # Run ROM and read debug log
    with GameBoyTestHarness(ROM_PATH) as harness:
        # Wait for matrix generation (~900 frames)
        harness.tick(frames=900)

        # Load symbol for wQRDebugCoords
        sym_path = ROM_PATH.with_suffix('.sym')
        symbols = {}
        with open(sym_path) as f:
            for line in f:
                if ':' in line:
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        addr_str = parts[0].split(':')[1]
                        symbol = parts[1]
                        symbols[symbol] = int(addr_str, 16)

        debug_coords_addr = symbols['wQRDebugCoords']

        # Read first 40 bytes (20 placements * 2 bytes each)
        debug_data = harness.read_memory(debug_coords_addr, 40)

        # Read debug instrumentation values from dedicated buffer
        # Instrumentation buffer starts at wQRDebugCoords + 40 (since coords buffer is 40 bytes)
        instrumentation_base = debug_coords_addr + 40

        # Read instrumentation fields (8 bytes total at base + offsets)
        desc_ptr_addr = symbols['wQRDebugDescriptorPtr']
        desc_ptr_bytes = harness.read_memory(desc_ptr_addr, 2)
        desc_ptr_lo = desc_ptr_bytes[0]
        desc_ptr_hi = desc_ptr_bytes[1]

        module_count_capture = harness.read_memory(symbols['wQRDebugModuleCount'], 1)[0]
        pair_count_after_set = harness.read_memory(symbols['wQRDebugPairCountAfterSet'], 1)[0]
        pair_count_before_call = harness.read_memory(symbols['wQRDebugPairCountBeforeCall'], 1)[0]
        pair_count_at_entry = harness.read_memory(symbols['wQRDebugPairCountAtEntry'], 1)[0]
        initial_column = harness.read_memory(symbols['wQRDebugInitialColumn'], 1)[0]
        instrumentation_marker = harness.read_memory(symbols['wQRDebugInstrumentationMarker'], 1)[0]

        # Ground truth check: read wQRPairCount directly (no instrumentation dependency)
        actual_pair_count = harness.read_memory(symbols['wQRPairCount'], 1)[0]

        # Also check the copy at 0xC438 and direct read now
        copy_data = harness.read_memory(0xC438, 2)
        direct_data = harness.read_memory(0xC129, 2)
        load_current_version_debug = harness.read_memory(0xC606, 4)

        # Check execution markers
        markers = harness.read_memory(0xC600, 0x25)
        print(f"\n=== Execution Markers ===")
        print(f"Entry: 0x{markers[0]:02X} (expect 0xDD)")
        print(f"GenerateECC returned: 0x{markers[0x10]:02X} (expect 0xAA)")
        print(f"ECC passed: 0x{markers[0x11]:02X} (expect 0xEE)")
        print(f"Before GenerateQRMatrix: 0x{markers[0x12]:02X} (expect 0xDD)")
        print(f"After GenerateQRMatrix: 0x{markers[0x13]:02X} (expect 0xFF)")
        print(f"Matrix success: 0x{markers[0x14]:02X} (expect 0xCC)")
        print(f"Instrumentation marker (from buffer): 0x{instrumentation_marker:02X} (expect 0xBE)")

        # Read new debug values
        descriptor_debug = harness.read_memory(0xC750, 2)
        first_byte_matrix = descriptor_debug[0]
        raw_byte_from_descriptor = descriptor_debug[1]

        # Read descriptor pointer snapshots
        after_load = harness.read_memory(0xC760, 2)
        before_get = harness.read_memory(0xC762, 2)
        after_get = harness.read_memory(0xC764, 2)

        # Read what the first GetModuleCount returned (stored at 0xC43B)
        first_module_count = harness.read_memory(0xC43B, 1)[0]

        print(f"\n=== Descriptor Pointer Tracking ===")
        print(f"After LoadCurrentVersion: 0x{after_load[1]:02X}{after_load[0]:02X}")
        print(f"Before first GetModuleCount: 0x{before_get[1]:02X}{before_get[0]:02X}")
        print(f"After first GetModuleCount: 0x{after_get[1]:02X}{after_get[0]:02X}")
        print(f"First GetModuleCount returned: {first_module_count} (expected: 29)")

        print(f"\n=== Debug Initialization Values ===")
        print(f"Instrumentation marker (expect 0xBE): 0x{instrumentation_marker:02X}")
        print(f"Ground truth wQRPairCount (direct read): {actual_pair_count} (expected: 29)")
        print(f"Runtime wCurrentQRVersionPtr: 0x{desc_ptr_hi:02X}{desc_ptr_lo:02X}")
        print(f"Copy at 0xC438 (early backup): 0x{copy_data[1]:02X}{copy_data[0]:02X}")
        print(f"Direct read from 0xC129 (current): 0x{direct_data[1]:02X}{direct_data[0]:02X}")
        print(f"LoadCurrentVersion debug (HL): 0x{load_current_version_debug[1]:02X}{load_current_version_debug[0]:02X}")
        print(f"LoadCurrentVersion debug (readback): 0x{load_current_version_debug[3]:02X}{load_current_version_debug[2]:02X}")
        print(f"First byte of wQRMatrix before GetModuleCount: 0x{first_byte_matrix:02X}")
        print(f"Raw byte read from descriptor[1]: {raw_byte_from_descriptor} (expected: 29)")
        print(f"wQRPairCount after GetModuleCount: {pair_count_after_set} (expected: 29)")
        print(f"wQRPairCount before PlaceDataModules call: {pair_count_before_call} (expected: 29)")
        print(f"wQRPairCount at PlaceDataModules entry: {pair_count_at_entry} (expected: 29)")
        print(f"Cached module count (e): {module_count_capture} (expected: 29)")
        print(f"Initial column (c): {initial_column} (expected: 28)")

        # Read extended instrumentation fields
        seq_start = harness.read_memory(symbols['wQRDebugSequenceStart'], 1)[0]
        seq_start_strip = harness.read_memory(symbols['wQRDebugSequenceStartStrip'], 1)[0]
        seq_module_cache = harness.read_memory(symbols['wQRDebugSequenceModuleCache'], 1)[0]
        seq_row_init = harness.read_memory(symbols['wQRDebugSequenceRowInit'], 1)[0]
        seq_right_attempt = harness.read_memory(symbols['wQRDebugSequenceRightAttempt'], 1)[0]
        seq_left_attempt = harness.read_memory(symbols['wQRDebugSequenceLeftAttempt'], 1)[0]
        seq_strip_complete = harness.read_memory(symbols['wQRDebugSequenceStripComplete'], 1)[0]

        first_capture_marker = harness.read_memory(symbols['wQRDebugFirstCaptureMarker'], 1)[0]
        first_row_b = harness.read_memory(symbols['wQRDebugFirstRow'], 1)[0]
        first_col_c = harness.read_memory(symbols['wQRDebugFirstCol'], 1)[0]
        first_iter_d = harness.read_memory(symbols['wQRDebugFirstIter'], 1)[0]
        first_cached_e = harness.read_memory(symbols['wQRDebugFirstModuleCache'], 1)[0]
        first_row_buffer = harness.read_memory(symbols['wQRDebugFirstRowBuffer'], 1)[0]

        # Read new zigzag corruption debugging fields (DEBUGGING_ZIGZAG.md)
        row_after_calc = harness.read_memory(symbols['wQRDebugRowAfterCalc'], 1)[0]
        col_after_calc = harness.read_memory(symbols['wQRDebugColAfterCalc'], 1)[0]
        try_place_counter = harness.read_memory(symbols['wQRDebugTryPlaceBitCounter'], 1)[0]
        first_try_place_row = harness.read_memory(symbols['wQRDebugFirstTryPlaceBitRow'], 1)[0]
        first_try_place_col = harness.read_memory(symbols['wQRDebugFirstTryPlaceBitCol'], 1)[0]
        initial_direction = harness.read_memory(symbols['wQRDebugInitialDirection'], 1)[0]
        temp_col_value = harness.read_memory(symbols['wQRDebugTempColValue'], 1)[0]

        # Read existing IsModuleReserved trace (first 10 calls, 4 bytes each)
        reserve_trace_counter = harness.read_memory(0xC800, 1)[0]
        reserve_trace = harness.read_memory(0xC801, 40)  # $C800 is counter, $C801+ is log

        # DEBUG: Read BC before/after try_place_bit at caller level
        bc_before_try_place = harness.read_memory(0xC7F5, 2)
        bc_after_try_place = harness.read_memory(0xC7F7, 2)

        # NEW DEBUG: Read BC after pop at line 456
        bc_after_pop_456 = harness.read_memory(0xC7FA, 2)

        # NEW DEBUG: Read BC before/after IsModuleReserved
        bc_before_reserved = harness.read_memory(0xC7F1, 2)
        bc_after_reserved = harness.read_memory(0xC7FD, 2)

        # Read wQRTempCol value
        temp_col_mem = harness.read_memory(symbols['wQRDataTempCol'], 1)[0]
        pair_count_final = harness.read_memory(symbols['wQRPairCount'], 1)[0]

        # NEW DEBUG: Read BC immediately before store to wQRDebugCoords
        bc_before_any_instr = harness.read_memory(0xC7F5, 2)  # Immediately after pop at line 501 (NEW)
        bc_in_first_instr = harness.read_memory(0xC7FA, 2)  # Inside first instrumentation block (line 512-514)
        bc_after_instr_pop = harness.read_memory(0xC7ED, 2)  # Capture point 1 (line 526-529)
        bc_after_counter_increment = harness.read_memory(0xC7E6, 2)  # Capture point 2 (line 550-553)
        bc_at_log_start = harness.read_memory(0xC7E9, 2)  # Capture point 3 (line 568-571)
        bc_before_store = harness.read_memory(0xC7E2, 2)  # Capture before store (line 602-605)
        dest_addr = harness.read_memory(0xC7E4, 2)

        print(f"\n=== Sequence Markers ===")
        print(f"Start: 0x{seq_start:02X}  StartStrip: 0x{seq_start_strip:02X}  Cache: 0x{seq_module_cache:02X}")
        print(f"RowInit: 0x{seq_row_init:02X}  RightAttempt: 0x{seq_right_attempt:02X}  LeftAttempt: 0x{seq_left_attempt:02X}")
        print(f"StripComplete: 0x{seq_strip_complete:02X}")
        print(f"First capture marker: 0x{first_capture_marker:02X}")
        print(f"wQRRowBuffer BEFORE first call: {first_row_buffer} (expected: 0)")

        print(f"\n=== First try_place_bit Call ===")
        print(f"Register b (row): {first_row_b} (expected: 28)")
        print(f"Register c (col): {first_col_c} (expected: 28)")
        print(f"Register d (iter index): {first_iter_d} (expected: 0)")
        print(f"Register e (cached count): {first_cached_e} (expected: 29)")

        print(f"\n=== Zigzag Corruption Analysis (DEBUGGING_ZIGZAG.md) ===")
        print(f"Initial direction flag: {initial_direction} (expect: 255 = ZIGZAG_UP)")
        print(f"wQRPairCount (final memory read): {pair_count_final} (expect: 29)")
        print(f"wQRTempCol value (first load via instrumentation): {temp_col_value} (expect: 28)")
        print(f"wQRTempCol value (final memory read): {temp_col_mem} (expect: 28)")
        print(f"Row after .row_calculated: {row_after_calc} (expect: 28)")
        print(f"Col after .row_calculated: {col_after_calc} (expect: 28)")
        print(f"try_place_bit counter: {try_place_counter} (expect: 1 if captured)")
        print(f"Row at first try_place_bit: {first_try_place_row} (expect: 28)")
        print(f"Col at first try_place_bit: {first_try_place_col} (expect: 28)")

        # Corruption detection
        if row_after_calc != 28 or col_after_calc != 28:
            print(f"⚠️  CORRUPTION DETECTED at .row_calculated!")
            print(f"   Row error: {28 - row_after_calc}, Col error: {28 - col_after_calc}")
        elif first_try_place_row != 28 or first_try_place_col != 28:
            print(f"⚠️  CORRUPTION DETECTED between .row_calculated and try_place_bit!")
            print(f"   Row error: {28 - first_try_place_row}, Col error: {28 - first_try_place_col}")
        else:
            print(f"✅ No corruption detected in coordinate pipeline")

        print(f"\n=== BC Register Debugging ===")
        print(f"BC at first try_place_bit entry (callee): ({first_try_place_row}, {first_try_place_col})")
        print(f"BC BEFORE IsModuleReserved: ({bc_before_reserved[0]}, {bc_before_reserved[1]})")
        print(f"BC AFTER IsModuleReserved: ({bc_after_reserved[0]}, {bc_after_reserved[1]})")
        print(f"BC after pop at line 456 (after Set functions): ({bc_after_pop_456[0]}, {bc_after_pop_456[1]})")
        print(f"BC immediately after pop at line 501: ({bc_before_any_instr[0]}, {bc_before_any_instr[1]}) ← NEW")
        print(f"BC in first instrumentation block (line 512): ({bc_in_first_instr[0]}, {bc_in_first_instr[1]}) ← After push at 514")
        print(f"BC after instrumentation pop (line 526): ({bc_after_instr_pop[0]}, {bc_after_instr_pop[1]}) ← After pop at 527")
        print(f"BC after counter increment (line 550): ({bc_after_counter_increment[0]}, {bc_after_counter_increment[1]})")
        print(f"BC at log section start (line 568): ({bc_at_log_start[0]}, {bc_at_log_start[1]})")
        print(f"BC immediately before store (line 602): ({bc_before_store[0]}, {bc_before_store[1]}) ← CRITICAL")
        print(f"Destination address for store: 0x{dest_addr[1]:02X}{dest_addr[0]:02X} (expect wQRDebugCoords base)")
        print(f"BC after first try_place_bit return (caller): ({bc_after_try_place[0]}, {bc_after_try_place[1]})")

        print(f"\n=== First 10 IsModuleReserved Calls (total: {reserve_trace_counter}) ===")
        for i in range(min(10, reserve_trace_counter)):
            row = reserve_trace[i*4 + 0]
            col = reserve_trace[i*4 + 1]
            result = reserve_trace[i*4 + 2]  # 0xFF = reserved, other = not reserved
            res_str = "RESERVED" if result == 0xFF else "FREE"
            print(f"Call {i}: ({row:2d},{col:2d}) → {res_str}")

        # Parse coordinates
        asm_placements = []
        for i in range(20):
            row = debug_data[i * 2]
            col = debug_data[i * 2 + 1]
            asm_placements.append((row, col))

        print("\n=== ASM Actual (first 20 placements) ===")
        for i, (row, col) in enumerate(asm_placements):
            print(f"{i:2d}: ({row:2d},{col:2d})")

        # Compare
        print("\n=== Comparison ===")
        mismatches = []
        for i, (py_coords, asm_coords) in enumerate(zip(python_placements, asm_placements)):
            if py_coords != asm_coords:
                mismatches.append((i, py_coords, asm_coords))
                print(f"❌ Placement {i:2d}: Python=({py_coords[0]:2d},{py_coords[1]:2d}) ASM=({asm_coords[0]:2d},{asm_coords[1]:2d})")
            else:
                print(f"✓  Placement {i:2d}: ({py_coords[0]:2d},{py_coords[1]:2d})")

        if mismatches:
            print(f"\n{len(mismatches)}/20 placements INCORRECT")
            print(f"First mismatch at index {mismatches[0][0]}")
            pytest.fail(f"Zigzag placement mismatch: {len(mismatches)}/20 wrong")
        else:
            print("\n✅ All 20 placements CORRECT!")


if __name__ == "__main__":
    test_zigzag_debug_trace()
